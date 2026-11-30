import nibabel as nib
import numpy as np
import pytest

from beamster_validation.comparison import compare
from beamster_validation.integrity import describe, duplicate_candidates, inventory, compatible
from beamster_validation.lesions import component_sizes, summarize


def image(path, data, affine=None, description=b"", unit="mm"):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = nib.Nifti1Image(data, np.eye(4) if affine is None else affine)
    img.header.set_xyzt_units(unit)
    img.header["descrip"] = description
    nib.save(img, path)
    return describe(path)[0]


def test_components_and_volume(tmp_path):
    data = np.zeros((6, 6, 6), dtype=np.uint8)
    data[0, 0, 0] = data[1, 1, 1] = 1
    data[5, 5, 5] = 1
    info = image(tmp_path / "mask.nii", data, np.diag([2, 3, 4, 1]))
    assert sorted(component_sizes(data)) == [1, 2]
    assert info["voxel_mm3"] == pytest.approx(24)
    assert [n * info["voxel_mm3"] / 1000 for n in component_sizes(data)] == pytest.approx([0.048, 0.024])
    data[5, 5, 5] = 0
    assert component_sizes(data) == [2]
    assert component_sizes(np.zeros_like(data)) == []
    data[0, 0, 0] = 2
    with pytest.raises(ValueError, match="binary"):
        component_sizes(data)


def test_lesion_weighting_and_sample_sd():
    summary = summarize(2, [1, 1, 7])
    assert summary["mean_cm3"] == 3
    assert summary["mean_cm3"] != (1 + 7) / 2
    assert summary["sample_sd_cm3"] == pytest.approx(np.sqrt(12))
    assert summary["mean_1dp"] == "3.0"
    assert summarize(1, [1])["sample_sd_cm3"] is None


def test_inventory(tmp_path):
    cohort = tmp_path / "Dataset_A"
    cohort.mkdir()
    (tmp_path / "Dataset_B").mkdir()
    for name in ("Dataset_A_001.nii", "Dataset_A_001.nii.gz", "Dataset_A_002_segm.nii"):
        (cohort / name).touch()
    records, issues = inventory(tmp_path)
    assert len(records) == 2
    assert sum(issue["kind"] == "missing_file" for issue in issues) == 2
    assert sum(issue["kind"] == "duplicate_identifier" for issue in issues) == 1


def test_duplicates_and_release_changes(tmp_path):
    data = np.arange(8, dtype=np.int16).reshape((2, 2, 2))
    a = image(tmp_path / "a.nii", data)
    b = image(tmp_path / "b.nii", data, description=b"different header")
    c = image(tmp_path / "c.nii", data + 1)
    d = image(tmp_path / "d.nii", data, np.diag([-1, 1, 1, 1]))
    assert a["file_sha256"] != b["file_sha256"]
    assert a["voxel_sha256"] == b["voxel_sha256"]
    assert not compatible(a, d)
    gt = image(tmp_path / "gt.nii", (data == 1).astype(np.uint8))
    old = {"Dataset_A_001": {"mri": a, "gt": gt}, "Dataset_B_001": {"mri": b, "gt": gt}}
    pairs = duplicate_candidates(old)
    assert len(pairs) == 1 and pairs[0]["cross_cohort"] and pairs[0]["pair_duplicate"]
    modified = {"Dataset_A_001": {"mri": c, "gt": gt}}
    delta = compare(dict(files=old, tables={}), dict(files=modified, tables={}))
    assert delta["removed"] == ["Dataset_B_001"]
    assert [f["voxel_equal"] for f in delta["files"]] == [False, True]


def test_unit_conversion_and_output_guard(tmp_path):
    from beamster_validation.integrity import safe_outputs

    info = image(tmp_path / "microns.nii", np.ones((2, 2, 2), dtype=np.uint8),
                 np.diag([100, 200, 300, 1]), unit="micron")
    assert info["voxel_mm3"] == pytest.approx(0.006)
    with pytest.raises(ValueError):
        safe_outputs([tmp_path], tmp_path / "output")


def test_metadata_screen_reports_only_aggregate_flags(tmp_path):
    from beamster_validation.privacy import scan

    a = tmp_path / "Dataset_A"
    a.mkdir()
    (tmp_path / "Dataset_B").mkdir()
    data = np.zeros((2, 2, 2), dtype=np.uint8)
    img = nib.Nifti1Image(data, np.eye(4))
    img.header.extensions.append(nib.nifti1.Nifti1Extension(4, b"/mnt/example/private-location"))
    for name in ("Dataset_A_001.nii", "Dataset_A_001_segm.nii"):
        nib.save(img, a / name)

    report = scan(tmp_path)
    assert report["status"] == "REVIEW REQUIRED"
    assert report["counts"]["headers_flagged_home_or_mount_path"] == 2
    assert "private-location" not in str(report)
