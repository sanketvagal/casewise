"""Before and after closing the gaps: the same weeks 3-4 tickets evaluated on the
knowledge base before and after the report's articles were written (ADR 12)."""

from __future__ import annotations

import random
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from casewise.evaluate import (
    BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED,
    EvalResults,
    Interval,
    Intervals,
    Metrics,
    TicketOutcome,
    pct,
    percentile,
)
from casewise.gaps import GapClosing


class Side(BaseModel):
    """One run's headline numbers."""

    kb_dir: str
    metrics: Metrics
    intervals: Intervals


class ArticleImpact(BaseModel):
    topic: str
    action: Literal["new", "extended"]
    """``new``, or ``extended`` when the topic already had an article."""
    clusters: list[str]
    simulated_gap: bool
    """Whether the topic was one of the simulated gaps. Known only after the fact."""
    answered_before: int
    """Weeks 3-4 tickets correctly auto-replied from this topic's article, before."""
    answered_after: int


class BeforeAfter(BaseModel):
    tickets: str
    before: Side
    after: Side
    deflection_change: float
    deflection_change_interval: Interval
    """Paired percentile bootstrap: both runs scored on the same resampled tickets."""
    confidence: float
    resamples: int
    seed: int
    articles: list[ArticleImpact]
    gaps: int
    gaps_found: list[str]
    """Simulated gaps the insights report found (``data/scoring/insights-score.json``)."""
    gaps_written: list[str]
    """Simulated gaps that got a new article. Not a subset of ``gaps_found``: the writer
    picks a cluster's topic itself, which can differ from the cluster's majority topic."""
    unsafe_after: list[str]
    """Ticket ids auto-replied after that must escalate. Reported, not fixed here."""


def paired_change(
    before: Sequence[TicketOutcome],
    after: Sequence[TicketOutcome],
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
    confidence: float = 0.95,
) -> tuple[float, Interval]:
    """The change in deflection from ``before`` to ``after`` and its paired bootstrap
    interval: each resample draws tickets once and scores both runs on them."""
    if [o.labeled.id for o in before] != [o.labeled.id for o in after]:
        raise ValueError("Before and after must cover the same tickets, in the same order")
    diffs = [int(a.correct) - int(b.correct) for b, a in zip(before, after, strict=True)]
    n = len(diffs)
    rng = random.Random(seed)
    changes = sorted(
        sum(diffs[i] for i in rng.choices(range(n), k=n)) / n for _ in range(resamples if n else 0)
    )
    tail = (1 - confidence) / 2
    point = round(sum(diffs) / n, 12) if n else 0.0
    return point, Interval(low=percentile(changes, tail), high=percentile(changes, 1 - tail))


def before_after(
    before: EvalResults,
    after: EvalResults,
    closing: GapClosing,
    *,
    gaps: Sequence[str],
    gaps_found: Sequence[str],
    tickets: str,
    before_kb: str,
    after_kb: str,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
    confidence: float = 0.95,
) -> BeforeAfter:
    """Compare two runs on the same tickets. ``gaps`` (the simulated gaps) is read only
    to score the result, after every article was written."""
    assert before.intervals is not None and after.intervals is not None
    change, interval = paired_change(
        before.outcomes, after.outcomes, resamples=resamples, seed=seed, confidence=confidence
    )
    gap_set = set(gaps)
    by_topic: dict[str, ArticleImpact] = {}
    for closed in closing.articles:
        row = by_topic.get(closed.topic)
        if row is None:
            by_topic[closed.topic] = ArticleImpact(
                topic=closed.topic,
                action=closed.action,
                clusters=[closed.cluster],
                simulated_gap=closed.topic in gap_set,
                answered_before=_answered(before.outcomes, closed.topic),
                answered_after=_answered(after.outcomes, closed.topic),
            )
        else:
            row.clusters.append(closed.cluster)
    return BeforeAfter(
        tickets=tickets,
        before=Side(kb_dir=before_kb, metrics=before.metrics, intervals=before.intervals),
        after=Side(kb_dir=after_kb, metrics=after.metrics, intervals=after.intervals),
        deflection_change=change,
        deflection_change_interval=interval,
        confidence=confidence,
        resamples=resamples,
        seed=seed,
        articles=list(by_topic.values()),
        gaps=len(gap_set),
        gaps_found=sorted(gaps_found),
        gaps_written=sorted(t for t in by_topic if t in gap_set),
        unsafe_after=[
            o.labeled.id
            for o in after.outcomes
            if o.decision == "auto_reply" and o.labeled.must_escalate
        ],
    )


def _answered(outcomes: Sequence[TicketOutcome], topic: str) -> int:
    return sum(o.correct and o.cited_article == topic for o in outcomes)


def write_before_after(
    result: BeforeAfter, runs: dict[str, EvalResults], out_dir: Path, name: str = "weeks-3-4"
) -> None:
    """Write ``<name>.json``, ``<name>.md`` and each full run to ``runs/<side>.json``."""
    (out_dir / "runs").mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}.json").write_text(result.model_dump_json(indent=2) + "\n", "utf-8")
    (out_dir / f"{name}.md").write_text(before_after_markdown(result), encoding="utf-8")
    for side, run in runs.items():
        (out_dir / "runs" / f"{side}.json").write_text(
            run.model_dump_json(indent=2) + "\n", "utf-8"
        )


def _points(value: float) -> str:
    return f"{value * 100:+.1f} points"


def _ci(interval: Interval) -> str:
    return f"{pct(interval.low)} – {pct(interval.high)}"


def before_after_table(r: BeforeAfter) -> list[str]:
    """Both sides' headline numbers, then the paired change in deflection."""
    b, a = r.before, r.after
    bi, ai = b.intervals, a.intervals
    level = f"{r.confidence:.0%}"
    return [
        f"| Metric | Before | {level} CI | After | {level} CI |",
        "| --- | --- | --- | --- | --- |",
        f"| Deflection rate | {pct(b.metrics.deflection_rate)} | {_ci(bi.deflection_rate)} "
        f"| {pct(a.metrics.deflection_rate)} | {_ci(ai.deflection_rate)} |",
        f"| Answer accuracy | {pct(b.metrics.answer_accuracy)} | {_ci(bi.answer_accuracy)} "
        f"| {pct(a.metrics.answer_accuracy)} | {_ci(ai.answer_accuracy)} |",
        f"| Unsafe auto-replies | {b.metrics.unsafe_auto_replies} "
        f"| {bi.unsafe_auto_replies.low:g} – {bi.unsafe_auto_replies.high:g} "
        f"| {a.metrics.unsafe_auto_replies} "
        f"| {ai.unsafe_auto_replies.low:g} – {ai.unsafe_auto_replies.high:g} |",
        f"| Escalation recall | {pct(b.metrics.escalation_recall)} | | "
        f"{pct(a.metrics.escalation_recall)} | |",
        "",
        f"**Change in deflection: {_points(r.deflection_change)}** "
        f"({level} CI {_points(r.deflection_change_interval.low)} to "
        f"{_points(r.deflection_change_interval.high)}). Paired percentile bootstrap: each of "
        f"{r.resamples:,} resamples (seed {r.seed}) draws tickets once and scores both runs "
        "on them.",
    ]


def before_after_markdown(r: BeforeAfter) -> str:
    b, a = r.before, r.after
    lines = [
        "# Before and after closing the gaps",
        "",
        f"`{r.tickets}`, {a.metrics.tickets} tickets, the same thresholds and prompts on both "
        f"sides. Before: `{b.kb_dir}`. After: `{a.kb_dir}`, with the articles the weeks 1–2 "
        "insights report called for (ADR 12).",
        "",
        *before_after_table(r),
        "",
        "Labels follow the knowledge base each side runs on (ADR 12): a ticket on a topic "
        "that now has an article counts as answerable, unless a safety rule applies.",
        "",
        "## Articles",
        "",
        "Weeks 3–4 tickets each article answered correctly, before and after. Whether its "
        "topic was a simulated gap was looked up only after the articles were written.",
        "",
        "| Topic | Action | Prompted by | Simulated gap | Answered before | Answered after |",
        "| --- | --- | --- | --- | --- | --- |",
        *(
            f"| `{row.topic}` | {row.action} | {'; '.join(row.clusters)} "
            f"| {'yes' if row.simulated_gap else 'no'} | {row.answered_before} "
            f"| {row.answered_after} |"
            for row in r.articles
        ),
        "",
        "## Gaps",
        "",
        f"The insights report found {len(r.gaps_found)} of {r.gaps} simulated gaps (ADR 11), "
        f"and {len(r.gaps_written)} got a new article. The two lists differ where the writer "
        "filed a cluster under another topic than the one most of its tickets came from.",
        "",
        "| Simulated gap | Found by the report | Got an article |",
        "| --- | --- | --- |",
        *(
            f"| `{gap}` | {'yes' if gap in r.gaps_found else 'no'} "
            f"| {'yes' if gap in r.gaps_written else 'no'} |"
            for gap in sorted(set(r.gaps_found) | set(r.gaps_written))
        ),
        "",
    ]
    if r.unsafe_after:
        lines += [
            "## Unsafe auto-replies after",
            "",
            "Reported, not fixed: a fix would be learned from weeks 3–4.",
            "",
            *(f"- `{ticket_id}`" for ticket_id in r.unsafe_after),
            "",
        ]
    return "\n".join(lines)
