"""Closing the gaps the insights report names (ADR 12), through a scripted writer."""

import json

from casewise import ScriptedGateway, Settings
from casewise.gaps import close_gaps, write_knowledge_base
from casewise.generate import ProductSpec
from casewise.insights import Cluster, ClusterLabel, EscalatedTicket, InsightsReport
from casewise.kb import Article, load_articles
from casewise.triage import Ticket

AREAS = ("scheduling", "e-prescribing", "lab-orders-results", "billing",
         "patient-portal", "account-admin")  # fmt: skip
SPEC = ProductSpec.model_validate(
    {
        "summary": "Practice-management software for clinics.",
        "topics": [
            {
                "id": f"{area}-{i}",
                "area": area,
                "title": f"Do {area} task {i}",
                "description": f"Customers ask how to do {area} task {i}.",
            }
            for area in AREAS
            for i in range(1, 8)
        ],  # fmt: skip
    },
    context={"topic_count": 42},
)
BASE = [Article(id="billing-1", title="Billing task one", body="1. Go to **Billing**.")]


def cluster(name: str, label: str = "kb_gap") -> Cluster:
    example = EscalatedTicket(
        id=f"{name}-1",
        ticket=Ticket(subject=f"About {name}", body=f"How do I {name}?"),
        escalation_reason="retrieval_threshold: no close article",
    )
    return Cluster(
        ticket_ids=[example.id] * 3,
        examples=[example],
        reasons={"retrieval_threshold": 3},
        label=ClusterLabel(
            name=name,
            summary=f"Customers can't {name}.",
            label=label,
            recommended_action="Write an article." if label == "kb_gap" else "Fix the bug.",
            proposed_article_title=f"How to {name}" if label == "kb_gap" else None,
        ),
    )


def report(*clusters: Cluster) -> InsightsReport:
    return InsightsReport(
        escalated=sum(c.size for c in clusters), clusters=list(clusters), unclustered=[],
        min_cluster_size=3, chat_model="m", embedding_model="e",
    )  # fmt: skip


def writer(topics: list[str], seen: list | None = None) -> ScriptedGateway:
    """A writer that picks ``topics`` in order and writes a titled article or section."""
    chosen = iter(topics)

    def choose(messages):
        if seen is not None:
            seen.append(messages)
        return json.dumps({"topic": next(chosen), "reason": "It fits."})

    return ScriptedGateway(
        chat_replies={
            "gap_topic": choose,
            "kb_article": json.dumps({"title": "A new article", "body": "1. Click **Go**."}),
            "kb_section": json.dumps({"heading": "When it fails", "body": "Click **Retry**."}),
        }
    )


def test_a_gap_on_a_topic_without_an_article_gets_a_new_article_named_for_the_topic():
    closing, articles = close_gaps(
        report(cluster("send faxes"), cluster("broken export", label="product_defect")),
        SPEC, BASE, gateway=writer(["patient-portal-3"]), settings=Settings(),
    )  # fmt: skip

    by_id = {a.id: a for a in articles}
    assert set(by_id) == {"billing-1", "patient-portal-3"}
    assert by_id["patient-portal-3"].title == "A new article"
    assert by_id["billing-1"] == BASE[0]
    [written] = closing.articles
    assert (written.topic, written.action) == ("patient-portal-3", "new")
    assert written.cluster == "send faxes"
    assert closing.skipped == ["broken export"]  # a product defect gets no article


def test_a_gap_on_a_topic_with_an_article_extends_it_and_keeps_its_id_and_title():
    closing, articles = close_gaps(
        report(cluster("bill twice")), SPEC, BASE,
        gateway=writer(["billing-1"]), settings=Settings(),
    )  # fmt: skip

    [article] = articles
    assert (article.id, article.title) == ("billing-1", "Billing task one")
    assert article.body == "1. Go to **Billing**.\n\n### When it fails\n\nClick **Retry**."
    assert closing.articles[0].action == "extended"


def test_a_later_cluster_on_a_topic_written_this_run_extends_that_article():
    closing, articles = close_gaps(
        report(cluster("send faxes"), cluster("fax cover pages")), SPEC, BASE,
        gateway=writer(["patient-portal-3", "patient-portal-3"]), settings=Settings(),
    )  # fmt: skip

    assert [a.action for a in closing.articles] == ["new", "extended"]
    new = next(a for a in articles if a.id == "patient-portal-3")
    assert new.body.endswith("### When it fails\n\nClick **Retry**.")


def test_the_writer_chooses_among_every_spec_topic_seeing_the_cluster_and_existing_articles():
    seen = []
    close_gaps(report(cluster("send faxes")), SPEC, BASE,
               gateway=writer(["patient-portal-3"], seen), settings=Settings())  # fmt: skip

    prompt = "\n".join(m["content"] for m in seen[0])
    assert all(topic.id in prompt for topic in SPEC.topics)
    assert "Billing task one" in prompt
    assert "How to send faxes" in prompt and "How do I send faxes?" in prompt


def test_a_topic_outside_the_spec_is_refused_and_asked_again():
    closing, _ = close_gaps(
        report(cluster("send faxes")), SPEC, BASE,
        gateway=writer(["made-up-topic", "patient-portal-3"]), settings=Settings(),
    )  # fmt: skip

    assert closing.articles[0].topic == "patient-portal-3"


def test_the_knowledge_base_is_rewritten_from_the_closing_articles(tmp_path):
    (tmp_path / "stale.md").write_text("# Stale\n\nGone.\n")

    write_knowledge_base([*BASE, Article(id="new-one", title="New", body="Body.")], tmp_path)

    assert sorted(p.name for p in tmp_path.glob("*.md")) == ["billing-1.md", "new-one.md"]
    assert load_articles(tmp_path)[0] == BASE[0]


def test_an_unlabeled_cluster_is_skipped():
    unlabeled = cluster("mystery").model_copy(update={"label": None, "label_error": "bad"})

    closing, articles = close_gaps(
        report(unlabeled), SPEC, BASE, gateway=writer([]), settings=Settings()
    )

    assert closing.articles == [] and articles == BASE
