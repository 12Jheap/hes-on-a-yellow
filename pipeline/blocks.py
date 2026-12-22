"""Model input for the second-yellow risk: one row per booked player per five-minute block.

Blocks follow the match clock (45-50, 50-55, ...). First-half and second-half stoppage time
each get one block of their own. A player's first block starts at his booking and his last one
ends when he goes off, is sent off or the match ends, so `exposure` (minutes at risk) varies.
Extra time is left out.

Everything in a row was known when the block started.
"""
from collections import defaultdict

import pandas as pd

BLOCK = 5
LEAVING = ("sub_off", "second_yellow", "red", "left_pitch")


def goal_difference(goals, team_id, period, clock):
    """Goal difference for `team_id`, counting goals scored strictly before (period, clock)."""
    return sum((1 if g.team_id == team_id else -1) for g in goals if (g.period, g.clock) < (period, clock))


def edges(period, end):
    """Block boundaries for one half. The last block is stoppage time."""
    start = 0 if period == 1 else 45
    return [x for x in range(start, start + 45 + BLOCK, BLOCK) if x < end] + [end]


def build_blocks(m, p, e):
    e = e[e.period <= 2].sort_values(["match_id", "idx"])
    ends = m.set_index("match_id")[["end1", "end2"]].to_dict("index")
    who = {(r.match_id, r.player_id): r for r in p.itertuples()}
    goals, fouls, leave, booking = defaultdict(list), defaultdict(list), {}, {}
    cols = ["match_id", "team_id", "player_id", "period", "clock", "idx", "kind"]
    for r in e.loc[e.kind != "shot", cols].itertuples():
        if r.kind == "goal":
            goals[r.match_id].append(r)
            continue
        key = (r.match_id, r.player_id)
        if r.kind == "foul":
            fouls[key].append(r)
        elif r.kind == "yellow":
            booking.setdefault(key, r)
        elif r.kind in LEAVING:
            leave.setdefault(key, r)

    rows = []
    for key, y in booking.items():
        player, out = who.get(key), leave.get(key)
        # Skip goalkeepers, unused substitutes, and players booked after leaving the pitch.
        if player is None or player.group == "GK" or (out and out.idx < y.idx):
            continue
        for period in range(y.period, 3):
            cuts = edges(period, ends[y.match_id][f"end{period}"])
            gone = False
            for lo, hi in zip(cuts[:-1], cuts[1:]):
                start = max(lo, y.clock) if period == y.period else lo
                if start > hi:
                    continue
                stop, event = hi, 0
                if out and out.period == period and out.clock <= hi:
                    stop, gone, event = out.clock, True, int(out.kind == "second_yellow")
                if stop > start or event:
                    known = sum(f.idx <= y.idx or (f.period, f.clock) < (period, start) for f in fouls[key])
                    since = start - min(y.clock, 45) if period > y.period else start - y.clock
                    rows.append((*key, player.team_id, player.group, player.starter, y.period, y.clock,
                                 period, lo, start, max(stop - start, 0), since, known,
                                 goal_difference(goals[y.match_id], player.team_id, period, start), event))
                if gone:
                    break
            if gone:
                break
    names = ["match_id", "player_id", "team_id", "group", "starter", "booked_period", "booked_clock",
             "period", "block", "start", "exposure", "since", "fouls", "gd", "event"]
    d = pd.DataFrame(rows, columns=names)
    return d.merge(m[["match_id", "date", "gender", "competition"]], on="match_id")
