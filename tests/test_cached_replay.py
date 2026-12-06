"""Cached replay: a run recorded through the cache replays with no provider at all."""

import pytest

import replies as say
from casewise import CachedGateway, CacheMiss, ScriptedGateway, Settings, Ticket, triage
from casewise.gateway import ChatResult
from paths import FIXTURE_KB

TOPIC_VECTORS = {"password": [1.0, 0.0, 0.0], "appointment": [0.0, 1.0, 0.0]}

TICKET = Ticket(subject="Locked out", body="How do I reset my password?")


@pytest.fixture
def settings(tmp_path):
    return Settings(trace_dir=tmp_path / "traces", cache_dir=tmp_path / "cache", kb_dir=FIXTURE_KB)


def record_run(settings):
    """Stand-in for a live run: the scripted fake plays the provider behind the cache."""
    provider = ScriptedGateway(
        chat_replies={
            "intent": say.intent("reset-password"),
            "grounding": say.grounded(),
            "draft": say.draft("Use Forgot password.", "reset-password"),
        },
        embeddings=TOPIC_VECTORS,
        default_embedding=[0.0, 0.0, 1.0],
    )
    recording = CachedGateway(settings.cache_dir, provider=provider)
    return triage(TICKET, gateway=recording, settings=settings)


def outcome(result):
    return result.model_dump(exclude={"run_id", "trace_path"})


def test_replay_returns_the_same_result_as_the_run_it_was_recorded_from(settings):
    recorded = record_run(settings)

    replayed = triage(TICKET, gateway=CachedGateway(settings.cache_dir), settings=settings)

    assert recorded.decision == "auto_reply"
    assert outcome(replayed) == outcome(recorded)


def test_replay_of_an_unrecorded_ticket_fails_instead_of_calling_a_provider(settings):
    record_run(settings)
    unseen = Ticket(subject="Calendar", body="How do I move an appointment?")

    with pytest.raises(CacheMiss):
        triage(unseen, gateway=CachedGateway(settings.cache_dir), settings=settings)


def test_cache_is_keyed_by_model(settings):
    record_run(settings)
    other_model = Settings(
        trace_dir=settings.trace_dir,
        cache_dir=settings.cache_dir,
        kb_dir=FIXTURE_KB,
        chat_model="another-model",
    )

    with pytest.raises(CacheMiss):
        triage(TICKET, gateway=CachedGateway(settings.cache_dir), settings=other_model)


class Timed:
    """A provider whose answers carry a latency, counting the calls it gets."""

    def __init__(self, text="answer", latency_ms=120.0):
        self.text, self.latency_ms, self.calls = text, latency_ms, 0

    def chat(self, model, messages):
        self.calls += 1
        return ChatResult(text=self.text, input_tokens=3, output_tokens=1,
                          latency_ms=self.latency_ms)  # fmt: skip

    def embed(self, model, texts):
        raise AssertionError("not used")


MESSAGES = [{"role": "user", "content": "hi"}]


def test_a_recorded_latency_replays_with_its_answer(tmp_path):
    CachedGateway(tmp_path, provider=Timed()).chat("m", MESSAGES)

    replayed = CachedGateway(tmp_path).chat("m", MESSAGES)

    assert replayed.latency_ms == 120.0


def test_an_entry_without_latency_replays_with_none(tmp_path):
    CachedGateway(tmp_path, provider=Timed(latency_ms=None)).chat("m", MESSAGES)

    assert CachedGateway(tmp_path).chat("m", MESSAGES).latency_ms is None


def test_backfill_times_an_old_entry_once_and_keeps_its_text_and_tokens(tmp_path):
    CachedGateway(tmp_path, provider=Timed(text="original", latency_ms=None)).chat("m", MESSAGES)
    retimed = Timed(text="a different answer", latency_ms=80.0)
    backfill = CachedGateway(tmp_path, provider=retimed, backfill_latency=True)

    first = backfill.chat("m", MESSAGES)
    second = backfill.chat("m", MESSAGES)

    assert first.text == "original"
    assert first.input_tokens == 3
    assert first.latency_ms == 80.0
    assert second == first
    assert retimed.calls == 1
    assert CachedGateway(tmp_path).chat("m", MESSAGES).latency_ms == 80.0


def test_backfill_sends_an_entry_the_provider_cannot_time_only_once(tmp_path):
    CachedGateway(tmp_path, provider=Timed(latency_ms=None)).chat("m", MESSAGES)
    untimeable = Timed(latency_ms=None)
    backfill = CachedGateway(tmp_path, provider=untimeable, backfill_latency=True)

    backfill.chat("m", MESSAGES)
    backfill.chat("m", MESSAGES)

    assert untimeable.calls == 1


def test_without_recording_a_miss_reaches_the_provider_but_nothing_is_written(settings):
    """The demo's live box (ADR 14): read the committed cache, never store a reviewer's
    ticket."""
    record_run(settings)  # the knowledge base and this ticket are in the cache
    written = sorted(settings.cache_dir.rglob("*.json"))
    provider = ScriptedGateway(
        chat_replies={
            "intent": say.intent("reset-password"),
            "grounding": say.grounded(),
            "draft": say.draft("Use Forgot password.", "reset-password"),
            "review_draft": say.review_draft("A colleague will help."),
        },
        embeddings=TOPIC_VECTORS,
        default_embedding=[0.0, 0.0, 1.0],
    )
    gateway = CachedGateway(settings.cache_dir, provider=provider, record=False)

    triage(TICKET, gateway=gateway, settings=settings)  # every call a hit
    triage(Ticket(subject="New", body="An unseen question"), gateway=gateway, settings=settings)

    assert sorted(settings.cache_dir.rglob("*.json")) == written
