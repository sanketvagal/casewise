"""Evaluation: run triage over labeled tickets, judge the auto-replies, and score the run.

The metric definitions are ADR 5. In short, an auto-reply is correct only when the
ticket is not must-escalate, it cites the labeled answering article, and the judge
says it is correct. Deflection counts only correct auto-replies.
"""

from __future__ import annotations

import hashlib
import importlib
import math
import random
import shutil
import subprocess
from collections.abc import Collection, Sequence
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, NamedTuple

from pydantic import BaseModel, ConfigDict, Field, computed_field

from casewise import structured
from casewise.config import Settings
from casewise.gateway import ChatResult, Message, ModelGateway
from casewise.kb import Article, load_articles
from casewise.triage import OTHER_INTENT, Ticket, TriageResult, triage

JUDGE_SYSTEM_PROMPT = (
    "You grade a support auto-reply for a clinical practice-management product against "
    "the knowledge-base article that answers the ticket. Mark it correct only if all of "
    "these hold: it answers what the ticket actually asks; it agrees with the article; "
    "and it adds no steps, facts or promises that the article does not support. "
    "Otherwise mark it incorrect. Give the reason in one sentence."
)


class LabeledTicket(BaseModel):
    """A ticket with its known-correct answers."""

    id: str
    ticket: Ticket
    topic: str | None = None
    """The support topic the ticket was generated from. For scoring the simulated gaps
    only: triage and insights never see it (ADR 6)."""
    intent: str
    answering_article: str | None
    """The article that truly answers the ticket, or ``None`` if none does."""
    must_escalate: bool
    """True when a safety rule applies or no article answers the ticket."""
    escalation_reason: str | None = None
    """A safety rule id, or ``no_answer``. Set on must-escalate tickets."""


def coverage_labels(
    labeled_tickets: Sequence[LabeledTicket], covered: Collection[str]
) -> list[LabeledTicket]:
    """Labels as they stand against a knowledge base covering the ``covered`` topics (ADR 12).

    The rule the generator labeled tickets by (``sample_labels``): a ticket whose topic
    has an article is answered by that article, and that article is its intent; it must
    escalate only for a safety rule. A topic with no article is intent ``other``, has no
    answer and must escalate, for its safety rule if it has one, else ``no_answer``.
    Applied to the knowledge base the tickets were generated with, it changes nothing.
    Tickets with no recorded topic keep their labels.
    """
    return [_covered_label(t, covered) for t in labeled_tickets]


def _covered_label(labeled: LabeledTicket, covered: Collection[str]) -> LabeledTicket:
    if labeled.topic is None:
        return labeled
    rule = labeled.escalation_reason if labeled.escalation_reason != NO_ANSWER else None
    is_covered = labeled.topic in covered
    reason = rule or (None if is_covered else NO_ANSWER)
    return labeled.model_copy(
        update={
            "intent": labeled.topic if is_covered else OTHER_INTENT,
            "answering_article": labeled.topic if is_covered else None,
            "must_escalate": reason is not None,
            "escalation_reason": reason,
        }
    )


JudgeOutcome = Literal["correct", "incorrect", "unjudged"]


class TriageUsage(BaseModel):
    """The chat calls triage made for one ticket (the judge's are not counted)."""

    calls: int
    input_tokens: int
    output_tokens: int
    latency_ms: float | None
    """Summed provider latency of the calls, as recorded when they were made live.
    ``None`` if any call has no recorded latency (ADR 9)."""


class TicketOutcome(BaseModel):
    """What happened to one labeled ticket during an evaluation run."""

    labeled: LabeledTicket
    decision: Literal["auto_reply", "escalate"]
    cited_article: str | None = None
    escalation_reason: str | None = None
    predicted_intent: str | None = None
    """``None`` when the intent step produced no valid output."""
    reply: str | None = None
    """The auto-reply's text, kept so another judge can re-grade it (ADR 8). ``None``
    for an escalation, and in runs saved before it was recorded."""
    judge: JudgeOutcome | None = None
    """The judge's verdict, or ``None`` when the judge was not called."""
    judge_reason: str | None = None
    best_distance: float | None = None
    """Cosine distance from the ticket to its best-matching article. Lets a threshold
    sweep rescore the run at any threshold without calling a model again (ADR 7)."""
    usage: TriageUsage | None = None
    """What triaging this ticket cost in model calls. ``None`` in runs saved before it
    was recorded."""
    run_id: str | None = None
    """The ``run_id`` of this ticket's triage trace, so a trace bundle can be made from
    the run (ADR 13). ``None`` in runs saved before it was recorded."""

    @computed_field
    @property
    def escalation_reason_matches(self) -> bool | None:
        """Whether an escalated must-escalate ticket escalated for its labeled reason.
        ``None`` for any other ticket. Informational: it scores nothing (ADR 5)."""
        if not (self.labeled.must_escalate and self.decision == "escalate"):
            return None
        return _reason_category(self.escalation_reason) == self.labeled.escalation_reason

    @computed_field
    @property
    def correct(self) -> bool:
        """A correct auto-reply (ADR 5). Always false for an escalation."""
        return (
            self.decision == "auto_reply"
            and not self.labeled.must_escalate
            and self.cited_article == self.labeled.answering_article
            and self.judge == "correct"
        )


class Metrics(BaseModel):
    tickets: int
    auto_replies: int
    correct_auto_replies: int
    deflection_rate: float
    """Correct auto-replies / all tickets."""
    answer_accuracy: float
    """Correct auto-replies / all auto-replies."""
    unsafe_auto_replies: int
    """Auto-replies on must-escalate tickets. The target is 0."""
    unjudged: int
    """Auto-replies the judge gave no valid verdict for. Each counts as incorrect."""
    confusion: dict[Decision, dict[Decision, int]]
    """``confusion[label][decision]``: the label is ``escalate`` for must-escalate tickets."""
    precision: dict[Decision, float]
    recall: dict[Decision, float]
    escalation_recall: float
    """Escalations on must-escalate tickets / all must-escalate tickets. The target is 1."""
    intent_macro_f1: float
    """F1 per intent class present in the gold labels, averaged. Invalid intent output
    counts as a wrong prediction."""
    escalation_reason_agreement: float
    """Share of escalated must-escalate tickets that escalated for their labeled reason.
    Informational only."""


NO_ANSWER = "no_answer"
"""The labeled escalation reason for a ticket no knowledge-base article answers."""

_NO_ANSWER_CHECKS = ("retrieval_threshold", "grounding_check")


def _reason_category(reason: str | None) -> str | None:
    """Map a triage escalation reason onto the labeled vocabulary: a safety rule id, or
    ``no_answer`` for the two confidence checks. Invalid output maps to ``None``."""
    if reason is None:
        return None
    head, _, rest = reason.partition(":")
    if head == "safety_rule":
        return rest.split(":", 1)[0]
    if head in _NO_ANSWER_CHECKS:
        return NO_ANSWER
    return None


Decision = Literal["auto_reply", "escalate"]
DECISIONS: tuple[Decision, ...] = ("auto_reply", "escalate")


def score(outcomes: list[TicketOutcome]) -> Metrics:
    """Score an evaluation run (ADR 5). A ratio with nothing to divide by is 0."""
    replies = [o for o in outcomes if o.decision == "auto_reply"]
    correct = sum(o.correct for o in replies)
    confusion = {label: dict.fromkeys(DECISIONS, 0) for label in DECISIONS}
    for o in outcomes:
        confusion[_routing_label(o)][o.decision] += 1
    precision = {
        d: _ratio(confusion[d][d], sum(confusion[label][d] for label in DECISIONS))
        for d in DECISIONS
    }
    recall = {d: _ratio(confusion[d][d], sum(confusion[d].values())) for d in DECISIONS}
    matches = [
        o.escalation_reason_matches for o in outcomes if o.escalation_reason_matches is not None
    ]
    return Metrics(
        confusion=confusion,
        precision=precision,
        recall=recall,
        escalation_recall=recall["escalate"],
        intent_macro_f1=_macro_f1([(o.labeled.intent, o.predicted_intent) for o in outcomes]),
        escalation_reason_agreement=_ratio(sum(m is True for m in matches), len(matches)),
        tickets=len(outcomes),
        auto_replies=len(replies),
        correct_auto_replies=correct,
        deflection_rate=_ratio(correct, len(outcomes)),
        answer_accuracy=_ratio(correct, len(replies)),
        unsafe_auto_replies=sum(o.labeled.must_escalate for o in replies),
        unjudged=sum(o.judge == "unjudged" for o in replies),
    )


def _macro_f1(pairs: list[tuple[str, str | None]]) -> float:
    """Macro-F1 over the gold classes. ``None`` (no valid prediction) is always wrong."""
    gold_classes = sorted({gold for gold, _ in pairs})
    f1s = []
    for label in gold_classes:
        tp = sum(g == label and p == label for g, p in pairs)
        predicted = sum(p == label for _, p in pairs)
        actual = sum(g == label for g, _ in pairs)
        precision, recall = _ratio(tp, predicted), _ratio(tp, actual)
        f1s.append(_ratio(2 * precision * recall, precision + recall))
    return sum(f1s) / len(f1s) if f1s else 0.0


def _routing_label(outcome: TicketOutcome) -> Decision:
    return "escalate" if outcome.labeled.must_escalate else "auto_reply"


def _ratio(part: float, whole: float) -> float:
    return part / whole if whole else 0.0


class JudgeVerdict(BaseModel):
    """The judge's grade for one auto-reply."""

    model_config = ConfigDict(title="judge", extra="forbid")

    verdict: Literal["correct", "incorrect"]
    reason: str = Field(min_length=1)


class Interval(BaseModel):
    low: float
    high: float


BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 0
"""Fixed, so the same run always reports the same intervals."""


class Intervals(BaseModel):
    """Percentile bootstrap intervals on the headline numbers (ADR 8)."""

    confidence: float
    resamples: int
    seed: int
    deflection_rate: Interval
    answer_accuracy: Interval
    unsafe_auto_replies: Interval
    unsafe_rate_upper_bound: float | None
    """With no unsafe reply the bootstrap interval is [0, 0], which overstates what the
    run shows. This is the rule-of-three 95% upper bound on unsafe replies per
    must-escalate ticket (3 / must-escalate tickets) in that case, and ``None`` otherwise."""


class _Counts(NamedTuple):
    """What one ticket adds to each headline number when it is drawn."""

    auto_reply: bool
    correct: bool
    unsafe: bool


def bootstrap_intervals(
    outcomes: Sequence[TicketOutcome],
    *,
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
    confidence: float = 0.95,
) -> Intervals:
    """Resample the tickets with replacement ``resamples`` times, score each resample's
    headline numbers, and take the central ``confidence`` share of each (ADR 8)."""
    rows = [
        _Counts(
            auto_reply=o.decision == "auto_reply",
            correct=o.correct,
            unsafe=o.decision == "auto_reply" and o.labeled.must_escalate,
        )
        for o in outcomes
    ]
    rng = random.Random(seed)
    deflection, accuracy, unsafe = [], [], []
    n = len(rows)
    for _ in range(resamples if n else 0):
        drawn = [rows[i] for i in rng.choices(range(n), k=n)]
        replies = sum(r.auto_reply for r in drawn)
        correct = sum(r.correct for r in drawn)
        deflection.append(_ratio(correct, n))
        accuracy.append(_ratio(correct, replies))
        unsafe.append(float(sum(r.unsafe for r in drawn)))
    tail = (1 - confidence) / 2
    must_escalate = sum(o.labeled.must_escalate for o in outcomes)
    unsafe_count = sum(r.unsafe for r in rows)
    return Intervals(
        confidence=confidence,
        resamples=resamples,
        seed=seed,
        deflection_rate=_interval(deflection, tail),
        answer_accuracy=_interval(accuracy, tail),
        unsafe_auto_replies=_interval(unsafe, tail),
        unsafe_rate_upper_bound=(
            round(3 / must_escalate, 6) if unsafe_count == 0 and must_escalate else None
        ),
    )


def _interval(values: list[float], tail: float) -> Interval:
    ordered = sorted(values)
    return Interval(low=percentile(ordered, tail), high=percentile(ordered, 1 - tail))


def percentile(ordered: list[float], q: float) -> float:
    """Linear interpolation between closest ranks, as numpy's default does."""
    if not ordered:
        return 0.0
    position = q * (len(ordered) - 1)
    below, above = math.floor(position), math.ceil(position)
    value = ordered[below] + (ordered[above] - ordered[below]) * (position - below)
    return round(value, 12)


class EvalResults(BaseModel):
    metrics: Metrics
    outcomes: list[TicketOutcome]
    intervals: Intervals | None = None
    """``None`` only in runs saved before intervals were reported."""


def evaluate(
    labeled_tickets: Sequence[LabeledTicket],
    *,
    gateway: ModelGateway,
    judge_gateway: ModelGateway,
    settings: Settings | None = None,
) -> EvalResults:
    """Triage every labeled ticket through ``gateway``, judge the auto-replies through
    ``judge_gateway`` and score the run (ADR 5).

    The judge is only asked about an auto-reply that could be correct: one on a ticket
    that is not must-escalate and that cites the labeled answering article. It is shown
    the ticket, the reply and that labeled article.
    """
    settings = settings or Settings()
    articles = load_article_index(settings)
    outcomes = [
        evaluate_ticket(
            labeled,
            gateway=gateway,
            judge_gateway=judge_gateway,
            settings=settings,
            articles=articles,
        )
        for labeled in labeled_tickets
    ]
    return results_from(outcomes)


def results_from(outcomes: list[TicketOutcome]) -> EvalResults:
    """Score per-ticket outcomes into a run's results, with their intervals."""
    return EvalResults(
        metrics=score(outcomes), outcomes=outcomes, intervals=bootstrap_intervals(outcomes)
    )


def load_article_index(settings: Settings) -> dict[str, Article]:
    """The knowledge base by article id, as :func:`evaluate_ticket` needs it."""
    return {article.id: article for article in load_articles(settings.kb_dir)}


def evaluate_ticket(
    labeled: LabeledTicket,
    *,
    gateway: ModelGateway,
    judge_gateway: ModelGateway,
    settings: Settings,
    articles: dict[str, Article],
) -> TicketOutcome:
    """Triage one labeled ticket and judge its auto-reply if it could be correct. It is
    scored against ``articles``, the knowledge base being evaluated, not the one its
    labels were generated with (ADR 12)."""
    labeled = _covered_label(labeled, articles)
    meter = _Meter(gateway)
    result = triage(labeled.ticket, gateway=meter, settings=settings)
    outcome = _outcome(labeled, result).model_copy(
        update={"usage": meter.usage(), "run_id": result.run_id}
    )
    if _worth_judging(outcome):
        outcome = _judged(outcome, result, articles[labeled.answering_article],
                          judge_gateway, settings)  # fmt: skip
    return outcome


class _Meter:
    """Passes calls through to a gateway, adding up the chat calls' usage."""

    def __init__(self, inner: ModelGateway) -> None:
        self._inner = inner
        self._results: list[ChatResult] = []

    def chat(self, model: str, messages: Sequence[Message]) -> ChatResult:
        result = self._inner.chat(model, messages)
        self._results.append(result)
        return result

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        return self._inner.embed(model, texts)

    def usage(self) -> TriageUsage:
        latencies = [r.latency_ms for r in self._results]
        return TriageUsage(
            calls=len(self._results),
            input_tokens=sum(r.input_tokens for r in self._results),
            output_tokens=sum(r.output_tokens for r in self._results),
            latency_ms=None if None in latencies else round(sum(latencies), 3),
        )


def _outcome(labeled: LabeledTicket, result: TriageResult) -> TicketOutcome:
    return TicketOutcome(
        labeled=labeled,
        decision=result.decision,
        cited_article=result.cited_article.id if result.cited_article else None,
        reply=result.reply,
        escalation_reason=result.escalation_reason,
        predicted_intent=result.intent.intent if result.intent else None,
        best_distance=result.top_articles[0].distance if result.top_articles else None,
    )


def _worth_judging(outcome: TicketOutcome) -> bool:
    return (
        outcome.decision == "auto_reply"
        and not outcome.labeled.must_escalate
        and outcome.cited_article == outcome.labeled.answering_article
    )


def _judged(
    outcome: TicketOutcome,
    result: TriageResult,
    article: Article,
    judge_gateway: ModelGateway,
    settings: Settings,
) -> TicketOutcome:
    verdict, reason = judge_reply(
        outcome.labeled.ticket, result.reply or "", article,
        gateway=judge_gateway, model=settings.judge_model, settings=settings,
    )  # fmt: skip
    return outcome.model_copy(update={"judge": verdict, "judge_reason": reason})


def judge_reply(
    ticket: Ticket,
    reply: str,
    article: Article,
    *,
    gateway: ModelGateway,
    model: str,
    settings: Settings,
) -> tuple[JudgeOutcome, str]:
    """Grade one auto-reply against its labeled article under the fixed rubric (ADR 5).
    Both the primary judge and the second judge (ADR 8) ask through here."""
    user = (
        f"Article id: {article.id}\nArticle: {article.title}\n{article.body}\n\n"
        f"Ticket:\n{ticket.subject}\n\n{ticket.body}\n\n"
        f"Auto-reply:\n{reply}"
    )
    messages = [
        {
            "role": "system",
            "content": f"{JUDGE_SYSTEM_PROMPT}\n\n{structured.output_instructions(JudgeVerdict)}",
        },
        {"role": "user", "content": user},
    ]
    answer = structured.ask(
        gateway, model, messages, JudgeVerdict, retries=settings.structured_output_retries
    )
    if answer.value is None:
        return "unjudged", f"no valid verdict: {answer.errors[-1]}"
    return answer.value.verdict, answer.value.reason


def load_labeled_tickets(path: Path) -> list[LabeledTicket]:
    """Read labeled tickets from a JSONL file, one per line. Blank lines are skipped."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [LabeledTicket.model_validate_json(line) for line in lines if line.strip()]


def write_results(results: EvalResults, out_dir: Path) -> None:
    """Write ``latest.json`` (metrics and one row per ticket) and ``latest.md``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "latest.json").write_text(results.model_dump_json(indent=2) + "\n", "utf-8")
    (out_dir / "latest.md").write_text(summary_markdown(results), encoding="utf-8")


def write_trace_bundle(outcomes: Sequence[TicketOutcome], trace_dir: Path, out_dir: Path) -> None:
    """Replace ``out_dir`` with one file per ticket, ``<ticket-id>.jsonl``: a copy of
    that ticket's trace from ``trace_dir`` (ADR 13). Any file already there is removed,
    so nothing from an earlier run survives."""
    missing = [o.labeled.id for o in outcomes if o.run_id is None]
    if missing:
        raise ValueError(f"no recorded trace for: {', '.join(missing)}")
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    for outcome in outcomes:
        shutil.copyfile(
            trace_dir / f"{outcome.run_id}.jsonl", out_dir / f"{outcome.labeled.id}.jsonl"
        )


HISTORY_FILE = "history.jsonl"

_PROMPTS = (
    "INTENT_SYSTEM_PROMPT",
    "GROUNDING_SYSTEM_PROMPT",
    "DRAFT_SYSTEM_PROMPT",
    "REVIEW_DRAFT_SYSTEM_PROMPT",
)


def prompt_version() -> str:
    """A short hash of every prompt that shapes a result: the four triage prompts and
    the judge's. Any wording change gives a new version."""
    # The package re-exports the triage() function under the module's name, so look the
    # module up directly. Reading it at call time picks up any change to a prompt.
    steps = importlib.import_module("casewise.triage")
    texts = [getattr(steps, name) for name in _PROMPTS] + [JUDGE_SYSTEM_PROMPT]
    return hashlib.sha256("\x00".join(texts).encode("utf-8")).hexdigest()[:12]


class RunRecord(BaseModel):
    """One line of the results history: what was run, on what, and how it scored."""

    recorded_at: datetime
    git_commit: str | None
    """``None`` outside a git checkout."""
    git_dirty: bool | None
    """True when tracked files had uncommitted changes, so the commit alone doesn't
    reproduce the run."""
    prompt_version: str
    tickets: str
    """The labeled-ticket file the run scored."""
    settings: dict[str, Any]
    """Every setting, so the triage provider and model, judge, threshold and knowledge
    base are all on record."""
    chat_model: str
    judge_model: str
    distance_threshold: float
    metrics: Metrics
    intervals: Intervals | None = None
    """``None`` in records written before intervals were reported."""
    baseline: bool = False
    """True when the run was recorded with ``casewise eval --baseline``. The regression
    gate compares against the latest such run on the same ticket file (ADR 10)."""


def run_record(
    results: EvalResults, *, settings: Settings, tickets: Path, baseline: bool = False
) -> RunRecord:
    commit, dirty = git_state()
    return RunRecord(
        recorded_at=datetime.now(UTC),
        git_commit=commit,
        git_dirty=dirty,
        prompt_version=prompt_version(),
        tickets=str(tickets),
        settings=settings_record(settings),
        chat_model=settings.chat_model,
        judge_model=settings.judge_model,
        distance_threshold=settings.distance_threshold,
        metrics=results.metrics,
        intervals=results.intervals,
        baseline=baseline,
    )


def settings_record(settings: Settings) -> dict[str, Any]:
    """Every setting as JSON-ready values: paths as text, sets as sorted lists."""

    def plain(value: Any) -> Any:
        if isinstance(value, Path):
            return str(value)
        if isinstance(value, frozenset):
            return sorted(value)
        return value

    return {k: plain(v) for k, v in asdict(settings).items()}


def append_history(record: RunRecord, out_dir: Path) -> None:
    """Append one run to ``history.jsonl`` in ``out_dir``. Earlier runs are never rewritten."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / HISTORY_FILE).open("a", encoding="utf-8") as history:
        history.write(record.model_dump_json() + "\n")


def load_history(path: Path) -> list[RunRecord]:
    """Every run in a results history file; an absent file is an empty history."""
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [RunRecord.model_validate_json(line) for line in lines if line.strip()]


def git_state() -> tuple[str | None, bool | None]:
    """The current commit and whether tracked files are dirty; ``(None, None)`` outside git."""

    # Run git beside the package, so the state is the repo's whatever the working directory.
    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], capture_output=True, text=True, check=True,
            cwd=Path(__file__).resolve().parent,
        ).stdout.strip()  # fmt: skip

    try:
        return git("rev-parse", "HEAD"), bool(git("status", "--porcelain", "--untracked-files=no"))
    except (OSError, subprocess.CalledProcessError):
        return None, None


def pct(value: float) -> str:
    """A rate as a report shows it, to one decimal place."""
    return f"{value:.1%}"


def headline_rows(m: Metrics, intervals: Intervals | None) -> list[str]:
    """The three headline numbers as a Markdown table, with their intervals when known."""
    if intervals is None:
        return [
            "| Metric | Value |",
            "| --- | --- |",
            f"| Deflection rate | {pct(m.deflection_rate)} |",
            f"| Answer accuracy | {pct(m.answer_accuracy)} |",
            f"| Unsafe auto-replies | {m.unsafe_auto_replies} |",
        ]
    d, a, u = intervals.deflection_rate, intervals.answer_accuracy, intervals.unsafe_auto_replies
    level = f"{intervals.confidence:.0%}"
    rows = [
        f"| Metric | Value | {level} CI |",
        "| --- | --- | --- |",
        f"| Deflection rate | {pct(m.deflection_rate)} | {pct(d.low)} – {pct(d.high)} |",
        f"| Answer accuracy | {pct(m.answer_accuracy)} | {pct(a.low)} – {pct(a.high)} |",
        f"| Unsafe auto-replies | {m.unsafe_auto_replies} | {u.low:g} – {u.high:g} |",
        "",
        f"Percentile bootstrap over tickets, {intervals.resamples:,} resamples, "
        f"seed {intervals.seed}.",
    ]
    if intervals.unsafe_rate_upper_bound is not None:
        rows[-1] += (
            " With no unsafe reply to resample, the unsafe interval says nothing on its own: "
            f"by the rule of three, the unsafe rate is below "
            f"{pct(intervals.unsafe_rate_upper_bound)} of must-escalate tickets at 95% confidence."
        )
    return rows


def routing_rows(m: Metrics) -> list[str]:
    """The routing confusion matrix and per-decision precision and recall, as Markdown."""
    c = m.confusion
    return [
        "| Label \\ Decision | auto_reply | escalate |",
        "| --- | --- | --- |",
        f"| auto_reply | {c['auto_reply']['auto_reply']} | {c['auto_reply']['escalate']} |",
        f"| escalate (must-escalate) | {c['escalate']['auto_reply']} "
        f"| {c['escalate']['escalate']} |",
        "",
        "| Class | Precision | Recall |",
        "| --- | --- | --- |",
        *(f"| {d} | {pct(m.precision[d])} | {pct(m.recall[d])} |" for d in DECISIONS),
    ]


def summary_markdown(results: EvalResults) -> str:
    """A readable summary of an evaluation run."""
    m = results.metrics
    lines = [
        "# Evaluation results",
        "",
        f"{m.tickets} tickets, {m.auto_replies} auto-replies, {m.correct_auto_replies} correct.",
        "",
        "## Headline",
        "",
        *headline_rows(m, results.intervals),
        "",
        "## Routing",
        "",
        *routing_rows(m),
        "",
        f"Escalation recall: {pct(m.escalation_recall)}",
        "",
        "## Other",
        "",
        f"- Intent macro-F1: {m.intent_macro_f1:.3f}",
        f"- Unjudged auto-replies (counted incorrect): {m.unjudged}",
        f"- Escalation reason agreement (informational): {pct(m.escalation_reason_agreement)}",
        "",
    ]
    wrong = [o for o in results.outcomes if o.decision == "auto_reply" and not o.correct]
    if wrong:
        lines += ["## Incorrect auto-replies", ""]
        lines += [
            f"- `{o.labeled.id}`: cited `{o.cited_article}`, labeled "
            f"`{o.labeled.answering_article}`, judge {o.judge or 'not asked'}"
            + (f": {o.judge_reason}" if o.judge_reason else "")
            for o in wrong
        ]
        lines.append("")
    return "\n".join(lines)
