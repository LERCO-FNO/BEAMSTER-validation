"""Generate spreadsheet reports without emitting clinical cell values."""
import json
from collections import Counter

CORRECTIONS = {
    "csv_nested_records": "Export the affected lines as ordinary CSV fields with standard quoting.",
    "voxel_table_geometry": "Regenerate the affected dimensions or spacing fields from the MRI headers.",
    "table_formats_disagree": "Reconcile the CSV and XLSX values against the intended release source.",
    "spreadsheet_formula_or_error": "Inspect the flagged cells, recalculate in Excel, and verify references and cached values.",
    "table_membership": "Reconcile the table identifiers against the retained MRI/GT inventory.",
    "duplicate_table_identifier": "Resolve duplicate examination rows before exporting the table.",
    "table_row_width": "Align data rows with the declared columns and check for stray cells.",
}


def spreadsheet_reports(public, private, release, delta):
    public.mkdir(parents=True, exist_ok=True)
    private.mkdir(parents=True, exist_ok=True)
    heading = ["# BEAMSTER v2 spreadsheet validation", "",
               "Rows were matched to MRI examination identifiers. Examination records do not establish unique-patient counts.",
               "The clinical tables describe treatment and clinical covariates. The voxel tables describe image shape and spacing in mm.",
               "Lesion counts and volume statistics were calculated independently from the GT masks. The expected table schemas contain no lesion summary fields.", ""]
    detail = heading.copy()
    public_text = heading.copy()
    sheet_issues = [issue for issue in release["issues"]
                    if issue["kind"] in CORRECTIONS or "table" in issue["kind"] or "worksheet" in issue["kind"]]
    public_text.extend(["| File | Dataset A rows | Dataset B rows | Status |",
                        "|---|---:|---:|---|"])
    for name, info in release["tables"].items():
        if "rows" not in info:
            continue
        a, b = [sum(key.startswith(cohort) for key in info["rows"]) for cohort in ("Dataset_A", "Dataset_B")]
        issues = [i for i in sheet_issues if i["item"] in (name, name.rsplit(".", 1)[0])]
        change = delta["tables"].get(name) if delta else None
        changed = bool(change and (change["added"] or change["retained_rows_changed"] != change.get("verified_export_repairs", []) or not change["header_equal"]))
        status = ("FAIL" if any(i.get("severity") != "review" for i in issues)
                  else "REVIEW REQUIRED" if issues or changed else "PASS")
        public_text.append(f"| {name} | {a} | {b} | {status} |")
        detail.extend([f"## {name}", "", f"**{status}**", "",
                       f"Examination rows by cohort are {a} and {b}.",
                       f"Columns are {', '.join(info['header'])}.", ""])
        for profile in info["profiles"]:
            detail.append(f"- Worksheet or stream `{profile['worksheet']}` has populated cell types "
                          f"`{json.dumps(profile['types'], sort_keys=True)}`, "
                          f"{len(profile['formulas'])} formula cells and {len(profile['errors'])} error cells.")
        if not any(i["kind"] in {"table_membership", "duplicate_table_identifier"} for i in issues):
            detail.append("The normalized table contains each retained examination identifier exactly once.")
        if change:
            detail.extend(["", f"Compared with the corresponding v1 file, {len(change['removed'])} rows "
                          f"were removed, {len(change['added'])} added, and "
                          f"{len(change['retained_rows_changed'])} retained rows differ."])
            if changed:
                detail.append("Review the retained differences and schema against the approved source.")
        for issue in issues:
            details = {k: v for k, v in issue.items() if k != "error"}
            detail.extend(["", f"- `{json.dumps(details, sort_keys=True)}`",
                           f"  {CORRECTIONS.get(issue['kind'], 'Inspect the affected source file before release.')}"])
        detail.append("")
    public_text.append("")
    for issue in sheet_issues:
        if issue["kind"] == "csv_nested_records":
            count = len(issue["line_numbers"])
            public_text.append(f"- {issue['item']} contains {count} CSV line(s) encoded as a single quoted field.")
    for basename in ("Table_clinical_data", "image_voxel_parameters"):
        a = release["tables"].get(f"{basename}.csv")
        b = release["tables"].get(f"{basename}.xlsx")
        if not a or not b or a["header"] != b["header"]:
            continue
        differences = {}
        for key in sorted(a["rows"].keys() & b["rows"].keys()):
            cols = [col for col, x, y in zip(a["header"][1:], a["rows"][key], b["rows"][key]) if x != y]
            if cols:
                differences[key] = cols
        if differences:
            totals = Counter(col for items in differences.values() for col in items)
            public_text.append(f"- The two {basename} formats disagree on {len(differences)} examination rows. "
                               "Reconcile the affected fields against the approved source before release.")
            detail.extend(["## Fields with differing representations", "",
                           "Resolve the source values before regenerating the CSV and workbook.",
                           f"Field difference counts are `{json.dumps(totals, sort_keys=True)}`.",
                           f"Affected release codes and fields are `{json.dumps(differences, sort_keys=True)}`.", ""])
    for kind in sorted({i["kind"] for i in sheet_issues}):
        count = sum(i["kind"] == kind for i in sheet_issues)
        public_text.append(f"- {count} finding(s) for {kind.replace('_', ' ')}. "
                           f"{CORRECTIONS.get(kind, 'Inspect the affected source file before release.')}")
    missing_names = sorted({i["item"] for i in sheet_issues if i["kind"] in ("missing_table_file", "unreadable_table")})
    for name in missing_names:
        detail.append(f"- Required spreadsheet or release file `{name}` could not be validated.")
    if delta:
        changes = sum(len(item["retained_rows_changed"]) for item in delta["tables"].values())
        repairs = sum(len(item.get("verified_export_repairs", [])) for item in delta["tables"].values())
        public_text.extend(["", f"Comparing with v1 found {changes} changed retained rows, including "
                            f"{repairs} verified XLSX-to-CSV repairs."])
    profiles = [p for info in release["tables"].values() for p in info.get("profiles", [])]
    if profiles and not any(p["formulas"] or p["errors"] for p in profiles):
        public_text.extend(["", "The inspected sheets contain zero formula cells and zero Excel error cells. "
                            "There are no formula-derived lesion statistics or cached formula values to reconcile."])
    (public / "BEAMSTER_v2_spreadsheet_validation_summary.md").write_text("\n".join(public_text) + "\n", encoding="utf-8")
    (private / "BEAMSTER_v2_spreadsheet_validation.md").write_text("\n".join(detail) + "\n", encoding="utf-8")
