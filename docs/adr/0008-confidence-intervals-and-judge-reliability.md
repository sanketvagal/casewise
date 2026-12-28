# 8. Bootstrap intervals on the headline numbers; judge reliability measured by a third-family re-judge

Date: 2026-11-28

Status: Accepted

## Context

The baseline rests on small counts: 200 held-out tickets, 43 auto-replies, 103 must-escalate tickets. A point estimate alone doesn't say whether a later change of a few points is real. Every correctness verdict also comes from one LLM judge (ADR 5). If that judge is lenient or erratic, answer accuracy and deflection inherit the error, and nothing in the run would show it.

Issue 07 named Gemini as the second judge. That was written before ADR 5 made Gemini Flash-Lite the primary judge, and a second Gemini judge would share the first one's blind spots.

## Decision

**Confidence intervals.** Every evaluation reports a 95% percentile bootstrap interval for deflection rate, answer accuracy and unsafe auto-replies. Tickets are resampled with replacement, 10,000 times, with a fixed seed (0), so the same run always reports the same interval. Each resample is scored with the ADR 5 definitions. The intervals go into `latest.json`, `latest.md` and the results history.

A run with no unsafe auto-reply has nothing for the bootstrap to resample, so its unsafe interval is [0, 0]. That overstates what the run shows. In that case the report also gives the rule-of-three 95% upper bound on the unsafe rate: 3 ÷ must-escalate tickets.

**Judge reliability.** `casewise agreement` re-judges saved runs with a second judge from a third model family: Qwen (`qwen/qwen3.8-27b` on Groq). Triage runs on OpenAI's gpt-oss and the primary judge on Google's Gemini. The second judge gets the same rubric, prompt and labeled article as the primary judge, through the same code path, under its own `second_judge_provider` and `second_judge_model` settings.

- **Population:** every auto-reply the primary judge marked correct or incorrect, in both the weeks 1–2 tuning run and the weeks 3–4 baseline. Re-judging changes no triage decision and no threshold, so using weeks 1–2 leaks nothing into tuning. The weeks 1–2 tuning run has no distance cut-off, so it contributes replies the tuned system would have escalated. That gives the judge more replies to grade, including more incorrect ones.
- **Settings:** the second judge runs without reasoning (`reasoning_effort="none"`) and with replies capped at 300 tokens. Groq's free tier allows Qwen 1,000 output tokens a minute and reserves the request's output limit up front, so a reasoning request was refused outright. The primary judge, Flash-Lite, doesn't reason either.
- **Sample:** all of them by default. `--sample N --seed S` draws a seeded subset, stratified by the primary judge's verdict so that the rare "incorrect" replies keep their share, with at least one each while N allows. Raw agreement is reported as undefined when no reply has a verdict from both judges.
- **Report:** raw agreement, Cohen's kappa, the 2×2 table and every disagreement with both judges' reasons. Kappa is undefined when chance agreement is 1, and is then reported as undefined, not as 0 or 1. Replies the second judge can't give a valid verdict for are listed and left out.

Evaluation outcomes now keep each auto-reply's text, so a saved run can be re-judged without triaging again.

## Result

The first recorded run: 124 replies, raw agreement 94.4%, Cohen's kappa 0.33. Gemini marked 6 replies incorrect and Qwen marked 5 incorrect, and they agreed on 2 of them. Six of the 7 disagreements are in the weeks 1–2 no-cut-off run. One is in the baseline (`gen-246`): if Qwen is right, baseline answer accuracy would be 41/43 (95.3%), which is inside its interval.

**Update, 2026-12-27 (issue 20): re-run on the current runs, with Claude as a third judge.** The first run could no longer be replayed, because issues 16 to 18 changed the runs it covered. The new one covers all 197 judged replies: 120 from weeks 1–2 and 77 from the issue 18 baseline (`eval/agreement/latest.md`). `claude-opus-5-6` graded them under the same rubric and labeled article, at medium effort. Its verdicts change no metric.

| Judges | Raw agreement | Cohen's kappa |
| --- | ---: | ---: |
| Gemini and Qwen | 90.9% | 0.315 |
| Gemini and Claude | 85.3% | 0.158 |
| Qwen and Claude | 86.3% | 0.351 |

- **Gemini is the most lenient.** It marked 9 replies incorrect, Qwen 19 and Claude 28. All three marked the same 4 incorrect.
- **The headline depends on the judge.** The baseline has 78 auto-replies. One (`gen-361`) cites the wrong article and is wrong without judging. Of the other 77, Gemini marks 2 incorrect, Qwen 6 and Claude 9, so accuracy is 96.2% (75/78), 91.0% (71/78) or 87.2% (68/78).
- **Claude is not the answer key.** Of the 19 replies where it disagrees with both others, it marked 18 incorrect. Many of those are for small additions, such as calling PDF "the most common choice". Others name a wrong step, such as a menu path the article doesn't give. Whether the small ones should count is a question about the rubric.
- **Gemini stays the primary judge.** Changing the judge or the rubric after seeing these results would start a new baseline (ADR 5). Hand-grading the replies the judges split on would show which one is closest.

## Considered options

- **Gemini Flash as the second judge.** This is what the issue said. Rejected: it's the same family as the primary judge, so kappa would mostly measure model size.
- **Claude as the second judge.** Rejected for now: it needs a new provider, a new dependency and a paid key, while Qwen uses the existing Groq provider and key. Update, 2026-12-27: Claude was added as a third judge instead (see Result). Qwen 3.8 is a Groq preview model and may be retired, but the cache keeps the recorded run replayable (ADR 2).
- **Baseline replies only.** Rejected: 43 replies with 42 marked correct gives a kappa that a single disagreement can swing across its whole range.
- **Normal-approximation (Wald) intervals.** Rejected: they leave [0, 1] near the edges, and answer accuracy is close to 100%.
- **Bootstrap intervals on kappa.** Deferred: with a handful of "incorrect" verdicts, the interval would be too wide to say anything.

## Consequences

- Kappa is low whenever almost every reply is correct, even when the judges rarely disagree. That is the prevalence effect. The report puts raw agreement and the disagreement list next to kappa, and these, not kappa alone, show whether the judge holds up.
- A disagreement is a prompt to read the reply, not a verdict. Neither judge is ground truth. Changing the rubric still starts a new baseline (ADR 5).
- Re-recording the agreement run needs `GROQ_API_KEY`. Replaying it needs nothing.
- Runs saved before this change have no reply text and are refused by `casewise agreement` until they are replayed.
