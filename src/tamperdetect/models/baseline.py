from __future__ import annotations

import io
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


@dataclass(frozen=True)
class BaselineResult:
    score: float  # 0..1, higher = more suspicious
    features: dict[str, float]
    ela_map: np.ndarray  # uint8, shape (H, W), 0..255


def _jpeg_recompress(pil_rgb: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    pil_rgb.save(buf, format="JPEG", quality=int(quality), optimize=True)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def compute_ela_map(pil_rgb: Image.Image, quality: int = 90) -> np.ndarray:
    q = int(np.clip(quality, 50, 100))
    recompressed = _jpeg_recompress(pil_rgb, q)

    a = np.asarray(pil_rgb, dtype=np.int16)
    b = np.asarray(recompressed, dtype=np.int16)
    diff = np.abs(a - b).astype(np.float32)

    diff_gray = (0.299 * diff[..., 0] + 0.587 * diff[..., 1] + 0.114 * diff[..., 2]).astype(
        np.float32
    )

    hi = float(np.percentile(diff_gray, 99.5))
    if hi <= 1e-6:
        return np.zeros(diff_gray.shape[:2], dtype=np.uint8)
    norm = np.clip(diff_gray / hi, 0.0, 1.0)
    return (norm * 255.0).astype(np.uint8)


def _laplacian_variance(np_rgb_uint8: np.ndarray) -> float:
    gray = cv2.cvtColor(np_rgb_uint8, cv2.COLOR_RGB2GRAY)
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    return float(lap.var())


def analyze_baseline(pil_rgb: Image.Image, np_rgb_uint8: np.ndarray, quality: int = 90) -> BaselineResult:
    ela = compute_ela_map(pil_rgb, quality=quality)
    ela_f = ela.astype(np.float32) / 255.0

    mean = float(ela_f.mean())
    std = float(ela_f.std())
    p95 = float(np.percentile(ela_f, 95))
    p99 = float(np.percentile(ela_f, 99))
    lap_var = _laplacian_variance(np_rgb_uint8)
    lap_norm = float(np.tanh(lap_var / 500.0))

    score = 0.0
    score += 0.55 * np.clip((p99 - 0.20) / 0.60, 0.0, 1.0)
    score += 0.25 * np.clip((std - 0.05) / 0.25, 0.0, 1.0)
    score += 0.10 * np.clip((p95 - 0.12) / 0.50, 0.0, 1.0)
    score += 0.10 * (1.0 - lap_norm)
    score = float(np.clip(score, 0.0, 1.0))

    feats = {
        "ela_mean": mean,
        "ela_std": std,
        "ela_p95": p95,
        "ela_p99": p99,
        "laplacian_variance": lap_var,
        "laplacian_norm": lap_norm,
    }
    return BaselineResult(score=score, features=feats, ela_map=ela)


def overlay_heatmap(np_rgb_uint8: np.ndarray, ela_map_uint8: np.ndarray, alpha: float = 0.45) -> np.ndarray:
    a = float(np.clip(alpha, 0.0, 1.0))
    heat_bgr = cv2.applyColorMap(ela_map_uint8, cv2.COLORMAP_JET)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)
    base = np_rgb_uint8.astype(np.float32)
    heat = heat_rgb.astype(np.float32)
    out = (base * (1.0 - a) + heat * a).round()
    return np.clip(out, 0, 255).astype(np.uint8)

