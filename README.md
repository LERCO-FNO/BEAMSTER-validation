# BEAMSTER validation

This repository validates the MRI examinations and ground-truth (GT) segmentation masks in BEAMSTER, a brain metastasis segmentation dataset for stereotactic radiotherapy. It recomputes connected-component counts and physical volumes for the planned Author Correction to the [Scientific Data article](https://doi.org/10.1038/s41597-026-07777-0). The imaging data are distributed separately through the [BEAMSTER Figshare record](https://doi.org/10.6084/m9.figshare.29365844).

Release 1 refers to the original published inventory. Release 2 refers to the corrected inventory with five clinically confirmed duplicate Dataset B examinations removed. Release 2 also repairs the CSV exports to match the source XLSX worksheets. The results here use the locally validated Release 2 files. To reproduce them, use an authorized copy of Release 2 and check the version listed on Figshare before downloading. The comparison takes separate local directories for the two releases.

## Reproduce on Windows

Install uv with `winget install --id=astral-sh.uv -e` or use another method from the [official installation guide](https://docs.astral.sh/uv/getting-started/installation/). Then run the following commands in PowerShell from the repository root. Replace the example input paths with your local dataset directories. The commands below store outputs under the ignored private_results directory so reruns leave the checked-in reports intact. Each input root should contain `Dataset_A`, `Dataset_B`, and `Spreadsheets`.

```powershell
uv sync --locked
uv lock --check
uv run --locked python -m pytest
$env:PYTHONPATH = 'src'
uv run --locked python -m beamster_validation.cli validate --dataset 'C:\data\BEAMSTER-v2' --private private_results/v2-only/details --public private_results/v2-only/aggregate
uv run --locked python -m beamster_validation.cli compare --dataset 'C:\data\BEAMSTER-v2' --original 'C:\data\BEAMSTER-v1' --private private_results/comparison/details --public private_results/comparison/aggregate
```

Run the separate header screen to reproduce the aggregate metadata review.

```powershell
uv run --locked python -m beamster_validation.privacy --dataset 'C:\data\BEAMSTER-v2' --output private_results/BEAMSTER_v2_metadata_screen.json
```

Both analysis commands generate the v2 statistics CSV from individual GT component volumes. The comparison also verifies the original inventory and writes aggregate and private comparison reports. The CLI exits with 0 on PASS, 1 on FAIL and 2 when review is required. A v2-only run marks checks that require v1 evidence as REVIEW REQUIRED. Review status does not prevent the CLI from saving the calculated results.

The project pins Python 3.13.5 and locks dependencies in `uv.lock`. Run `uv sync --locked` from a fresh checkout to recreate `.venv`. Examination-level details belong in the ignored `private_results/` directory. Use a private location for redirected console logs because progress messages include dataset examination codes.

## Method

The workflow pairs the MRI and mask files by examination code and checks their shapes, affines, spacing, orientation, and spatial units. GT is binary with background 0 and foreground 1. SciPy labels 3D 26-connected components using the full 3 x 3 x 3 neighborhood. The connected-components-3d implementation independently verifies voxel memberships. A component may consist of a single foreground voxel.

The absolute determinant of the spatial 3 x 3 affine in millimetres is the voxel volume in mm3. Multiply that volume by the component's voxel count and divide by 1000 to obtain cm3. The mean and sample standard deviation use each component volume once, with `ddof=1` for the SD. NumPy and Python's standard-library statistics provide independent calculations. The combined summary pools individual volumes from both cohorts.

Duplicate detection hashes scaled voxel arrays in a canonical representation and checks candidate geometry in stored coordinates. It checks MRI and GT separately and together, so a difference in compression or a header field does not conceal matching voxel content. See [Methodology](docs/methodology.md) for the classification rules and [Reproducibility](docs/reproducibility.md) for execution details.

Components measure connected regions in the provided GT. Touching lesions can merge and fragmented annotations can split. The study team's clinical confirmation of lesion correspondence is separate from the automated computation. Examination counts do not establish a unique-patient count.

## Release 2 results

| Cohort | MRI examinations | Lesions | Mean volume (cm?) | Sample SD (cm?) |
|---|---:|---:|---:|---:|
| Dataset A | 113 | 281 | 5.4 | 9.9 |
| Dataset B | 22 | 40 | 0.3 | 0.5 |
| Combined | 135 | 321 | 4.7 | 9.4 |

- [v2 lesion statistics CSV](results/BEAMSTER_v2_summary_statistics.csv)
- [v2 validation checklist](results/BEAMSTER_v2_validation_summary.md)
- [v1 to v2 comparison](results/BEAMSTER_v1_v2_comparison.md)
- [v2 spreadsheet validation](results/BEAMSTER_v2_spreadsheet_validation_summary.md)
- [v2 CSV export verification](results/BEAMSTER_v2_CSV_export_summary.md)
- [v2 AFNI metadata audit](results/BEAMSTER_v2_AFNI_metadata_audit_summary.md)
- [v2 metadata screen](results/BEAMSTER_v2_metadata_screen.json)
- [Local execution and public-output audit](results/repository_audit.md)

The authors reviewed the AFNI audit and chose to retain the existing metadata. The audit status remains REVIEW REQUIRED. The legacy v1 spreadsheet-format discrepancy is listed separately in the comparison checklist.

The validation code is licensed under [Apache 2.0](LICENSE). The Figshare record provides the dataset license.
