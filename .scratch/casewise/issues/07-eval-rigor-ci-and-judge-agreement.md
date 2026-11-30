# 07: Evaluation rigor: confidence intervals + judge agreement

**What to build:** The evaluation report shows how far each headline number could move, and checks that the judge can be trusted. Bootstrap confidence intervals go on the three headline numbers, and a second model family re-judges a sample, with Cohen's kappa reported.

**Blocked by:** 04, 05

**Status:** done

- [x] Bootstrap confidence intervals on deflection rate, answer accuracy and unsafe auto-replies, with a fixed seed
- [x] A second-family judge (Gemini) re-judges a configurable sample of auto-replies — implemented with Qwen instead; see the second-judge note below and ADR 8
- [x] Cohen's kappa between the two judges is reported, with the disagreements listed
- [x] Tests: on a known case, the interval contains the point estimate and the same seed gives the same interval
- [x] Tests: Cohen's kappa matches a hand-computed example
- [x] ADR written for how judge reliability is measured

## Comments

**2026-11-28 (agent):** These choices were settled with the author before the live run. ADR 8 records them.

- **Second judge:** Qwen (`qwen/qwen3.8-27b` on Groq), not Gemini. Gemini Flash-Lite is already the primary judge (ADR 5), and a same-family re-judge would mostly measure model size. Triage is OpenAI's gpt-oss, so Qwen makes three families.
- **Sample:** every judged reply in the weeks 1–2 tuning run and the weeks 3–4 baseline (124). `--sample N --seed S` draws a seeded subset, stratified by the primary verdict. Re-judging changes no decision, so weeks 1–2 leak nothing into tuning.
- **Recording:** run live by the agent.

**2026-11-28 (agent):** Implemented test-first on branch `07-eval-rigor-ci-and-judge-agreement`.

- **Interface:**
  - `bootstrap_intervals()` in `evaluate.py`. Every evaluation now carries `intervals` (95%, 10,000 resamples, seed 0) in `latest.json`, `latest.md` and the history.
  - When no reply is unsafe, the report adds the rule-of-three upper bound on the unsafe rate.
  - `casewise agreement [--runs ...] [--sample N] [--seed S] [--out eval/agreement]`, backed by `judge_agreement()` and `cohens_kappa()` in `agreement.py`.
  - Outcomes now keep the reply text. Both judges grade through one `judge_reply()`.
- **Settings:** `second_judge_provider` (`groq`) and `second_judge_model`.
  - Groq request options are now per model. Qwen runs without reasoning and with replies capped at 300 tokens, because the free tier's 1,000 output tokens a minute refused a reasoning request outright. gpt-oss is unchanged.
- **Tests:** 19 new, for 116 in all.
  - The interval contains the point estimate. The same seed gives the same interval.
  - The rule-of-three bound.
  - Kappa matches a hand-computed example (0.4), and is undefined when chance agreement is 1.
  - Agreement end to end, with the disagreements, the seeded sample and the second judge's unjudged replies.
  - The CLI under replay.
  - The per-model Groq options.
  - Two deliberate breaks each failed a test: an unseeded bootstrap (after the seed test was tightened to few resamples) and a wrong kappa chance term.
- **Results:**
  - **Baseline intervals:** deflection 21.0% (15.5–27.0%), answer accuracy 97.7% (92.1–100%), unsafe 0 (rate below 2.9% by the rule of three).
  - **Replay:** tune and eval were replayed with no keys. The metrics are unchanged, and the new history line is clean on `11691c4`.
  - **Agreement:** 124 replies, raw agreement 94.4%, kappa 0.33, 7 disagreements (6 in weeks 1–2, 1 in the baseline).
- **For the author:** `gen-246`, the baseline disagreement, is borderline. The reply follows the article's troubleshooting steps but adds "adding the permission will make it visible to patients", a promise the article doesn't make. Qwen's objection has some merit. If you side with Qwen, baseline accuracy would be 41/43 (95.3%). The labels and numbers are left as recorded, since the rubric is fixed (ADR 5).
- **Caveats:**
  - Kappa is low from prevalence (118 of 124 replies marked correct by Gemini), not from frequent disagreement. The report says so next to the number.
  - A first recording attempt with reasoning on stopped after 4 calls on the rate limit. Those 4 entries were deleted before the re-run, because the cache key doesn't include sampling settings (ADR 2).
