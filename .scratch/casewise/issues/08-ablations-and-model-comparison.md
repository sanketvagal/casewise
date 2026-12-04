# 08: Ablations + model comparison

**What to build:** Two tables showing that each design choice earns its place. An ablation table re-runs the evaluation with the safety rules, grounding check or retrieval threshold turned off in turn. A model comparison table runs triage on gpt-oss-120b (served by Groq) vs Gemini and reports accuracy, cost per ticket and latency.

**Blocked by:** 06

**Status:** done

- [x] The evaluation accepts switches to turn off the safety rules, grounding check or retrieval threshold
- [x] The ablation table reports the headline numbers for the full system and for each component turned off
- [x] The model comparison reports accuracy, deflection, unsafe auto-replies, cost per ticket and latency for each provider
- [x] Both tables are committed as results, and their caches are committed
- [x] Tests: turning off a component changes the results on a fixture built to show its effect
- [x] ADR written for what the ablations showed (or didn't)

## Comments

**2026-11-30, decisions from the grilling session**

- Run on today's system (issue 06 baseline, threshold 0.30); issue 16 re-runs these tables after it lands.
- Weeks 3–4 only (200 tickets).
- "Off" means: safety rules: skip the rules node only. Threshold: `NO_CUT_OFF` (2.0), so every best match reaches grounding. Grounding: skip the check, so a match within the threshold drafts straight away. One component off per row, plus the full system.
- Comparison: gpt-oss-120b (Groq) vs `gemini-3.5-flash-lite`, same prompts and threshold, untuned per provider; invalid-output escalations reported.
- Gemini judges both rows; Qwen re-judges every Gemini-row auto-reply and that row reports both accuracies. Self-family bias (and Gemini-generated data) disclosed.
- Cost: list price (dated, sourced) × recorded triage tokens; judge excluded; free tiers noted.
- Latency: `latency_ms` stored in cache entries (final attempt only, no backoff); old gpt-oss entries backfilled by a timing-only pass that keeps cached answers.
- `casewise ablations` / `casewise compare` write `eval/ablations/` and `eval/comparison/`; neither appends to `history.jsonl`.
- One ADR (0009) after the results.

**2026-11-30, progress**

Groq's free-tier daily limit (200k tokens/24h) stopped the latency backfill with 94 gpt-oss calls left. Chose to wait for free quota rather than pay.

**2026-12-02, progress**

- The comparison is complete, gpt-oss latency backfill included.
- Ablations are partly recorded (Groq daily limit again): rules off 200/200, grounding off 199/200, threshold off 137/200. Re-running `casewise ablations` resumes from the cache.

**2026-12-03, done**

All ablation rows recorded; both tables replay identically with no API key. Results and reasoning in ADR 9: every layer stops at least one unsafe reply the others miss (rules 3, threshold 2, grounding 1), and gpt-oss-120b stays the triage model (same deflection and safety as Gemini Flash-Lite, ~30% cheaper per ticket, keeps the judge cross-family).
