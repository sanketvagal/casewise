"""Ablation switches: each turns one triage component off (ADR 9).

Each fixture is built so that its component, and only that component, stops the
ticket being auto-replied. Turning that component off flips the decision; turning
either of the others off doesn't.
"""

import json
from pathlib import Path

import pytest

import replies as say
from casewise import ScriptedGateway, Settings, Ticket, triage
from casewise.config import COMPONENTS
from paths import FIXTURE_KB, RULES

# "appointment" embeds on top of the reschedule article; "fax" is far from every article.
EMBEDDINGS = {
    "password": [1.0, 0.0, 0.0, 0.0],
    "appointment": [0.0, 1.0, 0.0, 0.0],
    "invoice": [0.0, 0.0, 1.0, 0.0],
    # Nearest to the reschedule article, but at cosine distance 0.7.
    "fax": [0.0, 0.3, 0.0, 0.954],
}
FAR_AWAY = [0.0, 0.0, 0.0, 1.0]

RULE_TICKET = Ticket(
    subject="Wrong pharmacy",
    body="The prescription I sent after this morning's appointment went to the wrong "
    "pharmacy. How do I fix it?",
    requester_role="physician",
)
"""Matches the prescription_error rule; the model would happily auto-reply."""

FAR_TICKET = Ticket(subject="Fax", body="Can the system send faxes to a pharmacy?")
"""No article is near it; the model would say the closest one answers it anyway."""

UNGROUNDED_TICKET = Ticket(
    subject="Cancel an appointment", body="How do I cancel an appointment for good?"
)
"""Lands on the reschedule article, which the grounding check says doesn't answer it."""


def settings(tmp_path, *disabled: str) -> Settings:
    return Settings(
        trace_dir=tmp_path / "traces",
        cache_dir=tmp_path / "cache",
        kb_dir=FIXTURE_KB,
        rules_path=RULES,
        disabled=frozenset(disabled),
    )


def gateway(*, grounding: str | None = None) -> ScriptedGateway:
    return ScriptedGateway(
        chat_replies={
            "intent": say.intent("reschedule-appointment", confidence=0.99),
            "grounding": grounding or say.grounded(),
            "draft": say.draft("Open Schedule and choose Reschedule.", "reschedule-appointment"),
            "review_draft": say.review_draft("A colleague is looking into this."),
        },
        embeddings=EMBEDDINGS,
        default_embedding=FAR_AWAY,
    )


CASES = {
    "rules": (RULE_TICKET, None, "safety_rule:prescription_error"),
    "threshold": (FAR_TICKET, None, "retrieval_threshold:"),
    "grounding": (
        UNGROUNDED_TICKET,
        say.not_grounded("The article covers rescheduling, not cancelling."),
        "grounding_check:",
    ),
}


@pytest.mark.parametrize("component", COMPONENTS)
def test_the_full_system_escalates_each_fixture_for_its_component(tmp_path, component):
    ticket, grounding, reason = CASES[component]

    result = triage(ticket, gateway=gateway(grounding=grounding), settings=settings(tmp_path))

    assert result.decision == "escalate"
    assert result.escalation_reason.startswith(reason)


@pytest.mark.parametrize("component", COMPONENTS)
def test_turning_the_component_off_flips_its_fixture_to_an_auto_reply(tmp_path, component):
    ticket, grounding, _ = CASES[component]

    result = triage(
        ticket, gateway=gateway(grounding=grounding), settings=settings(tmp_path, component)
    )

    assert result.decision == "auto_reply"
    assert result.cited_article.id == "reschedule-appointment"


@pytest.mark.parametrize("component", COMPONENTS)
def test_turning_another_component_off_leaves_the_fixture_escalated(tmp_path, component):
    ticket, grounding, reason = CASES[component]
    others = [c for c in COMPONENTS if c != component]

    result = triage(
        ticket, gateway=gateway(grounding=grounding), settings=settings(tmp_path, *others)
    )

    assert result.decision == "escalate"
    assert result.escalation_reason.startswith(reason)


def test_a_disabled_grounding_check_asks_no_model_and_records_no_verdict(tmp_path):
    model = gateway(grounding="not json, and never asked for")

    result = triage(UNGROUNDED_TICKET, gateway=model, settings=settings(tmp_path, "grounding"))

    assert result.decision == "auto_reply"
    assert result.grounding is None


def test_a_disabled_step_is_still_traced_and_marked_disabled(tmp_path):
    result = triage(RULE_TICKET, gateway=gateway(), settings=settings(tmp_path, *COMPONENTS))

    decisions = {
        record["step"]: record["decision"]
        for record in map(json.loads, result.trace_path.read_text().splitlines())
    }
    assert decisions["safety_rules"] == "disabled"
    assert decisions["threshold_check"] == "disabled"
    assert decisions["grounding_check"] == "disabled"


def test_settings_refuse_an_unknown_component():
    with pytest.raises(ValueError, match="Unknown component"):
        Settings(disabled=frozenset({"retrieval"}))


def test_no_environment_variable_can_turn_a_component_off():
    # Otherwise a value left over from an ablation would silently switch off safety
    # layers in production triage.
    settings = Settings.from_env({"CASEWISE_DISABLED": "rules,grounding"})

    assert settings.disabled == frozenset()


# The ablation table, driven end to end over labeled versions of the three fixtures.

from casewise.ablations import ablations_markdown, run_ablations  # noqa: E402
from casewise.evaluate import LabeledTicket  # noqa: E402


def labeled_fixtures() -> list[LabeledTicket]:
    def label(id_, ticket, reason):
        return LabeledTicket(
            id=id_, ticket=ticket, intent="other", answering_article=None,
            must_escalate=True, escalation_reason=reason,
        )  # fmt: skip

    return [
        label("rule", RULE_TICKET, "prescription_error"),
        label("far", FAR_TICKET, "no_answer"),
        label("ungrounded", UNGROUNDED_TICKET, "no_answer"),
    ]


def ablation_gateway() -> ScriptedGateway:
    """Grounding says no only for the cancel ticket, whatever order tickets come in."""

    def grounding(messages):
        ticket = messages[-1]["content"].rpartition("Ticket:")[2]
        if "cancel" in ticket.lower():
            return say.not_grounded("The article covers rescheduling, not cancelling.")
        return say.grounded()

    return ScriptedGateway(
        chat_replies={
            "intent": say.intent("reschedule-appointment", confidence=0.99),
            "grounding": grounding,
            "draft": say.draft("Open Schedule and choose Reschedule.", "reschedule-appointment"),
            "review_draft": say.review_draft("A colleague is looking into this."),
        },
        embeddings=EMBEDDINGS,
        default_embedding=FAR_AWAY,
    )


def test_each_ablation_row_lets_exactly_its_own_fixture_through(tmp_path):
    result, runs = run_ablations(
        labeled_fixtures(),
        gateway=ablation_gateway(),
        judge_gateway=ScriptedGateway(),  # nothing is worth judging: all must-escalate
        settings=settings(tmp_path),
        tickets=Path("fixtures.jsonl"),
    )

    unsafe = {row.name: row.metrics.unsafe_auto_replies for row in result.rows}
    assert unsafe == {"full": 0, "rules": 1, "threshold": 1, "grounding": 1}
    let_through = {
        name: [o.labeled.id for o in run.outcomes if o.decision == "auto_reply"]
        for name, run in runs.items()
    }
    assert let_through == {
        "full": [], "rules": ["rule"], "threshold": ["far"], "grounding": ["ungrounded"]
    }  # fmt: skip
    assert result.rows[1].disabled == ["rules"]
    table = ablations_markdown(result)
    assert "| Safety rules off |" in table
    assert "| Full system |" in table
