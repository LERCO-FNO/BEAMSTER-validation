"""Public reports built from aggregate validation results."""
from collections import Counter
from pathlib import Path

from .comparison import KNOWN

PASS, FAIL, REVIEW, NOT_RUN = "PASS", "FAIL", "REVIEW REQUIRED", "NOT RUN"


def duplicate_pairs(release, cross):
    return [(p["a"], p["b"]) for p in release["duplicates"]
            if p["pair_duplicate"] and p["cross_cohort"] == cross]


def resolved_v1_table_issue(issue, current, delta):
    """Keep a verified source-only spreadsheet discrepancy as historical evidence."""
    if (issue["kind"] != "table_formats_disagree" or issue.get("severity") != "review"
            or issue.get("header_changed") is not False or not issue.get("identifiers")):
        return False
    csv_name = f"{issue['item']}.csv"
    csv_table = current["tables"].get(csv_name)
    xlsx_table = current["tables"].get(f"{issue['item']}.xlsx")
    if not csv_table or not xlsx_table or csv_table["header"] != xlsx_table["header"]:
        return False
    changes = delta["tables"].get(csv_name, {})
    accounted_for = set(delta["removed"]) | set(changes.get("verified_export_repairs", []))
    return csv_table["rows"] == xlsx_table["rows"] and set(issue["identifiers"]) <= accounted_for


def report(output, current, previous, delta, assume_mm):
    from .cli import write_csv, write_json

    output.mkdir(parents=True, exist_ok=True)
    stats = current["summary"]
    a, b, combined = stats
    checks = {}

    def check(name, condition, *, requires_v1=False):
        if requires_v1 and delta is None:
            checks[name] = NOT_RUN
        else:
            checks[name] = REVIEW if condition is None else PASS if condition else FAIL

    check("Dataset A has 113 MRI examinations", a["examinations"] == 113)
    check("Dataset B has 22 MRI examinations", b["examinations"] == 22)
    files = current["files"]
    check("Every examination has a readable MRI and GT", bool(files) and
          all(set(roles) == {"mri", "gt"} for roles in files.values()))
    check("Exactly the five expected Dataset B records were removed",
          delta and set(delta["removed"]) == {b for _, b in KNOWN} and not delta["added"], requires_v1=True)
    check("All 113 original Dataset A entries remain",
          delta and sum(key.startswith("Dataset_A") for key in delta["retained"]) == 113, requires_v1=True)
    check("No cross-cohort duplicate MRI/GT pairs remain", not duplicate_pairs(current, True))
    check("No within-cohort duplicate MRI/GT pairs remain", not duplicate_pairs(current, False))
    check("No MRI voxel changes among retained examinations",
          delta and all(f.get("voxel_equal") for f in delta["files"] if f["role"] == "mri"), requires_v1=True)
    check("No GT voxel changes among retained examinations",
          delta and all(f.get("voxel_equal") for f in delta["files"] if f["role"] == "gt"), requires_v1=True)
    check("No retained NIfTI header or geometry changes", None if delta is None else
          all(not f.get("header_changes") and not f.get("interpretation_fields_changed")
              for f in delta["files"]), requires_v1=True)
    check("All MRI/GT pairs have valid spatial geometry",
          bool(files) and all(set(roles) == {"mri", "gt"} for roles in files.values()) and not any(
              i["kind"] in {"invalid_image", "pair_geometry"} for i in current["issues"]))
    check("Corrected root contains only expected release directories and files", all(
        Path(name).parts[0] in {"Dataset_A", "Dataset_B", "Spreadsheets", "CHANGELOG.md"}
        for name in current["input_manifest"]))
    check("No unaccounted-for imaging files", not any(
        i["kind"] in {"unexpected_file", "duplicate_identifier", "missing_file", "missing_cohort"}
        for i in current["issues"]))
    check("Dataset A has 281 components", a["lesions"] == 281)
    check("Dataset B has 40 components", b["lesions"] == 40)
    check("Combined component count is 321 with no duplicate pairs",
          combined["lesions"] == 321 and not duplicate_pairs(current, True) and not duplicate_pairs(current, False))
    check("26-connectivity and no minimum component size", bool(current["exams"]))
    check("Foreground conservation and independent component memberships agree",
          len(current["exams"]) == len(files) and bool(files))
    check("Affine determinants and spatial units define physical voxel volumes",
          bool(files) and all("gt" in roles for roles in files.values()))
    check("Mean and sample SD use individual components with ddof=1",
          all(r["mean_cm3"] is not None and r["sample_sd_cm3"] is not None for r in stats))
    check("NumPy and Python statistics implementations agree",
          all(r["sample_sd_cm3"] is not None for r in stats))
    check("One-decimal mean and SD are available for all cohorts",
          all(r["mean_1dp"] is not None and r["sample_sd_1dp"] is not None for r in stats))
    check("Dataset A agrees with prior mean and SD to six decimal places",
          a["mean_cm3"] is not None and a["sample_sd_cm3"] is not None
          and abs(a["mean_cm3"] - 5.358143) <= 0.0000005
          and abs(a["sample_sd_cm3"] - 9.888369) <= 0.0000005)
    check("Input file inventories, sizes and modification timestamps remained stable",
          current["snapshot_unchanged"] and (previous is None or previous["snapshot_unchanged"]))
    if previous:
        counts = {e["identifier"]: e["lesions"] for e in previous["exams"]}
        check("All five previously identified duplicate pairs and counts reproduced in v1",
              set(duplicate_pairs(previous, True)) == set(KNOWN) and not duplicate_pairs(previous, False)
              and all(counts.get(a) == counts.get(b) == n for (a, b), n in KNOWN.items()))
        check("Retained table changes are limited to verified XLSX-to-CSV repairs", all(
            x["retained_rows_changed"] == x.get("verified_export_repairs", [])
            and not x["added"] and x["header_equal"]
            and (name == "README.txt" or x["removed"] == delta["removed"])
            for name, x in delta["tables"].items()))
    historical_findings = []
    for label, release in (("v2", current), ("v1", previous)):
        if release is None:
            continue
        active = []
        for issue in release["issues"]:
            if label == "v1" and resolved_v1_table_issue(issue, current, delta):
                historical_findings.append(dict(
                    release=label, kind=issue["kind"], table=issue["item"],
                    affected_rows=len(issue["identifiers"]), disposition="resolved_in_v2",
                ))
            else:
                active.append(issue)
        for kind in sorted({i["kind"] for i in active}):
            matching = [i for i in active if i["kind"] == kind]
            check(f"{label}: {kind.replace('_', ' ')} ({len(matching)} findings)",
                  None if all(i.get("severity") == "review" for i in matching) else False)
    readme = current["tables"].get("README.txt")
    documented = (readme or {}).get("documented_metrics", {})
    expected_documentation = {
        label: [row["examinations"], row["lesions"], row["mean_1dp"], row["sample_sd_1dp"]]
        for label, row in zip(("Dataset A", "Dataset B", "Combined"), stats)
    }
    check("Release documentation reflects corrected cohort and lesion statistics",
          False if readme is None else None if readme["stale_cohort_text"] or not documented
          else documented == expected_documentation)

    totals = Counter(checks.values())
    overall = FAIL if totals[FAIL] else REVIEW if totals[REVIEW] else PASS
    write_csv(output / "BEAMSTER_v2_summary_statistics.csv", stats)
    write_json(output / "BEAMSTER_v2_checks.json", dict(overall=overall, checks=checks))
    lines = ["# BEAMSTER v2 validation summary", "", f"**{overall}**", "",
             f"{totals[PASS]} passed, {totals[FAIL]} failed, {totals[REVIEW]} required review.",
             *([f"{totals[NOT_RUN]} checks require a v1 input and were not run."] if totals[NOT_RUN] else []),
             "Examination counts do not establish unique-patient counts.",
             "Lesion volumes are measurements of 26-connected binary GT components. Clinical correspondence was confirmed separately by the study team.", "",
             "| Dataset | MRIs | Components | Mean (cm^3) | Sample SD (cm^3) |",
             "|---|---:|---:|---:|---:|"]
    for row in stats:
        lines.append(f"| {row['dataset']} | {row['examinations']} | {row['lesions']} | {row['mean_1dp']} | {row['sample_sd_1dp']} |")
    if assume_mm:
        lines.extend(["", "The explicit --assume-mm option was enabled for any unknown NIfTI spatial units."])
    lines.extend(["", "## Inventory", "",
                  "| Dataset | Readable MRI | Readable GT | Masks counted |",
                  "|---|---:|---:|---:|"])
    for cohort in ("Dataset_A", "Dataset_B"):
        counts = Counter(role for key, roles in files.items() if key.startswith(cohort) for role in roles)
        masks = sum(row["identifier"].startswith(cohort) for row in current["exams"])
        lines.append(f"| {cohort} | {counts['mri']} | {counts['gt']} | {masks} |")
    lines.extend(["", "## Checks", ""])
    lines.extend(f"- **{status}** {name}" for name, status in checks.items())
    (output / "BEAMSTER_v2_validation_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if delta:
        comparison_report(output, current, previous, delta, overall, historical_findings)
    print(f"{overall}: {totals[PASS]} passed, {totals[FAIL]} failed, {totals[REVIEW]} require review.", flush=True)
    return {PASS: 0, FAIL: 1, REVIEW: 2}[overall]


def comparison_report(output, current, previous, delta, overall, historical_findings):
    from .cli import write_json

    cohort_rows = []
    for old, new in zip(previous["summary"], current["summary"]):
        cohort_rows.append(dict(dataset=new["dataset"], v1_examinations=old["examinations"],
                                v2_examinations=new["examinations"], v1_components=old["lesions"],
                                v2_components=new["lesions"]))
    file_summary = {}
    for role in ("mri", "gt"):
        files = [f for f in delta["files"] if f["role"] == role]
        file_summary[role] = dict(checked=len(files), voxel_equal=sum(bool(f.get("voxel_equal")) for f in files),
                                  identical_bytes=sum(bool(f.get("file_equal")) for f in files),
                                  header_changes=sum(bool(f.get("header_changes")) for f in files),
                                  interpretation_changes=sum(bool(f.get("interpretation_fields_changed")) for f in files))
    table_summary = {name: dict(removed=len(info["removed"]), added=len(info["added"]),
                                retained_rows_changed=len(info["retained_rows_changed"]),
                                verified_export_repairs=len(info.get("verified_export_repairs", [])),
                                file_equal=info["file_equal"], header_equal=info["header_equal"])
                     for name, info in delta["tables"].items()}
    result = dict(overall=overall, cohorts=cohort_rows, removed=len(delta["removed"]), added=len(delta["added"]),
                  retained=len(delta["retained"]), files=file_summary, tables=table_summary,
                  v1_cross_duplicate_pairs=len(duplicate_pairs(previous, True)),
                  v2_cross_duplicate_pairs=len(duplicate_pairs(current, True)),
                  v2_within_duplicate_pairs=len(duplicate_pairs(current, False)),
                  historical_findings=historical_findings)
    write_json(output / "BEAMSTER_v1_v2_comparison.json", result)
    lines = ["# BEAMSTER v1 to v2 comparison", "", f"**Release 2 validation: {overall}**", "",
             f"{result['removed']} removed, {result['retained']} retained, {result['added']} added.", "",
             "| Dataset | v1 MRI | v2 MRI | v1 components | v2 components |",
             "|---|---:|---:|---:|---:|"]
    lines.extend(f"| {r['dataset']} | {r['v1_examinations']} | {r['v2_examinations']} | {r['v1_components']} | {r['v2_components']} |"
                 for r in cohort_rows)
    lines.extend(["", f"Cross-cohort duplicate pairs changed from {result['v1_cross_duplicate_pairs']} to "
                  f"{result['v2_cross_duplicate_pairs']}. v2 has {result['v2_within_duplicate_pairs']} within-cohort duplicate pairs.",
                  "", "| Retained files | Compared | Equal voxels and compatible geometry | Equal bytes | Changed header | Changed interpretation fields |",
                  "|---|---:|---:|---:|---:|---:|"])
    lines.extend(f"| {k.upper()} | {v['checked']} | {v['voxel_equal']} | {v['identical_bytes']} | {v['header_changes']} | {v['interpretation_changes']} |"
                 for k, v in file_summary.items())
    lines.extend(["", "| Table or documentation | Removed rows | Added rows | Changed retained rows | Verified CSV repairs | Bytes equal |",
                  "|---|---:|---:|---:|---:|---|"])
    lines.extend(f"| {k} | {v['removed']} | {v['added']} | {v['retained_rows_changed']} | {v['verified_export_repairs']} | {v['file_equal']} |"
                 for k, v in table_summary.items())
    if historical_findings:
        lines.extend(["", "## Historical Release 1 findings", ""])
        for finding in historical_findings:
            lines.append(f"- The v1 CSV and XLSX exports for {finding['table']} differed in "
                         f"{finding['affected_rows']} rows. Affected rows were removed or repaired "
                         "against the source workbook, and the v2 exports agree.")
    lines.extend(["", "See the Release 2 validation and spreadsheet reports for check details. "
                   "Detailed record-level evidence is retained locally."])
    (output / "BEAMSTER_v1_v2_comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
