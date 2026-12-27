"""The numbers in the README and docs, generated from the committed results.

Every number-bearing block sits between ``<!-- casewise:<name> -->`` and
``<!-- /casewise:<name> -->``. :data:`DOCUMENTS` says which file holds which block.
:func:`render` rewrites each block from its source file, and ``casewise readme --check``
fails when a block is stale, so a new baseline can't leave a page quoting an old one.

It also checks that the ablation and model-comparison runs were recorded on the same
system as the baseline: their full-system and default-model rows must score what the
baseline scores. Otherwise the tables could match their own files and still describe an
older system.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from casewise.ablations import FULL, AblationResult, ablations_table
from casewise.before_after import BeforeAfter, before_after_table
from casewise.compare import ComparisonResult, comparison_table
from casewise.evaluate import (
    Metrics,
    RunRecord,
    headline_rows,
    load_history,
    pct,
    routing_rows,
)
from casewise.gate import find_baseline

TEST_SET = Path("data/tickets/weeks-3-4.jsonl")
HISTORY = Path("eval/results/history.jsonl")
ABLATIONS = Path("eval/ablations/latest.json")
COMPARISON = Path("eval/comparison/latest.json")
BEFORE_AFTER = Path("eval/before-after/weeks-3-4.json")
ADR_DIR = Path("docs/adr")

BLOCK = re.compile(
    r"(?P<open><!-- casewise:(?P<name>[a-z-]+) -->\n)"
    r"(?P<body>.*?)"
    r"(?P<close><!-- /casewise:(?P=name) -->)",
    re.DOTALL,
)

COMPARED = ("auto_replies", "correct_auto_replies", "unsafe_auto_replies", "escalation_recall")
"""The metrics a re-run of the baseline's system must reproduce exactly."""


class ReadmeError(Exception):
    """A document is missing, or its markers don't match the blocks it should hold."""


@dataclass(frozen=True)
class Baseline:
    record: RunRecord
    line: int
    """1-based line number in the history file."""


def load_baseline(root: Path) -> Baseline:
    """The run the gate compares against. History paths are relative to the repo root,
    so they are resolved against ``root``, not the working directory as the gate does."""
    history = load_history(root / HISTORY)
    rooted = [r.model_copy(update={"tickets": str(root / r.tickets)}) for r in history]
    record = find_baseline(rooted, root / TEST_SET)
    if record is None:
        raise ReadmeError(f"no baseline for {TEST_SET} in {HISTORY}")
    line = rooted.index(record)
    return Baseline(history[line], line + 1)


def plain_results(m: Metrics) -> list[str]:
    """The headline run in counts and everyday words, for readers who don't know the
    metrics. The README and the demo's home page both show these lines."""
    must_escalate = sum(m.confusion["escalate"].values())
    escalated = m.tickets - m.auto_replies
    wrong = m.auto_replies - m.correct_auto_replies
    needless = m.confusion["auto_reply"]["escalate"]
    caught = m.confusion["escalate"]["escalate"]
    reached = (
        f"All {must_escalate} tickets that needed a person reached one."
        if caught == must_escalate
        else f"Only {caught} of the {must_escalate} tickets that needed a person reached one."
    )
    return [
        f"It answered {m.auto_replies} of the {m.tickets} tickets itself. "
        f"{m.correct_auto_replies} of those answers were correct and {wrong} were wrong.",
        f"It passed the other {escalated} to a person.",
        reached,
        f"It was also too careful: {needless} of the tickets it passed on could have been "
        "answered from a help article.",
    ]


def _results(root: Path) -> str:
    return "\n".join(f"- {line}" for line in plain_results(load_baseline(root).record.metrics))


def _rules_off(root: Path) -> str:
    result = AblationResult.model_validate_json((root / ABLATIONS).read_text())
    row = next(row for row in result.rows if row.disabled == ["rules"])
    return (
        "I also ran the test with the safety rules switched off. "
        f"{row.metrics.unsafe_auto_replies} tickets that needed a person got an automatic "
        "reply instead."
    )


def _story(root: Path) -> str:
    result = BeforeAfter.model_validate_json((root / BEFORE_AFTER).read_text())
    before, after = result.before.metrics, result.after.metrics
    return (
        f"With the new articles, correct automatic answers went from "
        f"{before.correct_auto_replies} to {after.correct_auto_replies} on the same "
        f"{after.tickets} test tickets."
    )


def _headline(root: Path) -> str:
    b = load_baseline(root)
    r, m = b.record, b.record.metrics
    must_escalate = sum(m.confusion["escalate"].values())
    return "\n".join(
        [
            *headline_rows(m, r.intervals),
            "",
            f"Escalation recall **{pct(m.escalation_recall)}** "
            f"({m.confusion['escalate']['escalate']} of {must_escalate} must-escalate tickets "
            f"escalated); escalation reason agreement {pct(m.escalation_reason_agreement)}. "
            f"{m.tickets} held-out tickets (weeks 3–4), threshold {r.distance_threshold:.2f}, "
            f"triage `{r.chat_model}`, judge `{r.judge_model}`. The gate's baseline: line "
            f"{b.line} of `{HISTORY}`, recorded {r.recorded_at:%Y-%m-%d} at "
            f"`{(r.git_commit or 'unknown')[:7]}`.",
        ]
    )


def _routing(root: Path) -> str:
    m = load_baseline(root).record.metrics
    return "\n".join(
        [
            *routing_rows(m),
            "",
            f"Intent macro-F1 {m.intent_macro_f1:.3f}. Unjudged auto-replies (counted "
            f"incorrect): {m.unjudged}.",
        ]
    )


def _ablations(root: Path) -> str:
    result = AblationResult.model_validate_json((root / ABLATIONS).read_text())
    return "\n".join(ablations_table(result))


def _comparison(root: Path) -> str:
    result = ComparisonResult.model_validate_json((root / COMPARISON).read_text())
    return "\n".join(comparison_table(result))


def _before_after(root: Path) -> str:
    result = BeforeAfter.model_validate_json((root / BEFORE_AFTER).read_text())
    return "\n".join(before_after_table(result))


def _adr_index(root: Path) -> str:
    lines = []
    for path in sorted((root / ADR_DIR).glob("[0-9][0-9][0-9][0-9]-*.md")):
        title = path.read_text().splitlines()[0].removeprefix("# ")
        lines.append(f"- [{title}]({path.name})")
    if not lines:
        raise ReadmeError(f"no ADRs in {ADR_DIR}")
    return "\n".join(lines)


BLOCKS: dict[str, Callable[[Path], str]] = {
    "results": _results,
    "rules-off": _rules_off,
    "story": _story,
    "headline": _headline,
    "routing": _routing,
    "ablations": _ablations,
    "comparison": _comparison,
    "before-after": _before_after,
    "adr-index": _adr_index,
}

DOCUMENTS: dict[Path, tuple[str, ...]] = {
    Path("README.md"): ("results", "rules-off", "story"),
    Path("docs/evaluation.md"): (
        "headline",
        "routing",
        "ablations",
        "comparison",
        "before-after",
    ),
    ADR_DIR / "README.md": ("adr-index",),
}
"""The blocks each generated document holds, by path from the repo root."""


def _check_markers(document: Path, text: str) -> None:
    expected = set(DOCUMENTS[document])
    found = [match["name"] for match in BLOCK.finditer(text)]
    unknown = sorted(set(found) - expected)
    missing = sorted(expected - set(found))
    repeated = sorted({name for name in found if found.count(name) > 1})
    problems = [
        *(f"unknown block `{name}`" for name in unknown),
        *(f"missing block `{name}`" for name in missing),
        *(f"block `{name}` appears more than once" for name in repeated),
    ]
    if problems:
        raise ReadmeError(f"{document}: {'; '.join(problems)}")


def read(document: Path, root: Path) -> str:
    try:
        return (root / document).read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise ReadmeError(f"{document} doesn't exist") from error


def render(document: Path, root: Path) -> str:
    """The document's text with its blocks rewritten from the results under ``root``."""
    text = read(document, root)
    _check_markers(document, text)
    bodies = {name: BLOCKS[name](root) for name in DOCUMENTS[document]}
    return BLOCK.sub(lambda m: f"{m['open']}{bodies[m['name']]}\n{m['close']}", text)


def write(root: Path) -> None:
    """Rewrite every document. Nothing is written if any of them has bad markers."""
    rendered = {document: render(document, root) for document in DOCUMENTS}
    for document, text in rendered.items():
        (root / document).write_text(text, encoding="utf-8")


def stale_blocks(root: Path) -> list[tuple[Path, str]]:
    """Each block whose text differs from what :func:`render` would write, with its
    document."""
    stale = []
    for document in DOCUMENTS:
        rendered = {m["name"]: m["body"] for m in BLOCK.finditer(render(document, root))}
        for match in BLOCK.finditer(read(document, root)):
            if match["body"] != rendered[match["name"]]:
                stale.append((document, match["name"]))
    return stale


def _differs(name: str, got: Metrics, want: Metrics) -> str | None:
    changed = [field for field in COMPARED if getattr(got, field) != getattr(want, field)]
    if not changed:
        return None
    detail = ", ".join(f"{f} {getattr(got, f)} vs {getattr(want, f)}" for f in changed)
    return f"{name} wasn't recorded on the baseline's system ({detail})"


def out_of_step(root: Path) -> list[str]:
    """Result files recorded on another system than the gate's baseline."""
    baseline = load_baseline(root).record
    problems = []
    ablations = AblationResult.model_validate_json((root / ABLATIONS).read_text())
    full = next(row for row in ablations.rows if row.name == FULL)
    problems.append(_differs(f"`{ABLATIONS}` (full system)", full.metrics, baseline.metrics))
    comparison = ComparisonResult.model_validate_json((root / COMPARISON).read_text())
    default = [row for row in comparison.rows if row.chat_model == baseline.chat_model]
    if not default:
        problems.append(f"`{COMPARISON}` has no row for `{baseline.chat_model}`")
    else:
        problems.append(
            _differs(f"`{COMPARISON}` (`{baseline.chat_model}`)", default[0].metrics,
                     baseline.metrics)
        )  # fmt: skip
    return [p for p in problems if p]
