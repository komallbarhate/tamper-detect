import numpy as np
from PIL import Image

from tamperdetect.models.baseline import analyze_baseline


def test_smoke():
    img = Image.fromarray(np.zeros((32, 32, 3), dtype=np.uint8), mode="RGB")
    arr = np.array(img, dtype=np.uint8)
    res = analyze_baseline(img, arr, quality=90)
    assert 0.0 <= res.score <= 1.0
