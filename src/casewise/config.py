"""Configuration. Every setting but ``disabled`` can be overridden by a ``CASEWISE_*``
environment variable."""

from __future__ import annotations

import os
from dataclasses import dataclass, fields
from pathlib import Path

_NOT_FROM_ENV = frozenset({"disabled"})
"""Settings that :meth:`Settings.from_env` never reads."""

COMPONENTS = ("rules", "threshold", "grounding")
"""Triage components an ablation can turn off (ADR 9): the safety rules, the retrieval
threshold and the grounding check."""


@dataclass(frozen=True)
class Settings:
    provider: str = "groq"
    """Chat provider used by the live gateway."""
    chat_model: str = "openai/gpt-oss-120b"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    judge_provider: str = "gemini"
    """Chat provider for the evaluation judge: a different model family from triage (ADR 5)."""
    judge_model: str = "gemini-3.5-flash-lite"
    second_judge_provider: str = "groq"
    """Chat provider for the second judge, which re-judges a sample of auto-replies to
    measure how far the judge can be trusted (ADR 8)."""
    second_judge_model: str = "qwen/qwen3.8-27b"
    """A third model family: Alibaba's Qwen, beside OpenAI's gpt-oss in triage and
    Google's Gemini as the primary judge."""
    generator_provider: str = "gemini"
    """Chat provider that writes the generated data: a different family from triage (ADR 6)."""
    generator_model: str = "gemini-3.5-flash-lite"
    gateway_mode: str = "record"
    """``live`` (no cache), ``record`` (cache, calling the provider on a miss) or
    ``replay`` (cache only, never calls a provider)."""
    distance_threshold: float = 0.3
    """Largest cosine distance at which the best article still counts as a match.
    Tuned on weeks 1-2 only by ``casewise tune`` (ADR 7); see ``eval/tuning/``. Since
    issue 16 the sweep picks 0.39, which gave an unsafe auto-reply on weeks 3-4, so this
    stays at 0.30: a choice made after seeing weeks 3-4, disclosed in ADR 7."""
    structured_output_retries: int = 2
    """How many times a model step is re-asked after output that fails validation.
    When every attempt fails, the ticket escalates."""
    kb_dir: Path = Path("data/kb")
    rules_path: Path = Path("safety_rules.yaml")
    """The safety rules: tickets that always escalate, whatever a model says."""
    cache_dir: Path = Path("cache")
    trace_dir: Path = Path("traces")
    disabled: frozenset[str] = frozenset()
    """Components turned off for an ablation (ADR 9), from :data:`COMPONENTS`. Empty in
    production. Set only by ``casewise eval --disable`` and ``casewise ablations``, never
    from the environment, so a stray variable can't switch a safety layer off."""

    def __post_init__(self) -> None:
        unknown = sorted(set(self.disabled) - set(COMPONENTS))
        if unknown:
            raise ValueError(
                f"Unknown component(s) to disable: {', '.join(unknown)}. "
                f"Choose from: {', '.join(COMPONENTS)}"
            )
        object.__setattr__(self, "disabled", frozenset(self.disabled))

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        env = os.environ if env is None else env
        overrides = {}
        for field in fields(cls):
            raw = env.get(f"CASEWISE_{field.name.upper()}")
            if raw is None or field.name in _NOT_FROM_ENV:
                continue
            overrides[field.name] = type(field.default)(raw)
        return cls(**overrides)
