"""Release-table checks and retained-record comparison."""
import csv
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

from openpyxl import load_workbook

from .integrity import compatible, sha_file

TABLE_NAMES = ("image_voxel_parameters", "Table_clinical_data")
EXPECTED_FILES = {f"{name}.{suffix}" for name in TABLE_NAMES for suffix in ("csv", "xlsx")} | {"README.txt"}
KNOWN = {
    ("Dataset_A_043", "Dataset_B_006"): 3,
    ("Dataset_A_044", "Dataset_B_021"): 1,
    ("Dataset_A_051", "Dataset_B_011"): 6,
    ("Dataset_A_056", "Dataset_B_007"): 1,
    ("Dataset_A_071", "Dataset_B_029"): 3,
}


def cell(value):
    if value is None:
        return ""
    value = str(value).strip()
    try:
        numeric = Decimal(value)
        return format(numeric.normalize(), "f") if numeric.is_finite() else value
    except InvalidOperation:
        return value


def tables(root, records, issues):
    directory = root / "Spreadsheets"
    result = {}
    found = {p.name for p in directory.iterdir() if not p.name.startswith("~$")} if directory.is_dir() else set()
    for name in sorted(found ^ EXPECTED_FILES):
        issues.append(dict(kind="unexpected_table_file" if name in found else "missing_table_file", item=name))
    for name in sorted(found & EXPECTED_FILES):
        path = directory / name
        try:
            info = dict(sha256=sha_file(path))
            if path.suffix == ".txt":
                text = path.read_text(encoding="utf-8-sig")
                matched = re.search(r"Dataset_B contains (\d+) (?:cases|MRI examinations)", text)
                b_count = sum(identifier.startswith("Dataset_B") for identifier in records)
                documented = {
                    cohort: [int(exams), int(lesions), mean, sd]
                    for cohort, exams, lesions, mean, sd in re.findall(
                        r"^(Dataset A|Dataset B|Combined)[ 	]+(\d+)[ 	]+(\d+)[ 	]+"
                        r"(\d+\.\d)[ 	]+(\d+\.\d)[ 	]*$", text, re.MULTILINE)
                }
                result[name] = dict(info, stale_cohort_text=bool(matched and int(matched[1]) != b_count),
                                    documented_metrics=documented)
                continue
            profiles = []
            if path.suffix == ".csv":
                with path.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.reader(stream, strict=True))
                nested = []
                for number, row in enumerate(rows, 1):
                    if len(row) == 1 and "," in row[0]:
                        rows[number - 1] = next(csv.reader(row, strict=True))
                        nested.append(number)
                if nested:
                    issues.append(dict(kind="csv_nested_records", item=name, severity="review",
                                       line_numbers=nested))
                profiles.append(dict(worksheet="CSV", types={"text": sum(map(len, rows))},
                                     formulas=[], errors=[]))
            else:
                book = load_workbook(path, read_only=True, data_only=False)
                try:
                    if len(book.worksheets) != 1:
                        issues.append(dict(kind="unexpected_worksheet_count", item=name,
                                           severity="review", count=len(book.worksheets)))
                    for sheet in book.worksheets:
                        types = Counter()
                        formulas, errors, values = [], [], []
                        # Recalculate bounds from populated cells. Excel formatting can claim
                        # a used range that extends down to row 1,048,576.
                        sheet.reset_dimensions()
                        for row in sheet.iter_rows():
                            values_row = [c.value for c in row]
                            if not any(v is not None for v in values_row):
                                continue
                            values.append(values_row)
                            for c in row:
                                if c.value is None:
                                    continue
                                types[c.data_type] += 1
                                if c.data_type == "f":
                                    formulas.append(c.coordinate)
                                if c.data_type == "e":
                                    errors.append(c.coordinate)
                        profiles.append(dict(worksheet=sheet.title, types=dict(types),
                                             formulas=formulas, errors=errors))
                        if formulas or errors:
                            issues.append(dict(kind="spreadsheet_formula_or_error", item=name,
                                               severity="review", worksheet=sheet.title,
                                               formulas=formulas, errors=errors))
                        if sheet is book.worksheets[0]:
                            rows = values
                finally:
                    book.close()
            normalized = []
            for row in rows:
                cells = list(map(cell, row))
                while cells and not cells[-1]:
                    cells.pop()
                if cells:
                    normalized.append(tuple(cells))
            rows = normalized
            header, *body = rows
            if not header or header[0] != "Patient ID":
                raise ValueError("Missing Patient ID column")
            mapped = {}
            for row in body:
                if row[0] in mapped:
                    issues.append(dict(kind="duplicate_table_identifier", item=name))
                if len(row) > len(header):
                    issues.append(dict(kind="table_row_width", item=name))
                mapped[row[0]] = (row + ("",) * (len(header) - len(row)))[1:]
            missing, extra = set(records) - mapped.keys(), mapped.keys() - set(records)
            if missing or extra:
                issues.append(dict(kind="table_membership", item=name,
                                   missing=sorted(missing), extra=sorted(extra)))
            if name.startswith("image_voxel_parameters"):
                for identifier in sorted(mapped.keys() & records.keys()):
                    if identifier not in records or not isinstance(records[identifier].get("mri"), dict):
                        continue
                    mri = records[identifier]["mri"]
                    dimensions, spacing = mapped[identifier][:2]
                    shape = [int(v) for v in re.findall(r"\d+", dimensions)]
                    mm = [float(v) for v in re.findall(r"\d+(?:\.\d+)?", spacing)]
                    if shape != mri["shape"] or len(mm) != 3 or any(
                        abs(a - b) > 0.00501 for a, b in zip(mm, mri["spacing_mm"])
                    ):
                        issues.append(dict(kind="voxel_table_geometry", item=name,
                                           identifier=identifier, severity="review"))
            result[name] = dict(info, header=header, rows=mapped, profiles=profiles)
        except Exception as exc:
            issues.append(dict(kind="unreadable_table", item=name, error=str(exc)))
    for basename in TABLE_NAMES:
        csv_info, xlsx = (result.get(f"{basename}.{ext}") for ext in ("csv", "xlsx"))
        if csv_info and xlsx:
            differences = [key for key in sorted(csv_info["rows"].keys() | xlsx["rows"].keys())
                           if csv_info["rows"].get(key) != xlsx["rows"].get(key)]
            if differences or csv_info["header"] != xlsx["header"]:
                issues.append(dict(kind="table_formats_disagree", item=basename, identifiers=differences,
                                   header_changed=csv_info["header"] != xlsx["header"], severity="review"))
    return result


def compare(before, after):
    old, new = before["files"], after["files"]
    retained = sorted(old.keys() & new.keys())
    files = []
    for identifier in retained:
        for role in ("mri", "gt"):
            a, b = old[identifier].get(role), new[identifier].get(role)
            if a is None or b is None:
                files.append(dict(identifier=identifier, role=role, comparable=False))
                continue
            geometry = compatible(a, b)
            fields = sorted(key for key in a["header_fields"].keys() | b["header_fields"].keys()
                            if a["header_fields"].get(key) != b["header_fields"].get(key))
            metadata = [key for key in ("dtype", "forms", "scaling", "unit", "time_unit",
                                        "affine_mm", "spacing_mm", "orientation", "shape")
                        if a[key] != b[key]]
            files.append(dict(identifier=identifier, role=role, comparable=geometry,
                              voxel_digest_equal=a["voxel_sha256"] == b["voxel_sha256"],
                              voxel_equal=geometry and a["voxel_sha256"] == b["voxel_sha256"],
                              file_equal=a["file_sha256"] == b["file_sha256"],
                              header_changes=fields, interpretation_fields_changed=metadata))
    table_changes = {}
    for name in sorted(before["tables"].keys() | after["tables"].keys()):
        a, b = before["tables"].get(name, {}), after["tables"].get(name, {})
        x, y = a.get("rows", {}), b.get("rows", {})
        changed = sorted(k for k in x.keys() & y.keys() if x[k] != y[k])
        verified_repairs = []
        if name == "Table_clinical_data.csv" and a.get("header") == b.get("header"):
            old_workbook = before["tables"].get("Table_clinical_data.xlsx", {}).get("rows", {})
            new_workbook = after["tables"].get("Table_clinical_data.xlsx", {}).get("rows", {})
            allowed = {"Vital Status (0=Alive, 1=Deceased)", "Survival time (days from MRI)"}
            for identifier in changed:
                if old_workbook.get(identifier) != y[identifier] or new_workbook.get(identifier) != y[identifier]:
                    continue
                fields = [(field, old_value, new_value)
                          for field, old_value, new_value in zip(a["header"][1:], x[identifier], y[identifier])
                          if old_value != new_value]
                if fields and all(field in allowed and old_value == "" and new_value == "NaN"
                                  for field, old_value, new_value in fields):
                    verified_repairs.append(identifier)
        table_changes[name] = dict(file_equal=a.get("sha256") == b.get("sha256"),
                                   header_equal=a.get("header") == b.get("header"),
                                   removed=sorted(x.keys() - y.keys()), added=sorted(y.keys() - x.keys()),
                                   retained_rows_changed=changed, verified_export_repairs=verified_repairs)
    return dict(removed=sorted(old.keys() - new.keys()), added=sorted(new.keys() - old.keys()),
                retained=retained, files=files, tables=table_changes)
