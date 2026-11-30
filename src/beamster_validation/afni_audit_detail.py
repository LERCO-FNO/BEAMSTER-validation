"""Private AFNI evidence and follow-up procedure."""
from collections import Counter, defaultdict
from datetime import datetime
import re

from .afni_audit import HOME


def processing_date(text):
    text = re.sub(r"\s+", " ", text.strip().strip('"\x00')).strip()
    try:
        return datetime.strptime(text, "%a %b %d %H:%M:%S %Y").date()
    except ValueError:
        return None


def write_private_report(path, original, corrected, status, complete, counts, changed, stable_v1, stable_v2):
    retained = original.keys() & corrected.keys()
    lost = original.keys() - corrected.keys()
    added = corrected.keys() - original.keys()
    v1_afni = sum("AFNI XML (NIfTI code 4)" in item["types"] for item in original.values())
    affected = [name for name, item in corrected.items() if item["flags"]]
    accounts = Counter()
    homes = Counter()
    fields = Counter()
    grouped = defaultdict(list)
    date_match = 0
    for name, item in corrected.items():
        attrs = item["attributes"]
        fields.update(attrs.keys())
        history = attrs.get("HISTORY_NOTE", "")
        accounts.update((account, host) for account, host, _ in item["stamps"])
        home_accounts = HOME.findall(history)
        homes.update(home_accounts)
        generated_date = processing_date(attrs.get("IDCODE_DATE", ""))
        date_match += generated_date is not None and generated_date in {
            processing_date(stamp[2]) for stamp in item["stamps"]
        }
        grouped[(history, tuple(item["aliases"]), attrs.get("IDCODE_DATE", ""),
                 attrs.get("IDCODE_STRING", ""))].append(name)
    private_lines = [
        "# Private BEAMSTER v2 AFNI metadata audit", "", f"**{status}**", "",
        "This report is for internal review. It contains exact source histories and internal identifiers.", "",
        f"- Completed metadata inspections in v2: {complete}/{len(corrected)}.",
        f"- v2 files requiring review: {len(affected)}.",
        f"- v1 NIfTI files enumerated: {len(original)}. Files with AFNI XML: {v1_afni}.",
        f"- Retained filenames compared: {len(retained)}. Changed raw standard headers or decoded extension payloads: {len(changed)}.",
        f"- Original-only NIfTI files: {len(lost)}. Corrected-only NIfTI files: {len(added)}.",
        f"- Read-only file inventories, sizes and timestamps stable: v1={stable_v1}; v2={stable_v2}.",
        "", "## Contextual assessment", "",
        "- **Technical metadata.** Parsed AFNI XML includes spatial transforms, orientation, origin, voxel spacing, dimensions, auxiliary markers, template information, and AFNI command histories. The standard NIfTI text fields were checked separately. Processing history timestamps are tied to commands and machine/account stamps.",
        f"- **AFNI code and time context.** In {date_match} files the AFNI ID creation day matched a command-history processing day. The code and date fields identify AFNI dataset creation or handling. They are not labeled as dates of birth or examination dates.",
        "- **Historical source aliases.** Examine the anonymization-stage source names in the evidence below. The detected basename convention uses a cohort-wide alphabetic prefix and an examination number that agrees with the public filename. This is consistent with a technical alias. Confirm the naming convention and absence of internal linkage with the data custodian.",
        "- **Internal paths.** Histories include Windows drive paths, mounted Windows paths and account-home paths. Recognized source filename references are NIfTI intermediates. Paths reveal local layout and can correlate the release with internal processing.",
        "- **Potentially identifying environment metadata.** AFNI histories embed account names and workstation identifiers, including repeated user-at-host audit stamps. They can identify or link personnel or systems, even when patient identity is absent. The home paths expose additional account information. Treat exact values as internal.",
        "- **Clinical identifiers.** The visible metadata contains no confirmed patient name, patient initials, medical-record number, date of birth, identifying examination date, or original DICOM path. This is contextual screening of the headers, not verification against clinical source records. Unlabeled identifiers and linkage risk require human judgment.",
        "- **Version comparison.** The audit compares the on-disk standard header blocks and each ordered, type-tagged AFNI payload by SHA-256. Matching retained metadata predates v2. The comparison addresses the NIfTI files supplied as the local published-version copy.",
        "", "## Review and any eventual remediation", "",
        "Ask the privacy/data custodian to review the exact account and host strings and confirm the alias convention. Keep the current files untouched during review. For a public deposit, selective sanitization of history is recommended if those operational identifiers have no approved release purpose. If the custodian approves the current metadata for release, the audit provides no imaging reason to regenerate the files.",
        "", "If sanitization is approved, work on a separately versioned copy. Redact account names, hostnames, source paths and other disallowed history tokens while retaining a generic AFNI processing description. Prefer a parsed, targeted edit of HISTORY_NOTE to removing the complete extension. Preserve AFNI spatial fields, NIfTI qform and sform matrices and codes, effective affine, spacing, units, orientation, dimensions, dtype and scaling. Preserve raw stored voxels and verify exact equality of scaled voxel arrays for MRI and GT. Check MRI/GT alignment, component voxel memberships and volumes, and rerun the metadata audit to confirm the intended text was removed. Keep an internal hash manifest and review the new version before approval.",
        "", "## Findings by category", "",
    ]
    private_lines.extend(f"- {key}: {value} files." for key, value in sorted(counts.items()))
    private_lines.extend(["", "AFNI attribute names and per-file occurrences:", ""])
    private_lines.extend(f"- {key}: {value}" for key, value in sorted(fields.items()))
    private_lines.extend(["", "## Internal account and workstation evidence", "",
                          "Recognized account–host pairs and occurrence counts within history stamps:", ""])
    private_lines.extend(f"- {account!r} / {host!r}: {n}" for (account, host), n in sorted(accounts.items()))
    private_lines.extend(["", "Account-home path components and occurrence counts:", ""])
    private_lines.extend(f"- {account!r}: {n}" for account, n in sorted(homes.items()))
    private_lines.extend(["", "## Version comparison details", ""])
    private_lines.extend(f"- Original only: {name}" for name in sorted(lost))
    private_lines.extend(f"- Corrected only: {name}" for name in sorted(added))
    private_lines.extend(f"- Metadata changed: {name}" for name in changed)
    private_lines.extend(["", "## Affected file evidence", "",
                          "Each entry identifies the exact affected files and their AFNI history. "
                          "Paired files with identical evidence share an entry.", ""])
    for (history, aliases, date, afni_id), names in grouped.items():
        flagged = sorted(set().union(*(corrected[name]["flags"] for name in names)))
        if not flagged:
            continue
        private_lines.extend([f"### {', '.join(names)}", "",
                              f"- Flags: {', '.join(flagged)}",
                              f"- Historical NIfTI aliases: {', '.join(aliases)}",
                              f"- AFNI creation metadata: {date.strip()!r}; {afni_id.strip()!r}", ""])
        for name in names:
            if corrected[name]["standard_text"]:
                private_lines.extend([f"Standard header text in {name}:", "",
                                      "~~~text", repr(corrected[name]["standard_text"]), "~~~", ""])
        private_lines.extend(["~~~text", history.strip(), "~~~", ""])
    path.write_text("\n".join(private_lines) + "\n", encoding="utf-8")
