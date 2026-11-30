# BEAMSTER v1 to v2 comparison

**Release 2 validation: PASS**

5 removed, 135 retained, 0 added.

| Dataset | v1 MRI | v2 MRI | v1 components | v2 components |
|---|---:|---:|---:|---:|
| Dataset_A | 113 | 113 | 281 | 281 |
| Dataset_B | 27 | 22 | 54 | 40 |
| Combined | 140 | 135 | 335 | 321 |

Cross-cohort duplicate pairs changed from 5 to 0. v2 has 0 within-cohort duplicate pairs.

| Retained files | Compared | Equal voxels and compatible geometry | Equal bytes | Changed header | Changed interpretation fields |
|---|---:|---:|---:|---:|---:|
| MRI | 135 | 135 | 135 | 0 | 0 |
| GT | 135 | 135 | 135 | 0 | 0 |

| Table or documentation | Removed rows | Added rows | Changed retained rows | Verified CSV repairs | Bytes equal |
|---|---:|---:|---:|---:|---|
| README.txt | 0 | 0 | 0 | 0 | False |
| Table_clinical_data.csv | 5 | 0 | 14 | 14 | False |
| Table_clinical_data.xlsx | 5 | 0 | 0 | 0 | False |
| image_voxel_parameters.csv | 5 | 0 | 0 | 0 | False |
| image_voxel_parameters.xlsx | 5 | 0 | 0 | 0 | False |

## Historical Release 1 findings

- The v1 CSV and XLSX exports for Table_clinical_data differed in 15 rows. Affected rows were removed or repaired against the source workbook, and the v2 exports agree.

See the Release 2 validation and spreadsheet reports for check details. Detailed record-level evidence is retained locally.
