"""casewise demo: precomputed results only, no model calls.

Run from the repo root: uv run --extra demo streamlit run demo/app.py
"""

import streamlit as st

st.set_page_config(page_title="casewise", layout="wide")

st.navigation(
    [
        st.Page("views/evaluation.py", title="Evaluation", url_path="evaluation", default=True),
        st.Page("views/insights.py", title="Insights report", url_path="insights"),
        st.Page("views/replay.py", title="Trace replay", url_path="replay"),
    ]
).run()
