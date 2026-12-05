"""casewise demo: precomputed results by default; one page triages a ticket live (ADR 14).

Run from the repo root: uv run --extra demo streamlit run demo/app.py (add --extra live
to triage your own tickets with GROQ_API_KEY set; the examples run from the cache).
"""

import streamlit as st

st.set_page_config(page_title="casewise", layout="wide")

st.navigation(
    [
        st.Page("views/evaluation.py", title="Evaluation", url_path="evaluation", default=True),
        st.Page("views/insights.py", title="Insights report", url_path="insights"),
        st.Page("views/replay.py", title="Trace replay", url_path="replay"),
        st.Page("views/live.py", title="Try your own ticket", url_path="try"),
    ]
).run()
