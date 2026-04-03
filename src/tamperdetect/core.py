from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from tamperdetect.io_utils import LoadedImage
from tamperdetect.models.baseline import BaselineResult, analyze_baseline, overlay_heatmap


@dataclass(frozen=True)
class AnalysisArtifacts:
    score: float
    features: dict[str, float]
    created_at_utc: str
    model: str
    params: dict[str, float | int | str]


def analyze_image(img: LoadedImage, quality: int = 90) -> tuple[AnalysisArtifacts, BaselineResult, np.ndarray]:
    res = analyze_baseline(img.pil_rgb, img.np_rgb, quality=quality)
    overlay = overlay_heatmap(img.np_rgb, res.ela_map, alpha=0.45)
    report = AnalysisArtifacts(
        score=res.score,
        features=res.features,
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        model="baseline-ela-v1",
        params={"jpeg_quality": int(quality)},
    )
    return report, res, overlay


def report_to_json_dict(report: AnalysisArtifacts) -> dict:
    d = asdict(report)
    d["score"] = float(d["score"])
    d["features"] = {k: float(v) for k, v in d["features"].items()}
    return d


def safe_stem(path: str | Path) -> str:
    p = Path(path)
    return p.stem.replace(" ", "_")

