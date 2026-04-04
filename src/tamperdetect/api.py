from __future__ import annotations

import io
import json
from typing import Any

import numpy as np
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
from PIL import Image

from tamperdetect.core import analyze_image, report_to_json_dict
from tamperdetect.db import insert_scan
from tamperdetect.io_utils import LoadedImage

app = FastAPI(title="TamperDetect API", version="0.2.0")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/analyze")
async def analyze(
    file: UploadFile = File(...),
    quality: int = 90,
    db_path: str = "",
    heatmap_colormap: str = "turbo",
    scale_gap_colormap: str = "inferno",
    overlay_alpha: float = 0.45,
) -> Any:
    data = await file.read()
    pil = Image.open(io.BytesIO(data)).convert("RGB")
    np_rgb = np.array(pil, dtype=np.uint8)
    img = LoadedImage(path=file.filename, pil_rgb=pil, np_rgb=np_rgb)

    report, baseline, _overlay, _gap = analyze_image(
        img,
        quality=quality,
        heatmap_colormap=heatmap_colormap,
        scale_gap_colormap=scale_gap_colormap,
        overlay_alpha=overlay_alpha,
    )
    payload = report_to_json_dict(report)
    payload["filename"] = file.filename
    payload["ela_preview_shape"] = list(baseline.ela_map.shape)
    payload["scale_gap_preview_shape"] = list(baseline.scale_gap_map.shape)

    if db_path:
        scan_id = insert_scan(
            db_path,
            created_at_utc=report.created_at_utc,
            filename=file.filename,
            input_path=None,
            score=report.score,
            features=report.features,
            model=report.model,
            params=report.params,
            artifact_paths=None,
        )
        payload["db_id"] = scan_id

    return JSONResponse(content=json.loads(json.dumps(payload)))
