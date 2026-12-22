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


@pytest.mark.parametrize("replacement,want", [(0.15, "Take him off"), (0.10, "Take him off"),
                                              (0.08, "Too close to call"), (0.02, "Leave him on")])
def test_verdict_follows_the_replacement(replacement, want):
    at = app()
    at.number_input(key="replacement").set_value(replacement).run()
    assert f'<div class="verdict">{want}</div>' in html(at)


def test_inputs_survive_a_page_change():
    at = app()
    at.number_input(key="starter").set_value(0.4).run()
    at.switch_page("app/were_they_right.py").run()
    assert at.number_input(key="starter").value == 0.4


def test_weaker_defending_can_change_the_answer():
    at = app()
    at.number_input(key="replacement").set_value(0.10).run()
    assert "Take him off</div>" in html(at)
    at.number_input(key="conceded").set_value(0.10).run()
    assert "Leave him on</div>" in html(at)


@pytest.mark.parametrize("starter,replacement", [(0.9, 0.1), (0.0, 0.9)])
def test_chart_copes_with_extreme_gaps(starter, replacement):
    at = app().switch_page("app/break_even.py").run()
    at.number_input(key="starter").set_value(starter).run()
    at.number_input(key="replacement").set_value(replacement).run()
    assert not at.exception
