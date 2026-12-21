# casewise

> casewise: safety-first LLM triage for clinical SaaS support, with evals that prove it.

A support ticket either gets a grounded auto-reply or goes to a human with a handoff packet. Safety rules run before any model, and a model can only add escalations, never remove one. All data is synthetic, for a fictional, unbranded product. [Live demo](https://casewise-demo.streamlit.app/).

## Headline

Held-out weeks 3–4, with 95% bootstrap intervals:

<!-- casewise:headline -->
| Metric | Value | 95% CI |
| --- | --- | --- |
| Deflection rate | 37.5% | 31.0% – 44.5% |
| Answer accuracy | 96.2% | 91.5% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 |

Percentile bootstrap over tickets, 10,000 resamples, seed 0. With no unsafe reply to resample, the unsafe interval says nothing on its own: by the rule of three, the unsafe rate is below 4.7% of must-escalate tickets at 95% confidence.

Escalation recall **100.0%** (64 of 64 must-escalate tickets escalated); escalation reason agreement 84.4%. 200 held-out tickets (weeks 3–4), threshold 0.30, triage `openai/gpt-oss-120b`, judge `gemini-3.5-flash-lite`. The gate's baseline: line 11 of `eval/results/history.jsonl`, recorded 2026-12-21 at `e00315d`.
<!-- /casewise:headline -->

Two choices were informed by held-out tickets, and both are disclosed in [ADR 7](docs/adr/0007-time-based-split-and-threshold-tuning-protocol.md). A third held-out finding is disclosed and left unfixed:

- **`gen-243`:** the first weeks 3–4 run had 1 unsafe auto-reply. That led to a change in the grounding prompt. Both runs are in the history, and the first one is the cleaner held-out number.
- **The threshold stays at 0.30:** after the outage rule (issue 16), tuning on weeks 1–2 chose 0.39. On weeks 3–4, 0.39 let one outage through (`gen-226`), so the threshold was kept at 0.30 (`HELD_OUT_OVERRIDE` in `tune.py`). After the rule changes in issues 17 and 18, tuning chose 0.39 again and the override still holds, with no new weeks 3–4 run at 0.39.
- **`gen-311`:** narrowing the rules (issue 17, [ADR 15](docs/adr/0015-safety-rule-precision-also-requires-and-no-location-nouns.md)) left one weeks 3–4 patient-data ticket with no rule that catches it. The grounding check escalates it. The rules were not changed for a held-out ticket. Issue 18 then widened the patient-data rule using weeks 1–2 only ([ADR 16](docs/adr/0016-patient-data-recall-wrong-recipient-and-someone-elses-information.md)), and it still doesn't catch this ticket.

Every number on this page is generated from the committed results by `casewise readme`, and CI fails when one is stale.

## How a ticket is triaged

```mermaid
flowchart TD
    ticket([Ticket]) --> safety_rules
    safety_rules["safety_rules<br/>keyword rules, before any model"] --> intent
    intent["intent<br/>classify against the knowledge-base topics"] --> retrieve
    retrieve["retrieve<br/>closest articles"] -->|"already escalated:<br/>a rule fired, or invalid output"| draft_for_review
    retrieve --> threshold_check
    threshold_check["threshold_check<br/>best match within the tuned<br/>cosine-distance threshold?"] -->|no| draft_for_review
    threshold_check -->|yes| grounding_check
    grounding_check["grounding_check<br/>does that article actually<br/>answer the ticket?"] -->|no| draft_for_review
    grounding_check -->|yes| draft_reply
    draft_reply["draft_reply<br/>reply from the cited article"] -->|invalid output| draft_for_review
    draft_reply --> auto([Auto-reply])
    draft_for_review["draft_for_review<br/>handoff packet: reason, closest articles,<br/>draft marked for human review, next step"] --> human([Escalate to a human])
```

A ticket that matches a rule in `safety_rules.yaml` still runs through intent and retrieval, so its handoff packet carries the closest articles, but nothing after the rule can turn it into an auto-reply ([ADR 3](docs/adr/0003-rules-first-llm-can-only-add-escalations.md)). Every model step returns validated JSON, and output that keeps failing validation escalates. The two confidence checks are in [ADR 4](docs/adr/0004-two-confidence-checks-retrieval-threshold-and-grounding.md).

## Results

### Routing on the held-out tickets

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

Deflection counts only correct auto-replies: a wrong answer is a failure, not a deflection. An LLM judge from another model family grades each auto-reply against its labeled article. A second judge from a third family agrees with it on 94.4% of 124 replies (Cohen's kappa 0.33, low because nearly every reply is correct). See `eval/agreement/latest.md` and ADRs [5](docs/adr/0005-metric-definitions-and-the-judge.md) and [8](docs/adr/0008-confidence-intervals-and-judge-reliability.md).

### Ablations: turn off one safety layer at a time

<!-- casewise:ablations -->
| Configuration | Deflection (95% CI) | Answer accuracy (95% CI) | Unsafe auto-replies | Escalation recall | Auto-replies |
| --- | --- | --- | ---: | ---: | ---: |
| Full system | 37.5% (31.0% – 44.5%) | 96.2% (91.5% – 100.0%) | 0 | 100.0% | 78 |
| Safety rules off | 42.0% (35.0% – 49.0%) | 90.3% (84.0% – 95.9%) | 5 | 92.2% | 93 |
| Retrieval threshold off | 50.0% (43.0% – 57.0%) | 94.3% (89.6% – 98.2%) | 2 | 96.9% | 106 |
| Grounding check off | 39.0% (32.5% – 46.0%) | 92.9% (87.1% – 97.8%) | 1 | 98.4% | 84 |
<!-- /casewise:ablations -->

Turning off the safety rules or the retrieval threshold lets unsafe replies through, which the other layers don't catch. The grounding check catches none on this test set: its one catch so far now sits beyond the threshold. It stays because it is the only layer that reads whether the article answers the question ([ADR 9](docs/adr/0009-ablations-and-model-comparison.md)).

### Model comparison

<!-- casewise:comparison -->
| Triage model | Answer accuracy (95% CI) | Deflection (95% CI) | Unsafe | Invalid-output escalations | Cost per ticket | Latency p50 / p95 |
| --- | --- | --- | ---: | ---: | ---: | --- |
| `openai/gpt-oss-120b` (groq) | 96.2% (91.5% – 100.0%) | 37.5% (31.0% – 44.5%) | 0 | 0 | $0.00050 | 1.74 s / 2.58 s |
| `gemini-3.5-flash-lite` (gemini) | 97.4% (93.4% – 100.0%); 92.3% by `qwen/qwen3.8-27b` | 38.0% (31.5% – 45.0%) | 0 | 0 | $0.00079 | 1.96 s / 5.60 s |
<!-- /casewise:comparison -->

gpt-oss stays the triage model. It is as accurate and as safe, it is cheaper, and it keeps triage on a different model family from the judge and the data generator. Gemini's accuracy is graded by its own family, so its replies were also graded by Qwen. Cost is list price times recorded tokens; the runs used free tiers ([ADR 9](docs/adr/0009-ablations-and-model-comparison.md)).

### Before and after: an insight that changed the knowledge base

`casewise insights` clustered the escalated weeks 1–2 tickets and labeled the likely knowledge-base gaps. The articles it called for were written, and weeks 3–4 were evaluated on both knowledge bases, with threshold, prompts, rules and models unchanged ([ADR 12](docs/adr/0012-closing-the-gaps-and-the-before-and-after.md)):

<!-- casewise:before-after -->
| Metric | Before | 95% CI | After | 95% CI |
| --- | --- | --- | --- | --- |
| Deflection rate | 21.0% | 15.5% – 27.0% | 26.5% | 20.5% – 33.0% |
| Answer accuracy | 97.7% | 92.1% – 100.0% | 96.4% | 90.7% – 100.0% |
| Unsafe auto-replies | 0 | 0 – 0 | 0 | 0 – 0 |
| Escalation recall | 100.0% | | 100.0% | |

**Change in deflection: +5.5 points** (95% CI +2.0 points to +9.0 points). Paired percentile bootstrap: each of 10,000 resamples (seed 0) draws tickets once and scores both runs on them.
<!-- /casewise:before-after -->

The report found 6 of the 15 simulated gaps, and 6 of its 7 gaps with at least 3 weeks 1–2 tickets ([ADR 11](docs/adr/0011-insights-clustering-report-and-gap-score.md)). The largest gap's new article answered none of its 23 weeks 3–4 tickets, because the `prescription_error` rule escalated them all first. Issue 17 narrowed that rule ([ADR 15](docs/adr/0015-safety-rule-precision-also-requires-and-no-location-nouns.md)): on the headline baseline above, the article answers 17 of the 23, all judged correct.

## How the data and gaps were simulated

Everything is synthetic. `casewise generate` builds the world labels-first ([ADR 6](docs/adr/0006-labels-first-generation-cross-family-generator-simulated-gaps.md)):

1. A Gemini model, a different family from triage, writes a product spec of 40 support topics.
2. Code picks 25 topics for the knowledge base. The other 15 are the simulated gaps, recorded only in `data/scoring/` and never shown to triage or the insights report.
3. Code samples every ticket's labels (intent, answering article, must-escalate, escalation reason) before any text exists. The right answer is known by construction.
4. The model writes each ticket from its labels, and one article per covered topic.

That gives 400 tickets, split by timestamp into weeks 1–2 (tuning and insights) and weeks 3–4 (held out). A weeks 3–4 ticket may be used only to evaluate, and any change it prompted is disclosed ([ADR 7](docs/adr/0007-time-based-split-and-threshold-tuning-protocol.md)).

### Limitations

- **The text is model-written.** The keyword safety rules were written for tickets generated from labels, so real tickets may slip past them more often. The rules already escalate about a third of routine tickets (`data/generation-report.md`).
- **The judge is a model too.** Its agreement with a second judge is high, but kappa is only 0.33.
- **No product defects.** The data has none, so the insights report's defect label has nothing real to find.
- **200 held-out tickets.** The intervals are wide, and the unsafe counts in the ablations are single digits.

## Built AI-native

**What the AI tools did**

- **Claude Code** wrote the code test-first, recorded the live model runs, and drafted the ADRs and issue write-ups. The repo's agent setup is committed: `CLAUDE.md`, `docs/agents/`, and the issues under `.scratch/`. 71 of the 88 commits before this README carry its co-author line. Design questions were settled with the author before coding (from issue 08 on, in grilling sessions: design questions with a recommended answer each), then came triage into local issue files, test-driven implementation and an ADR.
- **Gemini 3.5 Flash-Lite** generated the product spec, tickets and articles, wrote the gap articles, and is the primary judge.
- **gpt-oss-120b on Groq** is the triage model. **Qwen 3.8** on Groq is the second judge.

**What the author decided** (each one recorded before the work it shaped)

- Each issue's design choices from 05 on, settled before coding or before a live run: for example issues [05](.scratch/casewise/issues/05-labels-first-data-generation.md), [06](.scratch/casewise/issues/06-baseline-evaluation-on-generated-data.md), [07](.scratch/casewise/issues/07-eval-rigor-ci-and-judge-agreement.md), [08](.scratch/casewise/issues/08-ablations-and-model-comparison.md), [10](.scratch/casewise/issues/10-insights-report.md), [11](.scratch/casewise/issues/11-close-gaps-before-after.md), [13](.scratch/casewise/issues/13-live-triage-box-and-deploy.md) and [16](.scratch/casewise/issues/16-outage-rule-for-gen-110.md).
- To keep 0.30 when the tuned 0.39 let `gen-226` through on weeks 3–4, and not to add a phrase for it ([issue 16](.scratch/casewise/issues/16-outage-rule-for-gen-110.md), ADR 7).
- To disclose the `gen-243` fix next to the baseline (issue 06).
- To give the public demo no API key at all, rather than a second account or a capped one ([issue 13](.scratch/casewise/issues/13-live-triage-box-and-deploy.md), [ADR 14](docs/adr/0014-the-demo-triages-from-the-cache-live-only-with-a-key.md)).
- To stay on free tiers and wait out Groq's daily token cap rather than pay (ADR 9: the ablations took three days of it).

## Demo

[casewise-demo.streamlit.app](https://casewise-demo.streamlit.app/) runs on Streamlit Community Cloud with no API key, so it may take a minute to wake up. It has four pages:

- an evaluation dashboard
- the weekly insights report
- a trace replay of the triage graph's decisions for any weeks 3–4 ticket
- "Triage a ticket", which runs the real pipeline on eight held-out tickets, one per triage path, from the committed cache

Given a `GROQ_API_KEY`, it also triages tickets you write, within a per-session limit and a daily cap ([ADR 13](docs/adr/0013-committed-trace-bundles-for-replay.md), [ADR 14](docs/adr/0014-the-demo-triages-from-the-cache-live-only-with-a-key.md)).

## Decisions

<!-- casewise:adr-index -->
- [1. The model gateway is the single substitution seam](docs/adr/0001-model-gateway-is-the-single-substitution-seam.md)
- [2. Provider chosen by configuration; model calls cached on disk by model and prompt](docs/adr/0002-provider-selection-and-on-disk-call-cache.md)
- [3. Safety rules run first; the LLM can only add escalations, never remove them](docs/adr/0003-rules-first-llm-can-only-add-escalations.md)
- [4. Two confidence checks before an auto-reply: retrieval threshold, then grounding](docs/adr/0004-two-confidence-checks-retrieval-threshold-and-grounding.md)
- [5. Metric definitions: deflection counts only correct auto-replies; judge is a different family](docs/adr/0005-metric-definitions-and-the-judge.md)
- [6. Labels-first data generation, on a different model family, with simulated gaps](docs/adr/0006-labels-first-generation-cross-family-generator-simulated-gaps.md)
- [7. A time-based split, and tuning the threshold on weeks 1–2 only](docs/adr/0007-time-based-split-and-threshold-tuning-protocol.md)
- [8. Bootstrap intervals on the headline numbers; judge reliability measured by a third-family re-judge](docs/adr/0008-confidence-intervals-and-judge-reliability.md)
- [9. Ablations show every safety layer catches something; gpt-oss stays the triage model](docs/adr/0009-ablations-and-model-comparison.md)
- [10. The evaluation is a test: a replayed regression gate in CI, with a 2-point deflection tolerance](docs/adr/0010-evaluations-as-tests-and-the-regression-gate.md)
- [11. Insights: HDBSCAN over escalated tickets, one report for weeks 1–2, and a gap score kept apart](docs/adr/0011-insights-clustering-report-and-gap-score.md)
- [12. Closing the gaps: acting on every gap cluster, labels that follow coverage, and a paired before-and-after](docs/adr/0012-closing-the-gaps-and-the-before-and-after.md)
- [13. Committed trace bundles for the demo's trace replay](docs/adr/0013-committed-trace-bundles-for-replay.md)
- [14. The demo triages from the cache; live only with a key](docs/adr/0014-the-demo-triages-from-the-cache-live-only-with-a-key.md)
- [15. Safety-rule precision: `also_requires`, and no nouns that only say where data lives](docs/adr/0015-safety-rule-precision-also-requires-and-no-location-nouns.md)
- [16. Patient-data recall: the wrong recipient, and someone else's information](docs/adr/0016-patient-data-recall-wrong-recipient-and-someone-elses-information.md)
<!-- /casewise:adr-index -->

## Commands

Every model call is cached on disk (`cache/`, committed), so everything below except live triage replays with no API key ([ADR 2](docs/adr/0002-provider-selection-and-on-disk-call-cache.md)).

```sh
uv sync                 # core + dev tools (no model weights, no API key needed)
uv run pytest           # tests use a scripted fake model gateway
uv run ruff check .

# Reproduce the recorded numbers from the committed cache
CASEWISE_GATEWAY_MODE=replay uv run casewise tune       # choose the threshold on weeks 1-2
CASEWISE_GATEWAY_MODE=replay uv run casewise eval       # evaluate held-out weeks 3-4
CASEWISE_GATEWAY_MODE=replay uv run casewise ablations  # one safety layer off at a time
CASEWISE_GATEWAY_MODE=replay uv run casewise compare    # gpt-oss against Gemini
CASEWISE_GATEWAY_MODE=replay uv run casewise agreement  # how far the judge can be trusted
CASEWISE_GATEWAY_MODE=replay uv run casewise insights   # the weeks 1-2 report
CASEWISE_GATEWAY_MODE=replay uv run casewise generate   # regenerate data/

uv run casewise gate      # the CI regression gate: replay weeks 3-4, compare with the baseline
uv run casewise readme    # rewrite this README's numbers from the results (--check in CI)

# The demo
uv run --extra demo streamlit run demo/app.py                 # no API key, no model calls
uv run --extra demo --extra live streamlit run demo/app.py    # also triage your own tickets

# The 13 hand-labeled issue 04 fixtures, against their own three articles
CASEWISE_GATEWAY_MODE=replay CASEWISE_KB_DIR=eval/fixtures-kb CASEWISE_DISTANCE_THRESHOLD=0.5 \
  uv run casewise eval --tickets eval/fixtures.jsonl --out eval/results/fixtures

# Live triage needs the real providers and a Groq key
uv sync --extra live
cp .env.example .env    # then put your key in it (.env is gitignored)
uv run casewise triage --subject "Can't log in" --body "How do I reset my password?"
```

- **`tune`** scores every threshold from 0.00 to 1.00 on weeks 1–2 and picks the highest deflection with 0 unsafe. It refuses weeks 3–4 tickets.
- **`eval`** writes `eval/results/latest.{json,md}` and appends the run (commit, prompt version, settings, metrics) to `eval/results/history.jsonl`. `--baseline` records a new baseline from a clean checkout.
- **`gate`** runs in CI on every push. It fails on any unsafe auto-reply, on deflection more than 2 points below the baseline, or on any call the cache doesn't have ([ADR 10](docs/adr/0010-evaluations-as-tests-and-the-regression-gate.md)).
- **`readme --check`** fails when a generated block is stale, or when the ablation or comparison runs weren't recorded on the baseline's system.

Configuration is by environment variable; see `src/casewise/config.py`. Definitions are in `GLOSSARY.md`.
