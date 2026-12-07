"""Triage a ticket: run the real pipeline on a ticket now and show its trace (ADR 14).

Two modes, chosen by whether a Groq API key is configured:

- **Cached (no key, the hosted demo):** pick one of a few held-out tickets. The pipeline
  runs for real (safety rules, retrieval over the vector store, the checks, the graph)
  and every model reply is served from the committed cache. No model is ever called.
- **Live (a key, e.g. run locally):** write your own ticket. Model calls the cache doesn't
  hold go to Groq, are never written back, and are rate-limited per session and per day.
"""

import json
import os
import tempfile
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from loaders import CELLS, HEADLINE, ROOT, cell, load_results
from trace_view import render_graph, render_outcome, render_steps, render_ticket

from casewise.cache import CachedGateway
from casewise.config import Settings
from casewise.evaluate import TicketOutcome
from casewise.live import LiveGateway, LiveUnavailable, ProviderRateLimited
from casewise.ratelimit import RateLimiter, Verdict
from casewise.triage import Ticket, triage

# This is a Streamlit page script: a bare string after the module docstring is rendered
# on the page ("magic"), so constants are documented with comments, not docstrings.

# Live mode only. At most ~3k Groq tokens a ticket: 50 a day stays inside a free-tier
# account's 200k tokens a day, with room for structured-output retries (ADR 14).
PER_SESSION = 3
SESSION_WINDOW = timedelta(minutes=10)
PER_DAY = 50

# Fail fast: a reviewer waiting on a spinner is better told to try again (ADR 14).
LIVE_RETRIES = 1
LIVE_TIMEOUT_S = 30.0

MAX_SUBJECT = 150
MAX_BODY = 2000

ROLES = ["physician", "front desk", "biller", "practice admin"]
SIZES = ["solo", "small", "medium", "large"]
TIERS = ["essentials", "professional", "enterprise"]

EXAMPLES = {
    # Held-out tickets from the headline run, one per path through triage, so every
    # model call they make is a committed cache hit.
    "gen-248": "Auto-reply",
    "gen-361": "Auto-reply the evaluation marked wrong",
    "gen-286": "Safety rule: prescription",
    "gen-316": "Safety rule: patient data",
    "gen-257": "Safety rule: billing dispute",
    "gen-350": "Safety rule: suspected outage",
    "gen-394": "No answer in the knowledge base",
    "gen-251": "Grounding check",
}

PRECOMPUTED_PAGES = [
    ("views/evaluation.py", "Evaluation"),
    ("views/insights.py", "Insights report"),
    ("views/replay.py", "Trace replay"),
]

SETTINGS = Settings(
    kb_dir=ROOT / "data/kb",
    rules_path=ROOT / "safety_rules.yaml",
    cache_dir=ROOT / "cache",
    # Traces stay on the host's disposable disk, outside the repo.
    trace_dir=Path(tempfile.gettempdir()) / "casewise-live-traces",
)


def _api_key() -> str | None:
    """From the environment, a local .env, or the host's secrets."""
    load_dotenv(ROOT / ".env")
    if not os.environ.get("GROQ_API_KEY"):
        try:
            key = st.secrets.get("GROQ_API_KEY")
        except Exception:  # no secrets file: running locally without one
            key = None
        if key:
            os.environ["GROQ_API_KEY"] = key
    return os.environ.get("GROQ_API_KEY") or None


@st.cache_resource
def limiter() -> RateLimiter:
    """One limiter for every session in this process."""
    return RateLimiter(per_session=PER_SESSION, window=SESSION_WINDOW, per_day=PER_DAY)


@st.cache_resource
def cached_gateway() -> CachedGateway:
    """Replay only: a call the cache doesn't hold fails rather than reaching a model."""
    return CachedGateway(SETTINGS.cache_dir)


@st.cache_resource
def live_gateway() -> CachedGateway:
    """Built once per process, so the embedding model loads once."""
    live = LiveGateway(SETTINGS.provider, retries=LIVE_RETRIES, timeout_s=LIVE_TIMEOUT_S)
    return CachedGateway(SETTINGS.cache_dir, provider=live, record=False)


def example_outcomes() -> dict[str, TicketOutcome]:
    outcomes = {o.labeled.id: o for o in load_results(HEADLINE.results).outcomes}
    return {ticket_id: outcomes[ticket_id] for ticket_id in EXAMPLES}


def refusal(verdict: Verdict) -> str:
    if verdict.limit == "daily":
        return (
            "Today's live limit is reached (resets at 00:00 UTC). The precomputed pages "
            "still work: every evaluated ticket can be replayed step by step."
        )
    when = f"{verdict.retry_at:%H:%M} UTC" if verdict.retry_at else "later"
    return (
        f"You've triaged {PER_SESSION} tickets in the last "
        f"{SESSION_WINDOW.seconds // 60} minutes. Try again at {when}."
    )


def run_triage(ticket: Ticket, gateway: CachedGateway, example: str | None = None) -> None:
    """Triage the ticket and keep the run for display. Raises what triage raises."""
    st.session_state.pop("triage_run", None)
    with st.spinner("Triaging…"):
        result = triage(ticket, gateway=gateway, settings=SETTINGS)
    lines = result.trace_path.read_text(encoding="utf-8").splitlines()
    st.session_state.triage_run = {
        "ticket": ticket,
        "result": result,
        "steps": [json.loads(line) for line in lines if line.strip()],
        "example": example,
    }


def show_run(run: dict) -> None:
    result = run["result"]
    st.divider()
    render_graph(run["steps"])
    render_ticket(run["ticket"])
    render_outcome(
        run["steps"],
        decision=result.decision,
        reply=result.reply,
        cited_article=result.cited_article.id if result.cited_article else None,
        escalation_reason=result.escalation_reason,
    )
    if run["example"]:
        outcome = example_outcomes()[run["example"]]
        st.caption(
            f"In the evaluation, {run['example']} was a **{CELLS[cell(outcome)].lower()}**. "
            "Trace replay shows that run with its labels and the judge's verdict."
        )
    render_steps(run["steps"])
    st.caption(f"Run `{result.run_id}`. Its trace is kept only until the demo restarts.")


def cached_mode() -> None:
    st.info(
        "This hosted demo runs without a model API key. Pick a held-out ticket and the "
        "real pipeline triages it now: safety rules, retrieval over the vector store, the "
        "threshold and grounding checks. Each model reply is served from the recorded "
        "cache. To write your own ticket, run the demo locally with a Groq key (see the "
        "README)."
    )
    examples = example_outcomes()
    choice = st.selectbox(
        "Ticket",
        list(EXAMPLES),
        key="example_choice",
        format_func=lambda i: f"{EXAMPLES[i]}: {examples[i].labeled.ticket.subject} ({i})",
    )
    if st.button("Triage it", type="primary", key="run-example"):
        try:
            run_triage(examples[choice].labeled.ticket, cached_gateway(), example=choice)
        except Exception as error:  # a reviewer sees a message, not a stack trace
            st.error(f"Triage failed: {type(error).__name__}.")


def use_example(ticket_id: str) -> None:
    ticket = example_outcomes()[ticket_id].labeled.ticket
    st.session_state.update(
        live_subject=ticket.subject,
        live_body=ticket.body,
        live_role=ticket.requester_role,
        live_size=ticket.practice_size,
        live_tier=ticket.plan_tier,
    )


def live_mode() -> None:
    st.warning("Don't paste real patient or personal data.", icon="⚠️")
    session_id = st.session_state.setdefault("live_session_id", uuid.uuid4().hex)
    limits = limiter()

    st.markdown("**Start from an example** (these run from the cache)")
    columns = st.columns(4)
    for number, (ticket_id, label) in enumerate(EXAMPLES.items()):
        columns[number % 4].button(
            label,
            key=f"example-{ticket_id}",
            on_click=use_example,
            args=(ticket_id,),
            width="stretch",
        )

    verdict = limits.check(session_id)
    with st.form("live-ticket"):
        subject = st.text_input("Subject", max_chars=MAX_SUBJECT, key="live_subject")
        body = st.text_area("Body", max_chars=MAX_BODY, height=150, key="live_body")
        role, size, tier = st.columns(3)
        role.selectbox("Requester role", ROLES, key="live_role")
        size.selectbox("Practice size", SIZES, index=1, key="live_size")
        tier.selectbox("Plan tier", TIERS, index=1, key="live_tier")
        submitted = st.form_submit_button("Triage it", type="primary", disabled=not verdict.allowed)
    st.caption(
        f"Live limits: {PER_SESSION} tickets per {SESSION_WINDOW.seconds // 60} minutes "
        f"each, {PER_DAY} a day for everyone ({limits.used_today()} used today)."
    )

    if not verdict.allowed:
        st.info(refusal(verdict))
        if verdict.limit == "daily":
            for page, title in PRECOMPUTED_PAGES:
                st.page_link(page, label=title)

    if not submitted:
        return
    if not subject.strip() or not body.strip():
        st.warning("Give the ticket a subject and a body.")
        return
    if not (granted := limits.acquire(session_id)).allowed:
        st.info(refusal(granted))
        return
    ticket = Ticket(
        subject=subject.strip(),
        body=body.strip(),
        requester_role=st.session_state.live_role,
        practice_size=st.session_state.live_size,
        plan_tier=st.session_state.live_tier,
        timestamp=datetime.now(UTC).replace(microsecond=0),
    )
    try:
        run_triage(ticket, live_gateway())
    except ProviderRateLimited as error:
        if error.daily:
            limits.exhaust_today()
            st.info(refusal(limits.check(session_id)))
        else:
            st.warning("The model provider is busy right now. Try again in a minute.")
    except LiveUnavailable as error:
        st.warning(f"Live model calls aren't available: {error}")
    except Exception as error:  # a reviewer sees a message, not a stack trace
        st.error(f"Triage failed: {type(error).__name__}. Try again in a minute.")
    else:
        # The form above was drawn before this ticket was counted: draw it again so the
        # button and the counts reflect the limits now.
        st.rerun()


# --- The page -------------------------------------------------------------------------

st.title("Triage a ticket")
st.markdown(
    "Watch a support ticket for the fictional clinic product go through the same pipeline "
    "the evaluation measured, ending in an auto-reply or a handoff to a human."
)

if _api_key() is None:
    cached_mode()
else:
    live_mode()

if run := st.session_state.get("triage_run"):
    show_run(run)
