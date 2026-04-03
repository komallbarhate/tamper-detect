from __future__ import annotations

from pathlib import Path

import streamlit as st

from tamperdetect.artifacts import write_artifacts
from tamperdetect.core import analyze_image, safe_stem
from tamperdetect.db import insert_scan, list_scans
from tamperdetect.io_utils import LoadedImage, ensure_dir


APP_DIR = Path(__file__).resolve().parent
DEFAULT_DB = str(APP_DIR / "data" / "tamperdetect.sqlite3")
DEFAULT_OUT = str(APP_DIR / "outputs")


def main() -> None:
    st.set_page_config(page_title="TamperDetect", layout="wide")
    st.title("Digital Image Tampering Detection")
    st.caption("Upload an image → get a score + heatmap. History is saved in SQLite.")

    with st.sidebar:
        st.header("Settings")
        quality = st.slider("ELA JPEG quality", min_value=50, max_value=100, value=90, step=1)
        db_path = st.text_input("SQLite DB path", value=DEFAULT_DB)
        out_dir = st.text_input("Outputs folder", value=DEFAULT_OUT)
        history_limit = st.number_input("History rows", min_value=5, max_value=500, value=50, step=5)

    tab_analyze, tab_history = st.tabs(["Analyze", "History"])

    with tab_analyze:
        uploaded = st.file_uploader("Upload an image (JPG/PNG)", type=["jpg", "jpeg", "png", "webp"])
        if uploaded is None:
            st.info("Upload an image to analyze.")
        else:
            from PIL import Image
            import numpy as np

            pil = Image.open(uploaded).convert("RGB")
            np_rgb = np.array(pil, dtype=np.uint8)
            img = LoadedImage(path=uploaded.name, pil_rgb=pil, np_rgb=np_rgb)

            left, right = st.columns([1, 1])
            with left:
                st.subheader("Original")
                st.image(pil, use_container_width=True)

            report, baseline, overlay = analyze_image(img, quality=int(quality))

            stem = safe_stem(uploaded.name)
            ensure_dir(out_dir)
            artifact_paths = write_artifacts(out_dir, stem, report, baseline.ela_map, overlay)

            scan_id = insert_scan(
                db_path,
                created_at_utc=report.created_at_utc,
                filename=uploaded.name,
                input_path=None,
                score=report.score,
                features=report.features,
                model=report.model,
                params=report.params,
                artifact_paths=artifact_paths,
            )

            with right:
                st.subheader("Suspicion heatmap overlay")
                st.image(artifact_paths["overlay_path"], use_container_width=True)

            st.markdown(f"**Score:** `{report.score:.3f}`  \n**Saved scan id:** `{scan_id}`")

            with st.expander("Details (features)"):
                st.json({"score": report.score, **report.features})

    with tab_history:
        rows = list_scans(db_path, limit=int(history_limit))
        if not rows:
            st.info("No scans yet. Go to Analyze and upload an image.")
        else:
            st.subheader("Recent scans")
            st.dataframe(
                [
                    {"id": r.id, "created_at_utc": r.created_at_utc, "filename": r.filename, "score": r.score}
                    for r in rows
                ],
                use_container_width=True,
                hide_index=True,
            )
            pick = st.selectbox("Select scan id to preview", options=[r.id for r in rows])
            selected = next(r for r in rows if r.id == pick)
            if selected.overlay_path and Path(selected.overlay_path).exists():
                st.image(selected.overlay_path, use_container_width=True)
            else:
                st.write("Missing overlay file.")


if __name__ == "__main__":
    main()

