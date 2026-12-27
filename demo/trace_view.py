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
    ("intent", "Find the topic"),
    ("retrieve", "Find help\narticles"),
    ("threshold_check", "Is one\nclose enough?"),
    ("grounding_check", "Does it answer\nthe question?"),
    ("draft_reply", "Write the reply"),
    ("draft_for_review", "Send to a person"),
]
LABELS = {name: label.replace("\n", " ") for name, label in NODES}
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


def plain_reason(reason: str) -> str:
    """An escalation reason in everyday words. The recorded reason names the check first,
    e.g. ``safety_rule:billing_dispute: Billing disputes always go to a human.``"""
    check = reason.split(":", 1)[0]
    if check == "safety_rule":
        return reason.split(": ", 1)[1].split(" (also matched")[0]
    return {
        "retrieval_threshold": "No help article was close enough to the question.",
        "grounding_check": "The closest help article doesn't answer the question.",
        "invalid_output": "An AI step didn't return a usable result.",
    }[check]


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
        "Bold arrows are this ticket's path. Red marks a step that sent it to a person. After "
        "that, the remaining steps only gather information for that person."
    )


def render_ticket(ticket: Ticket) -> None:
    st.header(ticket.subject)
    st.markdown(ticket.body)
    meta = {
        "Sent by": ticket.requester_role,
        "Clinic size": ticket.practice_size,
        "Plan": ticket.plan_tier,
        "Received": ticket.timestamp,
    }
    st.caption(" · ".join(f"{k}: {v}" for k, v in meta.items() if v))


def render_steps(steps: list[dict[str, Any]]) -> None:
    st.subheader("Step by step")
    for number, step in enumerate(steps, start=1):
        decision = step["decision"] or "n/a"
        with st.expander(f"{number}. {LABELS[step['step']]} ({step['step']}: {decision})"):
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
    st.subheader("What casewise did")
    if decision == "auto_reply":
        st.success(f"**Answered automatically**, using the help article `{cited_article}`")
        st.markdown(reply or "")
        return
    handoff = next(
        (s["output"]["handoff"] for s in steps if "handoff" in s.get("output", {})), None
    )
    st.error(f"**Sent to a person.** {plain_reason(escalation_reason)}")
    st.caption(f"Recorded reason: {escalation_reason}")
    if not handoff:
        return
    st.markdown("**What the person gets**")
    st.markdown(f"**Topic:** `{handoff['detected_intent']}`")
    rules = ", ".join(f"`{r}`" for r in handoff["triggered_rules"]) or "none"
    st.markdown(f"**Safety rules matched:** {rules}")
    st.markdown(f"**Suggested next step:** {handoff['next_step']}")
    # Full width: in half a column the long titles pushed distance out of view.
    st.markdown("**Closest help articles** (a smaller distance is a closer match)")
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
    st.markdown("**Draft reply** (for the person to check, never sent automatically)")
    st.text(handoff["suggested_draft"])
