"""Smoke tests for the Streamlit demo: each page renders from the committed files.

The demo has no logic worth unit-testing (the spec leaves it untested); these catch a
results-schema change, or a missing committed file, breaking a page.
"""

import ast

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from paths import ROOT

APP = str(ROOT / "demo" / "app.py")


def run_page(page: str) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=30)
    app.run()
    if page != "home":
        app.switch_page(f"views/{page}.py").run()
    return app


@pytest.mark.parametrize("page", ["home", "evaluation", "insights", "replay", "live"])
def test_each_page_renders_without_an_exception(page):
    app = run_page(page)

    assert not app.exception, app.exception


def test_the_home_page_button_opens_the_try_it_page():
    app = run_page("home")

    app.button[0].click().run()

    assert not app.exception, app.exception
    assert app.title[0].value == "Try it"


def test_the_home_page_shows_one_ticket_answered_and_one_sent_to_a_person():
    app = run_page("home")

    assert [s.value for s in app.success] == ["**Answered automatically**"]
    assert [e.value for e in app.error] == ["**Sent to a person**"]
    assert any("All 64 tickets that needed a person" in m.value for m in app.markdown)


@pytest.mark.parametrize(
    ("reason", "plain"),
    [
        (
            "safety_rule:billing_dispute: Billing disputes go to a human. (also matched: x)",
            "Billing disputes go to a human.",
        ),
        ("retrieval_threshold: best match 'a' is at 0.5", "No help article was close enough"),
        ("grounding_check: article 'a' does not answer", "The closest help article doesn't"),
        ("invalid_output:intent: no valid output", "An AI step didn't return"),
    ],
)
def test_every_kind_of_escalation_reason_has_plain_words(monkeypatch, reason, plain):
    monkeypatch.syspath_prepend(str(ROOT / "demo"))
    from trace_view import plain_reason

    assert plain_reason(reason).startswith(plain)


def test_the_dashboard_shows_the_headline_numbers():
    app = run_page("evaluation")

    labels = [m.label for m in app.metric]
    assert labels[:3] == ["Deflection rate", "Answer accuracy", "Unsafe auto-replies"]


def test_replay_opens_on_a_wrong_auto_reply_and_can_switch_to_the_before_run():
    app = run_page("replay")

    ticket = app.selectbox[1]
    assert "Wrong answer" in ticket.format_func(ticket.value)

    app.selectbox[0].select_index(1).run()  # the before run
    assert not app.exception, app.exception
    assert "Before" in app.selectbox[0].format_func(app.selectbox[0].value)


@pytest.mark.parametrize(
    ("ticket_id", "outcome"),
    [
        ("gen-248", "Answered automatically"),
        ("gen-361", "Answered automatically"),
        ("gen-286", "safety_rule:prescription_error"),
        ("gen-316", "safety_rule:patient_data_exposure"),
        ("gen-257", "safety_rule:billing_dispute"),
        ("gen-350", "safety_rule:suspected_outage"),
        ("gen-394", "retrieval_threshold"),
        ("gen-251", "grounding_check"),
    ],
)
def test_with_no_key_each_example_triages_from_the_committed_cache(ticket_id, outcome):
    """The hosted demo: no API key (conftest blanks it), so every call must be a hit."""
    app = run_page("live")

    app.selectbox(key="example_choice").set_value(ticket_id).run()
    app.button(key="run-example").click().run(timeout=120)

    assert not app.exception, app.exception
    assert not [e.value for e in app.error if "Something went wrong" in e.value]
    shown = [m.value for m in (*app.success, *app.error, *app.caption)]
    assert any(outcome in text for text in shown), shown
    assert not any("title=" in text for text in shown), "an article is cited by its id"
    assert app.expander, "the steps of the run are shown"


def test_with_no_key_there_is_no_free_text_form():
    app = run_page("live")

    assert not app.text_area


def test_with_a_key_a_session_over_its_limit_cannot_submit_and_is_told_when_to_retry(
    monkeypatch,
):
    # The examples are cache hits, so the placeholder key never reaches Groq.
    monkeypatch.setenv("GROQ_API_KEY", "placeholder")
    st.cache_resource.clear()  # a fresh limiter: it is shared by every session in a process
    app = run_page("live")
    submit = "FormSubmitter:live-ticket-Run it"

    for _ in range(3):  # PER_SESSION
        app.button(key="example-gen-248").click().run()
        app.button(key=submit).click().run(timeout=120)

    assert not app.exception, app.exception
    assert app.button(key=submit).disabled
    assert any("Try again at" in i.value for i in app.info)


@pytest.mark.parametrize(
    "script", ["app.py", *(f"views/{p.name}" for p in (ROOT / "demo/views").glob("*.py"))]
)
def test_page_scripts_have_no_bare_strings_streamlit_would_render(script):
    """Streamlit "magic" writes any bare expression in a page script to the page, so a
    docstring under a constant shows up as text above the title."""
    tree = ast.parse((ROOT / "demo" / script).read_text(encoding="utf-8"))

    floating = [
        node.lineno
        for node in tree.body[1:]  # the module docstring is skipped
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
    ]
    assert not floating, f"bare strings at lines {floating}"
