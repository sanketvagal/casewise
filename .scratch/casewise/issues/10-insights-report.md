# 10: Insights report

**What to build:** `casewise insights` turns escalated weeks 1–2 tickets into a weekly Markdown report for Product and Engineering. Clusters are ordered by volume. Each has a name, a summary, example tickets, a label (likely knowledge-base gap or product defect), and a recommended action. A separate score (not shown in the report) says how many of the simulated knowledge-base gaps were found.

**Blocked by:** 02, 03, 05

**Status:** done

- [x] Escalated tickets are embedded through the gateway and clustered with HDBSCAN, with no preset number of clusters
- [x] An LLM names and summarizes each cluster, labels it as a gap or a defect, and recommends an action (structured output)
- [x] The report is ordered by cluster volume and includes example tickets
- [x] Runs only on weeks 1–2
- [x] A separate score compares the gap clusters found against the recorded uncovered topics
- [x] Tests: scripted embeddings forming separated clusters produce the expected clusters, ordered by volume, and every section has all required parts
- [x] ADR written for the clustering approach and report format

## Comments

**2026-12-04, decisions from the grilling session**

- Input: every escalated weeks 1–2 ticket, whatever the reason (rule, low retrieval confidence, failed grounding). Each cluster shows its escalation-reason breakdown.
- `insights()` takes triage results; `casewise insights` runs triage on weeks 1–2 through the cached gateway itself.
- One report covering weeks 1–2, not one per week: per-week splits leave ~1.5 tickets per gap, too few for HDBSCAN. Recorded in the ADR.
- Embed the ticket text only (no triage outputs), with the existing MiniLM model through `gateway.embed`.
- `sklearn.cluster.HDBSCAN`, `min_cluster_size=3` (the least we'd call recurring), default `min_samples`, Euclidean on normalized vectors. Fixed up front; never tuned against the gap score.
- Labeling: the triage chat model, one structured-output call per cluster with up to ~10 tickets plus the knowledge-base article titles (never the gap list). Schema: `name`, `summary`, `label` (`kb_gap` | `product_defect`), `recommended_action`, `proposed_article_title` (gaps only, feeds issue 11).
- The generated data has no product defects (outage situations are closest). Keep the label; don't regenerate; say so in the ADR and README.
- Report: every cluster ordered by volume; 3 example tickets per cluster (highest membership probability); reason breakdown; a footer with the unclustered count. Written to `data/insights/weeks-1-2.md`, committed.
- Gap score: a cluster's topic is the majority label topic of its tickets. A simulated gap is found if it's the majority topic of a `kb_gap` cluster. Recall (found / 15) and precision, written to `data/scoring/insights-score.json`, committed, not part of the CI gate.
- ADR 11; glossary entries for Insights report, Cluster, Gap recall / gap precision.

**2026-12-04, done**

Recorded on weeks 1–2: 153 escalations, 20 clusters (13 gap, 7 defect), 29 unclustered. Gap recall 6/15 (40%), precision 6/13 (46%). Six of the nine misses have 2 tickets or fewer in weeks 1–2, and one more ties 4–4 in a cluster named for it. Replay from the cache reproduces the report byte for byte. Details in ADR 11.
