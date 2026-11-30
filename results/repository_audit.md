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
| Public repository candidates | PASS | No imaging or clinical record files were included. The Git index was empty. |
| AFNI provenance metadata | REVIEW REQUIRED | The authors chose to retain it after review. The separate privacy audit and its limitations remain in effect. |
| v1 spreadsheet-format discrepancy | REVIEW REQUIRED | The historical discrepancy remains in v1. The affected v2 export fields match the source workbook. |

The imaging/spreadsheet comparison checklist records 27 pass, 0 fail and 1 historical review finding(s).
The local release manifest includes 276 release files. It excludes 2 temporary Office lock files.
No publication or Git write operation was performed.

## GitHub publication preflight

- The locked standalone rerun reproduced the v2 results and flagged an input snapshot change confined to the dataset changelog. A follow-up verified a stable snapshot, all 270 image hashes, and the spreadsheet and README hashes. It recorded 20 PASS, 0 FAIL and 5 checks requiring v1 input. The saved v1/v2 comparison already passed those checks.
- The regenerated full-precision statistics CSV matches the curated CSV byte for byte. The independent recomputation from 321 exported individual lesion volumes agrees for both cohorts and the combined set.
- The working-tree and existing-index audit found no medical imaging, private spreadsheets, clinical rows, internal paths, or credentials in the proposed public repository. The single commit in local history contains only the initial README and Apache 2.0 license.
- The explicit staging list selected 31 paths in a dry run against a temporary index. Private reports, release backups, virtual environments and caches are ignored. The real index has no staged changes.
