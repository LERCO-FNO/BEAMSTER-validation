"""Command-line entry point for validation and release comparison."""
import argparse
import csv
import importlib.metadata
import json
import platform
from collections import Counter
from pathlib import Path

import numpy as np

from .comparison import KNOWN, compare, tables
from .integrity import COHORTS, compatible, describe, duplicate_candidates, inventory, safe_outputs, sha_file, snapshot
from .lesions import component_sizes, summarize


def analyze(root, assume_mm, reusable=None):
    initial = snapshot(root)
    records, issues = inventory(root)
    files, exams, lesions = {}, [], []
    prior_exams = {row["identifier"]: row for row in reusable["exams"]} if reusable else {}
    prior_lesions = {}
    if reusable:
        for row in reusable["lesions"]:
            prior_lesions.setdefault(row["identifier"], []).append(row)
    for index, (identifier, paths) in enumerate(sorted(records.items()), 1):
        roles = files[identifier] = {}
        print(f"Exam {index}/{len(records)} ({identifier})", flush=True)
        for role, path in sorted(paths.items()):
            if path is None:
                continue
            try:
                old = reusable["files"].get(identifier, {}).get(role) if reusable else None
                digest = sha_file(path)
                reuse = old and digest == old["file_sha256"] and (
                    role == "mri" or identifier in prior_exams
                )
                if reuse:
                    info, data = old, None
                else:
                    info, data = describe(path, assume_mm, digest)
                roles[role] = info
                for warning in info["warnings"]:
                    issues.append(dict(kind=warning, item=identifier, role=role, severity="review"))
                if role == "gt" and reuse:
                    exams.append(prior_exams[identifier])
                    lesions.extend(prior_lesions.get(identifier, []))
                    if not prior_exams[identifier]["lesions"]:
                        issues.append(dict(kind="empty_mask", item=identifier, severity="review"))
                    elif prior_exams[identifier]["foreground_voxels"] == np.prod(info["shape"]):
                        issues.append(dict(kind="full_mask", item=identifier, severity="review"))
                elif role == "gt":
                    sizes = component_sizes(data)
                    if not sizes or sum(sizes) == data.size:
                        issues.append(dict(kind="empty_mask" if not sizes else "full_mask",
                                           item=identifier, severity="review"))
                    volumes = [size * info["voxel_mm3"] / 1000 for size in sizes]
                    exams.append(dict(identifier=identifier, lesions=len(sizes), foreground_voxels=sum(sizes),
                                      voxel_mm3=info["voxel_mm3"], total_cm3=sum(volumes)))
                    lesions.extend(dict(identifier=identifier, component=i, voxels=size, volume_cm3=volume)
                                   for i, (size, volume) in enumerate(zip(sizes, volumes), 1))
                elif (old.get("constant_mri", False) if reuse else np.min(data) == np.max(data)):
                    info["constant_mri"] = True
                    issues.append(dict(kind="constant_mri", item=identifier, severity="review"))
                del data
            except Exception as exc:
                issues.append(dict(kind="invalid_image", item=identifier, role=role, error=str(exc)))
        if len(roles) == 2 and not compatible(roles["mri"], roles["gt"]):
            issues.append(dict(kind="pair_geometry", item=identifier))
    duplicates = duplicate_candidates(files)
    for pair in duplicates:
        if not pair["pair_duplicate"]:
            issues.append(dict(kind="partial_or_geometry_mismatched_duplicate",
                               item=[pair["a"], pair["b"]], severity="review"))
    sheet_data = tables(root, files, issues)
    preserved = initial == snapshot(root)
    if not preserved:
        issues.append(dict(kind="input_snapshot_changed", item="release"))
    summary = []
    for cohort in (*COHORTS, "Combined"):
        summary.append(dict(dataset=cohort, **summarize(
            sum(key.startswith(cohort) or cohort == "Combined" for key in files),
            [row["volume_cm3"] for row in lesions
             if row["identifier"].startswith(cohort) or cohort == "Combined"])))
    return dict(files=files, exams=exams, lesions=lesions, issues=issues, duplicates=duplicates,
                tables=sheet_data, summary=summary, snapshot_unchanged=preserved,
                input_manifest=initial)


def write_csv(path, rows, fields=None):
    with path.open("w", encoding="utf-8", newline="") as stream:
        if fields or rows:
            writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def save_release(output, release, name):
    output.mkdir(parents=True, exist_ok=True)
    # Record table membership and hashes without copying clinical cell values.
    technical = dict(release, tables={
        name: {**{k: v for k, v in info.items() if k not in ("rows", "header")},
               "identifiers": sorted(info.get("rows", {}))}
        for name, info in release["tables"].items()
    })
    write_json(output / f"{name}_technical.json", technical)
    write_csv(output / f"{name}_lesions.csv", release["lesions"],
              ["identifier", "component", "voxels", "volume_cm3"])
    write_csv(output / f"{name}_examinations.csv", release["exams"],
              ["identifier", "lesions", "foreground_voxels", "voxel_mm3", "total_cm3"])
    write_json(output / f"{name}_duplicates.json", release["duplicates"])


def environment():
    return dict(python=platform.python_version(), platform=platform.system(),
                packages={dist.metadata["Name"]: dist.version for dist in sorted(
                    importlib.metadata.distributions(), key=lambda d: d.metadata["Name"].lower())})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("validate", "compare"))
    parser.add_argument("--dataset", type=Path, required=True, help="Release to validate (v2 for compare)")
    parser.add_argument("--original", type=Path, help="Original release required for compare")
    parser.add_argument("--private", type=Path, required=True, help="Git-ignored detailed results directory")
    parser.add_argument("--public", type=Path, required=True, help="Aggregate results directory")
    parser.add_argument("--assume-mm", action="store_true", help="Interpret unspecified spatial units as mm")
    args = parser.parse_args()
    if (args.mode == "compare") != bool(args.original):
        parser.error("--original is required for compare and applies only to compare")
    roots = [args.dataset] + ([args.original] if args.original else [])
    if any(not root.is_dir() for root in roots):
        parser.error("All input releases must be existing directories")
    if args.public.resolve().is_relative_to(args.private.resolve()) or args.private.resolve().is_relative_to(args.public.resolve()):
        parser.error("Public and private outputs must use separate directory trees")
    safe_outputs(roots, args.private, args.public)

    start = [snapshot(root) for root in roots]
    current = analyze(args.dataset, args.assume_mm)
    save_release(args.private, current, "v2" if args.original else "release")
    previous = delta = None
    if args.original:
        previous = analyze(args.original, args.assume_mm, current)
        save_release(args.private, previous, "v1")
        delta = compare(previous, current)
        write_json(args.private / "comparison.json", delta)
    write_json(args.private / "environment.json", environment())

    for root, initial, release in zip(roots, start, [current, previous]):
        if snapshot(root) != initial and release["snapshot_unchanged"]:
            release["snapshot_unchanged"] = False
            release["issues"].append(dict(kind="input_snapshot_changed", item="release"))
    from .reports import report
    from .spreadsheet_report import spreadsheet_reports
    spreadsheet_reports(args.public, args.private, current, delta)
    return report(args.public, current, previous, delta, args.assume_mm)


if __name__ == "__main__":
    raise SystemExit(main())
