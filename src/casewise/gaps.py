"""Closing the gaps the insights report names (ADR 12).

Every cluster the weeks 1-2 report labels a knowledge-base gap gets acted on, largest
first. The generator model (the one that wrote the original articles) picks the product
topic the cluster belongs under, from the whole product spec. A topic with no article
gets a new one, named for the topic and covering all of it; a topic with an article
gets a new section in it. Nothing here sees the list of simulated gaps or any weeks 3-4
ticket: the gaps are read only afterwards, to score the result.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from casewise.config import Settings
from casewise.gateway import ModelGateway
from casewise.generate import ARTICLE_PROMPT, ArticleText, ProductSpec, Topic, ask_structured
from casewise.insights import Cluster, InsightsReport
from casewise.kb import Article

CHOOSE_PROMPT = (
    "You maintain the knowledge base of the support site for a fictional clinical "
    "practice-management product. A support insights report found a recurring problem "
    "that customers could not get answered from the knowledge base. Choose the one product "
    "topic, from the product's topic list, that an article answering this problem belongs "
    "under. Some topics already have an article: if the problem belongs under one of "
    "those, choose it, and that article will be extended. Give the topic id exactly as "
    "listed."
)
SECTION_PROMPT = (
    "You maintain the knowledge base of the support site for a fictional clinical "
    "practice-management product. It has no brand name: never name it, and never name a "
    "real company, product or person. A support insights report found a recurring problem "
    "that the existing article below does not answer. Write one new section for that "
    "article that answers it for clinic staff: numbered steps with menu paths in bold "
    "(like **Settings > Staff**), the limits or conditions that apply, and what to do if "
    "it doesn't work. Invent plausible specifics, consistent with the article. The body is "
    "Markdown, 60 to 180 words, with no heading of its own."
)
NEW_ARTICLE_NOTE = (
    "The article must answer the whole topic, and must also cover the recurring problem "
    "the insights report found under it."
)


class TopicChoice(BaseModel):
    model_config = ConfigDict(title="gap_topic", extra="forbid")

    topic: str = Field(description="The id of the product topic the article belongs under")
    reason: str = Field(min_length=1)

    @field_validator("topic")
    @classmethod
    def _a_spec_topic(cls, value: str, info: ValidationInfo) -> str:
        topics = (info.context or {}).get("topics")
        if topics is not None and value not in topics:
            raise ValueError("must be one of the listed topic ids")
        return value


class ArticleSection(BaseModel):
    model_config = ConfigDict(title="kb_section", extra="forbid")

    heading: str = Field(min_length=1)
    body: str = Field(min_length=1, description="The section body in Markdown, no heading")


class ClosedGap(BaseModel):
    """What was written for one report cluster."""

    cluster: str
    cluster_size: int
    proposed_title: str | None
    topic: str
    action: Literal["new", "extended"]
    article_title: str
    reason: str
    """Why the writer chose this topic."""


class GapClosing(BaseModel):
    articles: list[ClosedGap]
    """In report order: largest cluster first."""
    skipped: list[str]
    """Clusters given no article: product defects, and clusters with no valid label."""
    generator_model: str


def close_gaps(
    report: InsightsReport,
    spec: ProductSpec,
    articles: Sequence[Article],
    *,
    gateway: ModelGateway,
    settings: Settings,
) -> tuple[GapClosing, list[Article]]:
    """Act on every gap cluster in ``report`` and return the record and the new knowledge
    base (``articles`` with the new and extended ones). Raises
    :class:`~casewise.generate.GenerationError` when a writing step stays invalid."""
    kb = {article.id: article for article in articles}
    topics = {topic.id: topic for topic in spec.topics}
    closed, skipped = [], []
    for cluster in report.clusters:
        if cluster.label is None or cluster.label.label != "kb_gap":
            skipped.append(cluster.label.name if cluster.label else "(no valid label)")
            continue
        choice = _choose(cluster, spec, kb, gateway, settings)
        topic = topics[choice.topic]
        if topic.id in kb:
            kb[topic.id] = _extend(kb[topic.id], cluster, topic, gateway, settings)
            action = "extended"
        else:
            kb[topic.id] = _new_article(cluster, topic, gateway, settings)
            action = "new"
        closed.append(
            ClosedGap(
                cluster=cluster.label.name,
                cluster_size=cluster.size,
                proposed_title=cluster.label.proposed_article_title,
                topic=topic.id,
                action=action,
                article_title=kb[topic.id].title,
                reason=choice.reason,
            )
        )
    record = GapClosing(articles=closed, skipped=skipped, generator_model=settings.generator_model)
    return record, sorted(kb.values(), key=lambda a: a.id)


def _problem(cluster: Cluster) -> dict:
    """What the report says about a cluster, as the writer is shown it."""
    assert cluster.label is not None
    return {
        "name": cluster.label.name,
        "summary": cluster.label.summary,
        "recommended_action": cluster.label.recommended_action,
        "proposed_article_title": cluster.label.proposed_article_title,
        "example_tickets": [
            {"subject": t.ticket.subject, "body": t.ticket.body} for t in cluster.examples
        ],
    }


def _choose(
    cluster: Cluster,
    spec: ProductSpec,
    kb: dict[str, Article],
    gateway: ModelGateway,
    settings: Settings,
) -> TopicChoice:
    user = json.dumps(
        {
            "problem": _problem(cluster),
            "product": spec.summary,
            "topics": [
                {**topic.model_dump(), "existing_article": kb[topic.id].title}
                if topic.id in kb
                else topic.model_dump()
                for topic in spec.topics
            ],
        },
        indent=1,
    )
    return ask_structured(
        gateway, settings.generator_model, CHOOSE_PROMPT, user, TopicChoice,
        settings.structured_output_retries, context={"topics": [t.id for t in spec.topics]},
    )  # fmt: skip


def _new_article(
    cluster: Cluster, topic: Topic, gateway: ModelGateway, settings: Settings
) -> Article:
    user = json.dumps({"topic": topic.model_dump(), "problem": _problem(cluster)}, indent=1)
    text = ask_structured(
        gateway, settings.generator_model, f"{ARTICLE_PROMPT} {NEW_ARTICLE_NOTE}", user,
        ArticleText, settings.structured_output_retries,
    )  # fmt: skip
    return Article(id=topic.id, title=text.title.strip(), body=text.body.strip())


def _extend(
    article: Article, cluster: Cluster, topic: Topic, gateway: ModelGateway, settings: Settings
) -> Article:
    user = json.dumps(
        {
            "topic": topic.model_dump(),
            "article": {"title": article.title, "body": article.body},
            "problem": _problem(cluster),
        },
        indent=1,
    )
    section = ask_structured(
        gateway, settings.generator_model, SECTION_PROMPT, user, ArticleSection,
        settings.structured_output_retries,
    )  # fmt: skip
    heading = section.heading.lstrip("#").strip()
    body = f"{article.body}\n\n### {heading}\n\n{section.body.strip()}"
    return article.model_copy(update={"body": body})


def write_knowledge_base(articles: Sequence[Article], kb_dir: Path) -> None:
    """Rewrite ``kb_dir`` to hold exactly ``articles``, one ``<id>.md`` each."""
    kb_dir.mkdir(parents=True, exist_ok=True)
    for stale in kb_dir.glob("*.md"):
        stale.unlink()
    for article in articles:
        (kb_dir / f"{article.id}.md").write_text(
            f"# {article.title}\n\n{article.body.strip()}\n", encoding="utf-8"
        )


def write_closing(closing: GapClosing, out_dir: Path) -> None:
    """Write ``articles.json`` and ``articles.md``: what each cluster led to."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "articles.json").write_text(closing.model_dump_json(indent=2) + "\n", "utf-8")
    (out_dir / "articles.md").write_text(closing_markdown(closing), encoding="utf-8")


def closing_markdown(closing: GapClosing) -> str:
    lines = [
        "# Articles written for the weeks 1–2 insights report",
        "",
        f"Every cluster the report labeled a knowledge-base gap, largest first. Topic chosen "
        f"and article written by `{closing.generator_model}` (ADR 12).",
        "",
        "| Cluster | Tickets | Topic | Action | Article |",
        "| --- | --- | --- | --- | --- |",
        *(
            f"| {c.cluster} | {c.cluster_size} | `{c.topic}` | {c.action} | {c.article_title} |"
            for c in closing.articles
        ),
        "",
    ]
    if closing.skipped:
        lines += ["Given no article: " + "; ".join(closing.skipped) + ".", ""]
    return "\n".join(lines)
