"""Checks on the pipeline using small made-up matches, so no StatsBomb download is needed."""
import numpy as np
import pandas as pd

from pipeline.blocks import build_blocks, edges
from pipeline.extract import position_group
from pipeline.red_cost import estimate


def ev(match, team, player, period, clock, kind, idx):
    return dict(match_id=match, team_id=team, player_id=player, period=period, clock=float(clock), kind=kind, idx=idx)


def world(events, players=((1, 10, 100, "Centre-back"),)):
    m = pd.DataFrame([dict(match_id=1, date=pd.Timestamp("2020-01-01"), gender="male", competition="Cup",
                           home_id=10, away_id=20, end1=47.0, end2=94.0)])
    p = pd.DataFrame([dict(match_id=a, team_id=b, player_id=c, group=g, starter=True) for a, b, c, g in players])
    return m, p, pd.DataFrame(events)


def test_block_edges_include_stoppage_time():
    assert edges(1, 47)[-3:] == [40, 45, 47]
    assert edges(2, 94)[0] == 45 and edges(2, 94)[-2:] == [90, 94]
    assert edges(2, 90)[-1] == 90


def test_blocks_run_from_booking_to_second_yellow():
    d = build_blocks(*world([
        ev(1, 10, 100, 1, 32, "foul", 1), ev(1, 10, 100, 1, 32, "yellow", 2),
        ev(1, 20, 200, 1, 40, "goal", 3),
        ev(1, 10, 100, 2, 63, "foul", 4), ev(1, 10, 100, 2, 63, "second_yellow", 5),
    ]))
    assert d.event.sum() == 1 and d.event.iloc[-1] == 1
    assert d.exposure.sum() == (47 - 32) + (63 - 45)
    # The foul that got him sent off, and the goal, are not known before they happen.
    assert d.fouls.max() == 1
    assert d[d.start < 40].gd.eq(0).all() and d[d.period == 2].gd.eq(-1).all()
    # First-half stoppage time isn't counted twice in the time since the booking.
    assert d[d.period == 2].since.iloc[0] == 13


def test_blocks_stop_at_substitution_and_skip_goalkeepers():
    events = [ev(1, 10, 100, 1, 20, "yellow", 1), ev(1, 10, 100, 2, 45, "sub_off", 2),
              ev(1, 10, 101, 1, 20, "yellow", 3)]
    d = build_blocks(*world(events, ((1, 10, 100, "Winger"), (1, 10, 101, "GK"))))
    assert set(d.player_id) == {100}
    assert d.period.max() == 1 and d.event.sum() == 0


def test_booking_after_leaving_the_pitch_is_ignored():
    d = build_blocks(*world([ev(1, 10, 100, 1, 20, "sub_off", 1), ev(1, 10, 100, 1, 30, "yellow", 2)]))
    assert d.empty


def test_red_card_cost_recovers_a_known_effect():
    """Twenty matches end level. In one, the home side goes down to ten at 45 and loses by one."""
    n = 21
    m = pd.DataFrame(dict(match_id=range(n), home_id=10, away_id=20, end1=45.0, end2=90.0))
    e = pd.DataFrame([ev(0, 10, 1, 2, 45, "red", 1), ev(0, 20, 2, 2, 70, "goal", 2)])
    reds, cost, _ = estimate(m, e, np.ones((1, n)))
    assert len(reds) == 1
    assert cost == 2.0  # one goal in 45 minutes is two per 90


def test_position_groups():
    want = {"Goalkeeper": "GK", "Left Center Back": "Centre-back", "Right Wing Back": "Full-back",
            "Center Attacking Midfield": "Midfielder", "Left Midfield": "Winger", "Right Wing": "Winger",
            "Right Center Forward": "Forward", "Secondary Striker": "Forward"}
    assert {k: position_group(k) for k in want} == want
