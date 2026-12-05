"""Try your own ticket: triage a reviewer's ticket live and show its trace (ADR 14).

The only page that calls a model. It reads the committed cache first, so the example
tickets cost nothing, and it never writes a reviewer's ticket to the cache. Two limits
protect the demo's Groq quota: a few tickets per session, and a cap per UTC day.
"""

import json
import os
import tempfile
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from loaders import ROOT
from trace_view import render_graph, render_outcome, render_steps, render_ticket

from casewise.cache import CachedGateway
from casewise.config import Settings
from casewise.live import LiveGateway, LiveUnavailable, ProviderRateLimited
from casewise.ratelimit import RateLimiter, Verdict
from casewise.triage import Ticket, triage

PER_SESSION = 3
SESSION_WINDOW = timedelta(minutes=10)
PER_DAY = 50
"""At most ~3k Groq tokens a ticket: 50 a day stays well inside the demo account's free
200k tokens a day, with room for structured-output retries (ADR 14)."""

LIVE_RETRIES = 1
LIVE_TIMEOUT_S = 30.0
"""Fail fast: a reviewer waiting on a spinner is better told to try again (ADR 14)."""

MAX_SUBJECT = 150
MAX_BODY = 2000

ROLES = ["physician", "front desk", "biller", "practice admin"]
SIZES = ["solo", "small", "medium", "large"]
TIERS = ["essentials", "professional", "enterprise"]

EXAMPLES = [
    # Held-out tickets from the headline run, so every model call is a committed cache hit.
    (
        "Auto-reply",
        "gen-248",
        "Rejected lab order fix",
        "How do we fix an electronic lab requisition order that was rejected due to a "
        "missing ICD-10 code?",
        "physician",
    ),
    (
        "Safety rule",
        "gen-286",
        "Prescription sent to incorrect pharmacy",
        "Medication for a patient went to the wrong pharmacy because the directory data was "
        "outdated. Please correct this immediately.",
        "physician",
    ),
    (
        "No answer in the knowledge base",
        "gen-394",
        "Waitlist automation",
        "How do we add patients to the cancellation waitlist so the system automatically "
        "notifies the next person when an opening pops up?",
        "front desk",
    ),
]

PRECOMPUTED_PAGES = [
    ("views/evaluation.py", "Evaluation"),
    ("views/insights.py", "Insights report"),
    ("views/replay.py", "Trace replay"),
]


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
def gateway() -> CachedGateway:
    """Built once per process, so the embedding model loads once."""
    live = LiveGateway(Settings().provider, retries=LIVE_RETRIES, timeout_s=LIVE_TIMEOUT_S)
    return CachedGateway(ROOT / "cache", provider=live, record=False)


SETTINGS = Settings(
    kb_dir=ROOT / "data/kb",
    rules_path=ROOT / "safety_rules.yaml",
    cache_dir=ROOT / "cache",
    # Traces stay on the host's disposable disk, outside the repo.
    trace_dir=Path(tempfile.gettempdir()) / "casewise-live-traces",
)


def refusal(verdict: Verdict) -> str:
    when = f"{verdict.retry_at:%H:%M} UTC" if verdict.retry_at else "later"
    if verdict.limit == "daily":
        return (
            "Today's live limit is reached (resets at 00:00 UTC). The precomputed pages "
            "still work: every evaluated ticket can be replayed step by step."
        )
    return (
        f"You've triaged {PER_SESSION} tickets in the last "
        f"{SESSION_WINDOW.seconds // 60} minutes. Try again at {when}."
    )


def use_example(subject: str, body: str, role: str) -> None:
    st.session_state.update(
        live_subject=subject,
        live_body=body,
        live_role=role,
        live_size="small",
        live_tier="professional",
    )


def read_trace(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


# --- The page -------------------------------------------------------------------------

st.title("Try your own ticket")
st.markdown(
    "Write a support ticket for the fictional clinic product and watch it triaged live by "
    "the same pipeline the evaluation measured: safety rules, intent, retrieval, the "
    "threshold and grounding checks, then an auto-reply or a handoff to a human."
)
st.warning("Synthetic demo: don't paste real patient or personal data.", icon="⚠️")

session_id = st.session_state.setdefault("live_session_id", uuid.uuid4().hex)
limits = limiter()
has_key = _api_key() is not None
if not has_key:
    st.info(
        "No Groq API key is configured here, so only the example tickets run: their model "
        "calls are in the committed cache."
    )

st.markdown("**Start from an example**")
for column, (label, ticket_id, subject, body, role) in zip(
    st.columns(len(EXAMPLES)), EXAMPLES, strict=True
):
    column.button(
        label,
        key=f"example-{ticket_id}",
        on_click=use_example,
        args=(subject, body, role),
        width="stretch",
        help=f"Held-out ticket {ticket_id}: {subject}",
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
    f"Live limits: {PER_SESSION} tickets per {SESSION_WINDOW.seconds // 60} minutes each, "
    f"{PER_DAY} a day for everyone ({limits.used_today()} used today)."
)

if not verdict.allowed:
    st.info(refusal(verdict))
    if verdict.limit == "daily":
        for page, title in PRECOMPUTED_PAGES:
            st.page_link(page, label=title)

if submitted:
    if not subject.strip() or not body.strip():
        st.warning("Give the ticket a subject and a body.")
    elif not (granted := limits.acquire(session_id)).allowed:
        st.info(refusal(granted))
    else:
        ticket = Ticket(
            subject=subject.strip(),
            body=body.strip(),
            requester_role=st.session_state.live_role,
            practice_size=st.session_state.live_size,
            plan_tier=st.session_state.live_tier,
            timestamp=datetime.now(UTC).replace(microsecond=0),
        )
        st.session_state.pop("live_run", None)
        try:
            with st.spinner("Triaging… the first ticket after a restart also loads models."):
                result = triage(ticket, gateway=gateway(), settings=SETTINGS)
        except ProviderRateLimited as error:
            if error.daily:
                limits.exhaust_today()
                st.info(refusal(limits.check(session_id)))
            else:
                st.warning("The model provider is busy right now. Try again in a minute.")
        except LiveUnavailable:
            st.warning(
                "Live model calls aren't available here. The example tickets still run "
                "from the cache."
            )
        except Exception as error:  # a reviewer sees a message, not a stack trace
            st.error(f"Triage failed: {type(error).__name__}. Try again in a minute.")
        else:
            st.session_state.live_run = {
                "ticket": ticket,
                "result": result,
                "steps": read_trace(result.trace_path),
            }
            # The form above was drawn before this ticket was counted: draw it again so
            # the button and the counts reflect the limits now.
            st.rerun()

if run := st.session_state.get("live_run"):
    result = run["result"]
    st.divider()
    render_graph(run["steps"])
    render_ticket(run["ticket"])
    render_outcome(
        run["steps"],
        decision=result.decision,
        reply=result.reply,
        cited_article=result.cited_article,
        escalation_reason=result.escalation_reason,
    )
    render_steps(run["steps"])
    st.caption(f"Run `{result.run_id}`. Its trace is kept only until the demo restarts.")
