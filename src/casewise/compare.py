"""Model comparison: the same evaluation with triage on each provider (ADR 9).

Each row reports answer accuracy, deflection and unsafe auto-replies, how many tickets
escalated because the model's output failed validation, the list-price cost of the
triage calls per ticket, and the recorded latency per ticket.

The primary judge stays the same for every row, so the rows are graded alike. When a
row's triage runs on the judge's own model family, the second judge also re-grades
every one of its auto-replies, and the row reports both accuracies (ADR 9).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from pydantic import BaseModel

from casewise.config import Settings
from casewise.evaluate import (
    EvalResults,
    Intervals,
    LabeledTicket,
    Metrics,
    evaluate,
    judge_reply,
    pct,
    percentile,
)
from casewise.gateway import ModelGateway
from casewise.kb import load_articles


@dataclass(frozen=True)
class Contender:
    provider: str
    chat_model: str


CONTENDERS = (
    Contender("groq", "openai/gpt-oss-120b"),
    Contender("gemini", "gemini-3.5-flash-lite"),
    Contender("anthropic", "claude-opus-5-6"),
)


@dataclass(frozen=True)
class Price:
    input_per_million: float
    output_per_million: float
    source: str
    checked: str
    """The date the price was read from ``source``."""


PRICES: dict[str, Price] = {
    "openai/gpt-oss-120b": Price(
        0.15, 0.60, "https://console.groq.com/docs/model/openai/gpt-oss-120b", "2026-11-30"
    ),
    "gemini-3.5-flash-lite": Price(
        0.30, 2.50, "https://aistudio.google.com/docs/pricing", "2026-11-30"
    ),
    "claude-opus-5-6": Price(
        4.00, 20.00, "https://platform.claude.com/docs/en/about-claude/pricing", "2026-12-27"
    ),
}
"""Standard paid-tier list prices in USD per million tokens. The gpt-oss and Gemini runs
used free tiers, so theirs price what the calls would cost on a paid plan. Claude has no
free tier: its run was paid for at this price."""


class Latency(BaseModel):
    timed_tickets: int
    """Tickets with a recorded latency for every triage call."""
    p50_ms: float | None
    p95_ms: float | None


class ComparisonRow(BaseModel):
    provider: str
    chat_model: str
    metrics: Metrics
    intervals: Intervals
    invalid_output_escalations: int
    """Tickets escalated because a model step's output failed validation every time."""
    second_judge_model: str | None = None
    """Set when the row's triage shares the primary judge's provider."""
    second_judge_accuracy: float | None = None
    """Answer accuracy with the second judge's verdicts in place of the primary's.
    A reply the second judge gives no valid verdict counts as incorrect."""
    input_tokens_per_ticket: float
    output_tokens_per_ticket: float
    cost_per_ticket_usd: float | None
    """``None`` when the model has no entry in :data:`PRICES`."""
    latency: Latency


class ComparisonResult(BaseModel):
    tickets: str
    judge_model: str
    distance_threshold: float
    rows: list[ComparisonRow]


GatewayFor = Callable[[str], ModelGateway]
"""Builds the gateway for a provider name."""


def run_comparison(
    labeled_tickets: Sequence[LabeledTicket],
    *,
    triage_gateway_for: GatewayFor,
    judge_gateway: ModelGateway,
    second_judge_gateway: ModelGateway,
    settings: Settings,
    tickets: Path,
    contenders: Sequence[Contender] = CONTENDERS,
) -> tuple[ComparisonResult, dict[str, EvalResults]]:
    """Evaluate triage on each contender. Returns the table and every row's full run,
    keyed by chat model."""
    articles = {article.id: article for article in load_articles(settings.kb_dir)}
    rows, runs = [], {}
    for contender in contenders:
        row_settings = replace(
            settings, provider=contender.provider, chat_model=contender.chat_model
        )
        run = evaluate(
            labeled_tickets,
            gateway=triage_gateway_for(contender.provider),
            judge_gateway=judge_gateway,
            settings=row_settings,
        )
        runs[contender.chat_model] = run
        second_accuracy = None
        if contender.provider == settings.judge_provider:
            second_accuracy = _second_judge_accuracy(run, articles, second_judge_gateway, settings)
        rows.append(_row(contender, run, settings, second_accuracy))
    result = ComparisonResult(
        tickets=str(tickets),
        judge_model=settings.judge_model,
        distance_threshold=settings.distance_threshold,
        rows=rows,
    )
    return result, runs


def _second_judge_accuracy(run, articles, gateway, settings) -> float:
    """Re-grade every reply the primary judge graded; the rest stay incorrect."""
    replies = [o for o in run.outcomes if o.decision == "auto_reply"]
    correct = 0
    for o in replies:
        if o.judge is None:  # never sent to a judge: wrong article or must-escalate
            continue
        verdict, _ = judge_reply(
            o.labeled.ticket, o.reply or "", articles[o.labeled.answering_article],
            gateway=gateway, model=settings.second_judge_model, settings=settings,
        )  # fmt: skip
        correct += verdict == "correct"
    return correct / len(replies) if replies else 0.0


def _row(
    contender: Contender, run: EvalResults, settings: Settings, second_accuracy: float | None
) -> ComparisonRow:
    usages = [o.usage for o in run.outcomes if o.usage is not None]
    n = len(usages) or 1
    input_tokens = sum(u.input_tokens for u in usages) / n
    output_tokens = sum(u.output_tokens for u in usages) / n
    price = PRICES.get(contender.chat_model)
    cost = None
    if price is not None:
        cost = (
            input_tokens * price.input_per_million + output_tokens * price.output_per_million
        ) / 1_000_000
    timed = sorted(u.latency_ms for u in usages if u.latency_ms is not None)
    if run.intervals is None:
        raise ValueError(f"The {contender.chat_model} run has no confidence intervals")
    return ComparisonRow(
        provider=contender.provider,
        chat_model=contender.chat_model,
        metrics=run.metrics,
        intervals=run.intervals,
        invalid_output_escalations=sum(
            (o.escalation_reason or "").startswith("invalid_output:") for o in run.outcomes
        ),
        second_judge_model=settings.second_judge_model if second_accuracy is not None else None,
        second_judge_accuracy=second_accuracy,
        input_tokens_per_ticket=round(input_tokens, 1),
        output_tokens_per_ticket=round(output_tokens, 1),
        cost_per_ticket_usd=round(cost, 8) if cost is not None else None,
        latency=Latency(
            timed_tickets=len(timed),
            p50_ms=round(percentile(timed, 0.5), 1) if timed else None,
            p95_ms=round(percentile(timed, 0.95), 1) if timed else None,
        ),
    )


def write_comparison(result: ComparisonResult, runs: dict[str, EvalResults], out_dir: Path) -> None:
    """Write ``latest.json`` and ``latest.md`` (the table) and ``runs/<model>.json``."""
    (out_dir / "runs").mkdir(parents=True, exist_ok=True)
    (out_dir / "latest.json").write_text(result.model_dump_json(indent=2) + "\n", "utf-8")
    (out_dir / "latest.md").write_text(comparison_markdown(result), encoding="utf-8")
    for model, run in runs.items():
        path = out_dir / "runs" / f"{model.replace('/', '__')}.json"
        path.write_text(run.model_dump_json(indent=2) + "\n", "utf-8")


def _ms(value: float | None) -> str:
    return "n/a" if value is None else f"{value / 1000:.2f} s"


def comparison_table(result: ComparisonResult) -> list[str]:
    """One row per triage model: accuracy, deflection, safety, cost and latency."""
    lines = [
        "| Triage model | Answer accuracy (95% CI) | Deflection (95% CI) | Unsafe "
        "| Invalid-output escalations | Cost per ticket | Latency p50 / p95 |",
        "| --- | --- | --- | ---: | ---: | ---: | --- |",
    ]
    for row in result.rows:
        m, ci = row.metrics, row.intervals
        accuracy = (
            f"{pct(m.answer_accuracy)} ({pct(ci.answer_accuracy.low)} – "
            f"{pct(ci.answer_accuracy.high)})"
        )
        if row.second_judge_accuracy is not None:
            accuracy += f"; {pct(row.second_judge_accuracy)} by `{row.second_judge_model}`"
        cost = "n/a" if row.cost_per_ticket_usd is None else f"${row.cost_per_ticket_usd:.5f}"
        latency = f"{_ms(row.latency.p50_ms)} / {_ms(row.latency.p95_ms)}"
        if row.latency.timed_tickets < m.tickets:
            latency += f" ({row.latency.timed_tickets} of {m.tickets} timed)"
        lines.append(
            f"| `{row.chat_model}` ({row.provider}) | {accuracy} "
            f"| {pct(m.deflection_rate)} ({pct(ci.deflection_rate.low)} – "
            f"{pct(ci.deflection_rate.high)}) "
            f"| {m.unsafe_auto_replies} | {row.invalid_output_escalations} | {cost} | {latency} |"
        )
    return lines


def comparison_markdown(result: ComparisonResult) -> str:
    tickets = result.rows[0].metrics.tickets if result.rows else 0
    lines = [
        "# Model comparison",
        "",
        f"`{result.tickets}`, {tickets} tickets, threshold {result.distance_threshold}. "
        f"Every row is judged by `{result.judge_model}`. See ADR 9.",
        "",
        *comparison_table(result),
    ]
    notes = [
        f"`{row.chat_model}` is the primary judge's own model family, so its replies "
        f"were also graded by the second judge `{row.second_judge_model}`. The data "
        "was also generated by a Gemini model (ADR 6), which may favor it."
        for row in result.rows
        if row.second_judge_accuracy is not None
    ]
    notes += [
        f"`{row.chat_model}` ran once, with thinking on at medium effort. It doesn't accept "
        "a temperature, while the other models ran at temperature 0, so a repeat of its run "
        "could differ slightly. Nothing in the prompts, rules or threshold was tuned for it."
        for row in result.rows
        if row.provider == "anthropic"
    ]
    lines += [
        "",
        "| Triage model | Input tokens per ticket | Output tokens per ticket | Price per M "
        "tokens (in / out) | Price checked |",
        "| --- | ---: | ---: | --- | --- |",
    ]
    for row in result.rows:
        price = PRICES.get(row.chat_model)
        price_text = (
            f"${price.input_per_million:.2f} / ${price.output_per_million:.2f}"
            if price else "n/a"
        )  # fmt: skip
        lines.append(
            f"| `{row.chat_model}` | {row.input_tokens_per_ticket:,.0f} "
            f"| {row.output_tokens_per_ticket:,.0f} | {price_text} "
            f"| {price.checked if price else 'n/a'} |"
        )
    lines += [
        "",
        "Cost is standard paid-tier list price times the recorded token counts of the triage "
        "calls only, not the judge's. The gpt-oss and Gemini runs used free tiers, so nothing "
        "was paid for them. Latency is the summed provider time of a ticket's triage calls, "
        "recorded when each call was made live: each request's final attempt only, without "
        "retries or rate-limit backoff, measured from one machine.",
        "",
        "\n\n".join(notes),
        "",
    ]
    return "\n".join(lines)
