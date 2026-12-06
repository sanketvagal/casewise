"""casewise demo: precomputed results, and a page that runs triage on a ticket (ADR 14).

Run from the repo root: uv run --extra demo streamlit run demo/app.py
With --extra live and GROQ_API_KEY set, that page also triages tickets you write.
"""

import streamlit as st

st.set_page_config(page_title="casewise", layout="wide")

st.navigation(
    [
        st.Page("views/evaluation.py", title="Evaluation", url_path="evaluation", default=True),
        st.Page("views/insights.py", title="Insights report", url_path="insights"),
        st.Page("views/replay.py", title="Trace replay", url_path="replay"),
        st.Page("views/live.py", title="Triage a ticket", url_path="triage"),
    ]
).run()
