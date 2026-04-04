from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from tamperdetect.core import AnalysisArtifacts
from tamperdetect.io_utils import ensure_dir, save_png


def gray_to_rgb(gray_uint8: np.ndarray) -> np.ndarray:
    g = gray_uint8.astype(np.uint8)
    return np.stack([g, g, g], axis=-1)


def write_artifacts(
    out_dir: str | Path,
    stem: str,
    report: AnalysisArtifacts,
    ela_map_uint8: np.ndarray,
    overlay_rgb_uint8: np.ndarray,
    scale_gap_map_uint8: np.ndarray,
    scale_gap_overlay_rgb_uint8: np.ndarray,
) -> dict[str, str]:
    out = ensure_dir(out_dir)

    report_path = out / f"{stem}_report.json"
    ela_path = out / f"{stem}_ela.png"
    overlay_path = out / f"{stem}_overlay.png"
    scale_gap_path = out / f"{stem}_scale_gap.png"
    scale_gap_overlay_path = out / f"{stem}_scale_gap_overlay.png"

    payload = asdict(report)
    payload["score"] = float(payload["score"])
    payload["features"] = {k: float(v) for k, v in payload["features"].items()}
    report_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    save_png(ela_path, gray_to_rgb(ela_map_uint8))
    save_png(overlay_path, overlay_rgb_uint8)
    save_png(scale_gap_path, gray_to_rgb(scale_gap_map_uint8))
    save_png(scale_gap_overlay_path, scale_gap_overlay_rgb_uint8)

    return {
        "report_path": str(report_path),
        "ela_path": str(ela_path),
        "overlay_path": str(overlay_path),
        "scale_gap_path": str(scale_gap_path),
        "scale_gap_overlay_path": str(scale_gap_overlay_path),
    }
