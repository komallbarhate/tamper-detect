from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image


@dataclass(frozen=True)
class LoadedImage:
    path: str | None
    pil_rgb: Image.Image
    np_rgb: np.ndarray  # uint8, shape (H, W, 3)


def load_image(path: str) -> LoadedImage:
    p = Path(path)
    img = Image.open(p).convert("RGB")
    arr = np.array(img, dtype=np.uint8)
    return LoadedImage(path=str(p), pil_rgb=img, np_rgb=arr)


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_png(path: str | Path, rgb_uint8: np.ndarray) -> None:
    Image.fromarray(rgb_uint8, mode="RGB").save(path, format="PNG")

