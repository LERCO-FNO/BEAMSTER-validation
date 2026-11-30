"""Component counting and lesion-level descriptive statistics."""
import math
import statistics

import cc3d
import numpy as np
from scipy import ndimage


def component_sizes(data):
    foreground = data == 1
    if data.ndim != 3 or np.any((data != 0) & ~foreground):
        raise ValueError("Expected a 3D binary 0/1 segmentation")
    nvox = int(np.count_nonzero(foreground))
    if not nvox:
        return []
    bounds = []
    for axis in range(3):
        indices = np.flatnonzero(foreground.any(axis=tuple(i for i in range(3) if i != axis)))
        bounds.append(slice(indices[0], indices[-1] + 1))
    crop = np.ascontiguousarray(foreground[tuple(bounds)])
    primary, count = ndimage.label(crop, structure=np.ones((3, 3, 3), dtype=bool))
    first = primary[crop]
    del primary
    second = cc3d.connected_components(crop, connectivity=26)[crop]
    sizes = np.bincount(first, minlength=count + 1)[1:]
    pairs = np.unique(np.column_stack((first, second)), axis=0)
    if (int(sizes.sum()) != nvox or len(pairs) != count
            or len(np.unique(pairs[:, 0])) != count
            or len(np.unique(pairs[:, 1])) != count
            or np.any(second == 0)):
        raise ValueError("Component membership or foreground conservation disagreement")
    return sizes.tolist()


def summarize(examinations, volumes):
    mean = sd = median = minimum = maximum = None
    if volumes:
        mean = float(np.mean(volumes))
        median = float(np.median(volumes))
        minimum, maximum = min(volumes), max(volumes)
        if not math.isclose(mean, statistics.mean(volumes), rel_tol=1e-12):
            raise ValueError("Independent means disagree")
    if len(volumes) > 1:
        sd = float(np.std(volumes, ddof=1))
        if not math.isclose(sd, statistics.stdev(volumes), rel_tol=1e-12):
            raise ValueError("Independent sample SDs disagree")
    return dict(examinations=examinations, lesions=len(volumes), mean_cm3=mean,
                sample_sd_cm3=sd, median_cm3=median, min_cm3=minimum,
                max_cm3=maximum, total_cm3=math.fsum(volumes),
                mean_1dp=None if mean is None else f"{mean:.1f}",
                sample_sd_1dp=None if sd is None else f"{sd:.1f}")
