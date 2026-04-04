import numpy as np
from PIL import Image

from tamperdetect.core import analyze_image
from tamperdetect.insights import build_insights
from tamperdetect.io_utils import LoadedImage
from tamperdetect.models.baseline import analyze_baseline


def test_smoke():
    img = Image.fromarray(np.zeros((32, 32, 3), dtype=np.uint8), mode="RGB")
    arr = np.array(img, dtype=np.uint8)
    res = analyze_baseline(img, arr, quality=90)
    assert 0.0 <= res.score <= 1.0
    assert res.ela_map.shape == res.scale_gap_map.shape
    assert "ela_scale_correlation" in res.features

    loaded = LoadedImage(path="x.png", pil_rgb=img, np_rgb=arr)
    report, br, _a, _b = analyze_image(loaded, quality=90)
    assert report.insights["case_signature"]
    assert build_insights(report.score, report.features, 32, 32)["risk_band"]
