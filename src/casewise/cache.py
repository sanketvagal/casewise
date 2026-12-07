"""Cached replay: an on-disk cache of model calls, keyed by model and prompt."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from casewise.gateway import ChatResult, Message, ModelGateway


class CacheMiss(LookupError):
    """A call was not in the cache and there is no provider to fall back to."""

    def __init__(self, message: str, *, kind: str) -> None:
        super().__init__(message)
        self.kind = kind
        """The call that missed: ``chat`` or ``embed``."""


class CachedGateway:
    """Serve model calls from ``cache_dir``.

    With a ``provider``, a miss calls it and records the answer (record mode).
    Without one, a miss raises :class:`CacheMiss` (replay mode), so a replay can
    never reach a live model.

    Each entry is one JSON file named by the SHA-256 of its key. Embeddings are
    cached per text, so a batch only sends the provider the texts it has not seen.

    With ``backfill_latency``, a chat hit recorded before latency was stored is sent to
    the provider once more, only to time it: the entry keeps its text and token counts
    and gains ``latency_ms`` (ADR 9).

    With ``record=False``, a miss still goes to the provider but its answer is not
    stored: the demo's live box reads the committed cache and never writes a reviewer's
    ticket to disk (ADR 14).
    """

    def __init__(
        self,
        cache_dir: Path,
        provider: ModelGateway | None = None,
        *,
        backfill_latency: bool = False,
        record: bool = True,
    ) -> None:
        self._dir = Path(cache_dir)
        self._provider = provider
        self._backfill_latency = backfill_latency
        self._record = record

    def chat(self, model: str, messages: Sequence[Message]) -> ChatResult:
        key = {"kind": "chat", "model": model, "messages": [dict(m) for m in messages]}
        cached = self._read(key)
        if cached is not None:
            # Timed once: an entry the provider couldn't time keeps latency_ms None and
            # is not sent again.
            if self._backfill_latency and "latency_ms" not in cached:
                timed = self._require_provider(key).chat(model, messages)
                cached = {**cached, "latency_ms": timed.latency_ms}
                self._write(key, cached)
            return ChatResult(**cached)
        result = self._require_provider(key).chat(model, messages)
        value = {
            "text": result.text,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
        }
        if result.latency_ms is not None:
            value["latency_ms"] = result.latency_ms
        self._write(key, value)
        return result

    def embed(self, model: str, texts: Sequence[str]) -> list[list[float]]:
        keys = [{"kind": "embed", "model": model, "text": text} for text in texts]
        vectors = [self._read(key) for key in keys]
        missing = [i for i, vector in enumerate(vectors) if vector is None]
        if missing:
            provider = self._require_provider(keys[missing[0]])
            fresh = provider.embed(model, [texts[i] for i in missing])
            for i, vector in zip(missing, fresh, strict=True):
                vectors[i] = list(vector)
                self._write(keys[i], vectors[i])
        return vectors

    def _require_provider(self, key: dict[str, Any]) -> ModelGateway:
        if self._provider is None:
            preview = json.dumps(key)[:200]
            raise CacheMiss(
                f"No cached {key['kind']} call in {self._dir} for {preview}", kind=key["kind"]
            )
        return self._provider

    def _path(self, key: dict[str, Any]) -> Path:
        digest = hashlib.sha256(json.dumps(key, sort_keys=True).encode("utf-8")).hexdigest()
        return self._dir / key["kind"] / f"{digest}.json"

    def _read(self, key: dict[str, Any]) -> Any | None:
        path = self._path(key)
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))["value"]

    def _write(self, key: dict[str, Any], value: Any) -> None:
        if not self._record:
            return
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"key": key, "value": value}, indent=1), encoding="utf-8")
