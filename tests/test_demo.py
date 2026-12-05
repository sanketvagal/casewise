"""Smoke tests for the Streamlit demo: each page renders from the committed files.

The demo has no logic worth unit-testing (the spec leaves it untested); these catch a
results-schema change, or a missing committed file, breaking a page.
"""

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from paths import ROOT

APP = str(ROOT / "demo" / "app.py")


def run_page(page: str) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=30)
    app.run()
    if page != "evaluation":
        app.switch_page(f"views/{page}.py").run()
    return app


@pytest.mark.parametrize("page", ["evaluation", "insights", "replay", "live"])
def test_each_page_renders_without_an_exception(page):
    app = run_page(page)

    assert not app.exception, app.exception


def test_the_dashboard_shows_the_headline_numbers():
    app = run_page("evaluation")

    labels = [m.label for m in app.metric]
    assert labels[:3] == ["Deflection rate", "Answer accuracy", "Unsafe auto-replies"]


def test_replay_opens_on_a_wrong_auto_reply_and_can_switch_to_the_before_run():
    app = run_page("replay")

    ticket = app.selectbox[1]
    assert "Wrong auto-reply" in ticket.format_func(ticket.value)

    app.selectbox[0].select_index(1).run()  # the before run
    assert not app.exception, app.exception
    assert "Before" in app.selectbox[0].format_func(app.selectbox[0].value)


@pytest.mark.parametrize(
    ("example", "outcome"),
    [(0, "Auto-reply"), (1, "safety_rule:prescription_error"), (2, "retrieval_threshold")],
)
def test_each_live_example_triages_from_the_committed_cache_with_no_key(example, outcome):
    """No API key is set (conftest blanks it): every call must be a cache hit."""
    app = run_page("live")

    app.button[example].click().run()
    app.button(key="FormSubmitter:live-ticket-Triage it").click().run(timeout=120)

    assert not app.exception, app.exception
    assert not [e.value for e in app.error if "Triage failed" in e.value]
    shown = [m.value for m in (*app.success, *app.error)]
    assert any(outcome in text for text in shown), shown
    assert app.expander, "the steps of the run are shown"


def test_a_session_over_its_live_limit_cannot_submit_and_is_told_when_to_retry():
    st.cache_resource.clear()  # a fresh limiter: it is shared by every session in a process
    app = run_page("live")
    submit = "FormSubmitter:live-ticket-Triage it"

    for _ in range(3):  # PER_SESSION
        app.button[0].click().run()
        app.button(key=submit).click().run(timeout=120)

    assert app.button(key=submit).disabled
    assert any("Try again at" in i.value for i in app.info)
