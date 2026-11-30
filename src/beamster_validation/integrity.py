"""Inventory and NIfTI checks in stored voxel coordinates."""
import hashlib
import re
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import nibabel as nib
import numpy as np

PATTERN = re.compile(r"(Dataset_([AB])_\d{3})(_segm)?\.nii(?:\.gz)?")
COHORTS = ("Dataset_A", "Dataset_B")


def inventory(root):
    records = defaultdict(dict)
    issues = []
    for cohort in COHORTS:
        directory = root / cohort
        if not directory.is_dir():
            issues.append(dict(kind="missing_cohort", item=cohort))
        for path in sorted(directory.rglob("*")):
            if not path.is_file():
                continue
            match = PATTERN.fullmatch(path.name)
            if not match or f"Dataset_{match[2]}" != cohort or path.parent != directory:
                issues.append(dict(kind="unexpected_file", item=str(path.relative_to(root))))
                continue
            identifier, role = match[1], "gt" if match[3] else "mri"
            if role in records[identifier]:
                issues.append(dict(kind="duplicate_identifier", item=identifier, role=role))
                records[identifier][role] = None
            else:
                records[identifier][role] = path
    for identifier, roles in records.items():
        for role in ("mri", "gt"):
            if role not in roles:
                issues.append(dict(kind="missing_file", item=identifier, role=role))
    return dict(records), issues


def sha_file(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def describe(path, assume_mm=False, file_digest=None):
    img = nib.load(path)
    if len(img.shape) != 3 or min(img.shape) < 1:
        raise ValueError("Image must have three nonempty dimensions")
    unit, time_unit = img.header.get_xyzt_units()
    scale = {"mm": 1, "meter": 1000, "micron": 0.001}.get(unit)
    if unit == "unknown" and assume_mm:
        scale = 1
    if scale is None:
        raise ValueError("Unspecified spatial unit requires explicit --assume-mm")
    affine = img.affine.copy()
    affine[:3] *= scale
    spacing = np.array(img.header.get_zooms()) * scale
    volume = abs(float(np.linalg.det(affine[:3, :3])))
    if (not np.isfinite(affine).all() or not np.isfinite(volume) or volume <= 0
            or not np.allclose(affine[3], [0, 0, 0, 1])
            or np.any(spacing <= 0)
            or not np.allclose(np.linalg.norm(affine[:3, :3], axis=0), spacing,
                               rtol=1e-5, atol=1e-6)):
        raise ValueError("Invalid affine or inconsistent voxel spacing")
    forms = {}
    for name, getter in (("qform", img.get_qform), ("sform", img.get_sform)):
        matrix, code = getter(coded=True)
        if matrix is not None:
            matrix[:3] *= scale
            if not np.isfinite(matrix).all() or not np.linalg.det(matrix[:3, :3]):
                raise ValueError(f"Invalid coded {name}")
        forms[name] = dict(code=int(code), matrix=None if matrix is None else matrix.tolist())
    warnings = []
    if not any(form["code"] for form in forms.values()):
        warnings.append("fallback_affine")
    if all(form["code"] for form in forms.values()) and not np.allclose(
        forms["qform"]["matrix"], forms["sform"]["matrix"], rtol=0, atol=1e-3
    ):
        warnings.append("coded_forms_disagree")
    header_fields = {key: hashlib.sha256(np.asarray(img.header[key]).tobytes()).hexdigest()
                     for key in img.header.keys()}
    header_fields["extensions"] = hashlib.sha256(
        repr([(ext.get_code(), ext.content) for ext in img.header.extensions]).encode()
    ).hexdigest()
    text_fields = [bytes(img.header[key]).strip(b"\0 ") for key in ("descrip", "aux_file", "intent_name")]
    data = np.asanyarray(img.dataobj)
    digest = hashlib.sha256()
    # Float64 exactly represents all supported integer and floating voxel samples.
    # Stream bounded buffers in logical Fortran order so endianness and storage layout do not matter.
    for chunk in np.nditer(data, flags=["external_loop", "buffered"], order="F", buffersize=262144):
        if not np.isfinite(chunk).all() or data.dtype.kind not in "buif" or (
            data.dtype.kind in "ui" and data.dtype.itemsize >= 8
            and (chunk.max() > 2**53 or chunk.min() < -(2**53))
        ) or (data.dtype.kind == "f" and data.dtype.itemsize > 8):
            raise ValueError("Nonfinite or unsupported voxel values")
        values = chunk.astype("<f8", copy=True)
        values[values == 0] = 0
        digest.update(values.tobytes())
    return dict(shape=list(img.shape), affine_mm=affine.tolist(), spacing_mm=spacing.tolist(),
                orientation=list(nib.aff2axcodes(affine)), voxel_mm3=volume, unit=unit,
                time_unit=time_unit, dtype=str(img.get_data_dtype()), forms=forms,
                scaling=[float(img.dataobj.slope), float(img.dataobj.inter)],
                header_fields=header_fields, text_fields_present=sum(bool(v) for v in text_fields),
                extensions=len(img.header.extensions), file_sha256=file_digest or sha_file(path),
                voxel_sha256=digest.hexdigest(), warnings=warnings), data


def compatible(a, b):
    return (a["shape"] == b["shape"] and a["orientation"] == b["orientation"]
            and np.allclose(a["spacing_mm"], b["spacing_mm"], rtol=1e-5, atol=1e-6)
            and np.allclose(a["affine_mm"], b["affine_mm"], rtol=0, atol=1e-3))


def duplicate_candidates(files):
    groups = defaultdict(list)
    for identifier, roles in files.items():
        for role, info in roles.items():
            groups[(role, tuple(info["shape"]), info["voxel_sha256"])].append(identifier)
    candidates = defaultdict(dict)
    for (role, _, _), identifiers in groups.items():
        for a, b in combinations(sorted(identifiers), 2):
            candidates[(a, b)][role] = compatible(files[a][role], files[b][role])
    return [{"a": a, "b": b, "matching_arrays": roles,
             "cross_cohort": a[:9] != b[:9],
             "pair_duplicate": roles == {"mri": True, "gt": True}}
            for (a, b), roles in sorted(candidates.items())]


def snapshot(root):
    return {str(path.relative_to(root)): (path.stat().st_size, path.stat().st_mtime_ns)
            for path in root.rglob("*") if path.is_file() and not path.name.startswith("~$")}


def safe_outputs(roots, *outputs):
    for output in outputs:
        resolved = Path(output).resolve()
        for root in roots:
            if resolved.is_relative_to(root.resolve()) or root.resolve().is_relative_to(resolved):
                raise ValueError("Output locations must be separate from input datasets")
