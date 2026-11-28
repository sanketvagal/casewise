"""Judge agreement: how far the judge's verdicts can be trusted (ADR 8).

A second judge from another model family re-grades a sample of the auto-replies the
primary judge graded, under the same rubric and with the same labeled article. The
report gives raw agreement, Cohen's kappa, the 2x2 table and every disagreement.
"""

from __future__ import annotations

import json
import random
from collections.abc import Mapping, Sequence
from pathlib import Path

from pydantic import BaseModel

from casewise.config import Settings
from casewise.evaluate import EvalResults, JudgeOutcome, TicketOutcome, judge_reply
from casewise.gateway import ModelGateway
from casewise.kb import load_articles

VERDICTS = ("correct", "incorrect")

DEFAULT_RUNS = (Path("eval/tuning/weeks-1-2.json"), Path("eval/results/latest.json"))
"""The tuning run on weeks 1-2 and the baseline on weeks 3-4. Re-judging changes no
triage decision, so pooling the two leaks nothing into tuning."""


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


class AgreementResult(BaseModel):
    primary_judge_model: str
    second_judge_model: str
    runs: list[str]
    population: int
    """Auto-replies the primary judge gave a verdict, across all runs."""
    sample_size: int
    """Replies both judges gave a verdict, which agreement and kappa are computed over."""
    seed: int
    agreement: float
    kappa: float | None
    """``None`` when undefined (see :func:`cohens_kappa`)."""
    table: dict[str, dict[str, int]]
    """``table[primary][second]``: counts of each verdict pair."""
    disagreements: list[RejudgedReply]
    second_unjudged: list[str]
    """Sampled replies the second judge gave no valid verdict for. Left out of kappa."""
    items: list[RejudgedReply]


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
    ``sample`` draws that many of them, seeded by ``seed``; ``None`` re-judges them all.
    Replies are re-judged in ticket id order.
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
        picked = set(random.Random(seed).sample(range(len(population)), sample))
        chosen = [pair for i, pair in enumerate(population) if i in picked]

    articles = {article.id: article for article in load_articles(settings.kb_dir)}
    items = [_rejudge(name, o, articles, gateway, settings) for name, o in chosen]
    graded = [item for item in items if item.second != "unjudged"]
    primary = [item.primary for item in graded]
    second = [item.second for item in graded]
    table = {p: {s: 0 for s in VERDICTS} for p in VERDICTS}
    for p, s in zip(primary, second, strict=True):
        table[p][s] += 1
    agree = sum(p == s for p, s in zip(primary, second, strict=True))
    return AgreementResult(
        primary_judge_model=settings.judge_model,
        second_judge_model=settings.second_judge_model,
        runs=list(runs),
        population=len(population),
        sample_size=len(graded),
        seed=seed,
        agreement=agree / len(graded) if graded else 0.0,
        kappa=cohens_kappa(primary, second),
        table=table,
        disagreements=[item for item in graded if item.primary != item.second],
        second_unjudged=[item.id for item in items if item.second == "unjudged"],
        items=items,
    )


def _rejudge(name: str, outcome: TicketOutcome, articles, gateway, settings) -> RejudgedReply:
    verdict, reason = judge_reply(
        outcome.labeled.ticket, outcome.reply or "", articles[outcome.labeled.answering_article],
        gateway=gateway, model=settings.second_judge_model, settings=settings,
    )  # fmt: skip
    return RejudgedReply(
        id=outcome.labeled.id,
        run=name,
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
        f"- Raw agreement: {result.agreement:.1%}",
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
    return "\n".join([*lines, ""])
