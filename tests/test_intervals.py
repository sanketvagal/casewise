"""Bootstrap confidence intervals on the three headline numbers (ADR 8)."""

from casewise import Ticket
from casewise.evaluate import LabeledTicket, TicketOutcome, bootstrap_intervals, score


def ticket(id: str, *, must_escalate: bool = False) -> LabeledTicket:
    return LabeledTicket(
        id=id,
        ticket=Ticket(subject=id, body="..."),
        intent="reset-password",
        answering_article=None if must_escalate else "reset-password",
        must_escalate=must_escalate,
        escalation_reason="no_answer" if must_escalate else None,
    )


def reply(id: str, judge: str, *, must_escalate: bool = False) -> TicketOutcome:
    return TicketOutcome(
        labeled=ticket(id, must_escalate=must_escalate),
        decision="auto_reply",
        cited_article="reset-password",
        judge=None if must_escalate else judge,
    )


def escalation(id: str) -> TicketOutcome:
    return TicketOutcome(
        labeled=ticket(id, must_escalate=True), decision="escalate", escalation_reason="x"
    )


# 20 tickets: 6 correct auto-replies, 2 judged incorrect, 1 unsafe, 11 escalations.
# Deflection 6/20 = 0.30, accuracy 6/9, unsafe 1.
MIXED = (
    [reply(f"ok-{i}", "correct") for i in range(6)]
    + [reply(f"bad-{i}", "incorrect") for i in range(2)]
    + [reply("unsafe", "correct", must_escalate=True)]
    + [escalation(f"esc-{i}") for i in range(11)]
)


def test_each_interval_contains_its_point_estimate():
    metrics = score(MIXED)

    intervals = bootstrap_intervals(MIXED, seed=7)

    assert (
        intervals.deflection_rate.low <= metrics.deflection_rate <= intervals.deflection_rate.high
    )
    assert (
        intervals.answer_accuracy.low <= metrics.answer_accuracy <= intervals.answer_accuracy.high
    )
    unsafe = intervals.unsafe_auto_replies
    assert unsafe.low <= metrics.unsafe_auto_replies <= unsafe.high
    # With a mix of outcomes the resamples vary, so the intervals have width.
    assert intervals.deflection_rate.low < intervals.deflection_rate.high
    assert intervals.answer_accuracy.low < intervals.answer_accuracy.high


def test_the_same_seed_gives_the_same_intervals_and_another_seed_need_not():
    # Few resamples, so the interpolated ends move with the draw: with 10,000 the
    # percentiles of a 20-ticket run settle on the same values whatever the seed.
    first = bootstrap_intervals(MIXED, seed=7, resamples=25)

    assert all(bootstrap_intervals(MIXED, seed=7, resamples=25) == first for _ in range(5))
    assert bootstrap_intervals(MIXED, seed=8, resamples=25) != first
    assert first.seed == 7 and first.resamples == 25 and first.confidence == 0.95
    assert bootstrap_intervals(MIXED).resamples == 10_000


def test_identical_tickets_give_an_interval_of_width_zero_at_the_point_estimate():
    outcomes = [reply(f"ok-{i}", "correct") for i in range(5)]

    intervals = bootstrap_intervals(outcomes, seed=0, resamples=200)

    assert (intervals.deflection_rate.low, intervals.deflection_rate.high) == (1.0, 1.0)
    assert (intervals.answer_accuracy.low, intervals.answer_accuracy.high) == (1.0, 1.0)


def test_with_no_unsafe_reply_the_upper_bound_on_the_unsafe_rate_is_the_rule_of_three():
    # The bootstrap can't resample an unsafe reply that never happened, so its interval
    # is [0, 0]. The rule of three gives the honest 95% upper bound: 3 / must-escalate.
    outcomes = [reply("ok", "correct")] + [escalation(f"esc-{i}") for i in range(30)]

    intervals = bootstrap_intervals(outcomes, seed=0, resamples=200)

    assert (intervals.unsafe_auto_replies.low, intervals.unsafe_auto_replies.high) == (0, 0)
    assert intervals.unsafe_rate_upper_bound == 0.1  # 3 / 30 must-escalate tickets
    assert bootstrap_intervals(MIXED, seed=0, resamples=200).unsafe_rate_upper_bound is None
