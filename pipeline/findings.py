"""Reproduce the findings table from the brief.

    python -m pipeline.findings
"""
import numpy as np
import pandas as pd

from yellow import DATA, INTERIM


def load():
    return tuple(pd.read_parquet(INTERIM / f"{n}.parquet") for n in ("matches", "players", "events"))


def half_time_table(m, p, e):
    """One row per outfield starter still on the pitch at half-time.

    `booked`      had one yellow card in the first half
    `off_at_ht`   substituted before the second half kicked off (clock reads 45:00)
    `second`      sent off for a second yellow later in the match, extra time included
    """
    t = p[p.starter & (p.group != "GK")].copy()
    key = ["match_id", "player_id"]

    def flag(rows, name):
        t[name] = pd.MultiIndex.from_frame(t[key]).isin(pd.MultiIndex.from_frame(rows[key]))

    h1 = e.period == 1
    flag(e[h1 & e.kind.isin(["sub_off", "second_yellow", "red", "left_pitch"])], "gone")
    flag(e[h1 & (e.kind == "yellow")], "booked")
    flag(e[(e.period == 2) & (e.kind == "sub_off") & (e.clock == 45)], "off_at_ht")
    flag(e[(e.period >= 2) & (e.kind == "second_yellow")], "second")
    fouls = e[h1 & (e.kind == "foul")].groupby(key).size().rename("fouls_h1").reset_index()
    t = t[~t.gone].drop(columns="gone").merge(fouls, on=key, how="left")
    t["fouls_h1"] = t.fouls_h1.fillna(0).astype(int)
    t = t.merge(m[["match_id", "date", "competition", "season", "gender", "end2"]], on="match_id")
    t["year"] = t.date.dt.year
    return t


def share(s):
    return dict(rate=float(s.mean()), count=int(s.sum()), of=int(len(s)))


def left_on_cost(on, e, red_cost):
    """Average goals lost per booked player left on: his time a man down x the red-card cost."""
    sy = e[(e.kind == "second_yellow") & (e.period == 2)][["match_id", "player_id", "clock"]]
    lost = on.merge(sy, on=["match_id", "player_id"], how="left")
    return float(((lost.end2 - lost.clock).clip(lower=0).fillna(0) / 90 * red_cost).mean())


def second_half_fouls(t, e):
    """Second-half fouls per 90 by outfield starters still on after half-time, booked or not."""
    on = t[~t.off_at_ht]
    key = ["match_id", "player_id"]
    go = e[(e.period == 2) & e.kind.isin(["sub_off", "red", "second_yellow", "left_pitch"])]
    go = go.drop_duplicates(key)[key + ["clock"]]
    on = on.merge(go, on=key, how="left")
    mins = on.clock.fillna(on.end2).clip(upper=on.end2) - 45
    f = e[(e.period == 2) & (e.kind == "foul")].groupby(key).size().rename("f").reset_index()
    on = on.merge(f, on=key, how="left")
    r = {b: 90 * on.f.fillna(0)[on.booked == b].sum() / mins[on.booked == b].sum() for b in (True, False)}
    return dict(booked=float(r[True]), unbooked=float(r[False]), change=float(r[True] / r[False] - 1))


ERAS = {"2015-19": (2015, 2019), "2020-22": (2020, 2022), "2023-25": (2023, 2025)}


def summary(m, p, e, params, replays):
    t = half_time_table(m, p, e)
    b, u = t[t.booked], t[~t.booked]
    on = b[~b.off_at_ht]
    recent = on.date >= "2016-07-01"
    sy = e[e.kind == "second_yellow"].merge(on[["match_id", "player_id"]], on=["match_id", "player_id"])
    cost = params.red_cost
    era = lambda x: {k: {"booked": share(x[x.booked & x.year.between(*v)].off_at_ht),
                         "unbooked": share(x[~x.booked & x.year.between(*v)].off_at_ht)} for k, v in ERAS.items()}
    wsl = t[t.competition == "FA Women's Super League"]
    left = (params.end - 45) / 90
    r = replays[replays.date >= "2016-07-01"]
    return dict(
        matches=len(m), booked_off=share(b.off_at_ht), unbooked_off=share(u.off_at_ht),
        second_yellow_if_left_on=share(on.second),
        second_yellow_2015_16=share(on.second[~recent]), second_yellow_since=share(on.second[recent]),
        median_minute=float(sy.clock.median()),
        red_cost=[float(np.percentile(cost[1:], 2.5)), float(cost[0]), float(np.percentile(cost[1:], 97.5))],
        average_cost=left_on_cost(on, e, cost[0]), average_cost_since_2016=left_on_cost(on[recent], e, cost[0]),
        by_position={k: share(g) for k, g in on.groupby("group").second},
        first_half_fouls=dict(taken_off=float(b.fouls_h1[b.off_at_ht].mean()), left_on=float(on.fouls_h1.mean())),
        second_half_fouls=second_half_fouls(t, e),
        half_time_subs=era(t),
        half_time_subs_wsl=era(wsl),
        # If the player stays on to the end, what the model says about real decisions since 2016
        model_chance=float(r.chance.mean()), model_cost=float(r.even.mean() * left),
        model_break_even=dict(mean=float(r.even.mean()), smallest=float(r.even.min()), largest=float(r.even.max())),
    )


if __name__ == "__main__":
    import json

    from yellow.decision import Params

    print(json.dumps(summary(*load(), Params.load(), pd.read_parquet(DATA / "replays.parquet")), indent=1))
