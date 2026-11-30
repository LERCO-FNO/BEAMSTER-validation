# Methodology

## Inventory and spatial checks

The scanner expects flat Dataset_A and Dataset_B directories and joins MRI and GT by the shared examination code. Accepted image extensions are .nii and .nii.gz. Duplicate identifiers, missing roles, and unexpected files in either imaging directory are reported. The original root also contains historical scripts and outputs outside the release directories. These are outside the image inventory. The read-only run records a size and timestamp manifest before and after processing. Office lock files are transient and excluded.

The pipeline checks 3D shape, valid positive voxel spacing, nonsingular affine, coded qform and sform, effective affine orientation, and consistency between header spacing and affine column lengths. It flags disagreements between two coded transforms and examines MRI and GT in stored coordinates. Pair compatibility requires identical shape and orientation, spacing within relative 1e-5 and absolute 1e-6 mm, and affine differences no greater than 0.001 mm elementwise. There is no resampling. The linear determinant handles anisotropic and sheared grids. Known NIfTI units are converted to millimetres. Unknown units require an explicit assumption from the operator.

## Counts and summaries

Both labelers receive the same bounding box containing all foreground. Cropping retains every connected component. The foreground voxel count must equal the sum of all component sizes, and a one-to-one mapping between both sets of component labels must hold for every foreground voxel. Empty and full-volume GT masks are flagged for review. Nonbinary masks and nonfinite data produce errors.

Statistics use a flat vector of component volumes for each cohort and for both cohorts pooled. NumPy mean and sample SD are cross-checked against Python statistics.mean and statistics.stdev. The CSV preserves full floating-point output and supplies one-decimal formatted values separately. Undefined SD is blank when there are fewer than two components.

## Duplicates and release changes

Scaled voxel values are streamed into a SHA-256 digest as little-endian float64 in logical Fortran order with signed zero normalized. The scanner rejects storage types or values that cannot be represented safely by this comparison. Digest grouping also requires equal shape. MRI/GT duplicate pairs require both roles to match in voxel content and geometry. Partial matches and equal arrays with incompatible geometry are review findings. This checks exact voxel content and does not screen for near-duplicates or infer clinical identity.

For v1, a retained file with identical SHA-256 bytes can reuse the fully decoded v2 result. A changed file is decoded independently. The comparison records separate evidence for file bytes, scaled values, dtype, shape, spacing, affine, orientation, both coded transforms, units, intensity scaling, and header fields. Changes to spatial or interpretive metadata require review even when the scaled array agrees. The private comparison lists removed, retained and added records.

## Spreadsheet verification

The expected clinical and voxel parameter tables are examined in CSV and XLSX form. Each lists one examination per identifier. The voxel tables are checked against NIfTI shape and spacing, with allowance for up to 0.00501 mm of table rounding. The analysis compares normalized row values between encodings and releases, reviews worksheet cell types and formula or error cells, and flags nested CSV records even when a second parse recovers them. Clinical covariates are checked for representation and consistency between supplied files. This workflow does not independently verify clinical covariates against hospital data.

## Source metadata screen

The optional privacy command performs a pattern-based screen of text fields and readable NIfTI extensions. It reports counts of headers with path or identifier-like patterns without writing header text. This screen is a release review aid and does not establish de-identification.

## Historical scripts

The original component script uses valid binary foreground, full 26-connectivity and a volume determinant for millimetre NIfTIs. It discovers masks by suffix and leaves missing MRI partners, repeated identifiers and cross-cohort duplication outside its scope. The small-lesion script summarizes earlier exports and does not independently recount masks. The prior final verifier pairs files, validates geometry, independently checks connected-component memberships and uses lesion-level sample SD. It fingerprints all masks and examines the suspected MRI pairs, but its MRI inventory relies mainly on file metadata and candidate-specific tests. The current scan decodes every v2 MRI and GT and searches all cohorts for exact voxel duplicates. Historical CSV and workbook values serve as reference material only.
