# 11: Close the gaps: before and after

**What to build:** The project's headline story. Write the knowledge-base articles that the weeks 1–2 insights report called for, then re-evaluate on unseen weeks 3–4. Report deflection, accuracy and unsafe auto-replies before and after, with confidence intervals, plus how many simulated gaps the report found.

**Blocked by:** 06, 07, 10

**Status:** done

- [x] Only gaps named in the insights report get new articles, with no peeking at the uncovered-topic list
- [x] Re-evaluation on weeks 3–4 with thresholds unchanged
- [x] A before vs after table with confidence intervals for all three headline numbers
- [x] Reports how many of the simulated gaps were found
- [x] Results and caches are committed
- [x] ADR written for the gap-closing protocol and what the before-and-after result means (including the limits of a synthetic dataset)

## Comments

**2026-12-04, decisions from the grilling session**

- Done before issue 16, against the current baseline (history line 3, threshold 0.30). Issue 16's re-tune comes after and covers the new knowledge base.
- Labels follow knowledge-base coverage by the generator's own rule (`sample_labels`), applied at evaluation time: a ticket whose topic has an article gets that article as its answer and intent; it must escalate only for a safety rule; a topic with no article is `other`, no answer, `no_answer`. `labels.jsonl` is untouched. A test checks the rule reproduces today's labels on the pre-gap knowledge base.
- Every `kb_gap` cluster in the weeks 1–2 report is acted on, largest first. One cached structured call per cluster (generator model, `gemini-3.5-flash-lite`) sees the cluster (name, summary, examples, proposed title), the full 40-topic product spec and the existing article titles, and picks a spec topic. A topic with an article gets a new section; a topic without gets a new article covering the whole spec topic, the cluster's problem included. A later cluster landing on a topic already touched adds another section. Nothing sees the gap list or a weeks 3–4 ticket.
- The pre-gap knowledge base is kept in `data/kb-before-gaps/`; `data/kb` ships the new articles. The after-run is recorded with `--baseline`, so the CI gate moves to it.
- `casewise before-after` writes `eval/before-after/weeks-3-4.{json,md}`: before vs after with intervals for deflection, accuracy and unsafe; a paired bootstrap interval on the deflection change; escalation recall; a per-article table (cluster, topic, new or extended, simulated gap or not, weeks 3–4 tickets answered); gaps found (6/15) from the insights score.
- Unsafe replies in the after-run are reported, not fixed here: fixing would learn from weeks 3–4. A follow-up issue if any appear.
- Diagnostic only: re-run the threshold sweep on weeks 1–2 with the new knowledge base, written beside the real tuning. The default stays 0.30.
- ADR 12, glossary entries; ablations and model comparison not re-run.

**2026-12-05, done**

Weeks 3–4, threshold 0.30 unchanged: deflection 21.0% → 26.5% (paired 95% CI on the change +2.0 to +9.0 points), accuracy 97.7% → 96.4%, 0 unsafe on both sides, escalation recall 100% on both. The 13 gap clusters produced 6 new articles (all on simulated gaps) and 7 extended ones; 6 of 15 simulated gaps got an article. The largest new article (medication substitution) answered nothing: `prescription_error` escalates all 23 of its answerable weeks 3–4 tickets. Recorded as the new baseline. Details in ADR 12.

The weeks 1–2 diagnostic sweep moved to issue 16 (Groq's daily limit; 16 re-tunes anyway).
