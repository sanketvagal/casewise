"""Insights: cluster escalated tickets into recurring problems and report them (ADR 11).

Escalated weeks 1-2 tickets are embedded through the gateway and clustered with HDBSCAN,
which needs no preset number of clusters. A model names and summarizes each cluster,
labels it as a likely knowledge-base gap or product defect, and recommends an action.
The report lists every cluster, largest first.

The gap score is separate: it compares the clusters with the simulated gaps, which only
the scorer may see. Nothing in :func:`insights` reads the labels or the gap list.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sklearn.cluster import HDBSCAN

from casewise import structured
from casewise.config import Settings
from casewise.evaluate import LabeledTicket
from casewise.gateway import ModelGateway
from casewise.kb import load_articles
from casewise.triage import Ticket, triage
from casewise.tune import refuse_held_out

MIN_CLUSTER_SIZE = 3
"""The fewest tickets we'd call a recurring problem. Chosen up front, never tuned
against the gap score (ADR 11)."""

EXAMPLES_PER_CLUSTER = 3
TICKETS_SHOWN_TO_LABELER = 10

LABEL_SYSTEM_PROMPT = (
    "You read a group of escalated support tickets for a clinical practice-management "
    "product. Support staff had to handle every one by hand. The tickets were grouped "
    "because they are similar. Write a short name for the problem they share and a "
    "two-sentence summary for Product and Engineering. Then label the likely cause: "
    "kb_gap when the product works but customers can't find how to do this, so a "
    "help-center article would let them help themselves; product_defect when the "
    "product itself seems broken or behaves wrongly. The help center's current articles "
    "are listed: an article on a related task does not cover this one. Recommend one "
    "concrete action. For kb_gap, give the title of the article that should be written "
    "in proposed_article_title; for product_defect, set it to null."
)


class EscalatedTicket(BaseModel):
    """A ticket triage escalated, and why."""

    id: str
    ticket: Ticket
    escalation_reason: str

    @property
    def text(self) -> str:
        """The text that is embedded: the same text triage embeds."""
        return f"{self.ticket.subject}\n\n{self.ticket.body}"


class ClusterLabel(BaseModel):
    """What the model says a cluster is about."""

    model_config = ConfigDict(title="cluster_label", extra="forbid")

    name: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    label: Literal["kb_gap", "product_defect"]
    recommended_action: str = Field(min_length=1)
    proposed_article_title: str | None = None

    @model_validator(mode="after")
    def _article_only_for_gaps(self) -> ClusterLabel:
        if self.label == "kb_gap" and not (self.proposed_article_title or "").strip():
            raise ValueError("proposed_article_title is required when label is kb_gap")
        if self.label == "product_defect" and self.proposed_article_title is not None:
            raise ValueError("proposed_article_title must be null when label is product_defect")
        return self


class Cluster(BaseModel):
    ticket_ids: list[str]
    """Members, most typical first (by HDBSCAN membership probability)."""
    examples: list[EscalatedTicket]
    reasons: dict[str, int]
    """How many members each escalation reason accounts for, most first."""
    label: ClusterLabel | None
    """``None`` when the model gave no valid label after its retries."""
    label_error: str | None = None

    @property
    def size(self) -> int:
        return len(self.ticket_ids)


class InsightsReport(BaseModel):
    escalated: int
    clusters: list[Cluster]
    """Largest first."""
    unclustered: list[str]
    """Escalated tickets that fell into no cluster (HDBSCAN noise)."""
    min_cluster_size: int
    chat_model: str
    embedding_model: str


def insights(
    escalated: Sequence[EscalatedTicket],
    *,
    gateway: ModelGateway,
    settings: Settings | None = None,
) -> InsightsReport:
    """Cluster escalated weeks 1-2 tickets and label each cluster through ``gateway``.

    Raises :class:`~casewise.tune.HeldOutTickets`, before any model call, if a ticket
    is undated or from weeks 3-4: the gaps insights finds are fixed and then measured
    on weeks 3-4, so it must never see them.
    """
    settings = settings or Settings()
    refuse_held_out([(t.id, t.ticket) for t in escalated], purpose="Insights")
    tickets = sorted(escalated, key=lambda t: t.id)  # the same input order every run
    groups, unclustered = _cluster(tickets, gateway, settings)
    titles = [article.title for article in load_articles(settings.kb_dir)]
    clusters = [_labeled_cluster(members, titles, gateway, settings) for members in groups]
    return InsightsReport(
        escalated=len(tickets),
        clusters=clusters,
        unclustered=[t.id for t in unclustered],
        min_cluster_size=MIN_CLUSTER_SIZE,
        chat_model=settings.chat_model,
        embedding_model=settings.embedding_model,
    )


def triage_escalations(
    labeled_tickets: Sequence[LabeledTicket],
    *,
    gateway: ModelGateway,
    settings: Settings | None = None,
) -> list[EscalatedTicket]:
    """Triage weeks 1-2 tickets and keep the escalated ones, as :func:`insights` takes
    them. Only each ticket's id and text reach triage: never its labels.

    Raises :class:`~casewise.tune.HeldOutTickets` before any model call, like
    :func:`insights`.
    """
    settings = settings or Settings()
    refuse_held_out([(t.id, t.ticket) for t in labeled_tickets], purpose="Insights")
    escalated = []
    for labeled in labeled_tickets:
        result = triage(labeled.ticket, gateway=gateway, settings=settings)
        if result.decision == "escalate":
            escalated.append(
                EscalatedTicket(
                    id=labeled.id,
                    ticket=labeled.ticket,
                    escalation_reason=result.escalation_reason or "",
                )
            )
    return escalated


def _cluster(
    tickets: list[EscalatedTicket], gateway: ModelGateway, settings: Settings
) -> tuple[list[list[EscalatedTicket]], list[EscalatedTicket]]:
    """Groups of members, largest first and most typical member first, plus the noise."""
    if len(tickets) < MIN_CLUSTER_SIZE:
        return [], list(tickets)
    vectors = np.array(gateway.embed(settings.embedding_model, [t.text for t in tickets]))
    # Unit vectors, so Euclidean distance ranks pairs exactly as cosine distance does.
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    vectors = vectors / np.where(norms == 0, 1, norms)
    model = HDBSCAN(min_cluster_size=MIN_CLUSTER_SIZE, metric="euclidean", copy=True).fit(vectors)
    members: dict[int, list[tuple[float, EscalatedTicket]]] = {}
    noise = []
    for ticket, label, probability in zip(
        tickets, model.labels_, model.probabilities_, strict=True
    ):
        if label < 0:
            noise.append(ticket)
        else:
            members.setdefault(int(label), []).append((float(probability), ticket))
    groups = [
        [t for _, t in sorted(group, key=lambda pair: (-pair[0], pair[1].id))]
        for group in members.values()
    ]
    groups.sort(key=lambda group: (-len(group), min(t.id for t in group)))
    return groups, noise


def _labeled_cluster(
    members: list[EscalatedTicket], titles: list[str], gateway: ModelGateway, settings: Settings
) -> Cluster:
    shown = "\n\n".join(
        f"Ticket {i}:\n{t.text}" for i, t in enumerate(members[:TICKETS_SHOWN_TO_LABELER], 1)
    )
    articles = "\n".join(f"- {title}" for title in titles)
    user = (
        f"Current help-center articles:\n{articles}\n\n"
        f"The group has {len(members)} tickets. The most typical ones:\n\n{shown}"
    )
    messages = [
        {
            "role": "system",
            "content": f"{LABEL_SYSTEM_PROMPT}\n\n{structured.output_instructions(ClusterLabel)}",
        },
        {"role": "user", "content": user},
    ]
    reply = structured.ask(
        gateway,
        settings.chat_model,
        messages,
        ClusterLabel,
        retries=settings.structured_output_retries,
    )
    return Cluster(
        ticket_ids=[t.id for t in members],
        examples=members[:EXAMPLES_PER_CLUSTER],
        reasons=dict(
            sorted(
                Counter(reason_category(t.escalation_reason) for t in members).items(),
                key=lambda item: (-item[1], item[0]),
            )
        ),
        label=reply.value,
        label_error=None if reply.value else reply.errors[-1],
    )


def reason_category(reason: str) -> str:
    """The step that escalated, with the rule id for a safety rule:
    ``safety_rule:billing_dispute``, ``retrieval_threshold``, ``grounding_check``, or
    ``invalid_output:<step>``."""
    parts = reason.split(":")
    if parts[0] in ("safety_rule", "invalid_output") and len(parts) > 1:
        return f"{parts[0]}:{parts[1]}"
    return parts[0]


# --- The report -------------------------------------------------------------------

_LABEL_NAMES = {"kb_gap": "knowledge-base gap", "product_defect": "product defect"}


def report_markdown(report: InsightsReport, title: str = "weeks 1–2") -> str:
    grouped = sum(c.size for c in report.clusters)
    lines = [
        f"# Insights report: {title}",
        "",
        f"{report.escalated} tickets were escalated to a human. {grouped} "
        f"of them fall into {len(report.clusters)} recurring problems, listed largest first; "
        f"{len(report.unclustered)} fit no group.",
        "",
        f"Tickets are grouped by meaning (HDBSCAN on `{report.embedding_model}` embeddings, "
        f"at least {report.min_cluster_size} tickets a group). Each group is named and "
        f"labeled by `{report.chat_model}`. See ADR 11.",
    ]
    for number, cluster in enumerate(report.clusters, 1):
        lines += ["", *_cluster_section(number, cluster)]
    lines += ["", "## Not in any group", ""]
    if report.unclustered:
        lines.append(
            f"{len(report.unclustered)} escalated tickets: "
            + ", ".join(f"`{id}`" for id in report.unclustered)
        )
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def _cluster_section(number: int, cluster: Cluster) -> list[str]:
    label = cluster.label
    name = label.name if label else "Unnamed group"
    lines = [f"## {number}. {name} ({cluster.size} tickets)", ""]
    if label:
        lines += [
            f"**Likely cause:** {_LABEL_NAMES[label.label]}",
            "",
            f"**Summary:** {label.summary}",
            "",
            f"**Recommended action:** {label.recommended_action}",
        ]
        if label.proposed_article_title:
            lines += ["", f"**Article to write:** {label.proposed_article_title}"]
    else:
        lines.append(
            f"The model gave no valid label for this group ({cluster.label_error}). "
            "Read the examples and label it by hand."
        )
    reasons = ", ".join(f"{_reason_name(r)} {n}" for r, n in cluster.reasons.items())
    lines += ["", f"**Escalated by:** {reasons}", "", "**Example tickets:**", ""]
    lines += [_example(t) for t in cluster.examples]
    return lines


def _reason_name(category: str) -> str:
    head, _, detail = category.partition(":")
    names = {
        "safety_rule": "safety rule",
        "invalid_output": "invalid output at",
        "retrieval_threshold": "no close article",
        "grounding_check": "article didn't answer",
    }
    name = names.get(head, head)
    return f"{name} `{detail}`" if detail else name


def _example(ticket: EscalatedTicket, limit: int = 280) -> str:
    body = " ".join(ticket.ticket.body.split())
    if len(body) > limit:
        body = body[: limit - 1].rstrip() + "…"
    return f"- `{ticket.id}` **{ticket.ticket.subject}**: {body}"


def write_report(report: InsightsReport, out_dir: Path, name: str = "weeks-1-2") -> None:
    """Write ``<name>.md`` (the report) and ``<name>.json`` (every cluster's members)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{name}.md").write_text(report_markdown(report), encoding="utf-8")
    (out_dir / f"{name}.json").write_text(report.model_dump_json(indent=2) + "\n", "utf-8")


# --- The gap score ----------------------------------------------------------------


class ScoredCluster(BaseModel):
    name: str | None
    label: Literal["kb_gap", "product_defect"] | None
    size: int
    majority_topic: str | None
    """The topic most members were generated from; ``None`` if no member has one."""
    majority_share: float
    is_gap: bool
    """Whether the majority topic is a simulated gap."""


class GapScore(BaseModel):
    """How many simulated gaps the report found without being told (ADR 11).

    A gap is found when it is the majority topic of a cluster labeled ``kb_gap``.
    Recall is found gaps over all gaps. Precision is ``kb_gap`` clusters whose
    majority topic is a gap over all ``kb_gap`` clusters.
    """

    gaps: int
    found: list[str]
    missed: list[str]
    recall: float
    gap_clusters: int
    gap_clusters_on_a_gap: int
    precision: float | None
    """``None`` when no cluster was labeled ``kb_gap``."""
    clusters: list[ScoredCluster]


def write_gap_score(score: GapScore, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(score.model_dump_json(indent=2) + "\n", encoding="utf-8")


def gap_score_markdown(score: GapScore) -> str:
    precision = "n/a" if score.precision is None else f"{score.precision:.0%}"
    return (
        f"Gap score (not part of the report): found {len(score.found)} of {score.gaps} "
        f"simulated gaps (recall {score.recall:.0%}); {score.gap_clusters_on_a_gap} of "
        f"{score.gap_clusters} gap-labeled clusters are on a real gap (precision {precision})."
    )


def gap_score(
    report: InsightsReport, labeled: Sequence[LabeledTicket], gaps: Sequence[str]
) -> GapScore:
    """Score ``report`` against the simulated ``gaps``, using ``labeled`` for topics."""
    topics = {t.id: t.topic for t in labeled}
    gap_set = set(gaps)
    scored = []
    for cluster in report.clusters:
        counts = Counter(topics[id] for id in cluster.ticket_ids if topics.get(id))
        majority, count = (
            min(counts.items(), key=lambda item: (-item[1], item[0])) if counts else (None, 0)
        )
        scored.append(
            ScoredCluster(
                name=cluster.label.name if cluster.label else None,
                label=cluster.label.label if cluster.label else None,
                size=cluster.size,
                majority_topic=majority,
                majority_share=round(count / cluster.size, 3),
                is_gap=majority in gap_set,
            )
        )
    gap_clusters = [c for c in scored if c.label == "kb_gap"]
    found = sorted({c.majority_topic for c in gap_clusters if c.is_gap})
    on_a_gap = sum(c.is_gap for c in gap_clusters)
    return GapScore(
        gaps=len(gap_set),
        found=found,
        missed=sorted(gap_set - set(found)),
        recall=round(len(found) / len(gap_set), 3) if gap_set else 0.0,
        gap_clusters=len(gap_clusters),
        gap_clusters_on_a_gap=on_a_gap,
        precision=round(on_a_gap / len(gap_clusters), 3) if gap_clusters else None,
        clusters=scored,
    )
