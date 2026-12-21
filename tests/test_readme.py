"""The README's generated blocks (issue 14): rendering from the committed results, the
staleness check CI runs, the check that the ablation and comparison runs match the
baseline, and the triage diagram against the real graph."""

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

SKELETON = "# casewise\n\n" + "".join(
    f"<!-- casewise:{name} -->\nSTALE\n<!-- /casewise:{name} -->\n\n" for name in readme.BLOCKS
)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A copy of the committed results and ADRs, with a README of empty blocks."""
    for source in SOURCES:
        (tmp_path / source).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / source, tmp_path / source)
    shutil.copytree(ROOT / readme.ADR_DIR, tmp_path / readme.ADR_DIR)
    (tmp_path / "README.md").write_text(SKELETON)
    return tmp_path


def rendered(repo: Path) -> str:
    return readme.render((repo / "README.md").read_text(), repo)


def test_render_fills_every_block_from_the_baseline(repo: Path) -> None:
    text = rendered(repo)
    baseline = readme.load_baseline(repo).record

    assert "STALE" not in text
    assert f"| Deflection rate | {baseline.metrics.deflection_rate:.1%} |" in text
    assert f"line {readme.load_baseline(repo).line} of `eval/results/history.jsonl`" in text
    assert "| Grounding check off |" in text
    assert "| `openai/gpt-oss-120b` (groq) |" in text
    assert "**Change in deflection:" in text
    assert readme.stale_blocks(text, repo) == []


def test_render_keeps_text_outside_the_blocks(repo: Path) -> None:
    (repo / "README.md").write_text("intro\n" + SKELETON + "outro\n")

    text = rendered(repo)

    assert text.startswith("intro\n# casewise")
    assert text.endswith("outro\n")


def test_an_edited_number_makes_its_block_stale(repo: Path) -> None:
    # Whatever the committed number is, change it.
    text = re.sub(r"(\| Grounding check off \| )[\d.]+%", r"\g<1>199.0%", rendered(repo), count=1)

    assert readme.stale_blocks(text, repo) == ["ablations"]


def test_a_new_baseline_makes_the_headline_stale(repo: Path) -> None:
    text = rendered(repo)
    history = repo / readme.HISTORY
    last = json.loads(history.read_text().splitlines()[-1])
    last["metrics"]["deflection_rate"] = 0.4
    with history.open("a") as out:
        out.write(json.dumps(last) + "\n")

    assert readme.stale_blocks(text, repo) == ["headline"]


def test_a_new_adr_makes_the_index_stale(repo: Path) -> None:
    text = rendered(repo)
    (repo / readme.ADR_DIR / "0099-a-new-decision.md").write_text("# 99. A new decision\n")

    assert readme.stale_blocks(text, repo) == ["adr-index"]
    assert "- [99. A new decision](docs/adr/0099-a-new-decision.md)" in rendered(repo)


def test_every_committed_adr_is_indexed(repo: Path) -> None:
    text = rendered(repo)

    for path in (ROOT / readme.ADR_DIR).glob("0*.md"):
        assert f"](docs/adr/{path.name})" in text


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda t: t.replace("casewise:routing", "casewise:routeing"), "unknown block `routeing`"),
        (lambda t: t.replace("<!-- casewise:routing -->", ""), "missing block `routing`"),
        (lambda t: t + "<!-- casewise:adr-index -->\nx\n<!-- /casewise:adr-index -->\n",
         "block `adr-index` appears more than once"),
    ],
)  # fmt: skip
def test_markers_must_match_the_blocks(repo: Path, change, message: str) -> None:
    with pytest.raises(readme.ReadmeError, match=re.escape(message)):
        readme.render(change(SKELETON), repo)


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


def test_cli_check_fails_until_the_readme_is_rewritten(repo: Path, capsys) -> None:
    path = str(repo / "README.md")

    assert main(["readme", "--readme", path, "--check"]) == 1
    assert "block `headline` is stale" in capsys.readouterr().err
    assert (repo / "README.md").read_text() == SKELETON

    assert main(["readme", "--readme", path]) == 0
    assert main(["readme", "--readme", path, "--check"]) == 0


def test_cli_reports_bad_markers(repo: Path, capsys) -> None:
    (repo / "README.md").write_text("# no blocks\n")

    assert main(["readme", "--readme", str(repo / "README.md"), "--check"]) == 1
    assert "missing block `headline`" in capsys.readouterr().err


class _NoOpSteps:
    """Stands in for the graph's steps: every node is a no-op, so the graph builds."""

    def __getattr__(self, name: str):
        return lambda state: {}


def test_the_diagram_shows_every_node_of_the_triage_graph() -> None:
    [diagram] = re.findall(r"```mermaid\n(.*?)```", (ROOT / "README.md").read_text(), re.S)
    nodes = set(_build_graph(_NoOpSteps()).get_graph().nodes) - {"__start__", "__end__"}

    missing = {node for node in nodes if not re.search(rf"^\s*{node}\b", diagram, re.M)}
    assert nodes and not missing, f"README diagram lacks graph nodes: {sorted(missing)}"
