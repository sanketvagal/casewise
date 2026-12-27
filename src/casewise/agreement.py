"""Judge agreement: how far the judge's verdicts can be trusted (ADR 8).

A second judge from another model family re-grades a sample of the auto-replies the
primary judge graded, under the same rubric and with the same labeled article. The
report gives raw agreement, Cohen's kappa, the 2x2 table and every disagreement.

A third judge, Claude, then grades the same replies, and its agreement with each of the
other two is reported beside theirs. It changes no metric.
"""

from __future__ import annotations

import json
import random
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import get_args

from pydantic import BaseModel

from casewise.config import Settings
from casewise.evaluate import EvalResults, JudgeOutcome, TicketOutcome, judge_reply, pct
from casewise.gateway import ModelGateway
from casewise.kb import Article, load_articles

VERDICTS = tuple(v for v in get_args(JudgeOutcome) if v != "unjudged")
"""The verdicts kappa is computed over: every judge outcome but ``unjudged``."""

DEFAULT_RUNS = (Path("eval/tuning/weeks-1-2.json"), Path("eval/results/latest.json"))
"""The tuning run on weeks 1-2 and the baseline on weeks 3-4. Re-judging changes no
triage decision, so pooling the two leaks nothing into tuning."""


THIRD_JUDGE_PROVIDER = "anthropic"
THIRD_JUDGE_MODEL = "claude-opus-5-6"
"""The third judge. Not a :class:`Settings` field: it changes no evaluation result, so it
stays out of the settings the regression gate compares (ADR 10)."""


def cohens_kappa(a: Sequence[str], b: Sequence[str]) -> float | None:
    """Cohen's kappa between two raters' labels for the same items, in order.

    ``None`` when it is undefined: no items, or chance agreement of 1 (both raters gave
    every item the same single label).
    """
    if len(a) != len(b):
        raise ValueError("Both raters must label the same items")
    n = len(a)
    if n == 0:
        return None
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    chance = sum((a.count(label) / n) * (b.count(label) / n) for label in set(a) | set(b))
    if chance == 1:
        return None
    return (observed - chance) / (1 - chance)


class RejudgedReply(BaseModel):
    id: str
    run: str
    """Which saved run the reply came from."""
    primary: JudgeOutcome
    primary_reason: str | None
    second: JudgeOutcome
    second_reason: str


class PairAgreement(BaseModel):
    """How far the third judge agrees with one of the other two."""

    judge_model: str
    sample_size: int
    agreement: float | None
    kappa: float | None
    table: dict[str, dict[str, int]]
    """``table[other judge][third judge]``: counts of each verdict pair."""


class ThirdVerdict(BaseModel):
    id: str
    run: str
    verdict: JudgeOutcome
    reason: str


class ThirdJudge(BaseModel):
    judge_model: str
    with_primary: PairAgreement
    with_second: PairAgreement
    unjudged: list[str]
    """Replies the third judge gave no valid verdict for. Left out of both pairs."""
    items: list[ThirdVerdict]


class AgreementResult(BaseModel):
    primary_judge_model: str
    second_judge_model: str
    runs: list[str]
    population: int
    """Auto-replies the primary judge gave a verdict, across all runs."""
    sample_size: int
    """Replies both judges gave a verdict, which agreement and kappa are computed over."""
    seed: int
    agreement: float | None
    """``None`` when no reply has a verdict from both judges."""
    kappa: float | None
    """``None`` when undefined (see :func:`cohens_kappa`)."""
    table: dict[str, dict[str, int]]
    """``table[primary][second]``: counts of each verdict pair."""
    disagreements: list[RejudgedReply]
    second_unjudged: list[str]
    """Sampled replies the second judge gave no valid verdict for. Left out of kappa."""
    items: list[RejudgedReply]
    third: ThirdJudge | None = None


def judge_agreement(
    runs: Mapping[str, EvalResults],
    *,
    gateway: ModelGateway,
    settings: Settings | None = None,
    sample: int | None = None,
    seed: int = 0,
) -> AgreementResult:
    """Re-judge auto-replies from ``runs`` with the second judge and compare verdicts.

    The population is every auto-reply the primary judge marked correct or incorrect.
    ``sample`` draws that many of them, seeded by ``seed`` and stratified by the primary
    verdict (see :func:`_stratified_sample`); ``None`` re-judges them all. Replies are
    re-judged in ticket id order.
    """
    settings = settings or Settings()
    population = sorted(
        ((name, o) for name, results in runs.items() for o in results.outcomes
         if o.judge in VERDICTS),
        key=lambda pair: (pair[1].labeled.id, pair[0]),
    )  # fmt: skip
    missing = [o.labeled.id for _, o in population if o.reply is None]
    if missing:
        raise ValueError(
            f"{len(missing)} judged replies have no reply text (first: {missing[0]}). The run "
            "was saved before reply text was recorded: re-run it with "
            "CASEWISE_GATEWAY_MODE=replay to rewrite it from the cache."
        )
    chosen = population
    if sample is not None and sample < len(population):
        picked = _stratified_sample([o.judge for _, o in population], sample, seed)
        chosen = [pair for i, pair in enumerate(population) if i in picked]

    articles = {article.id: article for article in load_articles(settings.kb_dir)}
    items = [_rejudge(name, o, articles, gateway, settings) for name, o in chosen]
    graded = [item for item in items if item.second != "unjudged"]
    primary = [item.primary for item in graded]
    second = [item.second for item in graded]
    return AgreementResult(
        primary_judge_model=settings.judge_model,
        second_judge_model=settings.second_judge_model,
        runs=list(runs),
        population=len(population),
        sample_size=len(graded),
        seed=seed,
        agreement=_raw_agreement(primary, second),
        kappa=cohens_kappa(primary, second),
        table=_table(primary, second),
        disagreements=[item for item in graded if item.primary != item.second],
        second_unjudged=[item.id for item in items if item.second == "unjudged"],
        items=items,
    )


def add_third_judge(
    result: AgreementResult,
    runs: Mapping[str, EvalResults],
    *,
    gateway: ModelGateway,
    settings: Settings | None = None,
    model: str = THIRD_JUDGE_MODEL,
) -> AgreementResult:
    """``result`` with a third judge's verdict on every reply the first two both graded,
    under the same rubric, prompt and labeled article."""
    settings = settings or Settings()
    articles = {article.id: article for article in load_articles(settings.kb_dir)}
    outcomes = {(name, o.labeled.id): o for name, run in runs.items() for o in run.outcomes}
    graded = [item for item in result.items if item.second != "unjudged"]
    items = []
    for item in graded:
        o = outcomes[(item.run, item.id)]
        verdict, reason = judge_reply(
            o.labeled.ticket, o.reply or "", articles[o.labeled.answering_article],
            gateway=gateway, model=model, settings=settings,
        )  # fmt: skip
        items.append(ThirdVerdict(id=item.id, run=item.run, verdict=verdict, reason=reason))

    both = [(a, b) for a, b in zip(graded, items, strict=True) if b.verdict != "unjudged"]

    def pair(judge_model: str, others: list[str]) -> PairAgreement:
        third = [b.verdict for _, b in both]
        return PairAgreement(
            judge_model=judge_model,
            sample_size=len(both),
            agreement=_raw_agreement(others, third),
            kappa=cohens_kappa(others, third),
            table=_table(others, third),
        )

    third = ThirdJudge(
        judge_model=model,
        with_primary=pair(result.primary_judge_model, [a.primary for a, _ in both]),
        with_second=pair(result.second_judge_model, [a.second for a, _ in both]),
        unjudged=[i.id for i in items if i.verdict == "unjudged"],
        items=items,
    )
    return result.model_copy(update={"third": third})


def _raw_agreement(a: Sequence[str], b: Sequence[str]) -> float | None:
    return sum(x == y for x, y in zip(a, b, strict=True)) / len(a) if a else None


def _table(a: Sequence[str], b: Sequence[str]) -> dict[str, dict[str, int]]:
    table = {p: {s: 0 for s in VERDICTS} for p in VERDICTS}
    for x, y in zip(a, b, strict=True):
        table[x][y] += 1
    return table


def _stratified_sample(verdicts: Sequence[str], sample: int, seed: int) -> set[int]:
    """Indices of ``sample`` items, drawn per verdict in proportion to its share.

    Every verdict present gets at least one item while ``sample`` allows. "Incorrect" is
    rare, so a plain random draw of a few replies could miss it entirely, leaving kappa
    undefined or swung by one reply.
    """
    strata = {v: [i for i, x in enumerate(verdicts) if x == v] for v in VERDICTS}
    strata = {v: members for v, members in strata.items() if members}
    share = {v: sample * len(members) / len(verdicts) for v, members in strata.items()}
    quota = {v: min(len(strata[v]), max(1, int(share[v]))) for v in strata}
    while sum(quota.values()) > sample:  # only when sample < number of verdicts present
        quota[max(quota, key=quota.__getitem__)] -= 1
    by_remainder = sorted(strata, key=lambda v: share[v] - quota[v], reverse=True)
    while sum(quota.values()) < sample:
        for v in by_remainder:
            if quota[v] < len(strata[v]) and sum(quota.values()) < sample:
                quota[v] += 1
    rng = random.Random(seed)
    return {i for v, members in strata.items() for i in rng.sample(members, quota[v])}


def _rejudge(
    run: str,
    outcome: TicketOutcome,
    articles: Mapping[str, Article],
    gateway: ModelGateway,
    settings: Settings,
) -> RejudgedReply:
    verdict, reason = judge_reply(
        outcome.labeled.ticket, outcome.reply or "", articles[outcome.labeled.answering_article],
        gateway=gateway, model=settings.second_judge_model, settings=settings,
    )  # fmt: skip
    return RejudgedReply(
        id=outcome.labeled.id,
        run=run,
        primary=outcome.judge,
        primary_reason=outcome.judge_reason,
        second=verdict,
        second_reason=reason,
    )


def load_run(path: Path) -> EvalResults:
    """Read a saved run: an evaluation's ``latest.json``, or a tuning file, whose
    no-cut-off run is under ``sweep_run``."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return EvalResults.model_validate(data.get("sweep_run", data))


def write_agreement(result: AgreementResult, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "latest.json").write_text(result.model_dump_json(indent=2) + "\n", "utf-8")
    (out_dir / "latest.md").write_text(agreement_markdown(result), encoding="utf-8")


def agreement_markdown(result: AgreementResult) -> str:
    t = result.table
    kappa = "undefined" if result.kappa is None else f"{result.kappa:.3f}"
    agreement = "undefined" if result.agreement is None else pct(result.agreement)
    lines = [
        "# Judge agreement",
        "",
        f"Primary judge `{result.primary_judge_model}`, second judge "
        f"`{result.second_judge_model}`, same rubric and labeled article. See ADR 8.",
        "",
        f"Runs: {', '.join(f'`{r}`' for r in result.runs)}. {result.population} judged "
        f"auto-replies, {result.sample_size} re-judged with a verdict from both (seed "
        f"{result.seed}).",
        "",
        f"- Raw agreement: {agreement}",
        f"- Cohen's kappa: {kappa}",
        "",
        "| Primary \\ Second | correct | incorrect |",
        "| --- | ---: | ---: |",
        f"| correct | {t['correct']['correct']} | {t['correct']['incorrect']} |",
        f"| incorrect | {t['incorrect']['correct']} | {t['incorrect']['incorrect']} |",
        "",
        "Kappa corrects agreement for chance. When nearly every reply is correct, chance "
        "agreement is already high, so a few disagreements pull kappa down a long way. "
        "Read it with the raw agreement and the disagreements below.",
        "",
        f"## Disagreements ({len(result.disagreements)})",
        "",
    ]
    lines += [
        f"- `{d.id}` ({d.run}): primary **{d.primary}**: {d.primary_reason} "
        f"Second **{d.second}**: {d.second_reason}"
        for d in result.disagreements
    ] or ["None."]
    if result.second_unjudged:
        lines += [
            "",
            "## No valid verdict from the second judge",
            "",
            "Left out of agreement and kappa: "
            + ", ".join(f"`{i}`" for i in result.second_unjudged),
        ]
    if result.third is not None:
        lines += _third_judge_lines(result, result.third)
    return "\n".join([*lines, ""])


def _third_judge_lines(result: AgreementResult, third: ThirdJudge) -> list[str]:
    def row(name: str, n: int, agreement: float | None, kappa: float | None) -> str:
        raw = "undefined" if agreement is None else pct(agreement)
        return f"| {name} | {n} | {raw} | {'undefined' if kappa is None else f'{kappa:.3f}'} |"

    a, b = third.with_primary, third.with_second
    primary, second, claude = (f"`{m}`" for m in (a.judge_model, b.judge_model, third.judge_model))
    verdicts = {(v.run, v.id): v for v in third.items if v.verdict != "unjudged"}
    graded = [(i, verdicts[(i.run, i.id)]) for i in result.items if (i.run, i.id) in verdicts]
    split = [(i, v) for i, v in graded if i.primary != i.second]
    alone = [(i, v) for i, v in graded if i.primary == i.second != v.verdict]
    incorrect = [
        column.count("incorrect")
        for column in (
            [i.primary for i, _ in graded],
            [i.second for i, _ in graded],
            [v.verdict for _, v in graded],
        )
    ]
    with_primary = sum(i.primary == v.verdict for i, v in split)
    lines = [
        "",
        f"## Third judge: {claude}",
        "",
        "It graded the same replies under the same rubric and labeled article. Its verdicts "
        "change no metric.",
        "",
        "| Judges | Replies | Raw agreement | Cohen's kappa |",
        "| --- | ---: | ---: | ---: |",
        row(f"{primary} and {second}", result.sample_size, result.agreement, result.kappa),
        row(f"{primary} and {claude}", a.sample_size, a.agreement, a.kappa),
        row(f"{second} and {claude}", b.sample_size, b.agreement, b.kappa),
        "",
        f"Marked incorrect: {incorrect[0]} by {primary}, {incorrect[1]} by {second}, "
        f"{incorrect[2]} by {claude}.",
        "",
        f"Where the first two disagree ({len(split)}), it sides with {primary} on "
        f"{with_primary} and with {second} on {len(split) - with_primary}.",
        "",
        f"### Where it disagrees with both ({len(alone)})",
        "",
    ]
    lines += [
        f"- `{i.id}` ({i.run}): both others **{i.primary}**. Third **{v.verdict}**: {v.reason}"
        for i, v in alone
    ] or ["None."]
    if third.unjudged:
        lines += ["", "No valid verdict: " + ", ".join(f"`{i}`" for i in third.unjudged)]
    return lines
