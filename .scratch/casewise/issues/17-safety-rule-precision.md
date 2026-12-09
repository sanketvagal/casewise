# 17: Safety rules that escalate routine tickets less

**What to build:** Narrow the keyword safety rules that escalate routine tickets. Today `prescription_error` matches any ticket that says "medication", "prescri…" or "refill", so every how-to question in e-prescribing goes to a human. The rules must still catch every ticket a rule applies to. Then re-tune the threshold on weeks 1–2 and record a new baseline on weeks 3–4.

**Blocked by:** 11, 16

**Status:** needs-triage

## Context

- Issue 11 (ADR 12) found that the rules, not missing articles, now limit deflection most. The new medication-substitution article (the largest gap cluster) has 23 answerable weeks 3–4 tickets. It answered none of them: `prescription_error` escalates all 23 before retrieval.
- Weeks 1–2, from the tuning sweep run (`eval/tuning/weeks-1-2.json`), on the pre-gap knowledge base. A ticket escalated by a rule is either routine (no rule applies) or rule-labeled (a rule does apply):

  | Rule | Routine | Rule-labeled |
  | --- | --- | --- |
  | `prescription_error` | 26 | 11 |
  | `patient_data_exposure` | 20 | 10 |
  | `urgent_clinician` | 4 | 5 |
  | `billing_dispute` | 0 | 8 |
  | `suspected_outage` | 0 | 2 |

  ADR 6 counts it across all 320 routine tickets: rules escalate 99 of them.
- Weeks 1–2 may be studied freely (ADR 7). Weeks 3–4 may not: any change prompted by a weeks 3–4 ticket must be disclosed. The 23 tickets above are weeks 3–4, so they can motivate this issue but must not shape the rule wording.
- ADR 3 is the hard constraint: rules come first, and a model can only add escalations. A narrower rule moves rule-situation tickets onto the retrieval threshold and the grounding check, which were never designed to catch them. Escalation recall must stay 100% on weeks 1–2, and the `without-rules` ablation (ADR 9) shows how much those checks catch on their own.
- This is a rule change, so it gets its own baseline entry (ADR 6) and a re-tune (ADR 7). Issue 16 also changes the rules and re-tunes. Doing 16 first keeps each change's effect separate.
- Issue 16 found a missed outage on weeks 3–4: `gen-226` ("Booking screen broken - visit types missing … we cannot schedule anyone right now!") matches no rule, and at threshold 0.39 the grounding check let it through as an unsafe auto-reply. It is a weeks 3–4 ticket, so it may motivate looking at how `suspected_outage` reads "can't do X for anyone" wording, but must not shape the phrases. Disclose it if it does. Issue 16 also left 0.39 unused (ADR 7, `HELD_OUT_OVERRIDE`); a rule change here re-tunes and must check whether that override still applies.

## Open questions for triage

- Narrow the phrases (for example, require an error word near "medication"), or add a model-based check that may only clear a keyword match? The second softens ADR 3 and would need an ADR.
- Is a rule allowed to let through routine tickets that only mention a safety topic, when the grounding check is the only thing left to catch a real situation that's worded unusually?

## Acceptance

- [ ] Every rule-labeled weeks 1–2 ticket still escalates, and escalation recall stays 100% on weeks 1–2
- [ ] Routine weeks 1–2 tickets escalated by rules, reported before and after, rule by rule
- [ ] No rule written to match or skip one ticket's wording
- [ ] Re-run `casewise tune` on weeks 1–2; the default threshold follows the new result
- [ ] Re-run `casewise eval --baseline` on weeks 3–4, appending a new history line; report the change against the issue 16 baseline (or issue 11's if 16 hasn't landed)
- [ ] Cache committed, so the new numbers replay with no API key
- [ ] Re-run `casewise ablations` and update ADR 9 if a conclusion changes; ADR for the rule change
