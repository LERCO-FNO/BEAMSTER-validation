# BEAMSTER v2 local release audit

**PASS for the local v2 imaging inventory, computed statistics, spreadsheets and release documentation.**

| Area | Status | Evidence |
|---|---|---|
| Locked environment | PASS | uv sync --locked and uv lock --check completed. |
| Automated tests | PASS | Nine tests passed. |
| Independent v2 and comparison CLI runs | PASS | Both recomputed the same counts and statistics. The comparison also verified v1 removals. |
| Corrected release inventory | PASS | 135 MRI volumes and 135 masks; 113 Dataset A and 22 Dataset B examinations. |
| MRI, GT and geometry | PASS | All 270 retained files are byte-identical to v1; no duplicate pair remains. |
| Component statistics | PASS | 281 Dataset A and 40 Dataset B lesions; sample SD uses individual component volumes. |
| XLSX and installed CSV | PASS | Both exports match the unchanged XLSX worksheets and retain source-authored missing markers. |
| Dataset README | PASS | The documented counts, means and sample SDs match the independently recomputed results. |
| Original release | PASS | The source inventory, file sizes and timestamps remained unchanged. |

The Release 2 comparison checklist records 27 passes, zero failures, and zero checks requiring review. The standalone run recorded 20 passes, zero failures, and 5 checks that require v1 input.
The release manifest covers 276 files and excludes two temporary Office lock files.

An independent recomputation from all 321 individual lesion volumes reproduced the curated full-precision statistics for both cohorts and the combined dataset.

## Historical Release 1 finding

The v1 clinical CSV and XLSX differed in 15 rows. The v2 comparison verified 14 retained-row repairs against the source workbook. The other affected row belonged to a removed duplicate examination. The v2 exports agree.
