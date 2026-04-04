from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from tamperdetect.insights import build_insights
from tamperdetect.io_utils import LoadedImage
from tamperdetect.models.baseline import BaselineResult, analyze_baseline, overlay_heatmap


@dataclass(frozen=True)
class AnalysisArtifacts:
    score: float
    features: dict[str, float]
    created_at_utc: str
    model: str
    params: dict[str, float | int | str]
    insights: dict[str, object]


def analyze_image(
    img: LoadedImage,
    quality: int = 90,
    *,
    heatmap_colormap: str = "turbo",
    scale_gap_colormap: str = "inferno",
    overlay_alpha: float = 0.45,
) -> tuple[AnalysisArtifacts, BaselineResult, np.ndarray, np.ndarray]:
    res = analyze_baseline(img.pil_rgb, img.np_rgb, quality=quality)
    overlay = overlay_heatmap(
        img.np_rgb, res.ela_map, alpha=overlay_alpha, colormap=heatmap_colormap
    )
    overlay_gap = overlay_heatmap(
        img.np_rgb, res.scale_gap_map, alpha=overlay_alpha, colormap=scale_gap_colormap
    )
    h, w = int(img.np_rgb.shape[0]), int(img.np_rgb.shape[1])
    insights = build_insights(res.score, res.features, h, w)
    report = AnalysisArtifacts(
        score=res.score,
        features=res.features,
        created_at_utc=datetime.now(timezone.utc).isoformat(),
        model="baseline-ela-v1",
        params={
            "jpeg_quality": int(quality),
            "heatmap_colormap": str(heatmap_colormap),
            "scale_gap_colormap": str(scale_gap_colormap),
            "overlay_alpha": float(overlay_alpha),
        },
        insights=insights,
    )
    return report, res, overlay, overlay_gap


def report_to_json_dict(report: AnalysisArtifacts) -> dict:
    d = asdict(report)
    d["score"] = float(d["score"])
    d["features"] = {k: float(v) for k, v in d["features"].items()}
    return d


def safe_stem(path: str | Path) -> str:
    p = Path(path)
    return p.stem.replace(" ", "_")
