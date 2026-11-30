"""Screen NIfTI metadata and emit aggregate findings without source text."""
import argparse
import re
from collections import Counter
from pathlib import Path

import nibabel as nib

from .cli import write_json
from .integrity import inventory, safe_outputs

PATTERNS = {
    "windows_path": rb"(?i)\b[a-z]:[\\/]",
    "home_or_mount_path": rb"(?i)/(?:home|users|mnt|media)/",
    "identifier_field": rb"(?i)patient[ _-]*(?:name|id|birth)|medical[ _-]*record|accession[ _-]*number",
    "email_address": rb"(?i)[a-z0-9_.+-]+@[a-z0-9_.-]+\.[a-z]{2,}",
}


def scan(root):
    records, issues = inventory(root)
    counts = Counter()
    counts["inventory_issues"] = len(issues)
    for roles in records.values():
        for path in roles.values():
            if path is None:
                continue
            try:
                img = nib.load(path)
                fields = [bytes(img.header[key]).strip(b"\0 ") for key in
                          ("descrip", "aux_file", "intent_name")]
                counts["nifti_headers_read"] += 1
                counts["headers_with_text_fields"] += any(fields)
                counts["headers_with_extensions"] += bool(img.header.extensions)
                unreadable = False
                for extension in img.header.extensions:
                    try:
                        content = extension.content
                        if isinstance(content, bytes):
                            fields.append(content)
                        else:
                            unreadable = True
                    except (NotImplementedError, ValueError):
                        unreadable = True
                counts["headers_with_uninspected_extensions"] += unreadable
                hit = False
                for name, pattern in PATTERNS.items():
                    matched = any(re.search(pattern, field) for field in fields)
                    counts[f"headers_flagged_{name}"] += matched
                    hit |= matched
                counts["headers_with_any_content_flag"] += hit
            except Exception:
                counts["unreadable_headers"] += 1
    review = any(counts[key] for key in (
        "inventory_issues", "headers_with_uninspected_extensions", "headers_with_any_content_flag",
        "unreadable_headers"
    )) or not counts["nifti_headers_read"]
    return dict(status="REVIEW REQUIRED" if review else "PASS", counts=dict(sorted(counts.items())),
                scope="Pattern-based header screen. Counts only, no source text and no guarantee of de-identification.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    safe_outputs([args.dataset], args.output)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report = scan(args.dataset)
    write_json(args.output, report)
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
