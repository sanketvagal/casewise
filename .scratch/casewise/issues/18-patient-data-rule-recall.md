# 18: Patient-data tickets no rule catches

**What to build:** Decide whether `patient_data_exposure` should catch the weeks 1–2 tickets that are labeled with it but match no rule today, and widen it if so. Phrases are chosen on weeks 1–2 only.

**Blocked by:** 17

**Status:** needs-triage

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
