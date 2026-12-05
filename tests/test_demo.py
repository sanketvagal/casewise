"""Smoke tests for the Streamlit demo: each page renders from the committed files.

The demo has no logic worth unit-testing (the spec leaves it untested); these catch a
results-schema change, or a missing committed file, breaking a page.
"""

import pytest
from streamlit.testing.v1 import AppTest

from paths import ROOT

APP = str(ROOT / "demo" / "app.py")


def run_page(page: str) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=30)
    app.run()
    if page != "evaluation":
        app.switch_page(f"views/{page}.py").run()
    return app


@pytest.mark.parametrize("page", ["evaluation", "insights", "replay"])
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
