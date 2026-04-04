from __future__ import annotations

import hashlib
import json
from typing import Any


def build_insights(
    score: float,
    features: dict[str, float],
    height: int,
    width: int,
) -> dict[str, Any]:
    """Template-based narrative + a stable case id for sharing (not cryptographic proof)."""
    p99 = float(features.get("ela_p99", 0.0))
    std = float(features.get("ela_std", 0.0))
    corr = float(features.get("ela_scale_correlation", 1.0))
    mad = float(features.get("ela_scale_mean_abs_diff", 0.0))
    lap_n = float(features.get("laplacian_norm", 0.0))
    q = int(features.get("ela_quality", 90))
    q_lo = int(features.get("ela_quality_low", 70))

    if score < 0.35:
        band = "lower (for this baseline)"
    elif score < 0.65:
        band = "elevated"
    else:
        band = "higher"

    bullets: list[str] = [
        f"ELA recompression used quality {q} with a second pass at {q_lo} to build the scale-gap map.",
        f"Global inconsistency tail (ELA p99) is {p99:.3f}; spread (std) is {std:.3f}.",
        f"Multi-scale ELA correlation is {corr:.3f} (1.0 ≈ uniform response; lower can hint at mixed sources).",
    ]
    if mad > 0.08:
        bullets.append(
            "Mean absolute difference between the two ELA passes is elevated—worth comparing the scale-gap overlay."
        )
    if lap_n > 0.85:
        bullets.append("Texture energy is high (sharp detail or text)—ELA can look noisy even on authentic images.")

    benign: list[str] = []
    if corr < 0.92:
        benign.append("Mixed JPEG history (screenshots, chat apps, or collages) often lowers multi-scale correlation.")
    if p99 > 0.55 and std < 0.12:
        benign.append("A few very bright ELA pixels with modest overall spread can happen on logos and UI chrome.")
    if lap_n < 0.25:
        benign.append("Very flat regions (sky, walls) can exaggerate relative ELA contrast.")

    payload = {
        "h": int(height),
        "w": int(width),
        "score": round(float(score), 4),
        "ela_p99": round(p99, 4),
        "ela_scale_correlation": round(corr, 4),
        "ela_scale_mean_abs_diff": round(mad, 4),
    }
    sig = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]

    return {
        "risk_band": band,
        "bullets": bullets,
        "benign_hints": benign,
        "case_signature": sig,
    }
