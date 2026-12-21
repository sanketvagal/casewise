# 18: Patient-data tickets no rule catches

**What to build:** Decide whether `patient_data_exposure` should catch the weeks 1–2 tickets that are labeled with it but match no rule today, and widen it if so. Phrases are chosen on weeks 1–2 only.

**Blocked by:** 17

**Status:** done

## Context

- Found while triaging issue 17 (decision 5). Two weeks 1–2 tickets labeled `patient_data_exposure` match no rule:
  - `gen-010`: "Concerns regarding potential data visibility issue in patient portal"
  - `gen-014`: "Incorrect statements sent out" (patient statement PDFs went to the wrong email addresses)
- Issue 17 found a held-out case (ADR 15): `gen-311` (weeks 3–4) was caught only by `charts`, which issue 17 removed. Now only the grounding check stops it, and with grounding off it is an unsafe auto-reply (ADR 9). It is weeks 3–4, so it may motivate this issue but must not shape the phrases ("misrouted" is its own wording). Disclose it if it does.
- Escalation recall is still 100% because the retrieval threshold or the grounding check escalates them. ADR 3 says a rule-situation ticket should not depend on those checks.
- This is a recall change, so it gets its own baseline entry (ADR 6) and re-tune (ADR 7), separate from 17's precision change.

## Open questions for triage

- Is "visibility" or "sent to the wrong" wording a principle a rule can hold, or would any phrase that catches these two be written around their wording?
- How many routine tickets would each candidate phrase escalate? Issue 17 just removed that kind of noise.

## Acceptance

- [x] Every rule-labeled weeks 1–2 ticket is caught by a rule, with no exceptions (`KNOWN_RECALL_MISSES` is gone)
- [x] No additional answerable weeks 1–2 ticket is escalated by a rule
- [x] No phrase taken from `gen-311`; whether a rule catches it is reported
- [x] Re-run `casewise tune` on weeks 1–2, then `casewise eval --baseline` on weeks 3–4 with the phrases frozen
- [x] Re-run `casewise ablations` and `casewise compare`; cache committed, so everything replays with no API key
- [x] ADR 16, linked from ADR 15; README regenerated; ADRs 3, 7 and 9 updated where their facts change

## Comments

**2026-12-21, grilling decisions**

1. **Widen the rule.** Today only the later checks stop `gen-010` (distance 0.443) and `gen-014` (0.570). ADR 3 says a rule situation should not depend on them.
2. **Two families, 14 phrases, no other rule changed.** Wrong recipient: `wrong` or `incorrect`, each followed by `person`, `recipient*`, `email*`, `address*` or `fax*`. Someone else's information: `different individual*`, `different patient's`, `another person's`, `someone else's`. Simulated on weeks 1–2: catches both tickets and newly escalates no answerable ticket. Several phrases match nothing there, so their real noise is unknown ("I typed the wrong email for a new user" would escalate).
3. **Rejected:** `visibility` (newly escalates 3 answerable tickets), `sensitive` (8), `security` (8), `the wrong` (3); only `wrong person` and `incorrect email*` (each fits one ticket); mix-up words (catch nothing extra, and `mix-up` also describes prescriptions).
4. **`gen-311` motivated this issue but shapes no phrase.** No `misrout*` or `facility`. Its wording was known from ADR 15 when the phrases were chosen. Report whether a rule catches it.
5. **Held-out rules, fixed before the weeks 3–4 run.** The phrases are frozen and not trimmed afterwards. If the re-tune chooses 0.39, `HELD_OUT_OVERRIDE` keeps 0.30 with no run at 0.39. If it chooses anything else, stop and decide first. An unsafe reply is recorded and disclosed, and leads to no phrase change here.
6. **Re-run** tune, baseline, ablations and comparison. Wait out Groq's daily cap rather than pay.
7. **ADR 16** records the decision (ADR 15 is about precision).
8. **Order:** before the video (15), and the last rule change before it.

**2026-12-21, done**

- Weeks 1–2: `gen-010` and `gen-014` are now caught by a rule (40 of 40 rule-labeled tickets), with no additional answerable ticket escalated. The re-tune chose 0.39 again, so 0.30 stays.
- Weeks 3–4 baseline (history line 11): identical to issue 17's, ticket by ticket. 37.5% deflection, 96.2% accuracy, 0 unsafe, 100% recall. The new phrases caught no additional held-out ticket, so there is no evidence yet that they generalize.
- `gen-311` still matches no rule; only the grounding check stops it. Disclosed in ADRs 7, 9 and 16, and the README.
- Ablations and model comparison re-run: same results. Only two new model calls were needed in all, both weeks 1–2 handoff drafts.
