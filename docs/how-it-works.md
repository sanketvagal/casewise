# How casewise works

This page covers how a ticket is handled and where the test data came from. The terms are defined in the [glossary](../GLOSSARY.md).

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

1. **Safety rules.** Keyword rules in `safety_rules.yaml` look for prescriptions, patient data, billing disputes, outages and urgent clinicians. A match means the ticket goes to a person. It still runs through the next two steps, so the person gets the closest articles, but nothing after the rule can turn it into an auto-reply ([ADR 3](adr/0003-rules-first-llm-can-only-add-escalations.md)).
2. **Intent.** A model picks the topic the ticket is about.
3. **Retrieval.** The ticket is compared with every help article by meaning, and the closest ones are kept.
4. **Threshold check.** If the best article is too far from the ticket, the ticket goes to a person.
5. **Grounding check.** A model reads the best article and says whether it answers everything the ticket asks. If not, the ticket goes to a person. [ADR 4](adr/0004-two-confidence-checks-retrieval-threshold-and-grounding.md) explains why there are two checks.
6. **Reply.** A model writes the answer from that article and cites it.

Every model step has to return valid JSON. If it keeps failing, the ticket goes to a person.

## How the data and gaps were simulated

Everything is synthetic. `casewise generate` writes the labels before the tickets ([ADR 6](adr/0006-labels-first-generation-cross-family-generator-simulated-gaps.md)):

1. A Gemini model, from a different family than the triage model, writes a product spec of 40 support topics.
2. Code picks 25 topics for the knowledge base. The other 15 are simulated gaps. They are recorded only in `data/scoring/`, and neither triage nor the insights report ever sees them.
3. Code samples every ticket's labels (intent, answering article, must-escalate, escalation reason) before any text exists, so the right answer is known from the start.
4. The model writes each ticket from its labels, and one article for each covered topic.

That gives 400 tickets, split by date. Weeks 1–2 are for tuning and for the insights report. Weeks 3–4 are held out: they may be used only to evaluate, and any change they prompted is disclosed ([ADR 7](adr/0007-time-based-split-and-threshold-tuning-protocol.md)).
