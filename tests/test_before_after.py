"""The before-and-after comparison of two evaluation runs on the same tickets (ADR 12)."""

from casewise.before_after import before_after, before_after_markdown, paired_change
from casewise.evaluate import LabeledTicket, TicketOutcome, results_from
from casewise.gaps import ClosedGap, GapClosing
from casewise.triage import Ticket


def outcome(id: str, topic: str, *, correct: bool, gap: bool = False) -> TicketOutcome:
    labeled = LabeledTicket(
        id=id,
        ticket=Ticket(subject=id, body=id),
        topic=topic,
        intent="other" if gap else topic,
        answering_article=None if gap else topic,
        must_escalate=gap,
        escalation_reason="no_answer" if gap else None,
    )
    if not correct:
        return TicketOutcome(labeled=labeled, decision="escalate", escalation_reason="x")
    return TicketOutcome(
        labeled=labeled, decision="auto_reply", cited_article=topic, judge="correct"
    )


BEFORE = [
    outcome("t1", "faxes", correct=False, gap=True),
    outcome("t2", "faxes", correct=False, gap=True),
    outcome("t3", "billing", correct=True),
    outcome("t4", "billing", correct=False),
]
AFTER = [
    outcome("t1", "faxes", correct=True),
    outcome("t2", "faxes", correct=False),
    outcome("t3", "billing", correct=True),
    outcome("t4", "billing", correct=True),
]
CLOSING = GapClosing(
    articles=[
        ClosedGap(
            cluster="Faxing",
            cluster_size=5,
            proposed_title="Faxes",
            topic="faxes",
            action="new",
            article_title="Send faxes",
            reason="r",
        ),
        ClosedGap(
            cluster="Billing",
            cluster_size=3,
            proposed_title="Bills",
            topic="billing",
            action="extended",
            article_title="Billing",
            reason="r",
        ),
    ],
    skipped=[],
    generator_model="g",
)


def test_a_change_every_resample_agrees_on_has_an_interval_that_excludes_zero():
    change, interval = paired_change(BEFORE * 25, AFTER * 25, resamples=2000)

    assert change == 0.5
    assert 0 < interval.low <= 0.5 <= interval.high


def test_no_change_has_a_zero_interval():
    change, interval = paired_change(BEFORE, BEFORE, resamples=500)

    assert change == 0 and interval.low == interval.high == 0


def test_runs_must_cover_the_same_tickets_in_the_same_order():
    try:
        paired_change(BEFORE, list(reversed(AFTER)))
    except ValueError as error:
        assert "same tickets" in str(error)
    else:
        raise AssertionError("expected a ValueError")


def test_each_article_reports_what_it_answered_before_and_after_and_whether_it_was_a_gap():
    result = before_after(
        results_from(BEFORE), results_from(AFTER), CLOSING,
        gaps=["faxes", "other-gap"], gaps_found=["faxes"], tickets="t.jsonl",
        before_kb="a", after_kb="b", resamples=200,
    )  # fmt: skip

    rows = {row.topic: row for row in result.articles}
    assert (rows["faxes"].answered_before, rows["faxes"].answered_after) == (0, 1)
    assert rows["faxes"].simulated_gap and not rows["billing"].simulated_gap
    assert (rows["billing"].answered_before, rows["billing"].answered_after) == (1, 2)
    assert result.gaps_written == ["faxes"]
    assert result.before.metrics.deflection_rate == 0.25
    assert result.after.metrics.deflection_rate == 0.75
    assert result.unsafe_after == []

    report = before_after_markdown(result)
    assert "25.0%" in report and "75.0%" in report and "+50.0 points" in report
    assert "1 of 2 simulated gaps" in report  # found by the report


def test_unsafe_replies_after_are_listed():
    unsafe = TicketOutcome(
        labeled=BEFORE[0].labeled, decision="auto_reply", cited_article="billing", judge=None
    )
    after = [unsafe, *AFTER[1:]]

    result = before_after(
        results_from(BEFORE), results_from(after), CLOSING,
        gaps=["faxes"], gaps_found=[], tickets="t.jsonl", before_kb="a", after_kb="b",
        resamples=200,
    )  # fmt: skip

    assert result.unsafe_after == ["t1"]
    assert "`t1`" in before_after_markdown(result)
