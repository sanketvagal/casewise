# 11. Insights: HDBSCAN over escalated tickets, one report for weeks 1–2, and a gap score kept apart

Date: 2026-12-04

Status: Accepted

## Context

The spec's headline story is that the insights report finds knowledge-base gaps in weeks 1–2, the missing articles get written (issue 11), and deflection rises on the unseen weeks 3–4. So the report has to find gaps without being told what they are. A separate score has to say how well it did, using the simulated gaps that only the scorer may see (ADR 6).

Weeks 1–2 has 200 tickets. At the tuned threshold (ADR 7), triage escalates 153 of them. Every one of the 59 tickets on a simulated gap escalates, along with 94 tickets on covered topics: rule matches on routine tickets (ADR 6's generation report) and tickets the retrieval threshold or grounding check sent to a human. The 15 simulated gaps are uneven. One has no weeks 1–2 tickets, one has 1 ticket, six have 2 tickets, and one has 22.

## Decision

**Input: every escalated weeks 1–2 ticket, whatever escalated it.** That includes safety rules, the retrieval threshold, the grounding check and invalid output. Leaving rule escalations out would drop gap tickets a rule caught first, and the outage and data-exposure tickets that look most like defects. Each cluster shows its escalation-reason breakdown, so a reader can tell a cluster of rule matches from a cluster of unanswered questions. `insights()` takes triage results (`EscalatedTicket`: id, ticket, reason). `casewise insights` gets them by running triage through the cached gateway. Both refuse any ticket that is undated or from weeks 3–4, before any model call, with the same guard tuning uses.

**One report covering weeks 1–2, not one per week.** The spec calls it a weekly report, and that's still how it would run in production. Here a per-week split leaves about 1.5 tickets per gap per week, too few for any cluster. The glossary records the term.

**Embedding: the ticket's text only**, meaning subject and body, the same text triage embeds, so every embedding comes from the cache. No triage output (intent, retrieved article, reason) is embedded, so clusters reflect what customers said, not what the pipeline decided. The model is the existing `all-MiniLM-L6-v2`, through `gateway.embed`.

**Clustering: `sklearn.cluster.HDBSCAN`, `min_cluster_size=3`, default `min_samples`, Euclidean on unit vectors** (which ranks pairs exactly as cosine does). HDBSCAN needs no preset number of clusters and leaves outliers unclustered instead of forcing them into a group. 3 is chosen on product grounds, as the fewest tickets we'd call a recurring problem. **It was never tuned against the gap score.** Doing that would leak the scoring-only gap list into the method. Tickets are sorted by id before clustering, so the result doesn't depend on input order. HDBSCAN's default never returns the whole input as a single cluster. That can't matter on 153 tickets, but it is why a test fixture needs at least two groups.

**Labeling: the triage chat model, one structured-output call per cluster.** It is shown up to 10 of the cluster's most typical tickets (by HDBSCAN membership probability) and the titles of the current knowledge-base articles. Triage sees those too. The gap list is never shown. The output is `name`, `summary`, `label` (`kb_gap` | `product_defect`), `recommended_action`, and `proposed_article_title`, which is required for a gap and must be null for a defect. That field gives issue 11 a specific list of articles to write. A cluster with no valid label after retries is still reported, with its examples and a note to label it by hand.

**The report** (`data/insights/weeks-1-2.md`) lists every cluster, not a top-N, largest first, with ties broken by first ticket id. Each section has the name, likely cause, summary, recommended action, the article to write (gaps only), the escalation-reason breakdown and 3 example tickets. A footer lists the unclustered tickets. `weeks-1-2.json` holds every cluster's members.

**The gap score** (`data/scoring/insights-score.json`) is computed after the report is written, and is not part of the report or the CI gate. A cluster's topic is the majority label topic of its members. A simulated gap is **found** when it is the majority topic of a cluster labeled `kb_gap`. A tie is not a majority: the lower topic id wins the tie, so a 50/50 cluster is credited to one topic only. **Recall** is found gaps over all 15. **Precision** is `kb_gap` clusters whose majority topic is a gap, over all `kb_gap` clusters.

**The defect label has nothing real to find.** The generator made no product defects (ADR 6). Outage and data-exposure situations are the closest thing. The label stays in the schema because a real support queue needs it, and the data's limits are stated here and in the README rather than fixed by regenerating the data.

## Results

153 escalated tickets form 20 clusters, and 29 tickets fit no cluster. 13 clusters are labeled gaps and 7 defects.

**Recall: 6 of 15 gaps found (40%).** The cause of the misses is mostly volume, not clustering:

| Simulated gaps | Weeks 1–2 tickets each | Found |
|---|---:|---:|
| 1 | 0 | 0 |
| 1 | 1 | 0 |
| 6 | 2 | 0 |
| 7 | 3 or more | 6 |

A gap with fewer than 3 escalated tickets can't form a cluster under `min_cluster_size=3`. Of the 7 gaps that could, 6 were found. The seventh, `review-system-audit-logs`, shares an 8-ticket cluster 4–4 with a covered topic. The model named that cluster "Accessing and exporting security audit logs…", and its proposed article covers audit logs. Only the tie rule keeps it from counting. Of the six 2-ticket gaps, one was absorbed into a larger cluster and five went unclustered. The 1-ticket gap joined a larger cluster.

**Precision: 6 of 13 gap clusters are on a real gap (46%).** The other 7 sit on covered topics. They are tickets the threshold or grounding check escalated because the existing article didn't answer the specific question asked (routing abnormal labs to a covering physician, reallocating misapplied remittance payments), or rule matches on routine billing questions. For Product this is an article that is incomplete rather than missing. The score counts it as a miss because it is scored against missing topics only.

**Recorded once.** These numbers come from one recorded run of the labeling model. Replaying from the cache reproduces them byte for byte. Re-recording would vary the labels and so the score. There is no interval: with 15 gaps, one more found moves recall by 7 points.

## Considered options

- **k-means or agglomerative clustering with a chosen k.** Rejected: the number of recurring problems is what we want to discover. HDBSCAN also leaves outliers unclustered, so one-off tickets aren't forced into a group.
- **`min_cluster_size=2`.** It would reach the six 2-ticket gaps, but a pair of similar tickets isn't a recurring problem, and choosing it after seeing the score would be tuning on the gaps. Revisit only with a product reason, and report the change as a change to the method.
- **Clustering non-rule escalations only.** Rejected, as above: it loses the gap tickets a rule caught first, and every defect-like cluster.
- **Embedding the intent or retrieved article alongside the text.** Rejected: it would cluster by the pipeline's guesses, and the intent labels are the article ids (issue 03), which would hide gaps.
- **Scoring by best-matching cluster per gap, ignoring the label.** Rejected: a gap found but labeled a defect wouldn't lead to an article, so it isn't found in the sense the story needs.

## Consequences

- Issue 11 writes the articles the 13 `kb_gap` clusters propose. That includes the 7 on covered topics, which extend or replace existing articles. Weeks 3–4 then measures whether deflection rises. The before-and-after is honest only because nothing here saw weeks 3–4 or was tuned on the gap list.
- Re-running `casewise insights` from the committed cache needs no keys. A change to the clustering, the prompt or the knowledge base needs a recorded run.
- The report is the demo's insights page (issue 12).
