"""Fit the final parameters and the replays used by the app.

    python -m pipeline.model       # writes data/model.json, data/replays.parquet and reports/

Each bootstrap draw resamples whole matches and refits both the second-yellow model and the
red-card cost, so their uncertainty travels together into the verdict.
"""
import json
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")  # one process per core beats threads here

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from pipeline import risk
from pipeline.blocks import build_blocks
from pipeline.findings import half_time_table, load, summary
from pipeline.red_cost import boot_weights, estimate
from yellow import DATA, ROOT
from yellow.decision import FEATURES, Params, second_yellow_path

DRAWS = 1000
_shared = {}


def _init(*args):
    _shared["args"] = args


def _draw(w_match):
    X, y, w, old, row, alpha = _shared["args"]
    ww = w * w_match[row]
    keep = ww > 0
    return risk.fit(X[keep], y[keep], ww[keep], alpha), risk.average_rate(y * w_match[row], ww, old)


def fit_all(m, p, e, d, test):
    X, y, w, old = risk.design(d), d.event.to_numpy(), risk.weights(d), risk.is_old(d)
    alpha = test["cross_validated"]["alpha"]
    row = d.match_id.map(pd.Series(np.arange(len(m)), index=m.match_id)).to_numpy()
    W = boot_weights(len(m), DRAWS)
    args = (X, y, w, old, row, alpha)
    with ProcessPoolExecutor(initializer=_init, initargs=args) as pool:
        draws = list(pool.map(_draw, W, chunksize=25))
    reds, cost, cost_draws = estimate(m, e, W)
    coef = np.vstack([risk.fit(X, y, w, alpha), *[c for c, _ in draws]])
    base = np.vstack([risk.average_rate(y, w, old), *[b for _, b in draws]])

    first = d.drop_duplicates(["match_id", "player_id"]).set_index(["match_id", "player_id"])
    f = e[(e.kind == "foul") & (e.period <= 2)].join(first[["booked_period", "booked_clock"]],
                                                    on=["match_id", "player_id"], how="inner")
    after = (f.period > f.booked_period) | ((f.period == f.booked_period) & (f.clock > f.booked_clock))
    params = Params(coef, np.r_[cost, cost_draws], float(after.sum() / d.exposure.sum()),
                    float(m.end2.mean()), test["with_era"]["beats_baseline"], base)
    return params, W, reds


def replays(params, W, m, e, p, t):
    """Every half-time decision on a booked starter, judged without using that match.

    A bootstrap draw leaves out about a third of the matches. Each decision uses only the draws
    that left its own match out, so nothing that happened afterwards can leak into the verdict.
    """
    b = t[t.booked].copy()
    y = e[(e.kind == "yellow") & (e.period == 1)].drop_duplicates(["match_id", "player_id"])
    b = b.merge(y[["match_id", "player_id", "clock"]].rename(columns={"clock": "booked_clock"}),
                on=["match_id", "player_id"])
    info = m.set_index("match_id")
    row = pd.Series(np.arange(len(m)), index=m.match_id)
    goals = e[(e.kind == "goal")]
    ht = goals[goals.period == 1].groupby(["match_id", "team_id"]).size()
    names = p.set_index(["match_id", "player_id"]).player
    off = e[(e.kind == "sub_off")].set_index(["match_id", "player_id"])
    second = e[e.kind == "second_yellow"].set_index(["match_id", "player_id"])
    cache, out = {}, []
    for r in b.itertuples():
        i = info.loc[r.match_id]
        home = r.team_id == i.home_id
        us, them = ht.get((r.match_id, r.team_id), 0), ht.get((r.match_id, i.away_id if home else i.home_id), 0)
        old = i.date < pd.Timestamp(risk.OLD_UNTIL)
        booked = min(r.booked_clock, 45)
        key = (r.group, round(booked), min(r.fouls_h1, 5), int(np.sign(us - them)), old)
        if key not in cache:
            chance, ten = second_yellow_path(params, r.group, round(booked), r.fouls_h1, us - them, old=old)
            cache[key] = chance.sum(1), (chance @ ten) / 90 * params.red_cost
        unseen = np.r_[False, W[:, row[r.match_id]] == 0]
        chance, cost = (c[unseen] for c in cache[key])
        lo, mid, hi = np.percentile(cost, [2.5, 50, 97.5]) / ((params.end - 45) / 90)
        k = (r.match_id, r.player_id)
        sub = off.loc[k] if k in off.index else None
        out.append(dict(
            date=i.date, competition=i.competition, season=i.season, gender=i.gender,
            stage=i.stage, home=i.home, away=i.away, home_score=i.home_score, away_score=i.away_score,
            team=i.home if home else i.away, opponent=i.away if home else i.home,
            player=r.player, group=r.group, booked=int(r.booked_clock) + 1, fouls=r.fouls_h1,
            ht_for=int(us), ht_against=int(them), taken_off=bool(r.off_at_ht),
            chance=float(np.median(chance)), even_low=lo, even=mid, even_high=hi,
            replacement=names.get((r.match_id, sub.other_id)) if sub is not None else None,
            off_minute=float(sub.clock) if sub is not None else np.nan,
            second_yellow_minute=float(second.loc[k].clock) if k in second.index else np.nan))
    return pd.DataFrame(out)


def main():
    m, p, e = load()
    m = m.reset_index(drop=True)
    d = build_blocks(m, p, e)
    (ROOT / "reports").mkdir(exist_ok=True)
    test = risk.run(d)
    params, W, reds = fit_all(m, p, e, d, test)
    r = replays(params, W, m, e, p, half_time_table(m, p, e))
    facts = summary(m, p, e, params, r)
    facts["red_cards_matched"] = len(reds)

    r3 = lambda a, k: np.round(a, k).tolist()
    (DATA / "model.json").write_text(json.dumps(dict(
        features=["intercept", *FEATURES], coef=r3(params.coef, 4), red_cost=r3(params.red_cost, 4),
        base=r3(params.base, 6), foul_rate=round(params.foul_rate, 5), end=round(params.end, 2),
        use_model=params.use_model)))
    r.to_parquet(DATA / "replays.parquet", index=False)
    (ROOT / "reports" / "risk_test.json").write_text(json.dumps(test, indent=1))
    (ROOT / "reports" / "findings.json").write_text(json.dumps(facts, indent=1))
    print(json.dumps(facts, indent=1))
    print(dict(zip(["intercept", *FEATURES], params.coef[0].round(3))))


if __name__ == "__main__":
    main()
