from __future__ import annotations

import argparse
from pathlib import Path

from tamperdetect.artifacts import write_artifacts
from tamperdetect.core import analyze_image, safe_stem
from tamperdetect.db import insert_scan
from tamperdetect.io_utils import ensure_dir, load_image


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Digital image tampering detection (baseline ELA).")
    p.add_argument("--image", required=True, help="Path to input image (jpg/png/etc).")
    p.add_argument("--out_dir", default="outputs", help="Directory to write artifacts.")
    p.add_argument("--quality", type=int, default=90, help="JPEG recompress quality for ELA (50..100).")
    p.add_argument("--db", default="", help="Optional SQLite DB path to save scan history.")
    return p


def main() -> None:
    args = build_parser().parse_args()
    img = load_image(args.image)
    out_dir = ensure_dir(args.out_dir)
    stem = safe_stem(args.image)

    report, baseline, overlay = analyze_image(img, quality=args.quality)
    artifact_paths = write_artifacts(out_dir, stem, report, baseline.ela_map, overlay)

    print(f"score={report.score:.3f}")
    print(f"report={Path(artifact_paths['report_path'])}")
    print(f"ela={Path(artifact_paths['ela_path'])}")
    print(f"overlay={Path(artifact_paths['overlay_path'])}")

    if args.db:
        scan_id = insert_scan(
            args.db,
            created_at_utc=report.created_at_utc,
            filename=Path(args.image).name,
            input_path=str(Path(args.image)),
            score=report.score,
            features=report.features,
            model=report.model,
            params=report.params,
            artifact_paths=artifact_paths,
        )
        print(f"db_id={scan_id}")


if __name__ == "__main__":
    main()

