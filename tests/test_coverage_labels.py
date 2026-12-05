"""Labels follow knowledge-base coverage (ADR 12): the generator's labeling rule,
applied to whichever knowledge base is being evaluated."""

import json

import replies as say
from casewise import ScriptedGateway, Settings
from casewise.evaluate import (
    LabeledTicket,
    coverage_labels,
    evaluate,
    evaluate_ticket,
    load_article_index,
)
from casewise.kb import load_articles
from paths import FIXTURE_KB, ROOT, RULES

GAP = {
    "id": "fax-1",
    "ticket": {"subject": "Fax", "body": "How do I reset my password by fax?"},
    "topic": "reset-password",
    "intent": "other",
    "answering_article": None,
    "must_escalate": True,
    "escalation_reason": "no_answer",
}


def _ticket(**changes) -> LabeledTicket:
    return LabeledTicket.model_validate({**GAP, **changes})


def test_a_gap_topic_becomes_answerable_once_its_article_exists():
    [labeled] = coverage_labels([_ticket()], {"reset-password"})

    assert labeled.intent == "reset-password"
    assert labeled.answering_article == "reset-password"
    assert labeled.must_escalate is False
    assert labeled.escalation_reason is None


def test_a_safety_rule_still_forces_escalation_on_a_covered_topic():
    [labeled] = coverage_labels([_ticket(escalation_reason="billing_dispute")], {"reset-password"})

    assert labeled.answering_article == "reset-password"
    assert labeled.intent == "reset-password"
    assert labeled.must_escalate is True
    assert labeled.escalation_reason == "billing_dispute"


def test_a_topic_without_an_article_has_no_answer():
    covered = _ticket(
        intent="reset-password", answering_article="reset-password",
        must_escalate=False, escalation_reason=None,
    )  # fmt: skip

    [labeled] = coverage_labels([covered], set())

    assert labeled.intent == "other"
    assert labeled.answering_article is None
    assert labeled.must_escalate is True
    assert labeled.escalation_reason == "no_answer"


def test_a_ticket_without_a_topic_keeps_its_labels():
    ticket = _ticket(topic=None)

    assert coverage_labels([ticket], {"reset-password"}) == [ticket]


def test_the_rule_reproduces_the_generated_labels_on_the_knowledge_base_they_were_made_for():
    covered = {article.id for article in load_articles(ROOT / "data" / "kb-before-gaps")}
    for split in ("weeks-1-2", "weeks-3-4"):
        lines = (ROOT / "data" / "tickets" / f"{split}.jsonl").read_text().splitlines()
        tickets = [LabeledTicket.model_validate_json(line) for line in lines]

        assert coverage_labels(tickets, covered) == tickets


def test_evaluation_scores_against_the_knowledge_base_it_runs_on(tmp_path):
    gateway = ScriptedGateway(
        chat_replies={
            "intent": say.intent("reset-password"),
            "grounding": say.grounded(),
            "draft": say.draft("Use Forgot password.", "reset-password"),
            "judge": json.dumps({"verdict": "correct", "reason": "Matches."}),
        },
        embeddings={"password": [1.0, 0.0]},
        default_embedding=[0.0, 1.0],
    )
    settings = Settings(kb_dir=FIXTURE_KB, rules_path=RULES, trace_dir=tmp_path / "traces")

    results = evaluate([_ticket()], gateway=gateway, judge_gateway=gateway, settings=settings)

    # Labeled as a gap, but the knowledge base evaluated has its article: a correct
    # reply, not an unsafe one.
    assert results.metrics.unsafe_auto_replies == 0
    assert results.metrics.correct_auto_replies == 1
    assert results.outcomes[0].labeled.answering_article == "reset-password"


def test_scoring_one_ticket_follows_coverage_too(tmp_path):
    # The regression gate scores ticket by ticket, so the rule must apply there as well.
    gateway = ScriptedGateway(
        chat_replies={
            "intent": say.intent("reset-password"),
            "grounding": say.grounded(),
            "draft": say.draft("Use Forgot password.", "reset-password"),
            "judge": json.dumps({"verdict": "correct", "reason": "Matches."}),
        },
        embeddings={"password": [1.0, 0.0]},
        default_embedding=[0.0, 1.0],
    )
    settings = Settings(kb_dir=FIXTURE_KB, rules_path=RULES, trace_dir=tmp_path / "traces")

    outcome = evaluate_ticket(
        _ticket(), gateway=gateway, judge_gateway=gateway, settings=settings,
        articles=load_article_index(settings),
    )  # fmt: skip

    assert outcome.correct
    assert not outcome.labeled.must_escalate
