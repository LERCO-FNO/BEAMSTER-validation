# BEAMSTER v2 spreadsheet validation

Rows were matched to MRI examination identifiers. Examination records do not establish unique-patient counts.
The clinical tables describe treatment and clinical covariates. The voxel tables describe image shape and spacing in mm.
Lesion counts and volume statistics were calculated independently from the GT masks. The expected table schemas contain no lesion summary fields.

| File | Dataset A rows | Dataset B rows | Status |
|---|---:|---:|---|
| Table_clinical_data.csv | 113 | 22 | PASS |
| Table_clinical_data.xlsx | 113 | 22 | PASS |
| image_voxel_parameters.csv | 113 | 22 | PASS |
| image_voxel_parameters.xlsx | 113 | 22 | PASS |


Comparing with v1 found 14 changed retained rows, including 14 verified XLSX-to-CSV repairs.

The inspected sheets contain zero formula cells and zero Excel error cells. There are no formula-derived lesion statistics or cached formula values to reconcile.
