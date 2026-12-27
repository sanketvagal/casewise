"""Home: what casewise does, in plain words, with two real tickets from the evaluation."""

import streamlit as st
from loaders import HEADLINE, load_results, load_trace
from trace_view import plain_reason

from casewise.readme import plain_results

# Both are held-out tickets from the headline run.
ANSWERED = "gen-248"
PASSED_ON = "gen-286"

results = load_results(HEADLINE.results)
outcomes = {o.labeled.id: o for o in results.outcomes}

st.title("casewise")
st.markdown(
    "#### casewise answers routine support tickets for a medical-office software product, "
    "and passes risky or unclear ones to a person."
)
st.markdown(
    "This is a demo project. The product is fictional and every ticket was written by an AI model."
)
if st.button("Try it on a ticket", type="primary"):
    st.switch_page("views/live.py")

st.header("Two example tickets")
left, right = st.columns(2)
with left, st.container(border=True):
    outcome = outcomes[ANSWERED]
    st.subheader(outcome.labeled.ticket.subject)
    st.markdown(outcome.labeled.ticket.body)
    st.success("**Answered automatically**")
    st.markdown(outcome.reply)
with right, st.container(border=True):
    outcome = outcomes[PASSED_ON]
    handoff = next(
        step["output"]["handoff"]
        for step in load_trace(HEADLINE, PASSED_ON)
        if "handoff" in step["output"]
    )
    st.subheader(outcome.labeled.ticket.subject)
    st.markdown(outcome.labeled.ticket.body)
    st.error("**Sent to a person**")
    st.markdown(plain_reason(outcome.escalation_reason))
    st.markdown(f"Suggested next step: {handoff['next_step']}")
    st.markdown("The person also gets the closest help articles and a draft reply to check.")

st.header("How it works")
st.markdown(
    "1. Keyword rules look for prescriptions, patient data, billing disputes, outages and "
    "urgent requests from clinicians. Those tickets always go to a person, and no AI model "
    "can overrule that.\n"
    "2. For the rest, casewise finds the closest help article and checks that it answers the "
    "question. If it doesn't, the ticket goes to a person.\n"
    "3. If it does, an AI model writes a reply from that article and names it."
)

st.header("Does it work?")
st.markdown(f"I tested it on {results.metrics.tickets} tickets set aside for testing:")
st.markdown("\n".join(f"- {line}" for line in plain_results(results.metrics)))
st.markdown(
    "Two choices were made after seeing results on these tickets, which makes the numbers a "
    "little optimistic. The "
    "[evaluation notes](https://github.com/sanketvagal/casewise/blob/main/docs/evaluation.md"
    "#what-was-changed-after-seeing-the-test-tickets) say what they were."
)
st.page_link("views/evaluation.py", label="See the full results")
st.page_link("views/insights.py", label="See which help articles it found missing")
st.markdown("[Code and documentation on GitHub](https://github.com/sanketvagal/casewise)")
