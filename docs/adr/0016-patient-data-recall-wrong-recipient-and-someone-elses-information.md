# 16. Patient-data recall: the wrong recipient, and someone else's information

Date: 2026-12-21

Status: Accepted

## Context

Two weeks 1–2 tickets labeled `patient_data_exposure` matched no rule, before or after issue 17 (ADR 15):

- `gen-010`: a portal profile showed "information belonging to an entirely different individual", perhaps "visible to the wrong person".
- `gen-014`: patient statement PDFs "went out to incorrect email addresses".

Neither was close to an unsafe reply. Both sit beyond the 0.30 threshold (distances 0.443 and 0.570), and with no cut-off the grounding check escalated both. But ADR 3 says a rule situation should not depend on those checks.

## Decision

**`patient_data_exposure` gains two families of phrases, 14 in all.** No other rule changes.

- **It went to the wrong recipient:** `wrong` or `incorrect`, each followed by `person`, `recipient*`, `email*`, `address*` or `fax*`.
- **It showed someone else's information:** `different individual*`, `different patient's`, `another person's`, `someone else's`.

The phrases were chosen on weeks 1–2 (ADR 7), prompted by these two tickets, and widened to the principle behind each so that the rule isn't written around one ticket's wording. They were committed before the weeks 3–4 run and not changed after it.

**Every rule-labeled weeks 1–2 ticket must now be caught by a rule.** The test that listed these two as known misses has no exceptions left.

**`gen-311` motivated this work but shaped no phrase.** It is the weeks 3–4 patient-data ticket that lost its rule in issue 17. Its wording ("misrouted to another facility") was already quoted in ADR 15 when these phrases were chosen, so `misrout*` and `facility` were deliberately left out.

## Results

**Weeks 1–2:** the rules catch all 40 rule-labeled tickets, up from 38. They escalate the same 17 answerable tickets and 1 `no_answer` ticket as before. The re-tune chose 0.39 again (52.0% deflection, 0 unsafe), so `HELD_OUT_OVERRIDE` keeps 0.30 (ADR 7).

**Weeks 3–4 (history line 11): nothing changed.** Every ticket has the same decision and escalation reason as on the issue 17 baseline: 37.5% deflection, 96.2% accuracy, 0 unsafe, 100% escalation recall, 84.4% reason agreement. The new phrases caught no additional held-out ticket, and cost none. `gen-311` still matches no rule; the grounding check escalates it, and with grounding off it is still unsafe (ADR 9).

So the gain is shown only on the tickets that prompted it. The held-out weeks show no harm, but no evidence that the phrases generalize either.

## Considered options

Counts are answerable weeks 1–2 tickets the phrase would newly escalate.

- **`visibility`** (3), **`security`** (8), **`the wrong`** (3), **`sensitive`** (8, and it catches neither ticket). Rejected: this is the noise issue 17 removed.
- **Only `wrong person` and `incorrect email*`.** Rejected: each fits one ticket.
- **Mix-up words (`mix-up`, `crossed over`, `cross-patient`).** Rejected: they catch nothing the two families miss, and `mix-up` also describes prescriptions.
- **Leave both tickets to the later checks.** Rejected: see ADR 3.

## Consequences

- Most of the 14 phrases match nothing on weeks 1–2, so their noise on real tickets is unknown. A routine "I typed the wrong email for a new user" now escalates.
- Phrase matching still misses wording nobody listed, and `gen-311` is a known example. The threshold and the grounding check remain the backstop.
