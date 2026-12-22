"""Run every page of the app headlessly and check the answers respond to the inputs."""
import pytest
from streamlit.testing.v1 import AppTest

from yellow import ROOT


def app():
    return AppTest.from_file(str(ROOT / "streamlit_app.py"), default_timeout=30).run()


def html(at):
    return " ".join(h.proto.body for h in at.get("html"))


@pytest.mark.parametrize("page", ["call", "break_even", "were_they_right", "method"])
def test_page_runs(page):
    at = app().switch_page(f"app/{page}.py").run()
    assert not at.exception


@pytest.mark.parametrize("gap,want", [(0.0, "Take him off"), (0.7, "Too close to call"), (3.0, "Leave him on")])
def test_verdict_follows_the_replacement(gap, want):
    at = app()
    at.slider(key="gap").set_value(gap).run()
    assert f'<div class="verdict">{want}</div>' in html(at)


def test_inputs_survive_a_page_change():
    at = app()
    at.slider(key="gap").set_value(4.0).run()
    at.switch_page("app/were_they_right.py").run()
    assert at.slider(key="gap").value == 4.0
