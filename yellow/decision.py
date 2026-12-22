"""The decision rule. Pure numpy, shared by the app and the pipeline.

    risk cost        = chance of a second yellow x goals lost playing with ten
    replacement cost = drop in quality from starter to substitute, in goals

    Take him off if risk cost > replacement cost.
"""
import json
from dataclasses import dataclass

import numpy as np

from yellow import DATA

POSITIONS = ["Centre-back", "Full-back", "Midfielder", "Winger", "Forward"]
FEATURES = ["Full-back", "Midfielder", "Winger", "Forward", "fouls", "minute", "since", "trailing", "leading",
            "season_2015_16"]

LEAVE, OFF, CLOSE = "Leave him on", "Take him off", "Too close to call"


def features(position, fouls, block, since, gd, old=False):
    """Feature matrix. Arguments broadcast; `position` is an array of names.

    `old` marks 2015/16, when second yellows were almost twice as common as in later matches.
    """
    position, fouls, block, since, gd, old = np.broadcast_arrays(position, fouls, block, since, gd, old)
    cols = [position == g for g in POSITIONS[1:]]
    cols += [np.minimum(fouls, 5), block / 90, np.maximum(since, 0) / 90, gd < 0, gd > 0, old]
    return np.column_stack([np.asarray(c, float).ravel() for c in cols])


def sigmoid(x):
    return 1 / (1 + np.exp(-x))


@dataclass
class Params:
    coef: np.ndarray       # draws x (1 + features); row 0 is the central estimate
    red_cost: np.ndarray   # goals per 90 minutes, one per draw; element 0 is the central estimate
    foul_rate: float       # fouls per minute by a booked player
    end: float             # typical clock reading at full time, stoppage included
    use_model: bool        # False: the model lost to the baseline, so use average rates
    base: np.ndarray       # draws x 2: average chance per five minutes, since 2016 and in 2015/16

    @classmethod
    def load(cls, path=DATA / "model.json"):
        d = json.loads(path.read_text())
        return cls(np.array(d["coef"]), np.array(d["red_cost"]), d["foul_rate"], d["end"],
                   d["use_model"], np.array(d["base"]))


def block_grid(now, end):
    """(clock at block start, minutes in block) from `now` to `end` in the second half."""
    starts = np.arange(45, 95, 5.0)
    stops = np.append(starts[1:], max(end, 90.0))
    lo, hi = np.maximum(starts, now), stops
    keep = hi > lo
    return starts[keep], lo[keep], (hi - lo)[keep]


def second_yellow_path(params, position, booked, fouls, gd, now=45.0, old=False):
    """Chance that a player left on until the end gets a second yellow in each block.

    Returns (chance per block [draws x blocks], minutes his team would then play with ten).
    """
    block, lo, mins = block_grid(now, params.end)
    if params.use_model:
        # He will keep committing fouls, at the usual rate for a booked player.
        x = features(position, fouls + params.foul_rate * (lo - now), block, lo - booked, gd, old)
        hazard = sigmoid(params.coef[:, :1] + params.coef[:, 1:] @ x.T)
    else:
        hazard = np.repeat(params.base[:, [int(old)]], len(block), axis=1)
    p = 1 - (1 - hazard) ** (mins / 5)
    still_on = np.cumprod(np.column_stack([np.ones(len(p)), 1 - p[:, :-1]]), axis=1)
    return still_on * p, params.end - (lo + mins / 2)


@dataclass
class Call:
    verdict: str
    risk: np.ndarray             # chance of a second yellow: low, central, high
    risk_cost: np.ndarray        # goals: low, central, high
    replacement_cost: float      # goals over the time left
    break_even: np.ndarray       # goals per 90: the quality gap at which the two sides are equal


def interval(draws):
    """Low, central, high: the central estimate with a 95% bootstrap range."""
    return np.array([np.percentile(draws[1:], 2.5), draws[0], np.percentile(draws[1:], 97.5)])


def verdict(low, high, gap):
    """Compare a break-even range with the replacement's quality gap (both goals per 90)."""
    if gap < low:
        return OFF
    if gap > high:
        return LEAVE
    return CLOSE


def quality_gap(starter, replacement, extra_conceded=0.0):
    """How much worse the team is with the replacement, in goals per 90 minutes.

    `starter` and `replacement` are each player's goals + assists per 90. `extra_conceded` is how
    many more goals the team would let in, which goals and assists can't show. Negative means
    the replacement makes the team better.
    """
    return round(starter - replacement + extra_conceded, 4)


def decide(params, position, booked, fouls, gd, gap, now=45.0, old=False):
    """`gap` is how much worse the team is with the replacement, in goals per 90 minutes."""
    chance, ten_men = second_yellow_path(params, position, booked, fouls, gd, now, old)
    cost = (chance @ ten_men) / 90 * params.red_cost
    left = (params.end - now) / 90
    even = interval(cost / left)
    return Call(verdict(even[0], even[2], gap), interval(chance.sum(axis=1)), interval(cost), gap * left, even)
