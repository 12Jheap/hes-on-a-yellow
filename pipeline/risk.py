"""Second-yellow risk: a logistic regression on five-minute blocks, tested on later matches.

    python -m pipeline.risk        # prints the test and writes reports/risk_test.json

Blocks shorter than five minutes count for less: a block with no second yellow is weighted by
the share of the five minutes that was played. The fitted chance is therefore per five minutes.

Two versions are tested. The first is the one planned in the brief. It showed that the model and
the baseline both expect far too many second yellows after 2022, because most of the training data
is from 2015/16, when they were almost twice as common. The second version, added after seeing
that, gives both the model and the baseline a separate level for 2015/16.
"""
import json

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from yellow import ROOT
from yellow.decision import features, sigmoid

SPLIT = "2023-01-01"
OLD_UNTIL = "2016-07-01"  # everything before this is the 2015/16 season
ALPHAS = [100, 30, 10, 3, 1, 0.3, 0.1]


def is_old(d):
    return (d.date < OLD_UNTIL).to_numpy()


def design(d, era=True):
    return features(d["group"].to_numpy(), d.fouls.to_numpy(), d.block.to_numpy(), d.since.to_numpy(),
                    d.gd.to_numpy(), is_old(d) & era)


def weights(d):
    return np.where(d.event == 1, 1.0, d.exposure / 5)


def fit(X, y, w, alpha):
    """Intercept and coefficients. The penalty shrinks everything except the 2015/16 level."""
    scale = np.ones(X.shape[1])
    scale[-1] = 30
    lr = LogisticRegression(alpha=alpha, solver="newton-cholesky").fit(X * scale, y, sample_weight=w)
    return np.r_[lr.intercept_, lr.coef_[0] * scale]


def predict(beta, X):
    return sigmoid(beta[0] + X @ beta[1:])


def losses(p, y, w):
    return -w * np.where(y == 1, np.log(p), np.log1p(-p))


def average_rate(y, w, old):
    """One rate for everybody in each era: (since 2016, 2015/16)."""
    return np.array([y[~old].sum() / w[~old].sum(), y[old].sum() / max(w[old].sum(), 1e-9)])


def folds_of(d, k, seed):
    ids = np.sort(d.match_id.unique())
    return pd.Series(np.random.default_rng(seed).permutation(len(ids)) % k, index=ids)[d.match_id].to_numpy()


def choose_alpha(d, X, y, w, k=5):
    """Pick the penalty by cross-validation, keeping each match in a single fold."""
    f = folds_of(d, k, 0)
    loss = [sum(losses(predict(fit(X[f != j], y[f != j], w[f != j], a), X[f == j]), y[f == j], w[f == j]).sum()
                for j in range(k)) for a in ALPHAS]
    return ALPHAS[int(np.argmin(loss))]


def compare(match, p, base, y, w, draws=2000, seed=0):
    """Model against baseline on the same blocks. Ranges resample whole matches."""
    by = pd.DataFrame(dict(match=match, gain=losses(base, y, w) - losses(p, y, w), y=y,
                           p=p * w, b=base * w, w=w)).groupby("match").sum()
    idx = np.random.default_rng(seed).integers(0, len(by), (draws, len(by)))
    boot = {c: by[c].to_numpy()[idx].sum(1) for c in by}
    gain = boot["gain"] / boot["w"]
    n1, rank = y.sum(), pd.Series(p).rank().to_numpy()
    cal = pd.DataFrame(dict(band=pd.qcut(p, 4, labels=False, duplicates="drop"), p=p * w, y=y, w=w))
    return dict(
        matches=len(by), second_yellows=int(n1),
        expected_model=float(by.p.sum()), expected_baseline=float(by.b.sum()),
        actual_over_expected=float(n1 / by.p.sum()),
        actual_over_expected_range=np.percentile(boot["y"] / boot["p"], [2.5, 97.5]).tolist(),
        log_loss_model=float(losses(p, y, w).sum() / w.sum()),
        log_loss_baseline=float(losses(base, y, w).sum() / w.sum()),
        gain_pct=float(100 * by.gain.sum() / losses(base, y, w).sum()),
        gain_range_pct=(100 * np.percentile(gain, [2.5, 97.5]) * w.sum() / losses(base, y, w).sum()).tolist(),
        gain_share_positive=float((gain > 0).mean()),
        # Chance that a block with a second yellow was given a higher risk than one without
        ranking=float((rank[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * (len(y) - n1))),
        calibration=[dict(expected=float(r.p / r.w), actual=float(r.y / r.w), events=int(r.y))
                     for r in cal.groupby("band").sum().itertuples()],
        beats_baseline=bool(by.gain.sum() > 0),
    )


def time_split(d, era):
    X, y, w, old = design(d, era), d.event.to_numpy(), weights(d), is_old(d) & era
    tr = (d.date < SPLIT).to_numpy()
    alpha = choose_alpha(d[tr], X[tr], y[tr], w[tr])
    beta = fit(X[tr], y[tr], w[tr], alpha)
    rate = average_rate(y[tr], w[tr], old[tr])
    te = ~tr
    return dict(alpha=alpha, trained_on=int(y[tr].sum()),
                **compare(d.match_id[te].to_numpy(), predict(beta, X[te]), rate[old[te].astype(int)], y[te], w[te]))


def cross_validate(d, k=10):
    """The same comparison using all 313 second yellows, each predicted from other matches."""
    X, y, w, old = design(d), d.event.to_numpy(), weights(d), is_old(d)
    f, alpha = folds_of(d, k, 1), choose_alpha(d, X, y, w)
    p, base = np.zeros(len(y)), np.zeros(len(y))
    for j in range(k):
        a, b = f != j, f == j
        p[b] = predict(fit(X[a], y[a], w[a], alpha), X[b])
        base[b] = average_rate(y[a], w[a], old[a])[old[b].astype(int)]
    return dict(alpha=alpha, **compare(d.match_id.to_numpy(), p, base, y, w))


def run(d):
    return dict(planned=time_split(d, era=False), with_era=time_split(d, era=True), cross_validated=cross_validate(d))


if __name__ == "__main__":
    from pipeline.blocks import build_blocks
    from pipeline.findings import load

    out = run(build_blocks(*load()))
    (ROOT / "reports" / "risk_test.json").write_text(json.dumps(out, indent=1))
    for k, v in out.items():
        print(k, json.dumps({a: b for a, b in v.items() if a != "calibration"}))
        print("   ", [(round(c["expected"] * 100, 2), round(c["actual"] * 100, 2), c["events"]) for c in v["calibration"]])
