"""casewise demo: precomputed results, and a page that runs triage on a ticket (ADR 14).

Run from the repo root: uv run --extra demo streamlit run demo/app.py
With --extra live and GROQ_API_KEY set, that page also triages tickets you write.
"""

import streamlit as st

st.set_page_config(page_title="casewise", layout="wide")

# url_path stays the same when a title changes, so links to a page keep working.
st.navigation(
    [
        st.Page("views/home.py", title="Home", default=True),
        st.Page("views/live.py", title="Try it", url_path="triage"),
        st.Page("views/evaluation.py", title="How well it works", url_path="evaluation"),
        st.Page("views/insights.py", title="What it learned", url_path="insights"),
        st.Page("views/replay.py", title="Look inside", url_path="replay"),
    ]
).run()
