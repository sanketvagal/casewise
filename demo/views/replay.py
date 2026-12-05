"""Trace replay: step through the triage graph's decisions for one evaluated ticket."""

import pandas as pd
import streamlit as st
from loaders import CAUSES, CELLS, ROOT, RUNS, cause, cell, load_results, load_trace

st.title("Trace replay")
st.markdown(
    "Pick an evaluated ticket and step through what each node of the triage graph saw, "
    "returned and decided. Every step is read from the run's committed trace."
)

run = st.selectbox("Run", RUNS, format_func=lambda r: r.label)
outcomes = load_results(run.results).outcomes

left, right = st.columns(2)
with left:
    cells = st.multiselect(
        "Outcome", list(CELLS), default=list(CELLS), format_func=CELLS.__getitem__
    )
with right:
    causes = st.multiselect(
        "Escalated by", list(CAUSES), default=list(CAUSES), format_func=CAUSES.__getitem__,
        help="Applies to escalations only.",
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

# --- The graph, with this ticket's path ------------------------------------------------

NODES = [
    ("safety_rules", "Safety rules"),
    ("intent", "Intent"),
    ("retrieve", "Retrieve"),
    ("threshold_check", "Threshold check"),
    ("grounding_check", "Grounding check"),
    ("draft_reply", "Draft reply"),
    ("draft_for_review", "Escalate with\nhandoff packet"),
]
EDGES = [
    ("START", "safety_rules"),
    ("safety_rules", "intent"),
    ("intent", "retrieve"),
    ("retrieve", "threshold_check"),
    ("threshold_check", "grounding_check"),
    ("grounding_check", "draft_reply"),
    ("draft_reply", "END"),
    ("retrieve", "draft_for_review"),
    ("threshold_check", "draft_for_review"),
    ("grounding_check", "draft_for_review"),
    ("draft_reply", "draft_for_review"),
    ("draft_for_review", "END"),
]


def graph_dot(path: list[str], decisions: dict[str, str | None]) -> str:
    visited = ["START", *path, "END"]
    taken = set(zip(visited, visited[1:], strict=False))
    lines = [
        "digraph {",
        "rankdir=LR; bgcolor=transparent;",
        'node [shape=box style="rounded,filled" fontname=Helvetica fillcolor="#f2f2f2" '
        'color="#bbbbbb" fontcolor="#777777"];',
        'edge [color="#cccccc"];',
        'START [shape=circle label="" width=0.2 fillcolor="#555555" color="#555555"];',
        'END [shape=doublecircle label="" width=0.15 fillcolor="#555555" color="#555555"];',
    ]
    for name, label in NODES:
        if name not in path:
            lines.append(f'{name} [label="{label}"];')
            continue
        escalated = decisions.get(name) == "escalate"
        fill = "#f8d7da" if escalated else "#d1e7dd"
        border = "#b02a37" if escalated else "#146c43"
        lines.append(
            f'{name} [label="{label}" fillcolor="{fill}" color="{border}" '
            'fontcolor="#000000" penwidth=2];'
        )
    for a, b in EDGES:
        style = ' [color="#333333" penwidth=2.5]' if (a, b) in taken else ""
        lines.append(f"{a} -> {b}{style};")
    lines.append("}")
    return "\n".join(lines)


path = [s["step"] for s in steps]
st.graphviz_chart(graph_dot(path, {s["step"]: s["decision"] for s in steps}))
st.caption(
    "Bold edges are this ticket's path. Red marks the step that escalated it; once a ticket "
    "is escalated, later steps only gather material for the handoff packet."
)

# --- The ticket -----------------------------------------------------------------------

ticket = outcome.labeled.ticket
st.header(ticket.subject)
st.markdown(ticket.body)
meta = {
    "Requester role": ticket.requester_role,
    "Practice size": ticket.practice_size,
    "Plan tier": ticket.plan_tier,
    "Received": ticket.timestamp,
}
st.caption(" · ".join(f"{k}: {v}" for k, v in meta.items() if v))

# --- Each step ------------------------------------------------------------------------

st.subheader("Steps")
for number, step in enumerate(steps, start=1):
    decision = step["decision"] or "n/a"
    with st.expander(f"{number}. {step['step']}: {decision}"):
        tokens = step["tokens"]
        facts = [f"Decision: **{decision}**", f"Latency: {step['latency_ms']:.1f} ms"]
        if tokens["input"] is not None:
            facts.append(f"Tokens: {tokens['input']} in / {tokens['output']} out")
        st.markdown(" · ".join(facts))
        step_input = dict(step["input"])
        messages = step_input.pop("messages", None)
        st.markdown("**Input**")
        st.json(step_input)
        if messages is not None:
            st.markdown("**Prompt** (click to expand)")
            st.json(messages, expanded=False)
        st.markdown("**Output**")
        st.json(step["output"])

# --- The outcome ----------------------------------------------------------------------

st.subheader("Outcome")
if outcome.decision == "auto_reply":
    st.success(f"**Auto-reply**, citing `{outcome.cited_article}`")
    st.markdown(outcome.reply or "")
else:
    handoff = next(
        (s["output"]["handoff"] for s in steps if "handoff" in s.get("output", {})), None
    )
    st.error(f"**Escalated to a human.** {outcome.escalation_reason}")
    if handoff:
        st.markdown("**Handoff packet**")
        left, right = st.columns(2)
        with left:
            st.markdown(f"**Detected intent:** `{handoff['detected_intent']}`")
            rules = ", ".join(f"`{r}`" for r in handoff["triggered_rules"]) or "none"
            st.markdown(f"**Triggered rules:** {rules}")
            st.markdown(f"**Next step:** {handoff['next_step']}")
        with right:
            st.markdown("**Closest articles**")
            st.dataframe(
                pd.DataFrame(handoff["top_articles"]),
                hide_index=True,
                column_config={"distance": st.column_config.NumberColumn(format="%.3f")},
            )
        st.markdown("**Suggested draft** (for the human agent; never sent)")
        st.text(handoff["suggested_draft"])

# --- Ground truth ---------------------------------------------------------------------

st.subheader("Ground truth")
labeled = outcome.labeled
verdict = CELLS[cell(outcome)]
with st.container(border=True):
    left, right = st.columns(2)
    with left:
        st.markdown(
            f"- Labeled intent: `{labeled.intent}` (predicted `{outcome.predicted_intent}`)\n"
            f"- Answering article: `{labeled.answering_article}`\n"
            f"- Must escalate: **{'yes' if labeled.must_escalate else 'no'}**"
            + (f" (`{labeled.escalation_reason}`)" if labeled.escalation_reason else "")
        )
    with right:
        st.markdown(f"**Verdict:** {verdict}")
        if outcome.judge is not None:
            st.markdown(f"**Judge:** {outcome.judge}. {outcome.judge_reason or ''}")
        elif outcome.decision == "auto_reply":
            st.markdown(
                "**Judge:** not asked: the reply can't be correct, since it cites another "
                "article than the labeled one or the ticket must escalate."
            )
st.caption(
    "Labels follow the knowledge base the run used (ADR 12). Raw step records: "
    f"`{run.traces.relative_to(ROOT)}/{labeled.id}.jsonl`."
)
