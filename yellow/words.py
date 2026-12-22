"""Turn the numbers into plain English."""
from yellow.decision import CLOSE, OFF


def one_in(p):
    n = 1 / p
    return f"1 in {round(n) if n < 50 else round(n / 5) * 5}"


def times(ratio):
    if ratio < 1.75:
        return "more than"
    if ratio < 9.5:
        return f"about {round(ratio)} times as much as"
    return "over 9 times as much as"


def explain(call):
    """One sentence saying why."""
    chance = f"There is about a {one_in(call.risk[1])} chance of a second yellow"
    if call.verdict == OFF:
        if call.replacement_cost <= 0:
            return f"{chance}, and with a replacement at least as good, taking him off costs you nothing."
        return f"{chance}, and this replacement is good enough that the change costs less than the risk."
    if call.verdict == CLOSE:
        return f"{chance}, and bringing on this replacement costs about the same, so the data can't separate the two."
    ratio = call.replacement_cost / call.risk_cost[1]
    return f"{chance}, but bringing on this replacement would cost your team {times(ratio)} that risk."
