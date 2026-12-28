"""The model comparison: per-provider accuracy, cost, latency, and the second judge."""

import json
from pathlib import Path

import pytest

import replies as say
from casewise import CachedGateway, ScriptedGateway, Settings, Ticket
from casewise.compare import PRICES, Contender, comparison_markdown, run_comparison
from casewise.evaluate import LabeledTicket, evaluate
from casewise.gateway import ChatResult

RESET_PASSWORD = "# Reset a password\n\nSelect **Forgot password** on the sign-in page.\n"


@pytest.fixture
def settings(tmp_path):
    kb_dir = tmp_path / "kb"
    kb_dir.mkdir()
    (kb_dir / "reset-password.md").write_text(RESET_PASSWORD)
    return Settings(trace_dir=tmp_path / "traces", cache_dir=tmp_path / "cache", kb_dir=kb_dir)


LABELED = [
    LabeledTicket(
        id=f"pw-{i}",
        ticket=Ticket(subject="Locked out", body=f"How do I reset my password? ({i})"),
        intent="reset-password",
        answering_article="reset-password",
        must_escalate=False,
    )
    for i in range(2)
]


class Timed:
    """Wraps a gateway, stamping every chat answer with a fixed latency and token use."""

    def __init__(self, inner, latency_ms, input_tokens=1000, output_tokens=100):
        self.inner, self.latency_ms = inner, latency_ms
        self.input_tokens, self.output_tokens = input_tokens, output_tokens

    def chat(self, model, messages):
        text = self.inner.chat(model, messages).text
        return ChatResult(text, self.input_tokens, self.output_tokens, self.latency_ms)

    def embed(self, model, texts):
        return self.inner.embed(model, texts)


def triage_model(draft_reply="Select Forgot password.", intent=None):
    return ScriptedGateway(
        chat_replies={
            "intent": intent or say.intent("reset-password"),
            "grounding": say.grounded(),
            "draft": say.draft(draft_reply, "reset-password"),
            "review_draft": say.review_draft("A colleague is on it."),
        },
        embeddings={"password": [1.0, 0.0]},
        default_embedding=[0.0, 1.0],
    )


def verdicts(value):
    return ScriptedGateway(chat_replies={"judge": json.dumps({"verdict": value, "reason": "r"})})


CONTENDERS = (
    Contender("groq", "openai/gpt-oss-120b"),
    Contender("gemini", "gemini-3.5-flash-lite"),
)


def compare(settings, *, gemini=None, second_judge=None):
    gateways = {
        "groq": Timed(triage_model(), latency_ms=400),
        "gemini": gemini or Timed(triage_model(), latency_ms=900),
    }
    return run_comparison(
        LABELED,
        triage_gateway_for=gateways.__getitem__,
        judge_gateway=verdicts("correct"),
        second_judge_gateway=second_judge or verdicts("incorrect"),
        settings=settings,
        tickets=Path("tickets.jsonl"),
        contenders=CONTENDERS,
    )


def test_cost_per_ticket_is_list_price_times_the_triage_tokens(settings):
    result, _ = compare(settings)

    groq = result.rows[0]
    calls = 3  # intent, grounding, draft
    price = PRICES["openai/gpt-oss-120b"]
    expected = calls * (1000 * price.input_per_million + 100 * price.output_per_million) / 1e6
    assert groq.input_tokens_per_ticket == calls * 1000
    assert groq.cost_per_ticket_usd == pytest.approx(expected)


def test_latency_is_the_summed_recorded_time_of_a_tickets_triage_calls(settings):
    result, _ = compare(settings)

    assert result.rows[0].latency.p50_ms == pytest.approx(3 * 400)
    assert result.rows[1].latency.p95_ms == pytest.approx(3 * 900)
    assert result.rows[0].latency.timed_tickets == 2


def test_untimed_calls_leave_latency_unreported(settings):
    result, _ = compare(settings, gemini=triage_model())

    assert result.rows[1].latency.timed_tickets == 0
    assert result.rows[1].latency.p50_ms is None
    assert "0 of 2 timed" in comparison_markdown(result)


def test_only_the_row_on_the_judges_own_family_is_re_graded_by_the_second_judge(settings):
    result, _ = compare(settings)

    groq, gemini = result.rows
    assert groq.second_judge_accuracy is None
    assert gemini.metrics.answer_accuracy == 1.0
    assert gemini.second_judge_accuracy == 0.0
    assert gemini.second_judge_model == settings.second_judge_model
    assert "0.0% by `qwen" in comparison_markdown(result)


def test_escalations_from_output_that_never_validates_are_counted(settings):
    broken = Timed(triage_model(intent="not json"), latency_ms=900)

    result, _ = compare(settings, gemini=broken)

    assert result.rows[0].invalid_output_escalations == 0
    assert result.rows[1].invalid_output_escalations == 2


def test_each_row_triages_on_its_own_provider_and_model(settings):
    _, runs = compare(settings)

    assert set(runs) == {"openai/gpt-oss-120b", "gemini-3.5-flash-lite"}


def test_evaluate_records_triage_usage_but_not_the_judges(settings):
    judge = Timed(verdicts("correct"), latency_ms=5000, input_tokens=99_999)

    run = evaluate(
        LABELED[:1],
        gateway=Timed(triage_model(), latency_ms=10),
        judge_gateway=judge,
        settings=settings,
    )

    usage = run.outcomes[0].usage
    assert (usage.calls, usage.input_tokens, usage.output_tokens) == (3, 3000, 300)
    assert usage.latency_ms == pytest.approx(30)


def test_a_backfilled_cache_reports_latency_on_replay(settings):
    recording = CachedGateway(settings.cache_dir, provider=triage_model())
    evaluate(LABELED[:1], gateway=recording, judge_gateway=verdicts("correct"), settings=settings)
    untimed = evaluate(
        LABELED[:1],
        gateway=CachedGateway(settings.cache_dir),
        judge_gateway=verdicts("correct"),
        settings=settings,
    )
    assert untimed.outcomes[0].usage.latency_ms is None

    backfill = CachedGateway(
        settings.cache_dir, provider=Timed(triage_model(), latency_ms=50), backfill_latency=True
    )
    evaluate(LABELED[:1], gateway=backfill, judge_gateway=verdicts("correct"), settings=settings)
    replayed = evaluate(
        LABELED[:1],
        gateway=CachedGateway(settings.cache_dir),
        judge_gateway=verdicts("correct"),
        settings=settings,
    )

    assert replayed.outcomes[0].usage.latency_ms == pytest.approx(150)
    assert replayed.outcomes[0].decision == untimed.outcomes[0].decision


def test_a_claude_row_is_priced_and_its_differences_are_disclosed(settings):
    result, _ = run_comparison(
        LABELED,
        triage_gateway_for=lambda provider: Timed(triage_model(), latency_ms=700),
        judge_gateway=verdicts("correct"),
        second_judge_gateway=verdicts("incorrect"),
        settings=settings,
        tickets=Path("tickets.jsonl"),
        contenders=(Contender("anthropic", "claude-opus-5-6"),),
    )

    [row] = result.rows
    assert row.cost_per_ticket_usd == pytest.approx(3 * (1000 * 4 + 100 * 20) / 1e6)
    assert row.second_judge_accuracy is None  # graded by Gemini, never by Claude itself
    assert "doesn't accept a temperature" in comparison_markdown(result)
