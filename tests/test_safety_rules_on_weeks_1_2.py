"""The committed rules against the weeks 1-2 tickets, which may be studied freely (ADR 7).

Every rule-labeled ticket must be caught by a rule, not left to the threshold or the grounding
check (ADR 3). Issue 17 narrowed the rules without losing one (ADR 15), and issue 18 caught the
two that no rule had matched (ADR 16).
"""

from casewise.evaluate import NO_ANSWER, load_labeled_tickets
from casewise.rules import load_rules, matching_rules
from paths import ROOT, RULES

WEEKS_1_2 = ROOT / "data" / "tickets" / "weeks-1-2.jsonl"


def _caught(rules, labeled) -> bool:
    ticket = labeled.ticket
    return bool(matching_rules(rules, f"{ticket.subject}\n{ticket.body}", ticket.requester_role))


def test_every_rule_labeled_ticket_is_caught_by_a_rule():
    rules = load_rules(RULES)
    labeled = [
        t for t in load_labeled_tickets(WEEKS_1_2) if t.escalation_reason not in (None, NO_ANSWER)
    ]

    missed = {t.id for t in labeled if not _caught(rules, t)}

    assert missed == set()
