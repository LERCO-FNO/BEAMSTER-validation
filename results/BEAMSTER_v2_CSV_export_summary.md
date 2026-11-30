# BEAMSTER v2 CSV review exports

**PASS for XLSX-to-CSV fidelity and examination membership.**

UTF-8 without BOM, comma-delimited, with standard double quoting and CRLF record endings. Stored numeric precision and workbook text are preserved. Dates, times, formula cells and Excel error cells were absent.

| CSV | Worksheet | Data rows | Columns | Nested records fixed | Field representations changed |
|---|---|---:|---:|---:|---:|
| Table_clinical_data.csv | List1 | 135 | 12 | 1 | 270 |
| image_voxel_parameters.csv | Sheet1 | 135 | 3 | 135 | 0 |

Both exported tables match 113 Dataset A and 22 Dataset B examinations. The five removed records remain absent.
The clinical export restores 14 survival-time and one vital-status missing-value markers that are literal `NaN` text in the workbook. It also restores the workbook's integer representation in 255 cells with unchanged numeric values. No other field values changed.

## Provisional XLSX source review

- The targeted checks found no suspicious source values. The clinical dose column is stored as positive-integer text with a Gy suffix. The export preserves that representation.
- All 135 voxel table rows agree with the MRI header dimensions and spacing at the table's stated precision.

The approved exports were installed in the local v2 dataset after a second full comparison with the XLSX worksheets. Both installed CSVs were reopened and verified. The original CSVs were backed up privately and both source XLSX files retained their original hashes.
