"""The `casewise insights` command: offline replay of a recorded run, and its output files."""

import json

import replies as say
from casewise import CachedGateway, ScriptedGateway, Settings
from casewise.cli import main
from casewise.evaluate import LabeledTicket
from casewise.insights import insights, triage_escalations
from paths import FIXTURE_KB

WEEK_1 = "2026-10-06T09:00:00Z"
WEEK_3 = "2026-10-20T09:00:00Z"


def _row(id, subject, body, *, topic, must_escalate, timestamp=WEEK_1):
    return {
        "id": id,
        "ticket": {"subject": subject, "body": body, "timestamp": timestamp},
        "topic": topic,
        "intent": "other",
        "answering_article": None if must_escalate else "reset-password",
        "must_escalate": must_escalate,
        "escalation_reason": "no_answer" if must_escalate else None,
    }


LABELED = [
    _row("pw-1", "Locked out", "How do I reset my password?", topic="reset-password",
         must_escalate=False),
    *[
        _row(f"fax-{n}", f"Fax {n}", f"How do I send a fax? (fax-{n})", topic="send-faxes",
             must_escalate=True)
        for n in range(1, 4)
    ],
    *[
        _row(f"export-{n}", f"Export {n}", f"Can I export to Excel? (export-{n})",
             topic="export-data", must_escalate=True)
        for n in range(1, 4)
    ],
]  # fmt: skip
"""Two groups: HDBSCAN never makes the whole input one cluster (ADR 11)."""


def _label(messages):
    if "Excel" in messages[-1]["content"]:
        return json.dumps(
            {
                "name": "Excel export broken",
                "summary": "Exports to Excel fail.",
                "label": "product_defect",
                "recommended_action": "Engineering should check the export.",
                "proposed_article_title": None,
            }
        )
    return json.dumps(
        {
            "name": "Sending faxes",
            "summary": "Customers ask how to send faxes. No article covers it.",
            "label": "kb_gap",
            "recommended_action": "Write an article on sending faxes.",
            "proposed_article_title": "Send a fax",
        }
    )


def record_a_run(settings: Settings) -> None:
    """Fill the cache the way a live recording would, with a scripted provider."""
    provider = ScriptedGateway(
        chat_replies={
            "intent": say.intent("other"),
            "grounding": say.grounded(),
            "draft": say.draft("Use Forgot password.", "reset-password"),
            "review_draft": say.review_draft("A colleague is looking at this."),
            "cluster_label": _label,
        },
        embeddings={
            "password": [1.0, 0.0, 0.0],
            "fax-1": [0.0, 1.0, 0.01],
            "fax-2": [0.0, 1.0, 0.02],
            "fax-3": [0.0, 1.0, 0.03],
            "export-1": [0.01, 0.0, -1.0],
            "export-2": [0.02, 0.0, -1.0],
            "export-3": [0.03, 0.0, -1.0],
        },
        default_embedding=[0.0, 0.0, 1.0],
    )
    gateway = CachedGateway(settings.cache_dir, provider=provider)
    labeled = [LabeledTicket.model_validate(row) for row in LABELED]
    insights(triage_escalations(labeled, gateway=gateway, settings=settings),
             gateway=gateway, settings=settings)  # fmt: skip


def replay_env(monkeypatch, tmp_path):
    monkeypatch.setenv("CASEWISE_GATEWAY_MODE", "replay")
    monkeypatch.setenv("CASEWISE_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setenv("CASEWISE_KB_DIR", str(FIXTURE_KB))
    monkeypatch.setenv("CASEWISE_TRACE_DIR", str(tmp_path / "traces"))


def write(tmp_path, name, content):
    path = tmp_path / name
    path.write_text(content)
    return path


def test_insights_replays_offline_and_writes_the_report_and_the_gap_score(
    tmp_path, monkeypatch, capsys
):
    record_a_run(
        Settings(cache_dir=tmp_path / "cache", trace_dir=tmp_path / "traces", kb_dir=FIXTURE_KB)
    )
    replay_env(monkeypatch, tmp_path)
    tickets = write(tmp_path, "t.jsonl", "".join(json.dumps(r) + "\n" for r in LABELED))
    gaps = write(tmp_path, "gaps.json", json.dumps(["send-faxes", "export-data"]))
    out, score_path = tmp_path / "insights", tmp_path / "score.json"

    exit_code = main(["insights", "--tickets", str(tickets), "--out", str(out),
                      "--gaps", str(gaps), "--score-out", str(score_path)])  # fmt: skip

    assert exit_code == 0
    report = (out / "weeks-1-2.md").read_text()
    assert "6 tickets were escalated" in report  # equal sizes: ordered by first ticket id
    assert "## 2. Sending faxes (3 tickets)" in report
    assert "## 1. Excel export broken (3 tickets)" in report
    assert "send-faxes" not in report  # the report never names a generation topic
    members = json.loads((out / "weeks-1-2.json").read_text())["clusters"][1]["ticket_ids"]
    assert sorted(members) == ["fax-1", "fax-2", "fax-3"]
    score = json.loads(score_path.read_text())
    assert score["found"] == ["send-faxes"]
    assert score["missed"] == ["export-data"]  # its cluster was labeled a defect
    assert score["recall"] == 0.5
    assert score["precision"] == 1.0
    assert "found 1 of 2 simulated gaps" in capsys.readouterr().out


def test_insights_refuses_weeks_3_4_tickets(tmp_path, monkeypatch, capsys):
    replay_env(monkeypatch, tmp_path)
    late = _row("late-1", "Late", "x", topic="t", must_escalate=True, timestamp=WEEK_3)
    tickets = write(tmp_path, "t.jsonl", json.dumps(late) + "\n")

    assert main(["insights", "--tickets", str(tickets), "--out", str(tmp_path / "o")]) == 1
    assert "late-1" in capsys.readouterr().err
