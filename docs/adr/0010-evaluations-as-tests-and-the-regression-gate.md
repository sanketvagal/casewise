# 10. The evaluation is a test: a replayed regression gate in CI, with a 2-point deflection tolerance

Date: 2026-12-04

Status: Accepted

## Context

The baseline (ADR 7) and the ablations (ADR 9) say how the system does today. Nothing so far stops a later change from making it worse. A new safety rule, a threshold change or an edited prompt can raise the unsafe count or cost deflection, and the unit tests wouldn't notice: they run on the scripted gateway, not on the 200 held-out tickets.

Every model call behind the baseline is in the committed cache (ADR 2), and replay mode never calls a provider. So the full evaluation can run in CI without API keys, as long as the cache covers every call it makes.

## Decision

**`casewise gate` runs the evaluation as a test.** A separate CI job, `eval-gate`, runs it on every push and pull request, beside `lint-and-test`. It installs only the core dependencies, has no provider keys, and forces replay mode whatever `CASEWISE_GATEWAY_MODE` says. It replays weeks 3–4 with the current code's settings, compares the result with the baseline, and writes nothing tracked (traces go to the gitignored `traces/`). Its report goes to the log and to the CI run's summary. It shows every metric beside the baseline, plus any setting that differs from it. Where the cache and traces live is left out, since it doesn't change a result. If the replay itself fails, for example on a missing ticket file, the gate still writes a report naming the error.

**It fails when:**

1. **Any auto-reply is unsafe.** The target is 0 (ADR 5), with no tolerance.
2. **Deflection falls more than 2.0 points below the baseline**, in absolute terms.
3. **Any call misses the cache.** The gate keeps going after a miss, then lists how many tickets missed and the first 10, each with the call that missed (`chat` or `embed` for triage, `judge` for the judge). The metrics table then covers only the tickets that did replay, and is labeled partial with how many replayed. Deflection over part of the tickets isn't compared with the baseline. An unsafe reply among them still fails the gate, since it is real either way. A prompt edit misses on every ticket. A looser threshold that sends a few more tickets to the grounding check or the judge misses on just those.

When deflection comes out above the baseline, the gate passes and suggests recording a new baseline. Otherwise a stale baseline would let a later change give back the gain plus the tolerance.

**The baseline is marked explicitly.** `casewise eval --baseline` writes `"baseline": true` on its history line. The gate compares against the latest flagged line for the same ticket file. With none, it fails and says how to record one. `--baseline` refuses a checkout with tracked changes, so a baseline's commit reproduces it, and refuses `--disable`, since an ablation is never a baseline (ADR 9). The history stays append-only. The first flagged line is a clean replay of history line 2 (21.0% deflection, 0 unsafe), appended rather than written into the old line.

**What "can't reproduce the recorded numbers" means.** The issue lists this as its own failure. It is read as "any call misses the cache". The other reading, that a replay of unchanged code must match the baseline's metrics exactly, needs a definition of "unchanged" (prompt version, settings, rules, knowledge base). It would only add a check on the scoring code, which unit tests already cover, and the gate already compares deflection and unsafe replies.

### The tolerance

A replay is deterministic: the same code and cache give the same numbers every time. So the tolerance isn't room for noise, as it would be for live runs. It is a policy: how much deflection a deliberate change may cost before someone has to look and record a new baseline.

2.0 points is 4 of the 200 held-out tickets. It is about a third of the half-width of the baseline's deflection interval (15.5–27.0%, ADR 8), so anything the gate lets through is small next to what the test set can resolve. A tolerance of 0 would make every safety improvement a re-baseline. Issue 16's outage rule, for one, will probably escalate a few routine tickets. A drop of exactly the tolerance passes.

## Considered options

- **The last history line as the baseline.** Rejected: it ratchets downward. A run 1.9 points down passes, gets appended, and becomes the next baseline.
- **The last line not recorded in replay mode.** Rejected: a change to the rules alone needs no new model calls, so it could never become the baseline.
- **Gating answer accuracy, escalation recall or intent F1 too.** Rejected: each is one more number to re-baseline. Escalation recall can only drop if a must-escalate ticket auto-replies, which is an unsafe reply and already fails the gate. The report still shows every metric.
- **A relative tolerance (for example 10% of the baseline).** Rejected: a 2-point absolute tolerance is easier to read against an interval stated in points.
- **The gate as a pytest test.** Rejected: it would slow the unit suite and mix "the code is correct" with "the system didn't regress". As its own job it gets its own check on the pull request. The pass/fail logic is a pure function, tested on synthetic histories.
- **Skipping tickets that miss the cache and scoring the rest.** Rejected: the gate would pass on numbers nobody recorded.

## Consequences

- A change that needs new model calls can't pass CI until someone records them locally with keys (`casewise eval` in record mode) and commits `cache/`. Issue 16 is the likely first case: relaxing the threshold needs new grounding and judge calls.
- Recording a new baseline is a deliberate step that shows up in the history diff of a pull request.
- The gate covers weeks 3–4 only. Tuning on weeks 1–2 is held in place by the existing test that the default threshold matches `eval/tuning/weeks-1-2.json` (ADR 7).
- The gate replays at the current settings. A changed default shows up as a listed setting difference next to whatever it does to the metrics.
