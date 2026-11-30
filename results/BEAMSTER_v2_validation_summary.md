# BEAMSTER v2 validation summary

**REVIEW REQUIRED**

27 passed, 0 failed, 1 required review.
Examination counts do not establish unique-patient counts.
Lesion volumes are measurements of 26-connected binary GT components. Clinical correspondence was confirmed separately by the study team.

| Dataset | MRIs | Components | Mean (cm3) | Sample SD (cm3) |
|---|---:|---:|---:|---:|
| Dataset_A | 113 | 281 | 5.4 | 9.9 |
| Dataset_B | 22 | 40 | 0.3 | 0.5 |
| Combined | 135 | 321 | 4.7 | 9.4 |

## Inventory

| Dataset | Readable MRI | Readable GT | Masks counted |
|---|---:|---:|---:|
| Dataset_A | 113 | 113 | 113 |
| Dataset_B | 22 | 22 | 22 |

## Checks

- **PASS** Dataset A has 113 MRI examinations
- **PASS** Dataset B has 22 MRI examinations
- **PASS** Every examination has a readable MRI and GT
- **PASS** Exactly the five expected Dataset B records were removed
- **PASS** All 113 original Dataset A entries remain
- **PASS** No cross-cohort duplicate MRI/GT pairs remain
- **PASS** No within-cohort duplicate MRI/GT pairs remain
- **PASS** No MRI voxel changes among retained examinations
- **PASS** No GT voxel changes among retained examinations
- **PASS** No retained NIfTI header or geometry changes
- **PASS** All MRI/GT pairs have valid spatial geometry
- **PASS** Corrected root contains only expected release directories and files
- **PASS** No unaccounted-for imaging files
- **PASS** Dataset A has 281 components
- **PASS** Dataset B has 40 components
- **PASS** Combined component count is 321 with no duplicate pairs
- **PASS** 26-connectivity and no minimum component size
- **PASS** Foreground conservation and independent component memberships agree
- **PASS** Affine determinants and spatial units define physical voxel volumes
- **PASS** Mean and sample SD use individual components with ddof=1
- **PASS** NumPy and Python statistics implementations agree
- **PASS** One-decimal mean and SD are available for all cohorts
- **PASS** Dataset A agrees with prior mean and SD to six decimal places
- **PASS** Input file inventories, sizes and modification timestamps remained stable
- **PASS** All five previously identified duplicate pairs and counts reproduced in v1
- **PASS** Retained table changes are limited to verified XLSX-to-CSV repairs
- **REVIEW REQUIRED** v1: table formats disagree (1 findings)
- **PASS** Release documentation reflects corrected cohort and lesion statistics
