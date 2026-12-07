"""Render one triage run from its trace: the graph with the ticket's path, the ticket, each
step and the outcome. Shared by the trace replay and the live box, so a live ticket looks
exactly like a replayed one."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from casewise.triage import Ticket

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


def render_graph(steps: list[dict[str, Any]]) -> None:
    path = [s["step"] for s in steps]
    st.graphviz_chart(graph_dot(path, {s["step"]: s["decision"] for s in steps}))
    st.caption(
        "Bold edges are this ticket's path. Red marks the step that escalated it; once a "
        "ticket is escalated, later steps only gather material for the handoff packet."
    )


def render_ticket(ticket: Ticket) -> None:
    st.header(ticket.subject)
    st.markdown(ticket.body)
    meta = {
        "Requester role": ticket.requester_role,
        "Practice size": ticket.practice_size,
        "Plan tier": ticket.plan_tier,
        "Received": ticket.timestamp,
    }
    st.caption(" · ".join(f"{k}: {v}" for k, v in meta.items() if v))


def render_steps(steps: list[dict[str, Any]]) -> None:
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


def render_outcome(
    steps: list[dict[str, Any]],
    *,
    decision: str,
    reply: str | None,
    cited_article: str | None,
    escalation_reason: str | None,
) -> None:
    st.subheader("Outcome")
    if decision == "auto_reply":
        st.success(f"**Auto-reply**, citing `{cited_article}`")
        st.markdown(reply or "")
        return
    handoff = next(
        (s["output"]["handoff"] for s in steps if "handoff" in s.get("output", {})), None
    )
    st.error(f"**Escalated to a human.** {escalation_reason}")
    if not handoff:
        return
    st.markdown("**Handoff packet**")
    st.markdown(f"**Detected intent:** `{handoff['detected_intent']}`")
    rules = ", ".join(f"`{r}`" for r in handoff["triggered_rules"]) or "none"
    st.markdown(f"**Triggered rules:** {rules}")
    st.markdown(f"**Next step:** {handoff['next_step']}")
    # Full width: in half a column the long titles pushed distance out of view.
    st.markdown("**Closest articles**")
    st.dataframe(
        pd.DataFrame(handoff["top_articles"]),
        hide_index=True,
        column_order=["distance", "id", "title"],
        column_config={
            "distance": st.column_config.NumberColumn(format="%.3f", width="small"),
            "id": st.column_config.TextColumn(width="medium"),
            "title": st.column_config.TextColumn(width="large"),
        },
    )
    st.markdown("**Suggested draft** (for the human agent; never sent)")
    st.text(handoff["suggested_draft"])
