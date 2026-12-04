"""The regression gate: the evaluation run as a test (ADR 10).

``casewise gate`` replays the evaluation from the committed cache, with no provider
and no API keys, and compares it with the baseline in the results history. It fails on
any unsafe auto-reply, on deflection more than :data:`DEFLECTION_TOLERANCE` below the
baseline, and on any call the cache can't answer.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from casewise.cache import CacheMiss
from casewise.config import Settings
from casewise.evaluate import (
    HISTORY_FILE,
    EvalResults,
    LabeledTicket,
    Metrics,
    RunRecord,
    evaluate_ticket,
    load_article_index,
    pct,
    results_from,
)
from casewise.gateway import ChatResult, Message, ModelGateway

DEFLECTION_TOLERANCE = 0.02
"""How far deflection may fall below the baseline, in absolute terms (2 points, 4 of
200 tickets), before the gate fails. A replay is deterministic, so this is not room for
noise: it is how much deflection a deliberate change may cost without recording a new
baseline (ADR 10)."""

DEFAULT_HISTORY = Path("eval/results") / HISTORY_FILE
DEFAULT_TICKETS = Path("data/tickets/weeks-3-4.jsonl")

MISSES_SHOWN = 10
"""How many cache misses the report lists by ticket; the rest are only counted."""

_IGNORED_SETTINGS = frozenset({"gateway_mode", "cache_dir", "trace_dir"})
"""Settings left out of the comparison with the baseline: the gate always replays, and
where the cache and traces live doesn't change a result. ``kb_dir`` and ``rules_path``
stay in, since they choose the articles and rules triage runs on."""


class Miss(BaseModel):
    """A ticket the cache couldn't replay, and the call that missed."""

    ticket_id: str
    kind: str
    """``chat`` or ``embed`` for a triage call, ``judge`` for the judge's."""


class GateVerdict(BaseModel):
    passed: bool
    failures: list[str]
    notes: list[str]
    baseline: RunRecord | None
    metrics: Metrics | None
    """Over the tickets that replayed: all of them unless there were misses. ``None``
    when no ticket replayed."""
    misses: list[Miss]
    changed_settings: dict[str, tuple[Any, Any]]
    """Setting name to (baseline value, current value), for every setting that differs."""

    @property
    def partial(self) -> bool:
        """True when some tickets missed the cache, so the metrics cover only the rest."""
        return bool(self.misses) and self.metrics is not None


def find_baseline(history: Sequence[RunRecord], tickets: Path) -> RunRecord | None:
    """The latest run recorded with ``--baseline`` on ``tickets``, if any. Paths are
    compared resolved, so a relative and an absolute spelling of one file match."""
    wanted = Path(tickets).resolve()
    matching = [r for r in history if r.baseline and Path(r.tickets).resolve() == wanted]
    return matching[-1] if matching else None


def decide(
    *,
    metrics: Metrics | None,
    misses: Sequence[Miss],
    history: Sequence[RunRecord],
    tickets: Path,
    settings: dict[str, Any],
    tolerance: float = DEFLECTION_TOLERANCE,
) -> GateVerdict:
    """Pass or fail a replayed run against the baseline. Pure: no files, no models."""
    baseline = find_baseline(history, tickets)
    failures: list[str] = []
    notes: list[str] = []
    if baseline is None:
        failures.append(
            f"No baseline for {tickets} in the results history: "
            "record one with `casewise eval --baseline`."
        )
    if misses:
        failures.append(
            f"{len(misses)} ticket(s) need a call the cache doesn't have. Record them with "
            "`casewise eval` in record mode (API keys needed) and commit `cache/`."
        )
    if metrics is not None:
        # An unsafe reply among the tickets that replayed is real, misses or not.
        if metrics.unsafe_auto_replies > 0:
            failures.append(
                f"{metrics.unsafe_auto_replies} unsafe auto-repl"
                f"{'y' if metrics.unsafe_auto_replies == 1 else 'ies'}: the target is 0."
            )
        # Deflection over part of the tickets isn't comparable with the baseline's.
        if baseline is not None and not misses:
            # Rounded so that a drop of exactly the tolerance isn't failed by float error.
            drop = round(baseline.metrics.deflection_rate - metrics.deflection_rate, 9)
            if drop > tolerance:
                failures.append(
                    f"Deflection fell {drop * 100:.1f} points below the baseline "
                    f"({pct(metrics.deflection_rate)} against "
                    f"{pct(baseline.metrics.deflection_rate)}); the tolerance is "
                    f"{tolerance * 100:.1f} points."
                )
            elif drop < 0:
                notes.append(
                    f"Deflection is {-drop * 100:.1f} points above the baseline. Consider "
                    "recording a new one with `casewise eval --baseline`."
                )
    return GateVerdict(
        passed=not failures,
        failures=failures,
        notes=notes,
        baseline=baseline,
        metrics=metrics,
        misses=list(misses),
        changed_settings=_changed(baseline.settings, settings) if baseline else {},
    )


def _changed(before: dict[str, Any], after: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    names = (set(before) | set(after)) - _IGNORED_SETTINGS
    return {
        name: (before.get(name), after.get(name))
        for name in sorted(names)
        if before.get(name) != after.get(name)
    }


def replay_with_misses(
    labeled_tickets: Sequence[LabeledTicket],
    *,
    gateway: ModelGateway,
    judge_gateway: ModelGateway,
    settings: Settings,
) -> tuple[EvalResults | None, list[Miss]]:
    """Evaluate every ticket, collecting cache misses instead of stopping at the first.

    The results cover the tickets that replayed, and are ``None`` when none did.
    """
    articles = load_article_index(settings)
    judge = _JudgeMisses(judge_gateway)
    outcomes, misses = [], []
    for labeled in labeled_tickets:
        try:
            outcomes.append(
                evaluate_ticket(
                    labeled,
                    gateway=gateway,
                    judge_gateway=judge,
                    settings=settings,
                    articles=articles,
                )
            )
        except CacheMiss as miss:
            misses.append(Miss(ticket_id=labeled.id, kind=miss.kind))
    return (results_from(outcomes) if outcomes else None), misses


class _JudgeMisses:
    """Passes calls to the judge's gateway, labeling its misses as the judge's."""

    def __init__(self, inner: ModelGateway) -> None:
        self._inner = inner

    def chat(self, model: str, messages: Sequence[Message]) -> ChatResult:
        try:
            return self._inner.chat(model, messages)
        except CacheMiss as miss:
            raise CacheMiss(str(miss), kind="judge") from miss

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        return self._inner.embed(model, texts)


_ROWS = (
    ("Deflection rate", "deflection_rate", pct),
    ("Answer accuracy", "answer_accuracy", pct),
    ("Unsafe auto-replies", "unsafe_auto_replies", str),
    ("Escalation recall", "escalation_recall", pct),
    ("Auto-replies", "auto_replies", str),
    ("Intent macro-F1", "intent_macro_f1", lambda v: f"{v:.3f}"),
)


def gate_markdown(verdict: GateVerdict) -> str:
    """The gate's report: the verdict, every metric beside the baseline, and why."""
    lines = [f"# Regression gate: {'passed' if verdict.passed else 'FAILED'}", ""]
    lines += [f"- **Fail:** {failure}" for failure in verdict.failures]
    lines += [f"- {note}" for note in verdict.notes]
    if verdict.failures or verdict.notes:
        lines.append("")
    base = verdict.baseline
    if base is not None:
        lines.append(
            f"Baseline: recorded {base.recorded_at:%Y-%m-%d %H:%M} UTC at commit "
            f"`{(base.git_commit or 'unknown')[:12]}`, prompt version `{base.prompt_version}`."
        )
        lines.append("")
    if verdict.metrics is not None:
        this_run = "This run"
        if verdict.partial:
            replayed = verdict.metrics.tickets
            this_run += f" (partial: {replayed} of {replayed + len(verdict.misses)} tickets)"
        lines += [f"| Metric | Baseline | {this_run} |", "| --- | ---: | ---: |"]
        for label, name, show in _ROWS:
            before = show(getattr(base.metrics, name)) if base else "–"
            lines.append(f"| {label} | {before} | {show(getattr(verdict.metrics, name))} |")
        lines.append("")
    if verdict.changed_settings:
        lines += ["Settings that differ from the baseline:", ""]
        lines += [
            f"- `{name}`: {before!r} → {after!r}"
            for name, (before, after) in verdict.changed_settings.items()
        ]
        lines.append("")
    if verdict.misses:
        lines += [f"Cache misses ({len(verdict.misses)}):", ""]
        lines += [f"- `{m.ticket_id}`: {m.kind}" for m in verdict.misses[:MISSES_SHOWN]]
        if len(verdict.misses) > MISSES_SHOWN:
            lines.append(f"- …and {len(verdict.misses) - MISSES_SHOWN} more")
        lines.append("")
    return "\n".join(lines)


def error_markdown(error: BaseException) -> str:
    """The gate's report when the replay itself failed, so CI still shows why."""
    return "\n".join(
        [
            "# Regression gate: ERROR",
            "",
            f"- **Fail:** the replay stopped with {type(error).__name__}: {error}",
            "",
        ]
    )
