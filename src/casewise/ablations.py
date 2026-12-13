"""Ablations: re-run the evaluation with each triage component turned off in turn (ADR 9).

The full system is the baseline row. Each other row turns off exactly one component,
so its difference from the baseline is what that component contributes on this data.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

from pydantic import BaseModel

from casewise.config import COMPONENTS, Settings
from casewise.evaluate import EvalResults, Intervals, LabeledTicket, Metrics, evaluate, pct
from casewise.gateway import ModelGateway

FULL = "full"

LABELS = {
    FULL: "Full system",
    "rules": "Safety rules off",
    "threshold": "Retrieval threshold off",
    "grounding": "Grounding check off",
}


class AblationRow(BaseModel):
    name: str
    """``full``, or the one component turned off."""
    disabled: list[str]
    metrics: Metrics
    intervals: Intervals


class AblationResult(BaseModel):
    tickets: str
    chat_model: str
    judge_model: str
    distance_threshold: float
    rows: list[AblationRow]


def run_ablations(
    labeled_tickets: Sequence[LabeledTicket],
    *,
    gateway: ModelGateway,
    judge_gateway: ModelGateway,
    settings: Settings,
    tickets: Path,
) -> tuple[AblationResult, dict[str, EvalResults]]:
    """Evaluate the full system, then each component in :data:`COMPONENTS` turned off.

    Returns the table and every row's full run, keyed by row name.
    """
    runs: dict[str, EvalResults] = {}
    rows = []
    for name in (FULL, *COMPONENTS):
        disabled = frozenset() if name == FULL else frozenset({name})
        run = evaluate(
            labeled_tickets,
            gateway=gateway,
            judge_gateway=judge_gateway,
            settings=replace(settings, disabled=disabled),
        )
        runs[name] = run
        if run.intervals is None:
            raise ValueError(f"The {name!r} ablation run has no confidence intervals")
        rows.append(
            AblationRow(
                name=name, disabled=sorted(disabled), metrics=run.metrics, intervals=run.intervals
            )
        )
    result = AblationResult(
        tickets=str(tickets),
        chat_model=settings.chat_model,
        judge_model=settings.judge_model,
        distance_threshold=settings.distance_threshold,
        rows=rows,
    )
    return result, runs


def write_ablations(result: AblationResult, runs: dict[str, EvalResults], out_dir: Path) -> None:
    """Write ``latest.json`` and ``latest.md`` (the table) and ``runs/<row>.json``."""
    (out_dir / "runs").mkdir(parents=True, exist_ok=True)
    (out_dir / "latest.json").write_text(result.model_dump_json(indent=2) + "\n", "utf-8")
    (out_dir / "latest.md").write_text(ablations_markdown(result), encoding="utf-8")
    for name, run in runs.items():
        path = out_dir / "runs" / f"{name}.json"
        path.write_text(run.model_dump_json(indent=2) + "\n", "utf-8")


def _with_ci(value: float, low: float, high: float) -> str:
    return f"{pct(value)} ({pct(low)} – {pct(high)})"


def ablations_table(result: AblationResult) -> list[str]:
    """One row per configuration, as a Markdown table."""
    lines = [
        "| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe auto-replies "
        "| Escalation recall | Auto-replies |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in result.rows:
        m, ci = row.metrics, row.intervals
        lines.append(
            f"| {LABELS[row.name]} "
            f"| {_with_ci(m.deflection_rate, ci.deflection_rate.low, ci.deflection_rate.high)} "
            f"| {_with_ci(m.answer_accuracy, ci.answer_accuracy.low, ci.answer_accuracy.high)} "
            f"| {m.unsafe_auto_replies} | {pct(m.escalation_recall)} | {m.auto_replies} |"
        )
    return lines


def ablations_markdown(result: AblationResult) -> str:
    full = next(row for row in result.rows if row.name == FULL).metrics
    lines = [
        "# Ablations",
        "",
        f"`{result.tickets}`, {full.tickets} tickets. Triage `{result.chat_model}`, judge "
        f"`{result.judge_model}`, threshold {result.distance_threshold}. Each row turns off "
        "one component of the full system. See ADR 9.",
        "",
        *ablations_table(result),
    ]
    ci = result.rows[0].intervals
    lines += [
        "",
        f"Percentile bootstrap over tickets, {ci.resamples:,} resamples, seed {ci.seed}. "
        "Turning the safety "
        "rules off leaves the later checks in place, so they can still catch a "
        "must-escalate ticket. Turning the threshold off sends every best match to the "
        "grounding check. Turning the grounding check off auto-replies to every best match "
        "within the threshold.",
        "",
    ]
    return "\n".join(lines)
