"""Rate limits for the demo's live triage box (ADR 14).

Two limits, both counted in tickets: a sliding window per session, and a cap on all
sessions together per UTC day. State is held in memory, so a restart resets it; the
provider's own daily quota is the backstop (see :meth:`RateLimiter.exhaust_today`).

Nothing here knows about Streamlit: the demo passes a session id and shows the verdict.
"""

from __future__ import annotations

import threading
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    limit: Literal["session", "daily"] | None = None
    """Which limit refused the request; ``None`` when it is allowed."""
    retry_at: datetime | None = None
    """When the refusing limit next lets a request through."""


def _now() -> datetime:
    return datetime.now(UTC)


class RateLimiter:
    """At most ``per_session`` tickets per session in any ``window``, and ``per_day``
    tickets across all sessions per UTC day. Safe to share between threads."""

    def __init__(
        self,
        *,
        per_session: int,
        window: timedelta,
        per_day: int,
        clock: Callable[[], datetime] = _now,
    ) -> None:
        self.per_session = per_session
        self.window = window
        self.per_day = per_day
        self._clock = clock
        self._lock = threading.Lock()
        self._sessions: dict[str, deque[datetime]] = {}
        self._day: date | None = None
        self._used = 0
        self._exhausted = False

    def check(self, session_id: str) -> Verdict:
        """Would a ticket from this session be allowed now? Uses no quota."""
        with self._lock:
            return self._verdict(session_id, self._clock())

    def acquire(self, session_id: str) -> Verdict:
        """Take one ticket from both limits if both allow it. A refusal uses nothing."""
        with self._lock:
            now = self._clock()
            verdict = self._verdict(session_id, now)
            if verdict.allowed:
                self._sessions.setdefault(session_id, deque()).append(now)
                self._used += 1
            return verdict

    def exhaust_today(self) -> None:
        """Refuse everyone until UTC midnight: the provider says its daily quota is spent,
        whatever this process has counted (it forgets its count on restart)."""
        with self._lock:
            self._roll_day(self._clock())
            self._exhausted = True

    def used_today(self) -> int:
        with self._lock:
            self._roll_day(self._clock())
            return self._used

    def _verdict(self, session_id: str, now: datetime) -> Verdict:
        self._roll_day(now)
        if self._exhausted or self._used >= self.per_day:
            tomorrow = datetime.combine(now.date() + timedelta(days=1), time(), tzinfo=UTC)
            return Verdict(False, "daily", tomorrow)
        recent = self._sessions.get(session_id)
        if recent is not None:
            while recent and recent[0] <= now - self.window:
                recent.popleft()
            if len(recent) >= self.per_session:
                return Verdict(False, "session", recent[0] + self.window)
        return Verdict(True)

    def _roll_day(self, now: datetime) -> None:
        today = now.astimezone(UTC).date()
        if today != self._day:
            self._day = today
            self._used = 0
            self._exhausted = False
            # Session windows are dropped with the day's count, which also stops the dict
            # growing. A session that filled its window just before midnight may start
            # again early: that is harmless, the daily cap is the real protection.
            self._sessions.clear()
