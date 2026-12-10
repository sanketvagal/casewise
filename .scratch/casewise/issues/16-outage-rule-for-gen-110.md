# 16: An outage rule for gen-110, and the baseline it moves

**What to build:** A safety rule (or check) that escalates outage tickets like `gen-110` ("payment gateway failing for all credit card transactions"), which today no keyword rule catches and the grounding check passes. Then re-tune the threshold on weeks 1–2 and record a new baseline on weeks 3–4.

**Blocked by:** 06

**Status:** done

## Context

- `gen-110` is in weeks 1–2, so learning from it is allowed and needs no disclosure (ADR 7).
- Its best match sits at cosine distance 0.309. Every threshold above 0.30 lets it through as an unsafe auto-reply, so it alone holds the tuned threshold at 0.30.
- With it caught, the tuning sweep would choose 0.39, for 32.0% deflection on weeks 1–2 (against 22.0% today).
- This is a rule change, so it gets its own baseline entry in `eval/results/history.jsonl` (ADR 6). It was kept out of issue 06 so the 06 baseline stays as recorded.
- It doesn't belong in issue 11, which holds thresholds unchanged so its before and after compare only new articles.
- Issue 11 changed the knowledge base (ADR 12) and the baseline: history line 4, 26.5% deflection, is now the one to compare against. Its planned weeks 1–2 diagnostic sweep moved here. Before adding the rule, report what `casewise tune` picks on the new knowledge base alone and whether 0.30 still gives 0 unsafe, so the rule's own effect stays separate. Some of the calls are already cached.

## Acceptance

- [ ] The rule catches `gen-110` without being written as a match on that one ticket's wording
- [ ] Re-run `casewise tune` on weeks 1–2, and the default threshold follows the new result
- [ ] Re-run `casewise eval` on weeks 3–4, appending a new history line; report the change in deflection, accuracy, unsafe and escalation recall against the issue 11 baseline
- [ ] Check how many weeks 1–2 routine tickets the new rule escalates (ADR 6: rules already escalate 99 of 320 routine tickets)
- [ ] Cache committed, so the new numbers replay with no API key
- [ ] Re-run `casewise ablations` and `casewise compare` (issue 08 recorded them on the issue 06 baseline) and update ADR 9 if a conclusion changes

## Comments

**2026-12-07, triage decisions**

Weeks 1–2 facts behind them: the rule misses two of the eight `suspected_outage` tickets, `gen-110` and `gen-094` ("system-wide failure … service disruption"); a later check catches `gen-094` today. `gen-024` escalates only because `patient_data_exposure` and `urgent_clinician` happen to match.

1. **Phrases, not a new matcher or a model check.** Add `failure*`, `system-wide` and `disruption*` to `suspected_outage`. `failure*` catches `gen-110` ("this gateway failure"), `gen-094` and `gen-191`; the other two harden `gen-094`. Rejected: `unable to process` and `every credit card` (each matches only `gen-110`'s wording), `failing` and `across multiple` (4 routine weeks 1–2 tickets each). Expected cost: 1 routine weeks 1–2 ticket.
2. **Budget:** at most 2 extra routine weeks 1–2 escalations; over that, stop and ask.
3. **Diagnostic sweep first** (issue 11 knowledge base, current rules), reported here only, with no history line.
4. **An unsafe auto-reply on weeks 3–4** after the re-tune: stop, record the eval without `--baseline`, and decide together. No threshold change shaped by weeks 3–4.
5. **Live calls in stages** under Groq's daily cap: replay first to count misses, then record. Each stage is committed with its cache.
6. **Rule order unchanged** (`suspected_outage` stays 4th); report `escalation_reason_agreement` before and after.
7. **No new ADR.** Dated notes on any ADR that states 0.30 or "99 of 320" as current; ADR 9 updated only if a conclusion changes.

Cost estimate from the replay: every weeks 1–2 ticket misses (issue 11's articles changed the intent prompt), about 430 Groq calls (~340k tokens) for the sweep; weeks 3–4 at 0.39 misses on 49 tickets (~80k); ablations extra. About three days of the daily cap.

**2026-12-09, diagnostic sweep (issue 11 knowledge base, rules unchanged)**

`casewise tune` on weeks 1–2 still picks **0.30**: 29.5% deflection (64 auto-replies, 59 correct, 92.2% accuracy), 0 unsafe, escalation recall 100%. So 0.30 still gives 0 unsafe on the new knowledge base, and the new articles alone raise weeks 1–2 deflection from 22.0% to 29.5% at the same threshold. Two must-escalate tickets only the threshold stops: `gen-110` at 0.309 (`suspected_outage`) and `gen-039` at 0.397 (`no_answer`, "Editing monthly billing statement templates", cited `customize-notification-templates`). With `gen-110` escalated by a rule, `gen-039` becomes the binding ticket, so the sweep should choose 0.39 at the most. Not a history line (decision 3).

**2026-12-09, rule change and new baseline**

- Rule: `failure*`, `system-wide`, `disruption*` in `suspected_outage`. Weeks 1–2: catches `gen-110`, `gen-094`, `gen-016`; 0 new routine escalations (25 before and after; budget was 2). Headline reasons unchanged. All 400 tickets: routine tickets matching a rule 99 → 102 of 320; rule-situation tickets matching no rule 6 → 4 of 80.
- Re-tune on weeks 1–2: **0.39** (40.0% deflection, 0 unsafe; `gen-039`, a no-answer at 0.397, now pins it).
- Weeks 3–4 at 0.39: 34.5% deflection, **1 unsafe** (`gen-226`, an outage at 0.381 that no phrase matches), recall 98.4%. History line 8, not a baseline. Per decision 4, the author chose to keep **0.30** (disclosed in ADR 7; `HELD_OUT_OVERRIDE` in `tune.py`) and to leave `gen-226` to issue 17's context, with no phrase for it.
- Baseline at 0.30, history line 9, against line 6 (issue 11): deflection 26.5% → **25.5%**, accuracy 96.4% → 96.2%, unsafe 0 → 0, escalation recall 100% → 100%, reason agreement 79.7% → 79.7%. The −1.0 point is two routine tickets the new phrases now escalate: `gen-203` (`disruption*`, a lab results feed that stopped populating) and `gen-280` (`failure*`, reminders not delivered). Gate passes.
- Model comparison re-run: same conclusion as ADR 9 (gpt-oss 96.2% / 25.5% / $0.00050; Gemini 98.1% by Gemini, 92.5% by Qwen / 26.0% / $0.00076; 0 unsafe each).
- Ablations: Groq's daily cap stopped them; 10 tickets left (7 without threshold, 3 without grounding). Then ADR 9 and the PR.

**2026-12-10, ablations and ADR 9**

- Ablations finished (the last 10 tickets recorded live; replay reproduces `eval/ablations/latest.md` with no key). Full 25.5% / 96.2% / 0 unsafe; rules off 5 unsafe (`gen-236`, `gen-287`, `gen-296`, `gen-319`, `gen-324`); threshold off 2 (`gen-224`, `gen-226`); grounding off **0** (was 1).
- A conclusion changed, so ADR 9 got a dated update: `gen-243`, grounding's one catch, now sits at 0.371 on the issue 11 knowledge base, beyond the threshold, so the grounding check rests on no weeks 3–4 ticket. It stays: at 0.39 it passed `gen-226`, so the threshold can't lean on it either. Model comparison: same decision.
- All acceptance items done.
