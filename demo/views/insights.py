"""What it learned: the insights report, as Product and Engineering would read it."""

import streamlit as st
from loaders import ROOT, load_json, load_markdown

st.title("What it learned")
st.markdown(
    "casewise groups the tickets it passed to a person and reports what keeps coming up. Each "
    "group gets a likely cause, such as a missing help article, and a suggested action. The "
    "report below covers the first two weeks of tickets."
)

score = load_json(ROOT / "data/scoring/insights-score.json")
if score:
    st.info(
        f"**How good is the report?** {score['gaps']} topics were left out of the help articles "
        f"on purpose, and the report was never told which. It found {len(score['found'])} of "
        f"them. It named {score['gap_clusters']} groups as missing articles, and "
        f"{score['gap_clusters_on_a_gap']} of those were topics left out on purpose."
    )

report = load_markdown(ROOT / "data/insights/weeks-1-2.md")
if report is None:
    st.warning("No insights report has been committed yet.")
else:
    st.markdown(report)
