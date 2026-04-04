from __future__ import annotations

from pathlib import Path

import streamlit as st

from tamperdetect.artifacts import write_artifacts
from tamperdetect.core import analyze_image, safe_stem
from tamperdetect.db import insert_scan, list_scans
from tamperdetect.io_utils import LoadedImage, ensure_dir


APP_DIR = Path(__file__).resolve().parent
DB_PATH = str(APP_DIR / "data" / "tamperdetect.sqlite3")
OUT_DIR = str(APP_DIR / "outputs")
HISTORY_LIMIT = 50


def _score_hint(score: float) -> str:
    if score < 0.35:
        return "Lower (for this baseline)"
    if score < 0.65:
        return "Elevated"
    return "Higher"


def main() -> None:
    st.set_page_config(page_title="TamperDetect", layout="wide", initial_sidebar_state="expanded")
    st.title("TamperDetect")
    st.caption(
        "Screening tool: ELA-based suspicion score, heatmaps, and a short forensic-style summary. "
        "Not a substitute for expert forensic review."
    )

    with st.sidebar:
        st.markdown("### Appearance")
        with st.expander("Heatmaps & blend", expanded=True):
            quality = st.slider(
                "ELA JPEG quality",
                min_value=50,
                max_value=100,
                value=90,
                step=1,
                help="Quality used when recompressing for Error Level Analysis.",
            )
            heatmap_cmap = st.selectbox(
                "ELA overlay palette",
                options=["turbo", "viridis", "inferno", "plasma", "hot", "jet"],
                index=0,
            )
            gap_cmap = st.selectbox(
                "Scale-gap overlay palette",
                options=["inferno", "turbo", "viridis", "plasma", "hot", "jet"],
                index=0,
                help="Compares ELA at two JPEG strengths; bright areas respond differently to recompression.",
            )
            overlay_alpha = st.slider(
                "Overlay strength",
                min_value=0.15,
                max_value=0.85,
                value=0.45,
                step=0.05,
                help="How strongly the heatmap is blended over the photo.",
            )
        st.markdown("### Privacy")
        private_session = st.checkbox(
            "Private session",
            value=False,
            help="Skips saving this run to History. Files may still be written on the server for this session.",
        )

    tab_analyze, tab_history = st.tabs(["Analyze", "History"])

    with tab_analyze:
        uploaded = st.file_uploader(
            "Drop an image here",
            type=["jpg", "jpeg", "png", "webp"],
            help="JPEG or PNG recommended. Large images may take a few seconds.",
        )
        if uploaded is None:
            st.info(
                "**How it works:** upload a photo → we show the original next to the ELA overlay, "
                "then detailed maps and a short written brief. Adjust colors in the sidebar if the heatmap is hard to read."
            )
        else:
            from PIL import Image
            import numpy as np

            pil = Image.open(uploaded).convert("RGB")
            np_rgb = np.array(pil, dtype=np.uint8)
            img = LoadedImage(path=uploaded.name, pil_rgb=pil, np_rgb=np_rgb)
            w, h = pil.size

            with st.spinner("Running analysis…"):
                report, baseline, overlay, overlay_gap = analyze_image(
                    img,
                    quality=int(quality),
                    heatmap_colormap=str(heatmap_cmap),
                    scale_gap_colormap=str(gap_cmap),
                    overlay_alpha=float(overlay_alpha),
                )
                stem = safe_stem(uploaded.name)
                ensure_dir(OUT_DIR)
                artifact_paths = write_artifacts(
                    OUT_DIR,
                    stem,
                    report,
                    baseline.ela_map,
                    overlay,
                    baseline.scale_gap_map,
                    overlay_gap,
                )

                scan_id = None
                if not private_session:
                    scan_id = insert_scan(
                        DB_PATH,
                        created_at_utc=report.created_at_utc,
                        filename=uploaded.name,
                        input_path=None,
                        score=report.score,
                        features=report.features,
                        model=report.model,
                        params=report.params,
                        artifact_paths=artifact_paths,
                    )

            st.toast("Analysis finished.", icon="🚀")

            ins = report.insights
            m1, m2, m3, m4 = st.columns([1.1, 1.1, 1.1, 1.4])
            with m1:
                st.metric("Suspicion score", f"{report.score:.3f}", help="0–1 for this baseline; higher = more inconsistent compression signals.")
            with m2:
                st.metric("Quick read", _score_hint(report.score))
            with m3:
                st.metric("Case signature", str(ins.get("case_signature", "—")))
            with m4:
                report_path = Path(artifact_paths["report_path"])
                st.download_button(
                    label="Download JSON report",
                    data=report_path.read_bytes(),
                    file_name=f"{stem}_report.json",
                    mime="application/json",
                    use_container_width=True,
                )

            st.divider()
            st.caption(f"**{uploaded.name}** · {w}×{h} px")
            if scan_id is not None:
                st.caption(f"Saved as history **#{scan_id}**")
            elif private_session:
                st.caption("*Private session — not listed in History.*")

            left, right = st.columns([1, 1])
            with left:
                st.subheader("Original")
                st.image(pil, use_container_width=True)
            with right:
                st.subheader("ELA overlay")
                st.caption("Inconsistent compression often shows up as brighter regions.")
                st.image(artifact_paths["overlay_path"], use_container_width=True)

            st.divider()
            st.subheader("Forensic brief")
            st.markdown(f"**Risk band (narrative):** {ins.get('risk_band', '—')}")
            for b in ins.get("bullets", []):
                st.markdown(f"- {b}")
            hints = ins.get("benign_hints") or []
            if hints:
                with st.expander("When scores can mislead (benign cases)", expanded=False):
                    for h in hints:
                        st.markdown(f"- {h}")

            st.divider()
            st.subheader("Map gallery")
            g1, g2 = st.columns(2)
            with g1:
                st.markdown("**ELA (grayscale)**")
                st.image(artifact_paths["ela_path"], use_container_width=True)
            with g2:
                st.markdown("**Scale-gap** (|ELA high − ELA low|)")
                st.caption("Strong response here means the area behaves differently across two recompression strengths.")
                st.image(artifact_paths["scale_gap_path"], use_container_width=True)

            st.markdown("**Scale-gap overlay**")
            st.image(artifact_paths["scale_gap_overlay_path"], use_container_width=True)

            with st.expander("All numeric features", expanded=False):
                st.json({"score": report.score, **report.features})

    with tab_history:
        rows = list_scans(DB_PATH, limit=HISTORY_LIMIT)
        if not rows:
            st.info("No saved scans yet. Run an analysis with **Private session** off to build history.")
        else:
            st.subheader("Past scans")
            st.caption("Newest first. Previews use files saved on the server when the scan ran.")
            display_rows = [
                {
                    "When (UTC)": r.created_at_utc[:19].replace("T", " "),
                    "File": r.filename or "—",
                    "Score": round(r.score, 3),
                    "Read": _score_hint(r.score),
                    "id": r.id,
                }
                for r in rows
            ]
            st.dataframe(
                [{k: v for k, v in row.items() if k != "id"} for row in display_rows],
                use_container_width=True,
                hide_index=True,
            )

            label_to_row = {
                f"#{r.id}  ·  {r.filename or '(no name)'}  ·  {r.score:.3f}": r for r in rows
            }
            choice = st.selectbox(
                "Preview overlay",
                options=list(label_to_row.keys()),
                index=0,
            )
            selected = label_to_row[choice]
            st.caption(f"Scan id **{selected.id}** · {selected.created_at_utc[:19]} UTC")
            if selected.overlay_path and Path(selected.overlay_path).exists():
                st.image(selected.overlay_path, use_container_width=True)
            else:
                st.warning("Overlay file is missing (host may have cleared storage).")


if __name__ == "__main__":
    main()
