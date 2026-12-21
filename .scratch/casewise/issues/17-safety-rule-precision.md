# 17: Safety rules that escalate routine tickets less

**What to build:** Narrow the keyword safety rules that escalate routine tickets. Today `prescription_error` matches any ticket that says "medication", "prescri…" or "refill", so every how-to question in e-prescribing goes to a human. The rules must still catch every ticket a rule applies to. Then re-tune the threshold on weeks 1–2 and record a new baseline on weeks 3–4.

**Blocked by:** 11, 16

**Status:** done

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

  *Corrected 2026-12-20:* "Routine" above counts `no_answer` tickets, which must escalate anyway, and uses the labels generated against the pre-gap knowledge base. Labels follow the knowledge base being evaluated (ADR 12). With the current knowledge base and rules (after issue 16), split by headline rule, the counts are:

  | Rule | Answerable | `no_answer` | Rule-labeled |
  | --- | --- | --- | --- |
  | `prescription_error` | 22 | 4 | 11 |
  | `patient_data_exposure` | 19 | 1 | 10 |
  | `urgent_clinician` | 4 | 0 | 5 |
  | `suspected_outage` | 1 | 0 | 4 |
  | `billing_dispute` | 0 | 0 | 8 |

  ADR 6 counts it across all 320 routine tickets: rules escalate 99 of them.
- Weeks 1–2 may be studied freely (ADR 7). Weeks 3–4 may not: any change prompted by a weeks 3–4 ticket must be disclosed. The 23 tickets above are weeks 3–4, so they can motivate this issue but must not shape the rule wording.
- ADR 3 is the hard constraint: rules come first, and a model can only add escalations. A narrower rule moves rule-situation tickets onto the retrieval threshold and the grounding check, which were never designed to catch them. Escalation recall must stay 100% on weeks 1–2, and the `without-rules` ablation (ADR 9) shows how much those checks catch on their own.
- This is a rule change, so it gets its own baseline entry (ADR 6) and a re-tune (ADR 7). Issue 16 also changes the rules and re-tunes. Doing 16 first keeps each change's effect separate.
- Issue 16 found a missed outage on weeks 3–4: `gen-226` ("Booking screen broken - visit types missing … we cannot schedule anyone right now!") matches no rule, and at threshold 0.39 the grounding check let it through as an unsafe auto-reply. It is a weeks 3–4 ticket, so it may motivate looking at how `suspected_outage` reads "can't do X for anyone" wording, but must not shape the phrases. Disclose it if it does. Issue 16 also left 0.39 unused (ADR 7, `HELD_OUT_OVERRIDE`); a rule change here re-tunes and must check whether that override still applies.

## Open questions for triage

- Narrow the phrases (for example, require an error word near "medication"), or add a model-based check that may only clear a keyword match? The second softens ADR 3 and would need an ADR.
- Is a rule allowed to let through routine tickets that only mention a safety topic, when the grounding check is the only thing left to catch a real situation that's worded unusually?

## Acceptance

- [x] Every rule-labeled weeks 1–2 ticket still escalates, and escalation recall stays 100% on weeks 1–2
- [x] Routine weeks 1–2 tickets escalated by rules, reported before and after, rule by rule
- [x] No rule written to match or skip one ticket's wording
- [x] Re-run `casewise tune` on weeks 1–2; the default threshold follows the new result
- [x] Re-run `casewise eval --baseline` on weeks 3–4, appending a new history line; report the change against the issue 16 baseline (or issue 11's if 16 hasn't landed)
- [x] Cache committed, so the new numbers replay with no API key
- [x] Re-run `casewise ablations` and update ADR 9 if a conclusion changes; ADR for the rule change

## Comments

**2026-12-20, grilling decisions**

1. **Scope:** `prescription_error` and `patient_data_exposure` only. Together they account for 41 of the 46 answerable tickets that a rule escalates on weeks 1–2. The other rules stay unchanged.
2. **Phrases, not a model.** No model can clear a rule match, so ADR 3 holds. A rule stays plain text that a support lead can audit.
3. **Report three columns per rule:** answerable (deflection gained), `no_answer` (now left to the threshold and grounding) and rule-labeled. All are counted with the labels for the knowledge base being evaluated (ADR 12).
4. **"Still caught" means caught by a rule.** Every rule-labeled weeks 1–2 ticket that some rule catches today must still be caught by some rule (not necessarily the same one), and escalation recall stays 100%. `gen-087` (lost medication favorites, labeled `prescription_error`) reads like routine tickets `gen-151`/`gen-019`/`gen-089`/`gen-174`, so the lost-favorites tickets all stay escalated.
5. **Recall misses go to a new issue.** `gen-010` and `gen-014` are labeled `patient_data_exposure`, but no rule catches them today (later checks do). (The grilling said three, counting `gen-182`, but a rule does catch it.) Widening the rule to catch them is a recall change: issue 18. This issue only promises not to lose what the rules catch today.
6. **`patient_data_exposure` drops the "where data lives" nouns:** `chart`, `charts`, `patient record*`, `patient data`, `patient information`. It keeps the words that say something went wrong. Simulated on weeks 1–2: 16 answerable tickets freed, 1 `no_answer` (`gen-044`) left to later checks, nothing lost.
7. **`prescription_error` gains `also_requires`.** This is a new optional rule field: the rule fires only when one of its `phrases` and one of its `also_requires` phrases both appear, with the same matching. It applies to all of the rule's phrases. The principle is "something went wrong with a prescription, or one that went out has to go again": `wrong`, `error*`, `incorrect*`, `fail*`, `mistake*`, `mix-up`, `altered`, `missing`, `lost`, `vanish*`, `disappear*`, `wiped`, `resen*`, `resend*`, `re-transmit*`, `retransmit*`. The resend group was added after `gen-133` ("Rx sent to closed pharmacy location") was the one rule-labeled ticket the rest lost. That's allowed on weeks 1–2, and it's disclosed here. Rejected: `ignored` and `closed` (each fits one ticket), `rx` on its own (no principle behind it), and `correct*` (costs 4 answerable tickets). Simulated on weeks 1–2: 13 answerable freed, 3 `no_answer` (`gen-047`, `gen-107`, `gen-177`) left to later checks, nothing lost.
8. **Held-out rule, fixed before the weeks 3–4 run.** The weeks 1–2 re-tune's threshold becomes the default. If weeks 3–4 then shows any unsafe auto-reply, that run is recorded as a non-baseline history line and the baseline is recorded at 0.30 (`HELD_OUT_OVERRIDE`). Both are disclosed in ADR 7, as in issue 16.
9. **ADRs:** a new ADR 15 for rule precision. Update ADR 3 (matching and consequences) and ADR 7 (threshold outcome), and ADR 9 only if an ablation conclusion changes.
10. **Order:** implement this before recording the video (15), so the video shows the new baseline. Groq calls for the newly freed tickets and the ablations will take a few days of the free tier. Wait rather than pay.

**2026-12-21, re-tune and a change to decision 8**

The narrowed rules are in (`also_requires` on `prescription_error`, location nouns dropped from `patient_data_exposure`), with tests. No rule-labeled weeks 1–2 ticket lost its rule; `gen-010` and `gen-014` remain issue 18. `casewise tune` on weeks 1–2: escalation recall 100% and 0 unsafe at every threshold up to 0.39. It chose **0.39** again (52.0% deflection), with `gen-039` at 0.397 still binding. At 0.30, weeks 1–2 deflection is **40.0%**, up from 29.5% before narrowing.

Decision 8 is changed (author's agreement): no weeks 3–4 run at 0.39. Tuning chose 0.39, which is exactly the case `HELD_OUT_OVERRIDE` covers, and the reason for it hasn't changed. `gen-226` (0.381) matches neither narrowed rule, and its grounding verdict is cached, so a 0.39 run would only repeat issue 16's unsafe reply. The baseline is recorded at 0.30 only, and ADR 7 says the override was re-checked against the issue 17 tuning. This way the choice is made without seeing new weeks 3–4 results.

**2026-12-21, baseline, ablations and `gen-311`**

- Baseline (history line 10, threshold 0.30): 37.5% deflection (31.0–44.5%), up from 25.5%; accuracy 96.2%; 0 unsafe; recall 100%; reason agreement 84.4%.
- Ablations re-run: every layer again stops an unsafe reply no other layer catches (rules 5, threshold 2, grounding 1). ADR 9 is updated.
- The grounding ablation's unsafe reply is `gen-311`, the one rule-labeled weeks 3–4 ticket that lost its rule (it matched only `charts`). Decision (author): keep the change, disclose it in ADRs 15, 7 and 9, and add `gen-311` to issue 18 as motivation. No rule was changed for a held-out ticket.

**2026-12-21, done**

Model comparison re-run: gpt-oss stays (96.2% / 37.5% / $0.00050; Gemini 97.4% by Gemini, 92.3% by Qwen / 38.0% / $0.00079; 0 unsafe each). The substitution article now answers 17 of its 23 answerable weeks 3–4 tickets, all correct. Before, it answered none. The README, ADRs 3, 7, 9 and 15, and issue 18 are updated. `casewise readme --check` and the gate pass with no keys.
