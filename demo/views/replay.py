"""Look inside: step through the triage graph's decisions for one evaluated ticket."""

import streamlit as st
from loaders import CAUSES, CELLS, ROOT, RUNS, cause, cell, load_results, load_trace
from trace_view import render_graph, render_outcome, render_steps, render_ticket

st.title("Look inside")
st.markdown(
    "Pick any test ticket to see each step casewise took and why. These are saved records of "
    "the test, so nothing runs when you open one. The page opens on a ticket casewise got wrong."
)

run = st.selectbox("Test run", RUNS, format_func=lambda r: r.label)
outcomes = load_results(run.results).outcomes

left, right = st.columns(2)
with left:
    cells = st.multiselect(
        "Outcome", list(CELLS), default=list(CELLS), format_func=CELLS.__getitem__
    )
with right:
    causes = st.multiselect(
        "Sent to a person by", list(CAUSES), default=list(CAUSES), format_func=CAUSES.__getitem__,
        help="Only affects tickets sent to a person.",
    )  # fmt: skip

shown = [
    o for o in outcomes if cell(o) in cells and (o.decision == "auto_reply" or cause(o) in causes)
]
if not shown:
    st.warning("No ticket matches these filters.")
    st.stop()

# Open on an honest failure: the first wrong auto-reply, if any is shown.
first_failure = next(
    (i for i, o in enumerate(shown) if cell(o) in ("unsafe_auto_reply", "wrong_auto_reply")), 0
)
outcome = st.selectbox(
    f"Ticket ({len(shown)} of {len(outcomes)})",
    shown,
    index=first_failure,
    format_func=lambda o: f"{o.labeled.id}: {o.labeled.ticket.subject} ({CELLS[cell(o)]})",
)
steps = load_trace(run, outcome.labeled.id)

# --- The run, step by step ------------------------------------------------------------

render_graph(steps)
render_ticket(outcome.labeled.ticket)
render_steps(steps)
render_outcome(
    steps,
    decision=outcome.decision,
    reply=outcome.reply,
    cited_article=outcome.cited_article,
    escalation_reason=outcome.escalation_reason,
)

# --- Ground truth ---------------------------------------------------------------------

st.subheader("What should have happened")
labeled = outcome.labeled
verdict = CELLS[cell(outcome)]
with st.container(border=True):
    left, right = st.columns(2)
    with left:
        st.markdown(
            f"- Topic: `{labeled.intent}` (casewise picked `{outcome.predicted_intent}`)\n"
            f"- Help article that answers it: `{labeled.answering_article or 'none'}`\n"
            f"- Needs a person: **{'yes' if labeled.must_escalate else 'no'}**"
            + (f" (`{labeled.escalation_reason}`)" if labeled.escalation_reason else "")
        )
    with right:
        st.markdown(f"**Result:** {verdict}")
        if outcome.judge is not None:
            st.markdown(f"**Grader:** {outcome.judge}. {outcome.judge_reason or ''}")
        elif outcome.decision == "auto_reply":
            st.markdown(
                "**Grader:** not asked. The reply can't be correct, because it used the wrong "
                "help article or the ticket needed a person."
            )
st.caption(
    "The right answers depend on which help articles the run had (ADR 12). Raw records: "
    f"`{run.traces.relative_to(ROOT)}/{labeled.id}.jsonl`."
)
