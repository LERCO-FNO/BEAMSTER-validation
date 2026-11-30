# Changelog

## Release 2

- Removed five duplicate Dataset B MRI examinations.
- Corrected the release inventory to 113 Dataset A and 22 Dataset B MRI examinations (135 total).
- Recalculated 281 Dataset A lesions and 40 Dataset B lesions (321 total).
- Recalculated mean lesion volumes and sample SDs in cm³: Dataset A 5.4 (SD 9.9), Dataset B 0.3 (SD 0.5), and combined 4.7 (SD 9.4).
- Repaired CSV exports to match the source XLSX worksheets.
- Verified byte-identical retained MRI and GT files. No MRI volumes or GT segmentations were manually edited.
- Updated the dataset README with the corrected metrics and validation methodology.
- Retained the existing AFNI processing metadata following author review. The privacy audit retains its documented limitations.
- Saved the [final validation](results/BEAMSTER_v2_validation_summary.md), [release comparison](results/BEAMSTER_v1_v2_comparison.md), and [release audit](results/repository_audit.md).
