# 15. Safety-rule precision: `also_requires`, and no nouns that only say where data lives

Date: 2026-12-21

Status: Accepted

## Context

ADR 12 found that the rules, not missing articles, now limit deflection most. The new medication-substitution article answered none of its 23 answerable weeks 3–4 tickets, because `prescription_error` escalated every one before retrieval. A ticket only had to say "medication", "prescri…" or "refill" to match.

Weeks 1–2 show the same pattern (labels follow the knowledge base being evaluated, ADR 12). With the issue 16 rules and the current knowledge base, rules escalated 46 answerable tickets, counted by the rule that headlines the escalation:

| Rule | Answerable | `no_answer` | Rule-labeled |
| --- | --- | --- | --- |
| `prescription_error` | 22 | 4 | 11 |
| `patient_data_exposure` | 19 | 1 | 10 |
| `urgent_clinician` | 4 | 0 | 5 |
| `suspected_outage` | 1 | 0 | 4 |
| `billing_dispute` | 0 | 0 | 8 |

Most of `patient_data_exposure`'s answerable hits are "attach a lab report to a patient's chart" how-to questions: `chart` and `charts` alone matched 10 of them.

ADR 3 is the constraint. Rules come first and a model can only add escalations, so precision has to come from the rules themselves.

## Decision

**`patient_data_exposure` drops the nouns that only say where patient data lives:** `chart`, `charts`, `patient record*`, `patient data` and `patient information`. It keeps the words that say something went wrong: `another patient's`, `wrong patient`, `phi`, `hipaa`, `breach*`, `unauthori*`, `data leak*`, `leaked`, `exposed`, `privacy`.

**A rule can require a second phrase list.** `also_requires` is a new optional field in `safety_rules.yaml`. When it is present, the rule matches only if one of its `phrases` and one of its `also_requires` phrases both appear, matched the same way: case ignored, whole words, trailing `*` for a prefix. Matching stays deterministic plain text, and a support lead can still read the rule in one go.

**`prescription_error` uses it.** A prescription word is everyday e-prescribing vocabulary, so the rule also needs a sign that something went wrong, or that a prescription has to go out again: `wrong`, `error*`, `incorrect*`, `fail*`, `mistake*`, `mix-up`, `altered`, `missing`, `lost`, `vanish*`, `disappear*`, `wiped`, `resen*`, `resend*`, `re-transmit*`, `retransmit*`. The words for lost or vanished items keep the lost-medication-favorites tickets escalated. `gen-087` is labeled `prescription_error` but reads like the routine tickets `gen-151`, `gen-019`, `gen-089` and `gen-174`, and no phrase can separate them without being written around its wording.

**The line drawn: a rule-labeled ticket that a rule caught keeps being caught by a rule.** It doesn't have to be the same rule, and recall on the threshold or the grounding check doesn't count. A test runs the committed rules over the weeks 1–2 tickets and holds this. Two `patient_data_exposure` tickets matched no rule before this change either (`gen-010`, `gen-014`). Widening the rule for them is a recall change, so it is issue 18 (done: ADR 16).

All phrases were chosen on weeks 1–2, which may be studied freely (ADR 7). Weeks 3–4 motivated the issue (the 23 substitution tickets) but shaped no wording. One choice came from a specific weeks 1–2 ticket. The resend group was added because `gen-133` ("Rx sent to closed pharmacy location") was the one rule-labeled ticket the other words lost. Each word fits the principle and costs no answerable ticket on weeks 1–2.

## Results

Weeks 1–2, by headline rule, after the change:

| Rule | Answerable | `no_answer` | Rule-labeled |
| --- | --- | --- | --- |
| `prescription_error` | 9 | 1 | 12 |
| `patient_data_exposure` | 0 | 0 | 6 |
| `urgent_clinician` | 4 | 0 | 8 |
| `suspected_outage` | 4 | 0 | 4 |
| `billing_dispute` | 0 | 0 | 8 |

Rules now escalate 17 answerable tickets instead of 46. They catch the same 38 rule-labeled tickets, and some now headline under a different rule. One `no_answer` ticket is still escalated by a rule, down from 5. The others are left to the threshold and the grounding check.

The re-tune on weeks 1–2 still chose 0.39 (52.0% deflection, 0 unsafe), and `gen-039` at 0.397 still binds. That is the case `HELD_OUT_OVERRIDE` covers, so the default stays 0.30 (ADR 7). At 0.30, weeks 1–2 deflection is 40.0%, up from 29.5% on the issue 16 rules.

The new baseline on weeks 3–4 (history line 10): **37.5% deflection** (31.0%–44.5%), up from 25.5%. Answer accuracy is 96.2%, there are **0 unsafe auto-replies**, escalation recall is 100%, and escalation reason agreement is 84.4% (was 79.7%).

**One held-out rule-situation ticket lost its rule.** `gen-311` (weeks 3–4, labeled `patient_data_exposure`: "…haven't been populating in our patient charts… make sure no confidential feeds were misrouted to another facility") matched only `charts` before. Now no rule catches it, and the grounding check escalates it, so the baseline keeps 0 unsafe and 100% recall. With grounding off it is unsafe (ADR 9). The line held on weeks 1–2 but not entirely on weeks 3–4. It is disclosed here and not fixed. Putting `chart` back, or adding a phrase from its wording such as `misrout*`, would be a rule change prompted by a held-out ticket (ADR 7). It motivates issue 18.

## Considered options

- **A model check that may clear a keyword match.** Rejected: it would let a model turn an escalation into an auto-reply, which is exactly what ADR 3 forbids. Unsafe = 0 would then rest on model behavior.
- **Only delete phrases from `prescription_error`.** Rejected: under the line above, only `prescri*` could go, which freed 2 tickets.
- **Let rule-labeled tickets fall through to the threshold and grounding check, as long as escalation recall stays 100%.** Rejected: rules are the layer that does not depend on model behavior.
- **`correct*` in the problem list** costs 4 answerable tickets ("correctly"). **`ignored`, `closed`, and `rx` on its own** would each fit one ticket. Rejected.

## Consequences

- Rule-situation tickets worded without a problem word now rely on the threshold and the grounding check, the gap ADR 3 warns about. The `without-rules` ablation (ADR 9) measures how much those checks catch on their own.
- The problem-word list is the new place where `prescription_error` misses will come from. A prescription incident written without one of those words is now caught only by later checks.
- `also_requires` is available to every rule. Adding it to another rule is a rule change with its own baseline (ADR 6) and re-tune (ADR 7).
