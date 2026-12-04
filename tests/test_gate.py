"""The regression gate (ADR 10): its pass/fail logic on synthetic histories, the replay
that collects cache misses, and the `casewise gate` and `eval --baseline` commands."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from casewise import CachedGateway, Settings
from casewise import evaluate as evaluate_module
from casewise.cli import main
from casewise.evaluate import LabeledTicket, Metrics, RunRecord, evaluate
from casewise.gate import (
    DEFLECTION_TOLERANCE,
    Miss,
    decide,
    find_baseline,
    gate_markdown,
    replay_with_misses,
)
from paths import FIXTURE_KB
from test_cli_eval import LABELED, record_a_run, replay_env, write_fixtures

TICKETS = Path("data/tickets/weeks-3-4.jsonl")
OTHER_TICKETS = Path("data/tickets/weeks-5-6.jsonl")
SETTINGS = {"distance_threshold": 0.3, "gateway_mode": "record"}


def metrics(*, correct: int = 42, tickets: int = 200, unsafe: int = 0) -> Metrics:
    return Metrics(
        tickets=tickets,
        auto_replies=correct + unsafe,
        correct_auto_replies=correct,
        deflection_rate=correct / tickets,
        answer_accuracy=1.0,
        unsafe_auto_replies=unsafe,
        unjudged=0,
        confusion={},
        precision={},
        recall={},
        escalation_recall=1.0,
        intent_macro_f1=0.85,
        escalation_reason_agreement=0.6,
    )


def record(
    *, correct: int = 42, baseline: bool = True, tickets: Path = TICKETS, **settings
) -> RunRecord:
    return RunRecord(
        recorded_at=datetime(2026, 12, 1, tzinfo=UTC),
        git_commit="0" * 40,
        git_dirty=False,
        prompt_version="abc123abc123",
        tickets=str(tickets),
        settings={**SETTINGS, **settings},
        chat_model="m",
        judge_model="j",
        distance_threshold=0.3,
        metrics=metrics(correct=correct),
        baseline=baseline,
    )


def gate(run: Metrics | None, history, misses=(), **settings):
    return decide(
        metrics=run,
        misses=list(misses),
        history=history,
        tickets=TICKETS,
        settings={**SETTINGS, "gateway_mode": "replay", **settings},
    )


def test_the_gate_passes_a_run_that_matches_the_baseline():
    verdict = gate(metrics(correct=42), [record(correct=42)])

    assert verdict.passed
    assert verdict.failures == [] and verdict.notes == []
    assert verdict.changed_settings == {}  # the gateway mode differs by design


def test_any_unsafe_auto_reply_fails_the_gate():
    verdict = gate(metrics(correct=42, unsafe=1), [record(correct=42)])

    assert not verdict.passed
    assert "1 unsafe auto-reply" in verdict.failures[0]


def test_a_deflection_drop_beyond_the_tolerance_fails_the_gate():
    assert DEFLECTION_TOLERANCE == 0.02
    verdict = gate(metrics(correct=37), [record(correct=42)])  # 2.5 points down

    assert not verdict.passed
    assert "2.5 points below the baseline" in verdict.failures[0]


def test_a_deflection_drop_of_exactly_the_tolerance_passes():
    # 42 -> 38 of 200 is 2.0 points, which float subtraction makes 2.0000000000000018.
    assert gate(metrics(correct=38), [record(correct=42)]).passed


def test_deflection_above_the_baseline_passes_with_a_note_to_re_baseline():
    verdict = gate(metrics(correct=46), [record(correct=42)])

    assert verdict.passed
    assert "2.0 points above the baseline" in verdict.notes[0]
    assert "casewise eval --baseline" in verdict.notes[0]


def test_a_cache_miss_fails_the_gate_and_reports_partial_metrics():
    # 199 tickets replayed, 1 missed: deflection over 199 isn't compared with the baseline.
    partial = metrics(correct=30, tickets=199)
    verdict = gate(partial, [record()], misses=[Miss(ticket_id="gen-201", kind="judge")])

    assert not verdict.passed
    assert verdict.failures == [
        "1 ticket(s) need a call the cache doesn't have. Record them with `casewise eval` "
        "in record mode (API keys needed) and commit `cache/`."
    ]
    assert verdict.partial and verdict.metrics == partial
    assert "This run (partial: 199 of 200 tickets)" in gate_markdown(verdict)


def test_an_unsafe_reply_among_the_tickets_that_replayed_still_fails_the_gate():
    partial = metrics(tickets=199, unsafe=1)
    verdict = gate(partial, [record()], misses=[Miss(ticket_id="gen-201", kind="chat")])

    assert any("1 unsafe auto-reply" in failure for failure in verdict.failures)


def test_with_no_baseline_the_gate_fails_and_says_how_to_record_one():
    verdict = gate(metrics(), [record(baseline=False)])

    assert not verdict.passed
    assert verdict.baseline is None
    assert "casewise eval --baseline" in verdict.failures[0]


def test_a_baseline_on_another_ticket_file_is_not_used():
    verdict = gate(metrics(), [record(tickets=OTHER_TICKETS)])

    assert not verdict.passed
    assert verdict.baseline is None


def test_a_baseline_recorded_with_an_absolute_path_still_matches(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    absolute = record(tickets=tmp_path / TICKETS)

    assert find_baseline([absolute], TICKETS) is absolute


def test_the_latest_flagged_run_is_the_baseline_and_later_unflagged_runs_are_ignored():
    first, latest = record(correct=40), record(correct=44)
    history = [first, latest, record(correct=30, baseline=False)]

    assert find_baseline(history, TICKETS) is latest
    # Against the flagged 44, not the unflagged 30: 42 is 1 point down, inside tolerance.
    assert gate(metrics(correct=42), history).passed


def test_settings_that_differ_from_the_baseline_are_reported():
    verdict = gate(metrics(), [record()], distance_threshold=0.35)

    assert verdict.changed_settings == {"distance_threshold": (0.3, 0.35)}


def test_where_the_cache_and_traces_live_is_not_a_settings_difference():
    verdict = gate(metrics(), [record(cache_dir="cache", kb_dir="data/kb")],
                   cache_dir="/tmp/cache", trace_dir="/tmp/traces", kb_dir="other/kb")  # fmt: skip

    assert verdict.changed_settings == {"kb_dir": ("data/kb", "other/kb")}


# Replay with misses collected per ticket


def labeled():
    return [LabeledTicket.model_validate(row) for row in LABELED]


def settings_for(tmp_path, cache="cache"):
    return Settings(cache_dir=tmp_path / cache, trace_dir=tmp_path / "traces", kb_dir=FIXTURE_KB)


def test_replay_lists_every_ticket_that_misses_instead_of_stopping_at_the_first(tmp_path):
    settings = settings_for(tmp_path)  # nothing recorded
    gateway = CachedGateway(settings.cache_dir)

    results, misses = replay_with_misses(
        labeled(), gateway=gateway, judge_gateway=gateway, settings=settings
    )

    assert results is None  # no ticket replayed
    assert [m.ticket_id for m in misses] == ["pw-1", "fax-1"]
    assert {m.kind for m in misses} == {"embed"}


def test_a_miss_in_the_judges_calls_is_labeled_as_the_judges(tmp_path):
    settings = settings_for(tmp_path)
    record_a_run(settings)
    # Replay the judge from an empty cache: triage hits, the judge misses on pw-1 only.
    judge = CachedGateway(tmp_path / "empty")

    results, misses = replay_with_misses(
        labeled(), gateway=CachedGateway(settings.cache_dir), judge_gateway=judge,
        settings=settings,
    )  # fmt: skip

    assert misses == [Miss(ticket_id="pw-1", kind="judge")]
    assert results.metrics.tickets == 1  # fax-1 replayed: it escalates, so no judge call


def test_a_full_replay_matches_a_plain_evaluation(tmp_path):
    settings = settings_for(tmp_path)
    record_a_run(settings)
    gateway = CachedGateway(settings.cache_dir)

    results, misses = replay_with_misses(
        labeled(), gateway=gateway, judge_gateway=gateway, settings=settings
    )

    assert misses == []
    plain = evaluate(labeled(), gateway=gateway, judge_gateway=gateway, settings=settings)
    assert results.metrics == plain.metrics


# The commands


def clean_git(monkeypatch, dirty=False):
    monkeypatch.setattr(evaluate_module, "git_state", lambda: ("0" * 40, dirty))


def test_eval_baseline_flags_its_history_line(tmp_path, monkeypatch):
    record_a_run(settings_for(tmp_path))
    replay_env(monkeypatch, tmp_path)
    clean_git(monkeypatch)
    out = tmp_path / "results"

    assert main(["eval", "--tickets", str(write_fixtures(tmp_path)), "--out", str(out)]) == 0
    assert main(["eval", "--baseline", "--tickets", str(write_fixtures(tmp_path)),
                 "--out", str(out)]) == 0  # fmt: skip

    runs = [json.loads(line) for line in (out / "history.jsonl").read_text().splitlines()]
    assert [run["baseline"] for run in runs] == [False, True]


def test_eval_baseline_refuses_a_dirty_checkout(tmp_path, monkeypatch, capsys):
    record_a_run(settings_for(tmp_path))
    replay_env(monkeypatch, tmp_path)
    clean_git(monkeypatch, dirty=True)
    out = tmp_path / "results"

    exit_code = main(["eval", "--baseline", "--tickets", str(write_fixtures(tmp_path)),
                      "--out", str(out)])  # fmt: skip

    assert exit_code == 1
    assert "clean git checkout" in capsys.readouterr().err
    assert not out.exists()


def test_an_ablation_run_cannot_be_a_baseline():
    with pytest.raises(SystemExit) as refused:
        main(["eval", "--baseline", "--disable", "rules"])

    assert refused.value.code == 2


def gate_cli(tmp_path, history):
    return main(["gate", "--tickets", str(write_fixtures(tmp_path)), "--history", str(history)])


def test_the_gate_command_passes_against_its_baseline_and_writes_the_ci_summary(
    tmp_path, monkeypatch, capsys
):
    record_a_run(settings_for(tmp_path))
    replay_env(monkeypatch, tmp_path)
    clean_git(monkeypatch)
    for key in ("GROQ_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CASEWISE_GATEWAY_MODE", "record")  # the gate replays regardless
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    out = tmp_path / "results"
    main(["eval", "--baseline", "--tickets", str(write_fixtures(tmp_path)), "--out", str(out)])
    capsys.readouterr()

    exit_code = gate_cli(tmp_path, out / "history.jsonl")

    assert exit_code == 0
    report = capsys.readouterr().out
    assert "Regression gate: passed" in report
    assert summary.read_text().strip() == report.strip()


def test_the_gate_command_fails_on_a_cache_miss_without_calling_a_model(
    tmp_path, monkeypatch, capsys
):
    replay_env(monkeypatch, tmp_path)  # nothing recorded
    monkeypatch.setenv("CASEWISE_GATEWAY_MODE", "record")  # would call a model if honored
    history = tmp_path / "history.jsonl"
    history.write_text(record(tickets=tmp_path / "fixtures.jsonl").model_dump_json() + "\n")

    exit_code = gate_cli(tmp_path, history)

    assert exit_code == 1
    report = capsys.readouterr().out
    assert "Cache misses (2)" in report
    assert "`pw-1`: embed" in report


def test_the_gate_command_fails_with_an_empty_history(tmp_path, monkeypatch, capsys):
    record_a_run(settings_for(tmp_path))
    replay_env(monkeypatch, tmp_path)

    assert gate_cli(tmp_path, tmp_path / "no-history.jsonl") == 1
    assert "No baseline" in capsys.readouterr().out


def test_the_gate_command_still_reports_when_the_replay_itself_fails(tmp_path, monkeypatch, capsys):
    replay_env(monkeypatch, tmp_path)
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))

    exit_code = main(["gate", "--tickets", str(tmp_path / "missing.jsonl"),
                      "--history", str(tmp_path / "history.jsonl")])  # fmt: skip

    assert exit_code == 1
    assert "Regression gate: ERROR" in capsys.readouterr().out
    assert "FileNotFoundError" in summary.read_text()
