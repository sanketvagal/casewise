"""The real gateway: a configured chat provider plus Sentence Transformers embeddings.

Provider SDKs and model weights are imported and loaded on first use, so building a
gateway is free and tests never pay for them. Install them with ``uv sync --extra live``.
"""

from __future__ import annotations

import importlib
import os
import time
from collections.abc import Callable, Sequence
from typing import Any

from casewise.cache import CachedGateway
from casewise.config import Settings
from casewise.gateway import ChatResult, Message, ModelGateway


class LiveUnavailable(RuntimeError):
    """A live provider cannot be used: its package or its API key is missing."""


class ProviderRateLimited(RuntimeError):
    """The provider refused a call for a rate limit, after any retries.

    ``daily`` is true when the limit is a daily quota (Groq's tokens or requests per day),
    which won't clear before the day ends; otherwise it is a per-minute limit. Callers
    outside this module catch this rather than a provider SDK's own error (ADR 1).
    """

    def __init__(self, message: str, *, daily: bool) -> None:
        super().__init__(message)
        self.daily = daily


def _missing(package: str) -> LiveUnavailable:
    return LiveUnavailable(
        f"Live model calls need the '{package}' package. Install the live providers with "
        "`uv sync --extra live`, or set CASEWISE_GATEWAY_MODE=replay to use the cache only."
    )


ChatFn = Callable[[str, Sequence[Message]], ChatResult]

GROQ_REASONING_EFFORT = "medium"
"""Reasoning effort for Groq reasoning models (gpt-oss accepts low, medium or high).
Fixed in code and not part of the cache key (ADR 2): changing it means clearing the
cache by hand. "medium" is Groq's documented default, pinned so a change of default on
Groq's side cannot silently change recorded behavior."""


GROQ_DEFAULT_OPTIONS: dict[str, Any] = {
    "reasoning_effort": GROQ_REASONING_EFFORT,
    # The answer is in message.content either way; this keeps the reasoning text out
    # of the response. gpt-oss rejects reasoning_format, so it is unset.
    "include_reasoning": False,
}
"""Request options for Groq models with no entry in ``GROQ_MODEL_OPTIONS``."""

GROQ_MODEL_OPTIONS: dict[str, dict[str, Any]] = {
    # The second judge (ADR 8). Groq's free tier allows Qwen 1,000 output tokens a
    # minute and reserves max_tokens per request, so a reasoning request never fits.
    # Without reasoning, like the Flash-Lite primary judge, a verdict is ~60 tokens.
    "qwen/qwen3.8-27b": {"reasoning_effort": "none", "max_tokens": 300},
}
"""Per-model request options. Fixed in code and not part of the cache key (ADR 2)."""


GROQ_RETRIES = 8
"""Retries the Groq SDK makes after a rate-limit or server error before giving up."""


GROQ_TIMEOUT_S = 120.0
"""How long one Groq request may take before it is abandoned and retried."""


def _groq_chat(retries: int | None = None, timeout_s: float | None = None) -> ChatFn:
    try:
        from groq import Groq, RateLimitError
    except ImportError as error:
        raise _missing("groq") from error

    if not os.environ.get("GROQ_API_KEY"):
        raise LiveUnavailable(
            "Live chat calls to Groq need GROQ_API_KEY. Export it or put it in a .env file "
            "in the directory you run casewise from."
        )
    # The SDK retries rate limits (429) and server errors itself, with backoff that
    # honors Retry-After. A free-tier evaluation run hits the per-minute limits often.
    # The timeout bounds each attempt, so a stalled connection fails and is retried.
    client = Groq(  # reads GROQ_API_KEY
        max_retries=GROQ_RETRIES if retries is None else retries,
        timeout=GROQ_TIMEOUT_S if timeout_s is None else timeout_s,
    )

    def chat(model: str, messages: Sequence[Message]) -> ChatResult:
        try:
            raw = client.chat.completions.with_raw_response.create(
                model=model,
                messages=[dict(m) for m in messages],
                temperature=0,
                **GROQ_MODEL_OPTIONS.get(model, GROQ_DEFAULT_OPTIONS),
            )
        except RateLimitError as error:
            # Groq names the limit it hit: "... on tokens per day (TPD): Limit 200000 ..."
            raise ProviderRateLimited(str(error), daily="per day" in str(error)) from error
        response = raw.parse()
        return ChatResult(
            text=response.choices[0].message.content or "",
            input_tokens=response.usage.prompt_tokens,
            output_tokens=response.usage.completion_tokens,
            # The final HTTP attempt only: the SDK's retries and backoff are left out.
            latency_ms=raw.elapsed.total_seconds() * 1000,
        )

    return chat


GEMINI_RETRIES = 5
"""Retries after a rate-limit, overload or connection error, waiting 5, 10, 20, 40 then
60 seconds."""

GEMINI_TIMEOUT_MS = 120_000
"""How long one Gemini request may take before it is abandoned and retried."""


def _gemini_chat(retries: int | None = None, timeout_s: float | None = None) -> ChatFn:
    try:
        from google import genai
        from google.genai import errors, types
    except ImportError as error:
        raise _missing("google-genai") from error
    # google-genai sends requests through httpx2 (3.x) or httpx (older). Both may be
    # installed, so retry either library's transport errors.
    transport_errors: tuple[type[Exception], ...] = ()
    for module in ("httpx2", "httpx"):
        try:
            transport_errors += (importlib.import_module(module).TransportError,)
        except ImportError:
            pass

    if not os.environ.get("GEMINI_API_KEY"):
        raise LiveUnavailable(
            "Live chat calls to Gemini need GEMINI_API_KEY (from Google AI Studio). Export "
            "it or put it in a .env file in the directory you run casewise from."
        )
    # With no timeout, one stalled connection once hung an evaluation run for a day.
    client = genai.Client(  # reads GEMINI_API_KEY
        http_options=types.HttpOptions(
            timeout=GEMINI_TIMEOUT_MS if timeout_s is None else int(timeout_s * 1000)
        )
    )
    retries = GEMINI_RETRIES if retries is None else retries

    def chat(model: str, messages: Sequence[Message]) -> ChatResult:
        # Gemini takes system text separately and calls the assistant role "model".
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part(text=m["content"])],
            )
            for m in messages
            if m["role"] != "system"
        ]
        config = types.GenerateContentConfig(system_instruction=system or None, temperature=0)
        for attempt in range(retries + 1):
            try:
                started = time.perf_counter()
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                # The successful attempt only: failed attempts and backoff are left out.
                latency_ms = (time.perf_counter() - started) * 1000
                break
            except (errors.APIError, *transport_errors) as error:
                # Free-tier rate limits (429), overload (503), timeouts and dropped
                # connections clear if you wait.
                transient = isinstance(error, transport_errors) or error.code in (429, 500, 503)
                if not transient or attempt == retries:
                    raise
                time.sleep(min(60, 5 * 2**attempt))
        usage = response.usage_metadata
        return ChatResult(
            text=response.text or "",
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=(usage.candidates_token_count or 0) if usage else 0,
            latency_ms=latency_ms,
        )

    return chat


ANTHROPIC_EFFORT = "medium"
"""How hard Claude thinks. Opus 5.6 can't turn thinking off. "medium" is its documented
default and matches ``GROQ_REASONING_EFFORT``, pinned for the same reason. Fixed in code
and not part of the cache key (ADR 2)."""

ANTHROPIC_MAX_TOKENS = 16_000
"""The API requires an output limit. Thinking counts toward it, so it is far above any
answer casewise asks for."""

ANTHROPIC_RETRIES = 8
"""Retries the Anthropic SDK makes after a rate-limit, overload or connection error."""

ANTHROPIC_TIMEOUT_S = 120.0
"""How long one Anthropic request may take before it is abandoned and retried."""

EMPTY_REPLY = "(empty reply)"
"""Stands in for an earlier empty answer: the API rejects an empty assistant message."""


def _anthropic_chat(retries: int | None = None, timeout_s: float | None = None) -> ChatFn:
    try:
        from anthropic import Anthropic, RateLimitError
    except ImportError as error:
        raise _missing("anthropic") from error

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise LiveUnavailable(
            "Live chat calls to Claude need ANTHROPIC_API_KEY (from the Claude Console, "
            "scoped to a workspace). Export it or put it in a .env file in the directory "
            "you run casewise from."
        )
    client = Anthropic(  # reads ANTHROPIC_API_KEY
        max_retries=ANTHROPIC_RETRIES if retries is None else retries,
        timeout=ANTHROPIC_TIMEOUT_S if timeout_s is None else timeout_s,
    )

    def chat(model: str, messages: Sequence[Message]) -> ChatResult:
        # Claude takes system text separately. No temperature: Opus 5.6 rejects it. No
        # fallback model either: an answer from another model would be scored as this one's.
        system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
        try:
            raw = client.messages.with_raw_response.create(
                model=model,
                max_tokens=ANTHROPIC_MAX_TOKENS,
                messages=[
                    {"role": m["role"], "content": m["content"] or EMPTY_REPLY}
                    for m in messages
                    if m["role"] != "system"
                ],
                output_config={"effort": ANTHROPIC_EFFORT},
                **({"system": system} if system else {}),
            )
        except RateLimitError as error:
            raise ProviderRateLimited(str(error), daily=False) from error
        response = raw.parse()
        # A refusal or a cut-off answer comes back as whatever text there is. It fails
        # validation, so the step is re-asked and then escalates, like any bad output.
        return ChatResult(
            text="".join(block.text for block in response.content if block.type == "text"),
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,  # thinking included
            # The final HTTP attempt only, as for Groq.
            latency_ms=raw.elapsed.total_seconds() * 1000,
        )

    return chat


CHAT_PROVIDERS: dict[str, Callable[..., ChatFn]] = {
    "groq": _groq_chat,
    "gemini": _gemini_chat,
    "anthropic": _anthropic_chat,
}
"""Chat providers by configuration name. Each factory builds its client when first called,
taking optional ``retries`` and ``timeout_s`` (``None`` keeps the provider's default)."""


class LiveGateway:
    """``retries`` and ``timeout_s`` override the provider's defaults, which suit batch
    runs. The demo's live box fails fast instead (ADR 14). Neither is part of the cache
    key: they change how long a call may take, not what it returns."""

    def __init__(
        self, provider: str, *, retries: int | None = None, timeout_s: float | None = None
    ) -> None:
        if provider not in CHAT_PROVIDERS:
            known = ", ".join(sorted(CHAT_PROVIDERS))
            raise ValueError(f"Unknown provider {provider!r}. Known providers: {known}")
        self._provider = provider
        self._retries = retries
        self._timeout_s = timeout_s
        self._chat: ChatFn | None = None
        self._embedders: dict[str, Any] = {}

    def chat(self, model: str, messages: Sequence[Message]) -> ChatResult:
        if self._chat is None:
            self._chat = CHAT_PROVIDERS[self._provider](
                retries=self._retries, timeout_s=self._timeout_s
            )
        return self._chat(model, messages)

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        if model not in self._embedders:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as error:
                raise _missing("sentence-transformers") from error

            self._embedders[model] = SentenceTransformer(model)
        return self._embedders[model].encode(list(texts), normalize_embeddings=True).tolist()


def build_gateway(
    settings: Settings, *, provider: str | None = None, backfill_latency: bool = False
) -> ModelGateway:
    """Build the gateway the configuration asks for (see ``Settings.gateway_mode``).

    ``provider`` overrides ``settings.provider``: the evaluation judge passes
    ``settings.judge_provider`` and the second judge ``settings.second_judge_provider``.
    ``backfill_latency`` times cached calls recorded without a latency (record mode only;
    see :class:`CachedGateway`).
    """
    provider = provider or settings.provider
    if backfill_latency and settings.gateway_mode != "record":
        raise ValueError("Backfilling latency calls providers: it needs gateway mode 'record'")
    if settings.gateway_mode == "replay":
        return CachedGateway(settings.cache_dir)
    if settings.gateway_mode == "record":
        return CachedGateway(
            settings.cache_dir, provider=LiveGateway(provider), backfill_latency=backfill_latency
        )
    if settings.gateway_mode == "live":
        return LiveGateway(provider)
    raise ValueError(
        f"Unknown gateway mode {settings.gateway_mode!r}. Use one of: live, record, replay"
    )
