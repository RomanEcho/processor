import numpy as np
from astropy.visualization import ZScaleInterval


def test_zscale_on_synthetic():
    rng = np.random.default_rng(42)
    data = rng.normal(100, 10, (100, 100)).astype(np.float32)
    interval = ZScaleInterval()
    vmin, vmax = interval.get_limits(data)
    assert vmin < vmax
    assert 50 < vmin < 150
    assert 50 < vmax < 200
