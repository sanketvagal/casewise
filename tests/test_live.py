"""The live provider clients: timeouts and which errors are retried."""

import datetime
import types as pytypes

import pytest

# The live providers are an optional extra that CI does not install.
genai = pytest.importorskip("google.genai")
groq = pytest.importorskip("groq")
httpx = pytest.importorskip("httpx")
httpx2 = pytest.importorskip("httpx2")

from casewise import live  # noqa: E402


def test_the_groq_client_has_a_request_timeout(monkeypatch):
    made = {}

    class FakeGroq:
        def __init__(self, **kwargs):
            made.update(kwargs)

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(groq, "Groq", FakeGroq)

    live._groq_chat()

    # With no timeout, a stalled request can hang a run (as one Gemini call once did).
    assert made.get("timeout") == live.GROQ_TIMEOUT_S


@pytest.mark.parametrize(
    "error", [httpx.ReadTimeout("slow"), httpx2.ReadTimeout("slow")], ids=["httpx", "httpx2"]
)
def test_gemini_retries_a_transport_error_from_either_http_library(monkeypatch, error):
    calls = []

    class FakeModels:
        def generate_content(self, **kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                raise error
            return pytypes.SimpleNamespace(text="ok", usage_metadata=None)

    class FakeClient:
        def __init__(self, **kwargs):
            self.models = FakeModels()

    monkeypatch.setenv("GEMINI_API_KEY", "test")
    monkeypatch.setattr(genai, "Client", FakeClient)
    monkeypatch.setattr(live.time, "sleep", lambda seconds: None)

    result = live._gemini_chat()("gemini-model", [{"role": "user", "content": "hi"}])

    assert result.text == "ok"
    assert len(calls) == 2
    # Timed from the successful attempt only, so the failed one and the backoff are out.
    assert result.latency_ms is not None and result.latency_ms < 1000


def groq_requests(monkeypatch, model):
    sent = []

    class FakeRawCompletions:
        def create(self, **kwargs):
            sent.append(kwargs)
            message = pytypes.SimpleNamespace(content='{"ok": true}')
            usage = pytypes.SimpleNamespace(prompt_tokens=1, completion_tokens=1)
            parsed = pytypes.SimpleNamespace(
                choices=[pytypes.SimpleNamespace(message=message)], usage=usage
            )
            return pytypes.SimpleNamespace(
                parse=lambda: parsed, elapsed=datetime.timedelta(milliseconds=250)
            )

    class FakeGroq:
        def __init__(self, **kwargs):
            completions = pytypes.SimpleNamespace(with_raw_response=FakeRawCompletions())
            self.chat = pytypes.SimpleNamespace(completions=completions)

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(groq, "Groq", FakeGroq)
    result = live._groq_chat()(model, [{"role": "user", "content": "hi"}])
    return sent[0], result


def test_a_groq_answer_carries_the_final_attempts_latency(monkeypatch):
    _, result = groq_requests(monkeypatch, "openai/gpt-oss-120b")

    assert result.latency_ms == pytest.approx(250)


def test_gpt_oss_on_groq_reasons_at_the_pinned_effort_with_the_reasoning_text_hidden(monkeypatch):
    request, _ = groq_requests(monkeypatch, "openai/gpt-oss-120b")

    assert request["reasoning_effort"] == live.GROQ_REASONING_EFFORT
    assert request["include_reasoning"] is False
    assert request["temperature"] == 0
    assert "max_tokens" not in request


def test_the_qwen_second_judge_answers_without_reasoning_and_with_capped_output(monkeypatch):
    # Groq's free tier allows Qwen 1,000 output tokens a minute and reserves max_tokens
    # per request, so an uncapped reasoning request can never be served.
    request, _ = groq_requests(monkeypatch, "qwen/qwen3.8-27b")

    assert request["reasoning_effort"] == "none"
    assert request["max_tokens"] == live.GROQ_MODEL_OPTIONS["qwen/qwen3.8-27b"]["max_tokens"]
    assert request["max_tokens"] <= 500
    assert request["temperature"] == 0


class FakeRateLimitError(Exception):
    pass


@pytest.mark.parametrize(
    ("message", "daily"),
    [
        ("Rate limit reached for model `m` on tokens per day (TPD): Limit 200000", True),
        ("Rate limit reached for model `m` on tokens per minute (TPM): Limit 8000", False),
    ],
)
def test_a_groq_rate_limit_is_reported_without_the_sdk_error_type(monkeypatch, message, daily):
    class FakeCompletions:
        class with_raw_response:  # noqa: N801
            @staticmethod
            def create(**kwargs):
                raise FakeRateLimitError(message)

    class FakeGroq:
        def __init__(self, **kwargs):
            self.chat = pytypes.SimpleNamespace(completions=FakeCompletions)

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(groq, "Groq", FakeGroq)
    monkeypatch.setattr(groq, "RateLimitError", FakeRateLimitError)

    with pytest.raises(live.ProviderRateLimited) as raised:
        live._groq_chat()("m", [{"role": "user", "content": "hi"}])

    assert raised.value.daily is daily


def test_the_live_gateway_can_fail_fast(monkeypatch):
    made = {}

    class FakeGroq:
        def __init__(self, **kwargs):
            made.update(kwargs)
            self.chat = pytypes.SimpleNamespace(completions=None)

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setattr(groq, "Groq", FakeGroq)

    gateway = live.LiveGateway("groq", retries=1, timeout_s=30)
    with pytest.raises(AttributeError):  # the fake client can't answer; it was built
        gateway.chat("m", [{"role": "user", "content": "hi"}])

    assert made == {"max_retries": 1, "timeout": 30}


class FakeAnthropic:
    """Records what the client is built with and sent, and answers with ``content``."""

    made: dict
    sent: list
    content: list

    def __init__(self, **kwargs):
        type(self).made = kwargs
        self.messages = pytypes.SimpleNamespace(
            with_raw_response=pytypes.SimpleNamespace(create=self._create)
        )

    def _create(self, **kwargs):
        type(self).sent.append(kwargs)
        usage = pytypes.SimpleNamespace(input_tokens=12, output_tokens=34)
        parsed = pytypes.SimpleNamespace(content=self.content, usage=usage)
        return pytypes.SimpleNamespace(
            parse=lambda: parsed, elapsed=datetime.timedelta(milliseconds=250)
        )


@pytest.fixture
def claude(monkeypatch):
    anthropic = pytest.importorskip("anthropic")
    FakeAnthropic.sent = []
    FakeAnthropic.content = [
        pytypes.SimpleNamespace(type="thinking", thinking=""),
        pytypes.SimpleNamespace(type="text", text='{"ok": true}'),
    ]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(anthropic, "Anthropic", FakeAnthropic)
    return FakeAnthropic


def test_claude_gets_system_text_apart_at_the_pinned_effort_and_no_temperature(claude):
    messages = [{"role": "system", "content": "Be brief."}, {"role": "user", "content": "hi"}]

    result = live._anthropic_chat()("claude-opus-5-6", messages)

    [request] = claude.sent
    assert request["system"] == "Be brief."
    assert request["messages"] == [{"role": "user", "content": "hi"}]
    assert request["output_config"] == {"effort": live.ANTHROPIC_EFFORT}
    assert "temperature" not in request  # Opus 5.6 rejects it
    assert claude.made["timeout"] == live.ANTHROPIC_TIMEOUT_S
    # The thinking block is left out of the text, and its tokens are in the output count.
    assert result.text == '{"ok": true}'
    assert (result.input_tokens, result.output_tokens) == (12, 34)
    assert result.latency_ms == pytest.approx(250)


def test_a_claude_reply_with_no_text_can_still_be_re_asked(claude):
    claude.content = []  # a refusal before any output
    chat = live._anthropic_chat()

    assert chat("m", [{"role": "user", "content": "hi"}]).text == ""

    # structured.ask sends the rejected reply back, and the API refuses an empty message.
    chat("m", [{"role": "user", "content": "hi"}, {"role": "assistant", "content": ""},
               {"role": "user", "content": "again"}])  # fmt: skip
    assert claude.sent[1]["messages"][1] == {"role": "assistant", "content": live.EMPTY_REPLY}


def test_claude_without_a_key_is_unavailable(monkeypatch):
    pytest.importorskip("anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")

    with pytest.raises(live.LiveUnavailable, match="ANTHROPIC_API_KEY"):
        live._anthropic_chat()
