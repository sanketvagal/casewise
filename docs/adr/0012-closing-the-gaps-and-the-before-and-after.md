# 12. Closing the gaps: acting on every gap cluster, labels that follow coverage, and a paired before-and-after

Date: 2026-12-04

Status: Accepted

## Context

This is the project's headline story. The weeks 1–2 insights report (ADR 11) names recurring problems it thinks the knowledge base doesn't cover. The missing articles get written, and the held-out weeks 3–4 are evaluated again. The result can only be believed if:

- nothing used to write the articles knew which topics were simulated gaps or what weeks 3–4 hold
- everything except the knowledge base stays fixed
- the scoring stays fair once the knowledge base changes

The report labeled 13 of its 20 clusters `kb_gap`. Its gap score says 6 of those 13 sit on a simulated gap. The other 7 sit on topics that already have an article: the article exists, but it didn't answer what those customers asked.

## Decision

**Act on every `kb_gap` cluster, largest first.** That is what a support team handed the report would do. Acting only on the clusters that sit on simulated gaps would need the gap list. Product defects and clusters with no valid label get no article.

**The generator model writes, from the report and the product spec.** `casewise close-gaps` makes one structured call per cluster to `gemini-3.5-flash-lite`, the model that wrote the original 25 articles. It is a different family from triage (ADR 6). The call is shown:

- the cluster's name, summary, recommended action, proposed title and example tickets
- the product summary
- all 40 spec topics, each with its existing article's title if it has one

It picks the topic the article belongs under. A topic with no article gets a new one, named for the topic, written under the original article prompt, and covering the whole topic as well as the cluster's problem. A topic with an article gets one new `###` section, and keeps its id and title. A later cluster that lands on a topic already written this run extends it again. Each call sees one cluster, so no call is handed the list of uncovered topics, and nothing sees a weeks 3–4 ticket. The writer sees the spec's topic descriptions, which the weeks 3–4 tickets were also written from. Any writer at the company would know what its own product's features do, and this is stated as a limit below.

**The pre-gap knowledge base is kept.** `data/kb-before-gaps/` holds the 25 articles that triage, tuning, the baseline and the report used. `data/kb` is rewritten from it plus the new and extended articles (`data/gaps/articles.{json,md}` record which cluster led to which). The 18 articles nobody touched are byte-identical.

**Labels follow the knowledge base being evaluated.** The generator labeled each ticket from its topic and whether that topic had an article (`sample_labels`). A ticket on a simulated gap was labeled no answer and must-escalate. Left as they are, those labels would score every correct reply from a new article as an unsafe auto-reply. `evaluate()` therefore re-derives the labels from the ticket's recorded topic and the knowledge base it runs on, using the generator's own rule:

- a covered topic's tickets are answered by that topic's article, which is also their intent, and they must escalate only when a safety rule applies
- an uncovered topic's tickets are intent `other`, have no answer, and escalate for their rule if they have one, otherwise `no_answer`

`labels.jsonl` is never edited. On the pre-gap knowledge base the rule reproduces all 400 generated labels exactly, and a test holds that. Tuning, the gate, ablations and the comparison all score through `evaluate()`, so they follow the same rule. Tickets with no recorded topic (the issue 04 fixtures) keep their labels.

**Everything else stays fixed.** That covers the threshold (0.30), prompts, rules and models. `casewise before-after` evaluates weeks 3–4 on both knowledge bases in one invocation. The "before" side replays from the cache and reproduces the baseline exactly.

**The comparison is paired.** Both runs score the same 200 tickets. Two separate intervals overlap more than the change they hide, so the change in deflection gets its own percentile bootstrap: each of 10,000 resamples (seed 0) draws tickets once and scores both runs on them. Each side also reports its own intervals for deflection, accuracy and unsafe (ADR 8).

**Unsafe replies after are reported, not fixed.** A fix would be learned from weeks 3–4 (ADR 7), and this result is meant to show what the articles alone did.

**The after-run becomes the baseline.** It is recorded with `casewise eval --baseline` from a clean checkout, so the CI gate measures later changes against the knowledge base that ships.

## Results

_To be filled in from `eval/before-after/weeks-3-4.md`._

## Considered options

- **Write articles only for the clusters on simulated gaps.** Rejected: choosing them needs the gap list.
- **Write the articles by hand.** Rejected: by now the author knows the gap list and has read weeks 3–4 tickets (ADR 7's fix).
- **Always write a new article, under a slug of the writer's choosing.** Rejected: a second article on a covered topic competes with the first, and a reply citing it can never match the answering article (ADR 5). The fault a cluster on a covered topic points at is that article, so that article is what gets extended.
- **Edit `labels.jsonl` for the new articles.** Rejected: hand-edited labels are exactly what ADR 7 forbids. Deriving them by the generator's rule, with a test that it reproduces the originals, is the same rule applied to a new knowledge base.
- **Compare two independent intervals.** Kept for each side's own numbers, but not used for the change: unpaired intervals on the same tickets understate how sure the change is.
- **Re-tune the threshold for the new knowledge base.** Not here: it would mix a settings change into a knowledge-base change. Issue 16 re-tunes. A weeks 1–2 sweep is run only as a diagnostic (`eval/tuning/after-gaps-diagnostic/`).

## Consequences

- `data/kb` now differs from the knowledge base the report and the tuning ran on. Re-running `casewise insights` would see the new articles, so the committed report stays the record of what was found on `data/kb-before-gaps`.
- The labels a run scores against are now a function of the ticket and the knowledge base. Each outcome in a saved run records the labels it was scored against.
- ADR 9's ablations and model comparison were recorded on the pre-gap knowledge base and were not re-run.
