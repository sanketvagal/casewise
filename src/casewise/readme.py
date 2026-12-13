"""The README's numbers, generated from the committed results.

Every number-bearing block in the README sits between ``<!-- casewise:<name> -->`` and
``<!-- /casewise:<name> -->``. :func:`render` rewrites each block from its source file, and
``casewise readme --check`` fails when a block is stale, so a new baseline can't leave the
README quoting an old one.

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
    """The README's markers don't match the blocks this module generates."""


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
        lines.append(f"- [{title}]({ADR_DIR / path.name})")
    if not lines:
        raise ReadmeError(f"no ADRs in {ADR_DIR}")
    return "\n".join(lines)


BLOCKS: dict[str, Callable[[Path], str]] = {
    "headline": _headline,
    "routing": _routing,
    "ablations": _ablations,
    "comparison": _comparison,
    "before-after": _before_after,
    "adr-index": _adr_index,
}


def _check_markers(text: str) -> None:
    found = [match["name"] for match in BLOCK.finditer(text)]
    unknown = sorted(set(found) - BLOCKS.keys())
    missing = sorted(BLOCKS.keys() - set(found))
    repeated = sorted({name for name in found if found.count(name) > 1})
    problems = [
        *(f"unknown block `{name}`" for name in unknown),
        *(f"missing block `{name}`" for name in missing),
        *(f"block `{name}` appears more than once" for name in repeated),
    ]
    if problems:
        raise ReadmeError("; ".join(problems))


def render(text: str, root: Path) -> str:
    """``text`` with every generated block rewritten from the results under ``root``."""
    _check_markers(text)
    bodies = {name: build(root) for name, build in BLOCKS.items()}
    return BLOCK.sub(lambda m: f"{m['open']}{bodies[m['name']]}\n{m['close']}", text)


def stale_blocks(text: str, root: Path) -> list[str]:
    """Names of the blocks whose text differs from what :func:`render` would write."""
    rendered = {m["name"]: m["body"] for m in BLOCK.finditer(render(text, root))}
    return [m["name"] for m in BLOCK.finditer(text) if m["body"] != rendered[m["name"]]]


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
