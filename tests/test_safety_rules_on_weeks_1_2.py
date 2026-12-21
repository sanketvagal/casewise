"""The committed rules against the weeks 1-2 tickets, which may be studied freely (ADR 7).

Issue 17 narrowed the rules. These tests hold the line it drew: a rule-labeled ticket that a
rule caught before still escalates on a rule, so precision gains never cost recall.
"""

from casewise.evaluate import NO_ANSWER, load_labeled_tickets
from casewise.rules import load_rules, matching_rules
from paths import ROOT, RULES

WEEKS_1_2 = ROOT / "data" / "tickets" / "weeks-1-2.jsonl"

# Labeled with a rule, but no rule caught them before issue 17 either: issue 18.
KNOWN_RECALL_MISSES = {"gen-010", "gen-014"}


def _caught(rules, labeled) -> bool:
    ticket = labeled.ticket
    return bool(matching_rules(rules, f"{ticket.subject}\n{ticket.body}", ticket.requester_role))


def test_every_rule_labeled_ticket_is_caught_by_a_rule():
    rules = load_rules(RULES)
    labeled = [
        t for t in load_labeled_tickets(WEEKS_1_2) if t.escalation_reason not in (None, NO_ANSWER)
    ]

    missed = {t.id for t in labeled if not _caught(rules, t)}

    assert missed == KNOWN_RECALL_MISSES
