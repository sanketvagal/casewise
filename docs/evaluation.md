# Evaluation

The full results, with error margins and the choices behind them. The [README](../README.md) has the short version, and the [glossary](../GLOSSARY.md) defines every term.

The numbers in the tables are generated from the committed results by `casewise readme`, and CI fails when one is out of date.

## Headline

These are the results on the held-out weeks 3–4.

- **Deflection rate** is the share of all tickets that got a correct automatic answer. A wrong answer is a failure and doesn't count.
- **Answer accuracy** is the share of automatic answers that were correct.
- **Unsafe auto-replies** are automatic answers to tickets that needed a person. The target is zero.
- **95% CI** is the range each number could plausibly fall in, given only 200 tickets.

<!-- casewise:headline -->
| Metric | Value | 95% CI |
| --- | --- | --- |
| Deflection rate | 37.5% | 31.0% – 44.5% |
| Answer accuracy | 96.2% | 91.5% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. With no unsafe reply to resample, the unsafe interval says nothing on its own: by the rule of three, the unsafe rate is below 4.7% of must-escalate tickets at 95% confidence.

Escalation recall **100.0%** (64 of 64 must-escalate tickets escalated); escalation reason agreement 84.4%. 200 held-out tickets (weeks 3–4), threshold 0.30, triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`. The gate's baseline: line 11 of `eval/results/history.jsonl`, recorded 2026-12-21 at `e00315d`.
<!-- /casewise:headline -->

### What was changed after seeing the test tickets

Two choices were informed by held-out tickets, and both are disclosed in [ADR 7](adr/0007-time-based-split-and-threshold-tuning-protocol.md). A third held-out finding is disclosed and left unfixed.

- `gen-243`: the first weeks 3–4 run had 1 unsafe auto-reply. That led to a change in the grounding prompt. Both runs are in the history, and the first one is the cleaner held-out number.
- The threshold stays at 0.30. After the outage rule (issue 16), tuning on weeks 1–2 chose 0.39. On weeks 3–4, 0.39 let one outage through (`gen-226`), so the threshold was kept at 0.30 (`HELD_OUT_OVERRIDE` in `tune.py`). After the rule changes in issues 17 and 18, tuning chose 0.39 again and the override still holds, with no new weeks 3–4 run at 0.39.
- `gen-311`: narrowing the rules (issue 17, [ADR 15](adr/0015-safety-rule-precision-also-requires-and-no-location-nouns.md)) left one weeks 3–4 patient-data ticket with no rule that catches it. The grounding check escalates it. The rules were not changed for a held-out ticket. Issue 18 then widened the patient-data rule using weeks 1–2 only ([ADR 16](adr/0016-patient-data-recall-wrong-recipient-and-someone-elses-information.md)), and it still doesn't catch this ticket.

## Routing on the held-out tickets

Rows are what should have happened to a ticket, and columns are what casewise did.

<!-- casewise:routing -->
| Label \ Decision | auto_reply | escalate |
| --- | --- | --- |
| auto_reply | 78 | 58 |
| escalate (must-escalate) | 0 | 64 |

| Class | Precision | Recall |
| --- | --- | --- |
| auto_reply | 100.0% | 57.4% |
| escalate | 52.5% | 100.0% |

Intent macro-F1 0.842. Unjudged auto-replies (counted incorrect): 0.
<!-- /casewise:routing -->

A model from another family, the judge, grades each auto-reply against its labeled article. Two more judges graded the same 197 replies, 120 from weeks 1–2 and 77 from the headline run. Qwen agrees with the judge on 90.9% of them and Claude on 85.3%. Cohen's kappa, which corrects for agreement by chance, is 0.31 and 0.16. It is low partly because nearly every reply is correct, and partly because the other two are stricter: Gemini marked 9 replies incorrect, Qwen 19 and Claude 28.

The headline accuracy depends on the judge. The same 78 auto-replies score 96.2% (75) by Gemini, 91.0% (71) by Qwen and 87.2% (68) by Claude. The headline keeps Gemini, the judge chosen before any of these runs. See the [agreement report](../eval/agreement/latest.md) and ADRs [5](adr/0005-metric-definitions-and-the-judge.md) and [8](adr/0008-confidence-intervals-and-judge-reliability.md).

## Turning off one safety layer at a time

This kind of test is called an ablation. Each row turns off one check and runs the same tickets again.

<!-- casewise:ablations -->
| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe auto-replies | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 37.5% (31.0% – 44.5%) | 96.2% (91.5% – 100.0%) | 0 | 100.0% | 78 |
| Safety rules off | 42.0% (35.0% – 49.0%) | 90.3% (84.0% – 95.9%) | 5 | 92.2% | 93 |
| Retrieval threshold off | 50.0% (43.0% – 57.0%) | 94.3% (89.6% – 98.2%) | 2 | 96.9% | 106 |
| Grounding check off | 39.0% (32.5% – 46.0%) | 92.9% (87.1% – 97.8%) | 1 | 98.4% | 84 |
<!-- /casewise:ablations -->

Turning off any layer lets at least one unsafe reply through that the others don't catch. For the grounding check it is a single ticket, `gen-311`. That check is also the only layer that reads whether the article answers the question ([ADR 9](adr/0009-ablations-and-model-comparison.md)).

## Model comparison

<!-- casewise:comparison -->
| Triage model | Answer accuracy (95% CI) | Deflection (95% CI) | Unsafe | Invalid-output escalations | Cost per ticket | Latency p50 / p95 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `openai/gpt-oss-120b` (groq) | 96.2% (91.5% – 100.0%) | 37.5% (31.0% – 44.5%) | 0 | 0 | $0.00050 | 1.74 s / 2.58 s |
| `gemini-3.5-flash-lite` (gemini) | 97.4% (93.4% – 100.0%); 92.3% by `qwen/qwen3.8-27b` | 38.0% (31.5% – 45.0%) | 0 | 0 | $0.00079 | 1.96 s / 5.60 s |
| `claude-opus-5-6` (anthropic) | 92.2% (85.5% – 97.5%) | 35.5% (29.0% – 42.5%) | 0 | 0 | $0.01884 | 4.71 s / 7.32 s |
<!-- /casewise:comparison -->

gpt-oss stays the triage model. On these tickets it is as safe as Gemini, about as accurate and cheaper, and it keeps triage on a different model family from the judge and the data generator. Gemini's accuracy is graded by its own family, so its replies were also graded by Qwen. Cost is list price times recorded tokens. The gpt-oss and Gemini runs used free tiers ([ADR 9](adr/0009-ablations-and-model-comparison.md)).

Claude Opus 5.6 was added later to see whether a much stronger model does better. Here it didn't. It got 71 of 77 automatic replies right against 75 of 78 for gpt-oss, at about 37 times the cost and nearly three times the wait. Neither let a risky ticket through. The accuracy gap is too small to call on 200 tickets. All 6 of its replies marked wrong were marked for adding something the article doesn't say, and 5 of those ended by asking the customer to write back with details. The prompts were written for gpt-oss and weren't tuned for Claude.

## Before and after the missing articles

`casewise insights` grouped the escalated weeks 1–2 tickets and labeled the likely knowledge-base gaps. A model wrote the articles it called for. Weeks 3–4 were then evaluated on both knowledge bases, with the threshold, prompts, rules and models unchanged ([ADR 12](adr/0012-closing-the-gaps-and-the-before-and-after.md)).

<!-- casewise:before-after -->
| Metric | Before | 95% CI | After | 95% CI |
| --- | --- | --- | --- | --- |
| Deflection rate | 21.0% | 15.5% – 27.0% | 26.5% | 20.5% – 33.0% |
| Answer accuracy | 97.7% | 92.1% – 100.0% | 96.4% | 90.7% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 | 0 | 0 – 0 |
| Escalation recall | 100.0% | | 100.0% | |

**Change in deflection: +5.5 points** (95% CI +2.0 points to +9.0 points). Paired percentile bootstrap: each of 10,000 resamples (seed 0) draws tickets once and scores both runs on them.
<!-- /casewise:before-after -->

The report found 6 of the 15 simulated gaps, and 6 of its 7 gaps with at least 3 weeks 1–2 tickets ([ADR 11](adr/0011-insights-clustering-report-and-gap-score.md)). The largest gap's new article answered none of its 23 weeks 3–4 tickets, because the `prescription_error` rule escalated them all first. Issue 17 narrowed that rule ([ADR 15](adr/0015-safety-rule-precision-also-requires-and-no-location-nouns.md)). In the headline run above, the article answers 17 of the 23, all judged correct.

## Limitations

- **The text is model-written.** The keyword safety rules were written for tickets generated from labels, so real tickets may slip past them more often.
- **The rules are cautious.** When the data was generated, they escalated about a third of routine tickets (`data/generation-report.md`). Issue 17 has since narrowed two of them.
- **The judge is a model too.** Two stricter judges put the headline accuracy at 91.0% and 87.2% instead of 96.2%, and nobody has checked by hand which one is right.
- **No product defects.** The data has none, so the insights report's defect label has nothing real to find.
- **200 held-out tickets.** The intervals are wide, and the unsafe counts in the ablations are single digits.
