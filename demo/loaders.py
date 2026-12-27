"""Read the committed results, reports and trace bundles the demo shows.

The demo is a client of the library: it parses saved runs with the library's own models,
reads files only and never calls a model.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import streamlit as st

from casewise.evaluate import EvalResults, TicketOutcome

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Run:
    """A saved evaluation run that has a trace bundle (ADR 13)."""

    label: str
    results: Path
    traces: Path


RUNS = [
    Run(
        "Main results: after the missing help articles were added",
        ROOT / "eval/results/latest.json",
        ROOT / "eval/results/traces",
    ),
    Run(
        "Before: without the missing help articles",
        ROOT / "eval/before-after/runs/before.json",
        ROOT / "eval/before-after/traces/before",
    ),
]

HEADLINE = RUNS[0]


@st.cache_data
def load_results(path: Path) -> EvalResults:
    return EvalResults.model_validate_json(path.read_text(encoding="utf-8"))


@st.cache_data
def load_json(path: Path) -> dict[str, Any] | None:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def load_markdown(path: Path) -> str | None:
    """A committed report, its headings demoted one level to sit under the page's title.
    ``None`` if the report doesn't exist yet."""
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    return "\n".join(f"#{line}" if line.startswith("#") else line for line in lines)


def load_trace(run: Run, ticket_id: str) -> list[dict[str, Any]]:
    """One ticket's trace from the run's bundle, one record per step."""
    lines = (run.traces / f"{ticket_id}.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


CELLS = {
    "wrong_auto_reply": "Wrong answer",
    "unsafe_auto_reply": "Answered, but needed a person",
    "correct_auto_reply": "Correct answer",
    "correct_escalation": "Rightly sent to a person",
    "needless_escalation": "Sent to a person, but could have been answered",
}
"""Where an outcome falls against its labels, failures first."""


def cell(outcome: TicketOutcome) -> str:
    must_escalate = outcome.labeled.must_escalate
    if outcome.decision == "escalate":
        return "correct_escalation" if must_escalate else "needless_escalation"
    if must_escalate:
        return "unsafe_auto_reply"
    return "correct_auto_reply" if outcome.correct else "wrong_auto_reply"


CAUSES = {
    "safety_rule": "Safety rule",
    "retrieval_threshold": "No close help article",
    "grounding_check": "Article doesn't answer the question",
    "invalid_output": "Invalid model output",
}


def cause(outcome: TicketOutcome) -> str | None:
    """What escalated the ticket, from its escalation reason's prefix; ``None`` for an
    auto-reply."""
    if outcome.escalation_reason is None:
        return None
    return outcome.escalation_reason.split(":", 1)[0]
