"""Synthetic release table coverage."""
import csv

from openpyxl import Workbook

from beamster_validation.comparison import tables


def test_spreadsheet_membership_and_nested_csv(tmp_path):
    directory = tmp_path / "Spreadsheets"
    directory.mkdir()
    identifier = "Dataset_A_001"
    records = {identifier: {"mri": {"shape": [2, 3, 4], "spacing_mm": [1.2, 2.3, 3.4]}}}
    clinical = [("Patient ID", "Age"), (identifier, 42)]
    geometry = [("Patient ID", "Image Dimensions (voxels)", "Voxel Size (mm)"),
                (identifier, "2 x 3 x 4", "1.20 x 2.30 x 3.40")]
    for name, rows in (("Table_clinical_data", clinical), ("image_voxel_parameters", geometry)):
        workbook = Workbook()
        for row in rows:
            workbook.active.append(row)
        workbook.save(directory / f"{name}.xlsx")
        with (directory / f"{name}.csv").open("w", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow([",".join(rows[0])])
            writer.writerows(rows[1:])
    (directory / "README.txt").write_text("Release information.", encoding="utf-8")

    issues = []
    data = tables(tmp_path, records, issues)
    assert {entry["kind"] for entry in issues} == {"csv_nested_records"}
    assert data["Table_clinical_data.csv"]["rows"] == {identifier: ("42",)}

    issues = []
    tables(tmp_path, {}, issues)
    assert sum(entry["kind"] == "table_membership" for entry in issues) == 4


def test_compare_recognizes_only_xlsx_verified_marker_repairs():
    from beamster_validation.comparison import compare

    name = "Table_clinical_data"
    ids = ["Dataset_A_001", "Dataset_A_002"]
    header = ("Patient ID", "Survival time (days from MRI)", "Other")
    prior_csv = {ids[0]: ("", "same"), ids[1]: ("", "old")}
    final_csv = {ids[0]: ("NaN", "same"), ids[1]: ("NaN", "new")}
    def release(csv_rows):
        return {"files": {}, "tables": {
            f"{name}.csv": {"header": header, "rows": csv_rows},
            f"{name}.xlsx": {"header": header, "rows": final_csv},
        }}
    delta = compare(release(prior_csv), release(final_csv))["tables"][f"{name}.csv"]
    assert delta["retained_rows_changed"] == ids
    assert delta["verified_export_repairs"] == ids[:1]
