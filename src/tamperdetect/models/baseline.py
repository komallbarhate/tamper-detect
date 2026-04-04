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
    # |ELA(q_high) − ELA(q_low)| — highlights regions where response differs across recompression
    scale_gap_map: np.ndarray  # uint8, shape (H, W), 0..255


def _cv_colormap(attr: str, fallback: int) -> int:
    return int(getattr(cv2, attr, fallback))


def resolve_colormap(name: str) -> int:
    n = (name or "turbo").strip().lower()
    turbo = _cv_colormap("COLORMAP_TURBO", int(cv2.COLORMAP_JET))
    table: dict[str, int] = {
        "turbo": turbo,
        "jet": int(cv2.COLORMAP_JET),
        "viridis": _cv_colormap("COLORMAP_VIRIDIS", int(cv2.COLORMAP_JET)),
        "inferno": _cv_colormap("COLORMAP_INFERNO", int(cv2.COLORMAP_JET)),
        "hot": int(cv2.COLORMAP_HOT),
        "plasma": _cv_colormap("COLORMAP_PLASMA", int(cv2.COLORMAP_JET)),
    }
    return table.get(n, turbo)


def _jpeg_recompress(pil_rgb: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    pil_rgb.save(buf, format="JPEG", quality=int(quality), optimize=True)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def compute_scale_gap_map(
    pil_rgb: Image.Image, quality_high: int, quality_low: int
) -> tuple[np.ndarray, float, float]:
    """ELA at two JPEG strengths; gap map + correlation + mean abs diff of normalized ELA."""
    qh = int(np.clip(quality_high, 50, 100))
    ql = int(np.clip(quality_low, 50, 100))
    if ql >= qh:
        ql = max(50, qh - 5)

    a = compute_ela_map(pil_rgb, quality=qh).astype(np.float32) / 255.0
    b = compute_ela_map(pil_rgb, quality=ql).astype(np.float32) / 255.0
    gap = np.abs(a - b)

    hi = float(np.percentile(gap, 99.5))
    if hi <= 1e-9:
        gap_u8 = np.zeros(gap.shape[:2], dtype=np.uint8)
    else:
        gap_u8 = (np.clip(gap / hi, 0.0, 1.0) * 255.0).astype(np.uint8)

    af = a.ravel()
    bf = b.ravel()
    if af.size < 2 or float(np.std(af)) < 1e-12 or float(np.std(bf)) < 1e-12:
        corr = 1.0
    else:
        c = np.corrcoef(af, bf)[0, 1]
        corr = float(c) if np.isfinite(c) else 1.0
    mad = float(np.mean(np.abs(a - b)))
    return gap_u8, corr, mad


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
    q = int(np.clip(quality, 50, 100))
    q_low = max(50, q - 20)

    ela = compute_ela_map(pil_rgb, quality=q)
    ela_f = ela.astype(np.float32) / 255.0

    scale_gap, ela_scale_corr, ela_scale_mad = compute_scale_gap_map(pil_rgb, q, q_low)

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
        "ela_quality": float(q),
        "ela_quality_low": float(q_low),
        "ela_scale_correlation": ela_scale_corr,
        "ela_scale_mean_abs_diff": ela_scale_mad,
    }
    return BaselineResult(score=score, features=feats, ela_map=ela, scale_gap_map=scale_gap)


def overlay_heatmap(
    np_rgb_uint8: np.ndarray,
    ela_map_uint8: np.ndarray,
    alpha: float = 0.45,
    colormap: int | str = "turbo",
) -> np.ndarray:
    a = float(np.clip(alpha, 0.0, 1.0))
    cmap = resolve_colormap(colormap) if isinstance(colormap, str) else int(colormap)
    heat_bgr = cv2.applyColorMap(ela_map_uint8, cmap)
    heat_rgb = cv2.cvtColor(heat_bgr, cv2.COLOR_BGR2RGB)
    base = np_rgb_uint8.astype(np.float32)
    heat = heat_rgb.astype(np.float32)
    out = (base * (1.0 - a) + heat * a).round()
    return np.clip(out, 0, 255).astype(np.uint8)
