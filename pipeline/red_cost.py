"""What playing with ten costs, in goals per 90 minutes.

    python -m pipeline.red_cost

Each second-half red card is matched to every other match that was still 11 v 11 at that minute
with the same score, seen from the same side (home or away), and that finished 11 v 11. The cost
is how much worse the ten-man team's goal difference then got, compared with its matches.
"""
import numpy as np
import pandas as pd

MINUTES = np.arange(45, 100)


def goal_difference_grid(m, e):
    """Home goal difference at the start of each second-half minute, one row per match."""
    g = e[(e.kind == "goal") & (e.period <= 2)].merge(m[["match_id", "home_id"]], on="match_id")
    sign = np.where(g.team_id == g.home_id, 1, -1)
    row = g.match_id.map(pd.Series(np.arange(len(m)), index=m.match_id)).to_numpy()
    when = np.where(g.period == 1, 0, g.clock)
    grid = np.zeros((len(m), len(MINUTES)))
    for j, t in enumerate(MINUTES):
        np.add.at(grid[:, j], row[when < t], sign[when < t])
    final = np.zeros(len(m))
    np.add.at(final, row, sign)
    return grid, final


def match_reds(m, e, strict=True, same_side=True):
    """First dismissal of each match, if in the second half, with the matches it is compared to.

    strict=False also allows comparison matches that had a red card later on.
    """
    m = m.reset_index(drop=True)
    grid, final = goal_difference_grid(m, e)
    out = e[e.kind.isin(["red", "second_yellow"]) & (e.period <= 2)].sort_values("idx")
    # A card shown to someone off the pitch leaves eleven players on it.
    first = out.drop_duplicates("match_id").set_index("match_id")
    red_at = m.match_id.map(first.period.sub(1) * 1000 + first.clock).to_numpy(float)
    row = pd.Series(np.arange(len(m)), index=m.match_id)

    rows, masks = [], []
    for r in first[first.period == 2].itertuples():
        i = row[r.Index]
        side = 1 if r.team_id == m.home_id[i] else -1
        j = min(int(r.clock) - 45, len(MINUTES) - 1)
        now = side * grid[i, j]
        # Goals in the same minute as the card but before it belong to the score at the time.
        eleven = np.isnan(red_at) if strict else ~(red_at < 1000 + r.clock)
        eleven = eleven & (np.arange(len(m)) != i) & (m.end2.to_numpy() > r.clock)
        home_like = eleven & (grid[:, j] == now)
        away_like = eleven & (-grid[:, j] == now)
        change_home, change_away = final - grid[:, j], -(final - grid[:, j])
        if same_side:
            keep, change = (home_like, change_home) if side == 1 else (away_like, change_away)
            keep, change = keep.astype(float), np.where(keep, change, 0.0)
        else:
            keep = home_like.astype(float) + away_like
            change = np.where(home_like, change_home, 0) + np.where(away_like, change_away, 0)
        if keep.sum() == 0:
            continue
        rows.append(dict(row=i, clock=r.clock, kind=r.kind, gd=now, change=side * final[i] - now,
                         left=max(m.end2[i] - r.clock, 0)))
        masks.append((keep, change))
    reds = pd.DataFrame(rows)
    return reds, np.array([k for k, _ in masks]), np.array([c for _, c in masks])


def cost_per_90(reds, keep, change, w):
    """`w` weights each match (all ones, or bootstrap counts)."""
    n = keep @ w
    expected = np.divide(change @ w, n, out=np.zeros(len(n)), where=n > 0)
    wr = w[reds.row] * (n > 0)
    return 90 * np.sum(wr * (expected - reds.change)) / np.sum(wr * reds.left)


def boot_weights(n, draws, seed=0):
    """How many times each match is drawn. The same draws feed the risk model and this one."""
    rng = np.random.default_rng(seed)
    return np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(draws)]).astype(float)


def estimate(m, e, W, **kw):
    reds, keep, change = match_reds(m, e, **kw)
    central = cost_per_90(reds, keep, change, np.ones(len(m)))
    return reds, central, np.array([cost_per_90(reds, keep, change, w) for w in W])


if __name__ == "__main__":
    from pipeline.findings import load

    m, _, e = load()
    W = boot_weights(len(m), 400)
    for name, kw in {"main": {}, "either side": dict(same_side=False), "later reds allowed": dict(strict=False)}.items():
        reds, c, b = estimate(m, e, W, **kw)
        print(f"{name:20s} n={len(reds)} {c:.2f} ({np.percentile(b, 2.5):.2f} to {np.percentile(b, 97.5):.2f})")
