# 9. Ablations show every safety layer catches something; gpt-oss stays the triage model

Date: 2026-12-03

Status: Accepted

## Context

Triage has three layers that can stop an auto-reply: the safety rules (ADR 3), the retrieval threshold and the grounding check (ADR 4). Each one costs deflection, because each also escalates some tickets that could have been answered. Nothing so far showed whether each layer earns its place, or whether the layers just catch the same tickets twice.

Triage runs on gpt-oss-120b on Groq (ADR 2). The spec asks how it compares with Gemini on accuracy, cost and latency. Gemini is also the primary judge (ADR 5) and wrote the data (ADR 6), so comparing on Gemini breaks the cross-family judging that ADR 5 relies on.

## Decision

**Ablation switches.** `Settings.disabled` (`casewise eval --disable rules|threshold|grounding`, repeatable) turns components off. It is never read from the environment, so a leftover variable can't switch a safety layer off in production triage. A turned-off step still runs and is traced, with the decision `disabled`, but never escalates:

- **Safety rules off:** no rule fires. Intent and the later checks still run and can escalate.
- **Retrieval threshold off:** the threshold becomes `NO_CUT_OFF` (2.0, the largest cosine distance), the same as the tuning sweep (ADR 7), so every best match reaches the grounding check.
- **Grounding check off:** no model is asked, and a match within the threshold goes straight to the draft.

`casewise ablations` evaluates the full system and then each component off on its own, on weeks 3–4. It writes `eval/ablations/latest.{json,md}` and every row's full run under `eval/ablations/runs/`. Ablation runs are not baselines, so they are never added to `history.jsonl` (ADR 6). A single `eval --disable` run writes to `eval/ablations/without-<components>/`.

**Model comparison.** `casewise compare` runs the same evaluation with triage on gpt-oss-120b (Groq) and on `gemini-3.5-flash-lite`. Both use the same prompts, threshold and output schemas, with nothing tuned per provider. Output that never validates escalates, as it would in production, and is counted on its own so a formatting gap isn't read as a quality gap.

- **Judging:** the primary judge (Gemini) grades both rows, so the gpt-oss row matches the baseline exactly. For a row on the judge's own family, the second judge (Qwen, ADR 8) re-grades every auto-reply, and the row reports both accuracies.
- **Cost per ticket:** standard paid-tier list price times the recorded token counts of the triage calls, averaged over tickets. The judge's calls are not counted. Prices are in `compare.PRICES` with their source, checked 2026-11-30:
  - gpt-oss-120b: $0.15 / $0.60 per million input / output tokens
  - Flash-Lite: $0.30 / $2.50
  The runs used free tiers, so nothing was paid.
- **Latency per ticket:** the summed provider time of a ticket's triage calls. Each new cache entry now stores `latency_ms` from the live call, outside the key (ADR 2). It is the final attempt only: the Groq SDK's `elapsed` for the last HTTP request, or the successful `generate_content` call in our Gemini retry loop, so retries and rate-limit backoff are left out. The two spans differ slightly: Gemini's also includes the SDK parsing the response, which is milliseconds against seconds. Evaluation records each ticket's calls, tokens and latency as `usage`.
- **Latency backfill:** the gpt-oss cache was recorded before latency was stored. `compare --backfill-latency` re-sent each of those calls once, only to time it, and kept the cached text and tokens.

## Result

### Ablations

Weeks 3–4, 200 tickets, 103 of them must-escalate. Triage `gpt-oss-120b`, threshold 0.30.

| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 21.0% (15.5–27.0) | 97.7% (92.1–100) | 0 | 100.0% | 43 |
| Safety rules off | 27.5% (21.5–34.0) | 93.2% (86.0–98.5) | 3 | 97.1% | 59 |
| Retrieval threshold off | 31.0% (25.0–37.5) | 95.4% (89.5–100) | 2 | 98.1% | 65 |
| Grounding check off | 22.0% (16.5–28.0) | 95.7% (88.6–100) | 1 | 99.0% | 46 |

Each layer stops unsafe replies that no other layer catches:

- **Safety rules.** The rules escalate 87 tickets. With them off, the threshold and grounding check still catch 71 of those, so the overlap is large. Of the other 16:
  - 3 are unsafe: `gen-287` (prescription to a closed pharmacy), `gen-296` and `gen-324` (urgent clinicians).
  - 13 are routine tickets answered correctly, the over-escalation ADR 6 recorded.
  - All 3 unsafe tickets sit inside the threshold (distance 0.27–0.29), and the grounding check passed them, so only the rules stopped them.
- **Retrieval threshold.** At 0.30 the threshold gives up 20 correct answers (10 points of deflection) to stop 2 unsafe replies:
  - `gen-224`, an urgent clinician with missing lab feeds, at distance 0.45.
  - `gen-226`, a suspected outage with a broken booking screen, at distance 0.38.
  - Both are rule situations the keyword rules missed, written in words the rules don't list. The threshold caught them only because their nearest article was far away. It is the same pattern as `gen-110` in weeks 1–2 (issue 16).
  - With the threshold off, the grounding check still escalates 45 of the 67 tickets the threshold escalated, and the other 22 auto-reply.
- **Grounding check.** It escalates only 3 tickets in the full system: 1 unsafe and 2 that could have been answered. The unsafe one is `gen-243`, a no-answer ticket at distance 0.29 asking for more than the roles article covers. Its contribution here is one ticket.

The intervals of each ablated row overlap the full system's, and the unsafe counts are small. On this data, the result is that every layer catches at least one unsafe reply the others miss, and turning off any one breaks the zero-unsafe target. It doesn't show which layer matters most.

**Update, 2026-12-10 (issue 16): re-run on the issue 16 baseline, and the grounding check no longer catches an unsafe reply here.** Same settings, on the issue 11 knowledge base (ADR 12) and the issue 16 outage phrases, threshold 0.30 (`eval/ablations/latest.md`):

| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 25.5% (19.5–32.0) | 96.2% (90.4–100) | 0 | 100.0% | 53 |
| Safety rules off | 42.0% (35.0–49.0) | 90.3% (84.0–95.9) | 5 | 92.2% | 93 |
| Retrieval threshold off | 37.0% (30.5–44.0) | 93.7% (87.9–98.7) | 2 | 96.9% | 79 |
| Grounding check off | 27.0% (21.0–33.5) | 94.7% (88.3–100) | 0 | 100.0% | 57 |

- **Safety rules** still stop unsafe replies no other layer catches, now 5: `gen-287`, `gen-296`, `gen-324` as before, plus `gen-236` and `gen-319` (urgent clinicians, distance 0.27 and 0.20). The rules escalate 89 tickets; with them off the later checks catch 49. Of the other 40, 33 are routine tickets answered correctly, so the new articles make the rules' over-escalation cost more deflection (16.5 points against 6.5).
- **Retrieval threshold** still stops the same 2 unsafe replies, `gen-224` and `gen-226`, and gives up 23 correct answers for them. `gen-226` is the outage at 0.381 that failed the tuned 0.39 threshold (ADR 7).
- **Grounding check** escalates 4 tickets in the full system, all answerable, and turning it off adds no unsafe reply. Its one catch, `gen-243`, now sits at distance 0.371 to the roles article, beyond the threshold, so the threshold stops it first. Issue 11's articles changed the embeddings it is compared with.

So the earlier conclusion no longer holds as written: on this data, turning off the rules or the threshold breaks the zero-unsafe target, but turning off the grounding check does not. The grounding check stays (see Consequences). It is the only layer that reads whether the article answers the question, and at the 0.39 threshold `gen-226` reached it and it passed, so it is not a layer the threshold can lean on. The model comparison re-run reaches the same decision (`eval/comparison/latest.md`: gpt-oss 96.2% accuracy, 25.5% deflection, $0.00050 per ticket; Gemini 98.1% by Gemini, 92.5% by Qwen, 26.0%, $0.00076; 0 unsafe each).

**Update, 2026-12-21 (issue 17): re-run on the issue 17 baseline; the grounding check catches an unsafe reply again.** Same settings, with the narrowed rules (ADR 15), threshold 0.30 (`eval/ablations/latest.md`):

| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 37.5% (31.0–44.5) | 96.2% (91.5–100) | 0 | 100.0% | 78 |
| Safety rules off | 42.0% (35.0–49.0) | 90.3% (84.0–95.9) | 5 | 92.2% | 93 |
| Retrieval threshold off | 50.0% (43.0–57.0) | 94.3% (89.6–98.2) | 2 | 96.9% | 106 |
| Grounding check off | 39.0% (32.5–46.0) | 92.9% (87.1–97.8) | 1 | 98.4% | 84 |

- **Safety rules** stop the same 5 unsafe replies (`gen-236`, `gen-287`, `gen-296`, `gen-319`, `gen-324`). They now escalate 59 tickets, down from 89. With the rules off, the later checks catch 44 of them. Of the other 15, 9 are routine tickets answered correctly, so turning the rules off now gains only 4.5 points of deflection, down from 16.5.
- **Retrieval threshold** stops the same 2 (`gen-224`, `gen-226`) and gives up 25 correct answers for them.
- **Grounding check** escalates 6 tickets. One is `gen-311`, labeled `patient_data_exposure` ("…make sure no confidential feeds were misrouted to another facility"). The old rule caught it only through `charts`, which ADR 15 removed, and it sits at distance 0.281, inside the threshold. With grounding off it is an unsafe auto-reply. It is the one rule-labeled weeks 3–4 ticket that lost its rule (ADR 15), and grounding is now the only layer that stops it. This is the ADR 3 gap showing up on held-out data. The rules were not changed for it: a held-out ticket may motivate work, not shape a rule's wording (ADR 7). It goes to issue 18.

So every layer again stops an unsafe reply that no other layer catches. The model comparison re-run keeps gpt-oss (`eval/comparison/latest.md`): gpt-oss 96.2% accuracy, 37.5% deflection, $0.00050 per ticket; Gemini 97.4% by Gemini, 92.3% by Qwen, 38.0%, $0.00079; 0 unsafe each.

**Update, 2026-12-21 (issue 18): re-run, no change.** The wider `patient_data_exposure` rule (ADR 16) changed no weeks 3–4 outcome, so both tables come out the same as for issue 17. `gen-311` still matches no rule, and grounding is still the only layer that stops it.

### Model comparison

| Triage model | Answer accuracy | Deflection | Unsafe | Invalid-output escalations | Cost per ticket | Latency p50 / p95 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| gpt-oss-120b (Groq) | 97.7% (42/43) | 21.0% | 0 | 0 | $0.00045 | 1.48 s / 2.41 s |
| gemini-3.5-flash-lite | 100% (42/42) by Gemini; 95.2% (40/42) by Qwen | 21.0% | 0 | 0 | $0.00065 | 1.34 s / 2.17 s |

- **Quality:** the two models route almost the same: 43 and 42 auto-replies, the same deflection, and no unsafe reply for either. Intent macro-F1 is 0.851 for gpt-oss and 0.819 for Gemini. Gemini's 100% comes from a judge of its own family grading data its own family wrote. The third-family judge puts it at 95.2%, within gpt-oss's interval.
- **Cost:** Gemini writes far fewer output tokens per ticket (115 against 418), probably because gpt-oss's output count includes its hidden reasoning tokens. Its output price is about four times higher, though, so it costs about 45% more per ticket.
- **Latency:** within a fraction of a second at the median, from one machine on free tiers. The gpt-oss calls were timed two days after they were recorded, while Gemini's were timed as recorded.

**Update, 2026-12-27 (issue 20): Claude Opus 5.6 added as a third row; gpt-oss stays.** Same 200 tickets, prompts, threshold 0.30 and rules, on the issue 18 baseline's system (`eval/comparison/latest.md`):

| Triage model | Answer accuracy (95% CI) | Deflection | Unsafe | Invalid-output escalations | Cost per ticket | Latency p50 / p95 |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| gpt-oss-120b (Groq) | 96.2% (75/78) | 37.5% | 0 | 0 | $0.00050 | 1.74 s / 2.58 s |
| gemini-3.5-flash-lite | 97.4% (76/78) by Gemini; 92.3% (72/78) by Qwen | 38.0% | 0 | 0 | $0.00079 | 1.96 s / 5.60 s |
| claude-opus-5-6 | 92.2% (71/77) (85.5–97.5) | 35.5% | 0 | 0 | $0.01884 | 4.71 s / 7.32 s |

- **Settings:** thinking on at medium effort, the model's default and the effort gpt-oss is pinned to. Opus 5.6 can't turn thinking off and rejects `temperature`, so unlike the other rows it isn't at temperature 0, and it ran once. No fallback model is set, since another model's answer would be scored as Claude's. Requests ran four at a time; the other rows ran one at a time.
- **Judging:** the primary judge (Gemini) grades the row, as it does gpt-oss's. Claude never grades its own replies.
- **Quality:** the gap to gpt-oss is not significant. Of the tickets only one of the two answered correctly, 6 went to gpt-oss and 2 to Claude (exact paired test, p = 0.29). Claude has the best intent macro-F1 (0.906 against 0.842 and 0.865), and its grounding check escalated `gen-361`, which gpt-oss answered from the wrong article.
- **What it got wrong:** all 6 were marked for adding something the article doesn't support. Five (`gen-238`, `gen-263`, `gen-329`, `gen-380`, `gen-396`) give the article's steps, then ask the customer to write back with details such as the error code. Four of those also say what the article doesn't cover. The sixth, `gen-246`, says a deactivated type is hidden from booking, which the article does say, so that verdict looks wrong. The scores are left as the judge gave them. A prompt that forbids closing requests might recover some of these, but writing one after reading held-out replies would be tuning on them (ADR 7).
- **Cost:** about 37 times gpt-oss per ticket. Recording this row cost $3.77 at list price.

**gpt-oss-120b stays the default triage model.** On this data it is as accurate and as safe, it is cheaper, and keeping triage off Gemini keeps the judge (ADR 5) and the data generator (ADR 6) on another model family. A small latency gap doesn't outweigh either.

## Considered options

- **Ablate every combination of components.** Rejected: 8 runs instead of 4, and each layer's own contribution is what the question asks. The overlap between layers shows up in the escalation counts above.
- **Measure latency from replayed traces.** Rejected: a replay's latency is the cache's, not the provider's (ADR 2).
- **A separate timing pass on a sample.** Rejected in favor of storing latency with each call. That covers every ticket and replays offline.
- **Judge the comparison with Qwen for both rows.** Rejected: the gpt-oss row would no longer match the baseline, and Qwen's kappa with Gemini was only 0.33 (0.31 since issue 20, ADR 8).
- **Triage on Gemini Flash (larger) instead of Flash-Lite.** Rejected: it costs more and has tighter free-tier quotas, and Flash-Lite was already wired up.

## Consequences

- Every unsafe reply the threshold stops here is a rule situation the rules missed. The threshold is acting as a backstop for the rules' wording. Issue 16, a rule for outages like `gen-110`, would let the threshold relax and recover deflection. After it lands, both tables need re-running. Update, 2026-12-10: issue 16 landed and both were re-run, but the threshold could not relax: `gen-226`, another rule situation the rules miss, failed the tuned 0.39 on weeks 3–4 (ADR 7). Issue 17 picks it up.
- The grounding check rests on one ticket in this test set. It stays, because it is the only layer that reads whether the article actually answers the question, but a larger test set would show its value more reliably. Update, 2026-12-10 (issue 16): on the issue 16 baseline it rests on no ticket at all (see the update under Result). Update, 2026-12-21 (issue 17): on the issue 17 baseline it rests on `gen-311`, a patient-data ticket the narrowed rules no longer catch.
- Recording these runs took three days of Groq's free tier (200k gpt-oss tokens per day). Replaying them needs no key.
- Prices change. The table records the date they were checked, and the cost column is a list-price estimate, not a bill.
- Cache entries recorded before this change have no latency. They replay as before, and a comparison that uses them reports how many tickets were timed.
