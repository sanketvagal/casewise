"""The live demo's rate limiter: a per-session window and a global daily cap (ADR 14)."""

from datetime import UTC, datetime, timedelta

from casewise.ratelimit import RateLimiter

NOON = datetime(2026, 12, 5, 12, 0, tzinfo=UTC)


class Clock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **kwargs: float) -> None:
        self.now += timedelta(**kwargs)


def limiter(clock: Clock, *, per_session: int = 3, per_day: int = 50) -> RateLimiter:
    return RateLimiter(
        per_session=per_session, window=timedelta(minutes=10), per_day=per_day, clock=clock
    )


def test_a_session_gets_its_quota_then_is_refused_until_the_window_passes():
    clock = Clock(NOON)
    limits = limiter(clock)

    assert all(limits.acquire("a").allowed for _ in range(3))
    refused = limits.acquire("a")

    assert not refused.allowed
    assert refused.limit == "session"
    assert refused.retry_at == NOON + timedelta(minutes=10)

    clock.advance(minutes=10)
    assert limits.acquire("a").allowed


def test_the_window_slides_from_each_tickets_own_time():
    clock = Clock(NOON)
    limits = limiter(clock)
    limits.acquire("a")
    clock.advance(minutes=4)
    limits.acquire("a")
    limits.acquire("a")

    clock.advance(minutes=6)  # the first ticket has left the window, the others haven't
    assert limits.acquire("a").allowed
    refused = limits.acquire("a")
    assert not refused.allowed
    assert refused.retry_at == NOON + timedelta(minutes=14)


def test_sessions_are_limited_separately():
    limits = limiter(Clock(NOON))
    for _ in range(3):
        limits.acquire("a")

    assert limits.acquire("b").allowed


def test_the_daily_cap_covers_all_sessions_and_resets_at_utc_midnight():
    clock = Clock(NOON)
    limits = limiter(clock, per_day=4)
    for session in ("a", "a", "b", "c"):
        assert limits.acquire(session).allowed

    refused = limits.acquire("d")
    assert not refused.allowed
    assert refused.limit == "daily"
    assert refused.retry_at == datetime(2026, 12, 6, tzinfo=UTC)

    clock.now = datetime(2026, 12, 6, 0, 0, tzinfo=UTC)
    assert limits.acquire("d").allowed


def test_the_daily_cap_wins_over_the_session_window():
    limits = limiter(Clock(NOON), per_day=3)
    for _ in range(3):
        limits.acquire("a")

    assert limits.check("a").limit == "daily"


def test_check_reports_without_using_the_quota():
    limits = limiter(Clock(NOON), per_session=1)

    assert limits.check("a").allowed
    assert limits.check("a").allowed
    assert limits.acquire("a").allowed
    assert not limits.check("a").allowed


def test_a_refused_request_uses_no_quota():
    clock = Clock(NOON)
    limits = limiter(clock, per_session=1, per_day=2)
    limits.acquire("a")
    limits.acquire("a")  # refused by the session window

    assert limits.acquire("b").allowed  # so the day still has one left for b


def test_exhausting_the_day_refuses_everyone_until_midnight():
    clock = Clock(NOON)
    limits = limiter(clock)

    limits.exhaust_today()

    assert limits.check("a").limit == "daily"
    clock.now = datetime(2026, 12, 6, 0, 0, 1, tzinfo=UTC)
    assert limits.check("a").allowed


def test_used_today_counts_every_session():
    limits = limiter(Clock(NOON))
    limits.acquire("a")
    limits.acquire("b")

    assert limits.used_today() == 2
