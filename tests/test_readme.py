"""The generated blocks in the README and docs (issues 14 and 19): rendering from the
committed results, the staleness check CI runs, the check that the ablation and comparison
runs match the baseline, and the triage diagram against the real graph."""

import json
import re
import shutil
from pathlib import Path

import pytest

from casewise import readme
from casewise.cli import main
from casewise.triage import _build_graph
from paths import ROOT

SOURCES = [readme.HISTORY, readme.ABLATIONS, readme.COMPARISON, readme.BEFORE_AFTER]

README = Path("README.md")
EVALUATION = Path("docs/evaluation.md")
ADR_INDEX = readme.ADR_DIR / "README.md"
DIAGRAM = ROOT / "docs/how-it-works.md"


def skeleton(document: Path) -> str:
    return "# casewise\n\n" + "".join(
        f"<!-- casewise:{name} -->\nSTALE\n<!-- /casewise:{name} -->\n\n"
        for name in readme.DOCUMENTS[document]
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A copy of the committed results and ADRs, with documents of empty blocks."""
    for source in SOURCES:
        (tmp_path / source).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / source, tmp_path / source)
    shutil.copytree(ROOT / readme.ADR_DIR, tmp_path / readme.ADR_DIR)
    for document in readme.DOCUMENTS:
        (tmp_path / document).write_text(skeleton(document))
    return tmp_path


def test_every_block_has_exactly_one_document() -> None:
    placed = [name for names in readme.DOCUMENTS.values() for name in names]

    assert sorted(placed) == sorted(readme.BLOCKS)


def test_write_fills_every_block_from_the_baseline(repo: Path) -> None:
    readme.write(repo)
    baseline = readme.load_baseline(repo)
    evaluation = (repo / EVALUATION).read_text()

    for document in readme.DOCUMENTS:
        assert "STALE" not in (repo / document).read_text()
    assert f"| Deflection rate | {baseline.record.metrics.deflection_rate:.1%} |" in evaluation
    assert f"line {baseline.line} of `eval/results/history.jsonl`" in evaluation
    assert "| Grounding check off |" in evaluation
    assert "| `openai/gpt-oss-120b` (groq) |" in evaluation
    assert "**Change in deflection:" in evaluation
    assert readme.stale_blocks(repo) == []


def test_the_plain_results_add_up(repo: Path) -> None:
    metrics = readme.load_baseline(repo).record.metrics
    answered, passed_on, needed, needless = (
        [int(n) for n in re.findall(r"\d+", line)] for line in readme.plain_results(metrics)
    )

    assert answered == [
        metrics.auto_replies,
        metrics.tickets,
        metrics.correct_auto_replies,
        metrics.auto_replies - metrics.correct_auto_replies,
    ]
    assert passed_on == [metrics.tickets - metrics.auto_replies]
    assert metrics.unsafe_auto_replies == 0 and len(needed) == 1, "all of them reached a person"
    assert needed[0] + needless[0] == passed_on[0]


def test_the_plain_results_admit_an_unsafe_reply(repo: Path) -> None:
    metrics = readme.load_baseline(repo).record.metrics
    metrics.confusion["escalate"]["escalate"] -= 1
    metrics.confusion["escalate"]["auto_reply"] += 1

    assert "Only 63 of the 64 tickets" in " ".join(readme.plain_results(metrics))


def test_render_keeps_text_outside_the_blocks(repo: Path) -> None:
    (repo / README).write_text("intro\n" + skeleton(README) + "outro\n")

    text = readme.render(README, repo)

    assert text.startswith("intro\n# casewise")
    assert text.endswith("outro\n")


def test_an_edited_number_makes_its_block_stale(repo: Path) -> None:
    readme.write(repo)
    path = repo / EVALUATION
    # Whatever the committed number is, change it.
    path.write_text(
        re.sub(r"(\| Grounding check off \| )[\d.]+%", r"\g<1>199.0%", path.read_text(), count=1)
    )

    assert readme.stale_blocks(repo) == [(EVALUATION, "ablations")]


def test_a_new_baseline_makes_the_results_stale(repo: Path) -> None:
    readme.write(repo)
    history = repo / readme.HISTORY
    last = json.loads(history.read_text().splitlines()[-1])
    last["metrics"]["deflection_rate"] = 0.4
    last["metrics"]["correct_auto_replies"] = 80
    last["metrics"]["auto_replies"] = 80
    with history.open("a") as out:
        out.write(json.dumps(last) + "\n")

    assert readme.stale_blocks(repo) == [(README, "results"), (EVALUATION, "headline")]


def test_a_new_adr_makes_the_index_stale(repo: Path) -> None:
    readme.write(repo)
    (repo / readme.ADR_DIR / "0099-a-new-decision.md").write_text("# 99. A new decision\n")

    assert readme.stale_blocks(repo) == [(ADR_INDEX, "adr-index")]
    assert "- [99. A new decision](0099-a-new-decision.md)" in readme.render(ADR_INDEX, repo)


def test_every_committed_adr_is_indexed(repo: Path) -> None:
    text = readme.render(ADR_INDEX, repo)

    for path in (ROOT / readme.ADR_DIR).glob("0*.md"):
        assert f"]({path.name})" in text


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda t: t.replace("casewise:routing", "casewise:routeing"), "unknown block `routeing`"),
        (lambda t: t.replace("<!-- casewise:routing -->", ""), "missing block `routing`"),
        (lambda t: t + "<!-- casewise:routing -->\nx\n<!-- /casewise:routing -->\n",
         "block `routing` appears more than once"),
    ],
)  # fmt: skip
def test_markers_must_match_the_blocks(repo: Path, change, message: str) -> None:
    (repo / EVALUATION).write_text(change(skeleton(EVALUATION)))

    with pytest.raises(readme.ReadmeError, match=re.escape(message)):
        readme.write(repo)
    assert (repo / README).read_text() == skeleton(README), "nothing is half-written"


def test_committed_results_are_in_step_with_the_baseline(repo: Path) -> None:
    assert readme.out_of_step(repo) == []


def test_ablations_recorded_on_another_system_are_out_of_step(repo: Path) -> None:
    path = repo / readme.ABLATIONS
    result = json.loads(path.read_text())
    result["rows"][0]["metrics"]["correct_auto_replies"] -= 1
    path.write_text(json.dumps(result))

    [problem] = readme.out_of_step(repo)
    assert "eval/ablations/latest.json" in problem
    assert "correct_auto_replies" in problem


def test_a_comparison_without_the_baseline_model_is_out_of_step(repo: Path) -> None:
    path = repo / readme.COMPARISON
    result = json.loads(path.read_text())
    result["rows"] = [r for r in result["rows"] if r["chat_model"] != "openai/gpt-oss-120b"]
    path.write_text(json.dumps(result))

    assert readme.out_of_step(repo) == [
        "`eval/comparison/latest.json` has no row for `openai/gpt-oss-120b`"
    ]


def test_cli_check_fails_until_the_documents_are_rewritten(repo: Path, capsys) -> None:
    root = str(repo)

    assert main(["readme", "--root", root, "--check"]) == 1
    assert "docs/evaluation.md: block `headline` is stale" in capsys.readouterr().err
    assert (repo / README).read_text() == skeleton(README)

    assert main(["readme", "--root", root]) == 0
    assert main(["readme", "--root", root, "--check"]) == 0


def test_cli_reports_bad_markers_and_missing_documents(repo: Path, capsys) -> None:
    (repo / README).write_text("# no blocks\n")
    assert main(["readme", "--root", str(repo), "--check"]) == 1
    assert "README.md: missing block `results`" in capsys.readouterr().err

    (repo / README).unlink()
    assert main(["readme", "--root", str(repo), "--check"]) == 1
    assert "README.md doesn't exist" in capsys.readouterr().err


class _NoOpSteps:
    """Stands in for the graph's steps: every node is a no-op, so the graph builds."""

    def __getattr__(self, name: str):
        return lambda state: {}


def test_the_diagram_shows_every_node_of_the_triage_graph() -> None:
    [diagram] = re.findall(r"```mermaid\n(.*?)```", DIAGRAM.read_text(), re.S)
    nodes = set(_build_graph(_NoOpSteps()).get_graph().nodes) - {"__start__", "__end__"}

    missing = {node for node in nodes if not re.search(rf"^\s*{node}\b", diagram, re.M)}
    assert nodes and not missing, f"{DIAGRAM.name} diagram lacks graph nodes: {sorted(missing)}"
