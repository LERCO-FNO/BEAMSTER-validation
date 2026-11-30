# BEAMSTER v2 local release audit

**PASS for the local v2 imaging inventory, computed statistics, spreadsheets and release documentation.**

| Area | Status | Evidence |
|---|---|---|
| Locked environment | PASS | uv sync --locked and uv lock --check completed. |
| Automated tests | PASS | Eight tests passed. |
| Independent v2 and comparison CLI runs | PASS | Both recomputed the same counts and statistics. The comparison also verified v1 removals. |
| Corrected release inventory | PASS | 135 MRI volumes and 135 masks; 113 Dataset A and 22 Dataset B examinations. |
| MRI, GT and geometry | PASS | All 270 retained files are byte-identical to v1; no duplicate pair remains. |
| Component statistics | PASS | 281 Dataset A and 40 Dataset B lesions; sample SD uses individual component volumes. |
| XLSX and installed CSV | PASS | Both exports match the unchanged XLSX worksheets and retain source-authored missing markers. |
| Dataset README and changelog | PASS | The README agrees with the independently recomputed results; a backup and proposed diff were retained locally. |
| Original release | PASS | The source inventory, file sizes and timestamps remained unchanged. |
| v1 spreadsheet-format discrepancy | REVIEW REQUIRED | The historical discrepancy remains in v1. The affected v2 export fields match the source workbook. |

The imaging/spreadsheet comparison checklist records 27 passes, zero failures, and one historical v1 spreadsheet-format review item.
The release manifest covers 276 files and excludes two temporary Office lock files.

An independent recomputation from all 321 individual lesion volumes reproduced the curated full-precision statistics for both cohorts and the combined dataset.
