"""Read-only, context-aware review of BEAMSTER's AFNI header provenance."""
import argparse
import gzip
import hashlib
import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

import nibabel as nib

from .integrity import PATTERN, safe_outputs

STAMP = re.compile(r"\[([-\w.]+)@([-\w.]+):\s*([^\]\r\n]+)\]")
SOURCE_TOKEN = re.compile(r"\S*anonym\S*", re.I)
CLINICAL = re.compile(r"\b(?:patient[\s_-]*(?:name|id)|date of birth|DOB|MRN|medical record|accession(?: number)?)\b", re.I)
DICOM_SOURCE = re.compile(r"(?i)\.(?:dcm|dicom)\b|[/\\](?:dicom|pacs)[/\\]")
NETWORK = re.compile(r"""(?i)(?:\\\\[\w.-]+\\[\w.-]+|smb://[\w.-]+|nfs://[\w.-]+)""")
WINDOWS = re.compile(r"(?i)\b[A-Z]:[\\/]")
EMAIL = re.compile(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b")
HOME = re.compile(r"(?i)(?:[/\\](?:Users|home)[/\\])([^/\\\s\"']+)")
MOUNT = re.compile(r"(?i)/mnt/[a-z]/")
TEXT_FIELDS = ("descrip", "aux_file", "intent_name", "db_name", "data_type")
CHECKS = {
    "Technical AFNI attributes and processing commands",
    "Processing timestamps and generated AFNI IDs",
}


def read_header(path):
    image = nib.load(path)
    opener = gzip.open if path.name.lower().endswith(".gz") else open
    with opener(path, "rb") as stream:
        header = stream.read(image.header.sizeof_hdr)
    if len(header) != image.header.sizeof_hdr:
        raise ValueError("Incomplete header")
    standard_text = {
        k: bytes(image.header[k]).strip(b"\0 ").decode("utf-8", "replace")
        for k in TEXT_FIELDS if k in image.header
    }
    extensions = [(e.get_code(), e.content) for e in image.header.extensions]
    if any(not isinstance(content, bytes) for _, content in extensions):
        raise ValueError("Non-byte extension requires a dedicated reader")
    return header, standard_text, extensions


def source_aliases(history):
    for token in SOURCE_TOKEN.findall(history):
        if not re.search(r"\.nii\b", token, re.I):
            continue
        name = re.split(r"[/\\]", token)[-1]
        stem = re.split(r"\.nii", name, flags=re.I)[0]
        if re.fullmatch(r"[A-Za-z0-9_]+", stem):
            yield stem


def scan(root):
    result = {}
    paths = sorted(p for p in root.rglob("*") if p.is_file() and p.name.lower().endswith((".nii", ".nii.gz")))
    before = {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in paths}
    for path in paths:
        relative = path.relative_to(root).as_posix()
        record = result[relative] = {"flags": set(), "attributes": {}, "stamps": [], "aliases": [],
                                     "standard_text": {}, "types": [], "digest": None}
        try:
            header, standard_text, extensions = read_header(path)
            record["digest"] = hashlib.sha256(header).hexdigest(), [
                (code, hashlib.sha256(data).hexdigest()) for code, data in extensions
            ]
            record["standard_text"] = {k: v for k, v in standard_text.items() if v}
            if record["standard_text"]:
                record["flags"].add("Populated standard header text requires inspection")
            for code, raw in extensions:
                if code != 4:
                    record["types"].append(f"NIfTI extension code {code}")
                    record["flags"].add("Extension requires a dedicated reader")
                    continue
                record["types"].append("AFNI XML (NIfTI code 4)")
                xml = ET.fromstring(raw.rstrip(b"\0"))
                if xml.tag != "AFNI_attributes" or any(
                    node.tag != "AFNI_atr" or "atr_name" not in node.attrib for node in xml
                ):
                    raise ValueError("Unexpected AFNI structure")
                for node in xml:
                    name = node.attrib["atr_name"]
                    if name in record["attributes"]:
                        raise ValueError("Unexpected repeated AFNI attribute")
                    record["attributes"][name] = node.text or ""
            attrs = record["attributes"]
            history = attrs.get("HISTORY_NOTE", "")
            record["stamps"] = STAMP.findall(history)
            record["aliases"] = list(source_aliases(history))
            text = "\n".join([*standard_text.values(), *attrs.values()])
            for label, condition in (
                ("Internal Windows, mount or account-home paths", WINDOWS.search(text) or MOUNT.search(text) or HOME.search(text)),
                ("Processing account and workstation identifiers", record["stamps"]),
                ("Possible clinical identity marker", CLINICAL.search(text)),
                ("Possible original DICOM source path", DICOM_SOURCE.search(text)),
                ("Possible network path", NETWORK.search(text)),
                ("Possible email address outside processing stamps", EMAIL.search(STAMP.sub("", text))),
            ):
                if condition:
                    record["flags"].add(label)
            match = PATTERN.fullmatch(path.name)
            if not match or not record["aliases"] or any(
                not s.rsplit("_", 1)[-1].isdigit()
                or int(s.rsplit("_", 1)[-1]) != int(match[1].rsplit("_", 1)[1])
                for s in record["aliases"]
            ):
                record["flags"].add("Historical input alias could not be matched to the release number")
        except Exception as exc:
            # The exception text may contain a private path or a metadata string.
            record["flags"].add(f"Metadata inspection incomplete ({type(exc).__name__})")
    after_paths = {p for p in root.rglob("*") if p.is_file() and p.name.lower().endswith((".nii", ".nii.gz"))}
    stable = after_paths == set(before) and all(
        (p.stat().st_size, p.stat().st_mtime_ns) == previous for p, previous in before.items()
    )
    return result, stable


def report(original, corrected, stable, public):
    counts = Counter(label for item in corrected.values() for label in item["flags"])
    def completed(item):
        return item["digest"] is not None and not any(
            flag.startswith("Metadata inspection incomplete") for flag in item["flags"]
        )

    complete = sum(map(completed, corrected.values()))
    complete_v1 = all(map(completed, original.values()))
    ext_count = sum(bool(item["types"]) for item in corrected.values())
    ext_types = sorted({kind for item in corrected.values() for kind in item["types"]})
    retained = original.keys() & corrected.keys()
    changed = sorted(key for key in retained if original[key]["digest"] != corrected[key]["digest"])
    review = sum(bool(item["flags"]) for item in corrected.values())
    status = "FAIL" if not (stable and corrected and original and complete_v1) or complete != len(corrected) else (
        "REVIEW REQUIRED" if review or changed or corrected.keys() - original.keys() else "PASS"
    )
    categories = set(counts) | CHECKS
    if corrected and all(item["aliases"] for item in corrected.values()) and not any(
        flag.startswith("Historical input alias could not") for flag in counts
    ):
        categories.add("Historical NIfTI aliases with numeric suffixes consistent with release identifiers")
    lines = [
        "# BEAMSTER v2 AFNI metadata audit", "", f"**{status}**", "",
        f"- NIfTI files inspected: {complete} of {len(corrected)}.",
        f"- Files containing extensions: {ext_count}.",
        f"- Extension types: {', '.join(ext_types) or 'none'}.",
        f"- Files requiring review: {review}.", "", "## Metadata categories", "",
        *(f"- {item}" for item in sorted(categories)),
    ]
    public.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return status, complete, counts, changed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--original", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--public", type=Path, required=True)
    args = parser.parse_args()
    roots = [args.dataset, args.original]
    if any(not root.is_dir() for root in roots):
        parser.error("Both dataset roots must exist")
    safe_outputs(roots, args.private, args.public)
    if args.private.resolve() == args.public.resolve() or "private_results" not in args.private.resolve().parts:
        parser.error("Use a separate private report inside an ignored private_results directory")
    corrected, stable_v2 = scan(args.dataset)
    original, stable_v1 = scan(args.original)
    for path in (args.private, args.public):
        path.parent.mkdir(parents=True, exist_ok=True)
    status, complete, counts, changed = report(
        original, corrected, stable_v2 and stable_v1, args.public
    )
    from .afni_audit_detail import write_private_report

    write_private_report(args.private, original, corrected, status, complete, counts, changed, stable_v1, stable_v2)
    print(f"{status}. Completed {complete} v2 metadata inspections. Reports saved.")
    return {"PASS": 0, "REVIEW REQUIRED": 2, "FAIL": 1}[status]


if __name__ == "__main__":
    raise SystemExit(main())
