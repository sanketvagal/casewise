"""The insights report: clustering, labeling, ordering, report contents and the gap score."""

import json
import random

import pytest

from casewise import ScriptedGateway, Settings
from casewise.evaluate import LabeledTicket
from casewise.insights import EscalatedTicket, gap_score, insights, report_markdown
from casewise.triage import Ticket
from casewise.tune import HeldOutTickets
from paths import FIXTURE_KB

WEEK_1 = "2026-10-06T09:00:00Z"
WEEK_3 = "2026-10-20T09:00:00Z"

DIMENSIONS = 8
CENTERS = {
    "invoice": 0,  # 5 tickets
    "fax": 1,  # 4 tickets
    "printer": 2,  # 3 tickets
}
OUTLIER_AXIS = 5


def _vector(axis: int, rng: random.Random) -> list[float]:
    """A point close to one axis: tight within a group, far from every other group."""
    return [(1.0 if i == axis else 0.0) + rng.uniform(-0.02, 0.02) for i in range(DIMENSIONS)]


def _world(sizes=(("invoice", 5), ("fax", 4), ("printer", 3)), outlier=True):
    """Escalated tickets in separated groups, and the scripted embeddings that place them.

    Each ticket's subject is a unique token (``invoice-1`` ...), so it gets its own vector.
    """
    rng = random.Random(0)
    tickets, embeddings = [], {}
    for word, size in sizes:
        for n in range(1, size + 1):
            token = f"{word}-{n}"
            tickets.append(_escalated(token, f"Problem with my {word}"))
            embeddings[f"[{token}]"] = _vector(CENTERS[word], rng)
    if outlier:
        tickets.append(_escalated("lonely-1", "Something unrelated"))
        embeddings["[lonely-1]"] = _vector(OUTLIER_AXIS, rng)
    return tickets, embeddings


def _escalated(token, body, *, reason="retrieval_threshold: too far", timestamp=WEEK_1):
    return EscalatedTicket(
        id=token,
        ticket=Ticket(subject=f"[{token}]", body=body, timestamp=timestamp),
        escalation_reason=reason,
    )


def _label(messages) -> str:
    """Name a group after the first group word its tickets mention."""
    text = messages[-1]["content"]
    word = next(w for w in ("invoice", "fax", "printer", "unrelated") if f"my {w}" in text)
    if word == "fax":
        return json.dumps(
            {
                "name": "Fax sending fails",
                "summary": "Faxes don't go out. It started this week.",
                "label": "product_defect",
                "recommended_action": "Engineering should check the fax integration.",
                "proposed_article_title": None,
            }
        )
    return json.dumps(
        {
            "name": f"How to manage {word}s",
            "summary": f"Customers ask how to manage {word}s. No article covers it.",
            "label": "kb_gap",
            "recommended_action": f"Write a help article about {word}s.",
            "proposed_article_title": f"Managing {word}s",
        }
    )


def _settings(tmp_path) -> Settings:
    return Settings(trace_dir=tmp_path / "traces", cache_dir=tmp_path / "cache", kb_dir=FIXTURE_KB)


def _run(tmp_path, tickets, embeddings, label=_label):
    gateway = ScriptedGateway(chat_replies={"cluster_label": label}, embeddings=embeddings)
    return insights(tickets, gateway=gateway, settings=_settings(tmp_path))


# --- Clustering -------------------------------------------------------------------


def test_separated_groups_become_clusters_ordered_by_volume(tmp_path):
    tickets, embeddings = _world()

    report = _run(tmp_path, tickets, embeddings)

    assert [sorted(c.ticket_ids) for c in report.clusters] == [
        [f"invoice-{n}" for n in range(1, 6)],
        [f"fax-{n}" for n in range(1, 5)],
        [f"printer-{n}" for n in range(1, 4)],
    ]
    assert [c.label.name for c in report.clusters] == [
        "How to manage invoices",
        "Fax sending fails",
        "How to manage printers",
    ]
    assert report.escalated == 13


def test_a_ticket_like_no_other_is_left_unclustered(tmp_path):
    tickets, embeddings = _world()

    report = _run(tmp_path, tickets, embeddings)

    assert report.unclustered == ["lonely-1"]
    assert "`lonely-1`" in report_markdown(report).split("## Not in any group")[1]


def test_the_result_does_not_depend_on_input_order(tmp_path):
    tickets, embeddings = _world()
    shuffled = tickets[:]
    random.Random(1).shuffle(shuffled)

    first = _run(tmp_path, tickets, embeddings)
    second = _run(tmp_path, shuffled, embeddings)

    assert first.model_dump() == second.model_dump()


def test_too_few_tickets_to_cluster_are_all_unclustered(tmp_path):
    tickets, embeddings = _world(sizes=(("invoice", 2),), outlier=False)

    report = _run(tmp_path, tickets, embeddings)

    assert report.clusters == []
    assert report.unclustered == ["invoice-1", "invoice-2"]


# --- Report contents --------------------------------------------------------------


def test_every_cluster_section_has_all_its_parts(tmp_path):
    tickets, embeddings = _world()

    markdown = report_markdown(_run(tmp_path, tickets, embeddings))

    sections = markdown.split("\n## ")[1:-1]  # the last section is the unclustered list
    assert len(sections) == 3
    for section in sections:
        assert section.splitlines()[0].endswith(" tickets)")
        for part in ("**Likely cause:**", "**Summary:**", "**Recommended action:**",
                     "**Escalated by:**", "**Example tickets:**"):  # fmt: skip
            assert part in section
        examples = [line for line in section.splitlines() if line.startswith("- `")]
        assert len(examples) == 3
    assert "**Article to write:** Managing invoices" in sections[0]
    assert "**Likely cause:** product defect" in sections[1]
    assert "**Article to write:**" not in sections[1]


def test_a_cluster_counts_the_reasons_its_tickets_were_escalated(tmp_path):
    tickets, embeddings = _world()
    tickets[0] = tickets[0].model_copy(
        update={"escalation_reason": "safety_rule:billing_dispute: matched 'refund'"}
    )

    report = _run(tmp_path, tickets, embeddings)

    assert report.clusters[0].reasons == {
        "retrieval_threshold": 4,
        "safety_rule:billing_dispute": 1,
    }
    assert "no close article 4, safety rule `billing_dispute` 1" in report_markdown(report)


def test_the_labeler_is_shown_the_knowledge_base_titles(tmp_path):
    tickets, embeddings = _world()
    prompts = []

    def label(messages):
        prompts.append(messages[-1]["content"])
        return _label(messages)

    _run(tmp_path, tickets, embeddings, label=label)

    assert prompts and all("- Reset a staff member's password" in p for p in prompts)


def test_a_cluster_with_no_valid_label_is_still_reported_for_a_human(tmp_path):
    tickets, embeddings = _world()

    report = _run(tmp_path, tickets, embeddings, label=lambda messages: "not json")

    assert all(c.label is None and c.label_error for c in report.clusters)
    section = report_markdown(report).split("\n## ")[1]
    assert section.startswith("1. Unnamed group (5 tickets)")
    assert "label it by hand" in section
    assert len([line for line in section.splitlines() if line.startswith("- `")]) == 3


def test_a_gap_label_must_propose_an_article(tmp_path):
    tickets, embeddings = _world()
    no_title = json.dumps(
        {"name": "n", "summary": "s", "label": "kb_gap", "recommended_action": "a",
         "proposed_article_title": None}
    )  # fmt: skip

    report = _run(tmp_path, tickets, embeddings, label=lambda messages: no_title)

    assert "proposed_article_title is required" in report.clusters[0].label_error


# --- Weeks 1-2 only ---------------------------------------------------------------


def test_insights_refuses_a_weeks_3_4_ticket_before_any_model_call(tmp_path):
    tickets, _ = _world()
    tickets.append(_escalated("late-1", "later", timestamp=WEEK_3))

    with pytest.raises(HeldOutTickets, match="Insights only uses weeks 1-2.*late-1"):
        insights(tickets, gateway=ScriptedGateway(), settings=_settings(tmp_path))


# --- The gap score ----------------------------------------------------------------


def _labeled(id: str, topic: str) -> LabeledTicket:
    return LabeledTicket(
        id=id,
        ticket=Ticket(subject=id, body="x", timestamp=WEEK_1),
        topic=topic,
        intent="other",
        answering_article=None,
        must_escalate=True,
        escalation_reason="no_answer",
    )


def test_the_gap_score_counts_gap_clusters_whose_majority_topic_is_a_gap(tmp_path):
    tickets, embeddings = _world()
    report = _run(tmp_path, tickets, embeddings)
    topics = {
        **{f"invoice-{n}": "invoicing" for n in range(1, 5)},
        "invoice-5": "something-else",
        **{f"fax-{n}": "faxing" for n in range(1, 5)},
        **{f"printer-{n}": "printing" for n in range(1, 4)},
        "lonely-1": "loneliness",
    }
    labeled = [_labeled(id, topic) for id, topic in topics.items()]

    score = gap_score(report, labeled, gaps=["invoicing", "faxing", "loneliness"])

    # invoices: a gap cluster on a gap (found). printers: a gap cluster on a covered
    # topic (a false gap). faxes: on a gap, but labeled a defect, so not found.
    assert score.found == ["invoicing"]
    assert score.missed == ["faxing", "loneliness"]
    assert score.recall == pytest.approx(1 / 3, abs=1e-3)
    assert (score.gap_clusters, score.gap_clusters_on_a_gap) == (2, 1)
    assert score.precision == 0.5
    assert score.clusters[0].majority_topic == "invoicing"
    assert score.clusters[0].majority_share == 0.8


def test_the_gap_score_has_no_precision_when_nothing_is_labeled_a_gap(tmp_path):
    tickets, embeddings = _world()
    report = _run(tmp_path, tickets, embeddings, label=lambda messages: "not json")

    score = gap_score(report, [], gaps=["invoicing"])

    assert score.precision is None
    assert score.recall == 0.0
