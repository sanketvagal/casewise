"""The weekly insights report, as Product and Engineering would read it."""

import streamlit as st
from loaders import ROOT, load_json, load_markdown

st.title("Insights report")

score = load_json(ROOT / "data/scoring/insights-score.json")
if score:
    st.info(
        "**Scoring, not part of the report.** The data simulates "
        f"{score['gaps']} knowledge-base gaps. The report labeled {score['gap_clusters']} "
        f"clusters as gaps; {score['gap_clusters_on_a_gap']} of them sit on a simulated gap "
        f"(precision {score['precision'] * 100:.0f}%), and they found {len(score['found'])} "
        f"of the {score['gaps']} gaps (recall {score['recall'] * 100:.0f}%). "
        "The report itself never sees the gap list (ADR 11).",
        icon="📏",
    )

report = load_markdown(ROOT / "data/insights/weeks-1-2.md")
if report is None:
    st.warning("No insights report has been committed yet.")
else:
    st.markdown(report)
