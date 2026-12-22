import numpy as np
import pytest

from yellow.decision import CLOSE, LEAVE, OFF, POSITIONS, Params, block_grid, decide, quality_gap, second_yellow_path, verdict
from yellow.words import explain, one_in


@pytest.fixture(scope="module")
def params():
    return Params.load()


def flat(chance, red_cost=1.8, end=95.0):
    """Parameters with a known, constant chance per five minutes and no uncertainty."""
    return Params(np.zeros((3, 11)), np.full(3, red_cost), 0.0, end, False, np.full((3, 2), chance))


def test_blocks_cover_the_time_left_exactly():
    for now in (45.0, 47.5, 62.0, 90.0):
        _, lo, mins = block_grid(now, 94.6)
        assert lo[0] == now
        assert mins.sum() == pytest.approx(94.6 - now)


def test_cost_matches_a_hand_calculation():
    # One full block left (90 to 95), 2% chance, half the block a man down on average.
    call = decide(flat(0.02), "Forward", 30, 1, 0, gap=0.0, now=90.0)
    assert call.risk[1] == pytest.approx(0.02)
    assert call.risk_cost[1] == pytest.approx(0.02 * 2.5 / 90 * 1.8)
    assert call.break_even[1] == pytest.approx(0.02 * 2.5 / 5 * 1.8)


def test_chance_over_the_half_never_double_counts():
    chance, _ = second_yellow_path(flat(0.5), "Forward", 30, 1, 0)
    assert chance.sum(1)[0] == pytest.approx(1 - 0.5**10)


def test_verdict_edges():
    assert verdict(0.01, 0.03, 0.005) == OFF
    assert verdict(0.01, 0.03, 0.02) == CLOSE
    assert verdict(0.01, 0.03, 0.05) == LEAVE


def test_break_even_agrees_with_the_rule_in_the_brief(params):
    """Risk cost > replacement cost exactly when the gap is below the break-even."""
    even = decide(params, "Centre-back", 30, 2, 0, gap=0).break_even[1]
    for gap in (even * 0.99, even * 1.01):
        call = decide(params, "Centre-back", 30, 2, 0, gap)
        assert (call.risk_cost[1] > call.replacement_cost) == (gap < even)


def test_shipped_model_behaves_sensibly(params):
    risk = lambda **k: decide(params, **{**dict(position="Centre-back", booked=30, fouls=2, gd=0, gap=0.05), **k})
    assert risk(fouls=4).risk[1] > risk(fouls=1).risk[1]
    assert risk(old=True).risk[1] > 1.5 * risk().risk[1]
    assert risk(now=75.0).break_even[1] < risk().break_even[1]
    for pos in POSITIONS:
        for f in range(6):
            c = risk(position=pos, fouls=f)
            assert 0.01 < c.risk[1] < 0.10
            assert c.break_even[0] < c.break_even[1] < c.break_even[2]


def test_every_verdict_gets_a_sentence(params):
    seen = set()
    for gap in (-0.2, 0, 0.005, 0.018, 0.022, 0.05, 0.5):
        call = decide(params, "Centre-back", 30, 2, 0, gap)
        text = explain(call)
        assert text.endswith(".") and text.count(". ") == 0
        seen.add(call.verdict)
    assert seen == {OFF, CLOSE, LEAVE}


def test_quality_gap():
    assert quality_gap(0.10, 0.05) == 0.05
    assert quality_gap(0.10, 0.10, 0.03) == 0.03
    assert quality_gap(0.05, 0.20) == -0.15


def test_one_in():
    assert one_in(0.0309) == "1 in 32"
    assert one_in(0.0099) == "1 in 100"
