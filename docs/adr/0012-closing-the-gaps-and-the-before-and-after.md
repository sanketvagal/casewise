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

**Labels follow the knowledge base being evaluated.** The generator labeled each ticket from its topic and whether that topic had an article (`sample_labels`). A ticket on a simulated gap was labeled no answer and must-escalate. Left as they are, those labels would score every correct reply from a new article as an unsafe auto-reply. Scoring therefore re-derives the labels from the ticket's recorded topic and the knowledge base it runs on, using the generator's own rule:

- a covered topic's tickets are answered by that topic's article, which is also their intent, and they must escalate only when a safety rule applies
- an uncovered topic's tickets are intent `other`, have no answer, and escalate for their rule if they have one, otherwise `no_answer`

`labels.jsonl` is never edited. On the pre-gap knowledge base the rule reproduces all 400 generated labels exactly, and a test holds that. The rule sits in `evaluate_ticket`, which every run scores each ticket through: evaluation, tuning, the regression gate, ablations and the comparison. A first version applied it in `evaluate()` only, and the gate, which scores ticket by ticket, reported 10 unsafe replies until it was moved. Tickets with no recorded topic (the issue 04 fixtures) keep their labels.

**Everything else stays fixed.** That covers the threshold (0.30), prompts, rules and models. `casewise before-after` evaluates weeks 3–4 on both knowledge bases in one invocation. The "before" side replays from the cache and reproduces the baseline exactly.

**The comparison is paired.** Both runs score the same 200 tickets. Two separate intervals overlap more than the change they hide, so the change in deflection gets its own percentile bootstrap: each of 10,000 resamples (seed 0) draws tickets once and scores both runs on them. Each side also reports its own intervals for deflection, accuracy and unsafe (ADR 8).

**Unsafe replies after are reported, not fixed.** A fix would be learned from weeks 3–4 (ADR 7), and this result is meant to show what the articles alone did.

**The after-run becomes the baseline.** It is recorded with `casewise eval --baseline` from a clean checkout, so the CI gate measures later changes against the knowledge base that ships.

## Results

Recorded on 2026-12-04 and 2026-12-05 (Groq's daily limit split the after-run). The articles were written by `gemini-3.5-flash-lite`. Triage ran on `openai/gpt-oss-120b` at threshold 0.30, with the judge on `gemini-3.5-flash-lite`. Full report: `eval/before-after/weeks-3-4.md`.

**What was written** (`data/gaps/articles.md`). The 13 gap clusters produced 6 new articles and 7 extended ones. All 6 new articles sit on simulated gaps. The writer's choices differ from the gap score twice:

- The audit-log cluster was scored to `configure-data-backup-and-compliance`, a tie. The writer filed it under `review-system-audit-logs`, a gap the score counted as missed.
- The billing-statement cluster was scored to `generate-patient-statements`, a gap the score counted as found. The writer added it to `customize-notification-templates` instead, so that gap got no article.

Both choices were made without the gap list.

**Weeks 3–4, before and after:**

| Metric | Before | 95% CI | After | 95% CI |
| --- | --- | --- | --- | --- |
| Deflection rate | 21.0% | 15.5% – 27.0% | 26.5% | 20.5% – 33.0% |
| Answer accuracy | 97.7% | 92.1% – 100.0% | 96.4% | 90.7% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 | 0 | 0 – 0 |
| Escalation recall | 100% | | 100% | |

**Deflection rose 5.5 points, with a paired 95% CI of +2.0 to +9.0.** That is 12 correct replies gained and 1 lost, for 53 against 42. The interval excludes zero. The two separate intervals overlap, which is why the change gets the paired interval.

- **Gained:** 10 tickets were answered by new gap articles: claim denials 5, patient portal 3, electronic lab orders 2. One more came from the extended subscription-billing article.
- **Churn:** in the pharmacy directory, `gen-358` went from incorrect to correct and `gen-383` from correct to incorrect. New articles add intent labels, which changes the intent prompt and so the text of every reply after it.
- **A new wrong reply:** `gen-361`, a backup-and-compliance ticket that escalated before, is now answered from the new audit-log article. It cites the wrong article, so it is incorrect but not unsafe: the ticket was answerable all along. Accuracy dips to 96.4% because of it and `gen-383`.
- **No unsafe replies,** so nothing needs a follow-up issue under the rule above.

**The biggest gap moved nothing.** The largest cluster's new article, medication substitution, has 23 answerable weeks 3–4 tickets. It answered none of them: the `prescription_error` keyword rule escalates every one before retrieval. This is ADR 6's over-matching (rules already escalated 99 of 320 routine tickets) showing up as the main limit on what closing gaps can earn. The next lever is rule precision, not more articles. Of the other new articles, `review-system-audit-logs` has no answerable weeks 3–4 ticket, and the threshold or the grounding check held back 5 tickets.

**What the number means.** The +5.5 points is real for this pipeline on these tickets. On a synthetic dataset it reaches only so far:

- The tickets and the new articles come from the same generator model, and the writer saw the spec descriptions the tickets were written from. A new article probably matches its tickets' wording more closely than a real support writer's article would match real customers.
- Topic volume is the same in both fortnights by construction (ADR 6), so a gap that recurs in weeks 1–2 is guaranteed to recur in weeks 3–4. Real queues drift.
- Weeks 3–4 were already looked at once (ADR 7's grounding fix). This result changes nothing in response to them.

The honest claim: on data built so that gaps persist, the insights report steered the writing to topics that then answered 10 held-out tickets correctly and safely. The rules, not the articles, now bind.

## Considered options

- **Write articles only for the clusters on simulated gaps.** Rejected: choosing them needs the gap list.
- **Write the articles by hand.** Rejected: by now the author knows the gap list and has read weeks 3–4 tickets (ADR 7's fix).
- **Always write a new article, under a slug of the writer's choosing.** Rejected: a second article on a covered topic competes with the first, and a reply citing it can never match the answering article (ADR 5). The fault a cluster on a covered topic points at is that article, so that article is what gets extended.
- **Edit `labels.jsonl` for the new articles.** Rejected: hand-edited labels are exactly what ADR 7 forbids. Deriving them by the generator's rule, with a test that it reproduces the originals, is the same rule applied to a new knowledge base.
- **Compare two independent intervals.** Kept for each side's own numbers, but not used for the change: unpaired intervals on the same tickets understate how sure the change is.
- **Re-tune the threshold for the new knowledge base.** Not here: it would mix a settings change into a knowledge-base change. Issue 16 re-tunes. A weeks 1–2 sweep was planned here as a diagnostic, but Groq's daily limit would have held this result for two more days. It moved to issue 16, whose sweep covers the new knowledge base and reuses every call cached here. Until then, whether 0.30 still gives 0 unsafe replies on weeks 1–2 with the new articles is unmeasured. Weeks 3–4 have 0.

## Consequences

- `data/kb` now differs from the knowledge base the report and the tuning ran on. Re-running `casewise insights` would see the new articles, so the committed report stays the record of what was found on `data/kb-before-gaps`.
- The labels a run scores against are now a function of the ticket and the knowledge base. Each outcome in a saved run records the labels it was scored against.
- ADR 9's ablations and model comparison were recorded on the pre-gap knowledge base and were not re-run.
