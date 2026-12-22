import pandas as pd
import streamlit as st

from app import ui

f, t = ui.report("findings"), ui.report("risk_test")
era, cv, plan = t["with_era"], t["cross_validated"], t["planned"]
pct = lambda s: f"{s['rate']:.1%} ({s['count']:,} of {s['of']:,})"
red = f["red_cost"]

st.title("How it works")
st.html('<p class="lede">The tool compares two costs, both in goals, over the time left in the match. '
        'If the risk costs more than the replacement, take him off.</p>')
a, b = st.columns(2, gap="large")
a.markdown("**What the risk costs**\n\nThe chance of a second yellow, multiplied by what a team loses by playing "
           "the rest of the match with ten.")
b.markdown("**What the replacement costs**\n\nHow much worse the team is with the substitute, for the rest of "
           "the match. This is the difference in goals + assists per 90, plus any extra goals you expect to concede.")

st.header("What the data says")
st.markdown(f"""
| {f['matches']:,} matches, July 2015 to July 2025 | |
|---|---|
| Booked players substituted at half-time | {pct(f['booked_off'])} |
| Unbooked players substituted at half-time | {pct(f['unbooked_off'])} |
| Booked players left on who got a second yellow | {pct(f['second_yellow_if_left_on'])} |
| The same, in the 2015/16 season | {pct(f['second_yellow_2015_16'])} |
| The same, since then | {pct(f['second_yellow_since'])} |
| Cost of a second-half red card | {red[1]:.1f} goals per 90 minutes (95% range {red[0]:.1f} to {red[2]:.1f}) |
| Average cost of leaving a booked player on | {f['average_cost']:.3f} goals a match |
""")

st.header("Does the risk model work?")
lo, hi = era["gain_range_pct"]
st.markdown(f"""
It was trained on matches up to 2022 and tested on {era['matches']:,} later matches with a booked player.
Those had {era['second_yellows']} second yellows, and the model expected {era['expected_model']:.0f}.

It beat giving every booked player the same risk, but only just: its error was {era['gain_pct']:.1f}% smaller,
with a 95% range from {lo:.1f}% to {hi:.1f}%. So the details you enter move the risk a little.
**How good the replacement is matters far more.**
""")
cal = pd.DataFrame(era["calibration"])
cal.insert(0, "Risk group", ["Lowest quarter", "Second", "Third", "Highest quarter"][:len(cal)])
for c in ("expected", "actual"):
    cal[c] = (100 * cal[c]).map("{:.2f}%".format)
cal.columns = ["Risk group", "Model said, per five minutes", "What happened", "Second yellows"]
st.dataframe(cal, hide_index=True)
st.markdown(f"""
**The model was changed after its first test.** The planned version expected {plan['expected_model']:.0f} second yellows
in those matches, and the simple average did no better. Second yellows were almost twice as common in 2015/16, which
supplies most of the training data. That season now has its own level, in both the model and the average. The
improvement on the test matches is therefore partly hindsight.
""")

st.header("What it can't tell you")
st.markdown(f"""
- **Managers may already take off the riskiest players.** The real risk of leaving a player on could be higher than the data shows.
- **A booked player may hold back.** Booked players commit {-f['second_half_fouls']['change']:.0%} fewer fouls after half-time. If that caution hurts the team, it isn't counted here.
- **Goals and assists are a rough guide to quality.** They miss defending, pressing and passing. They can also overstate a gap, because one goal can count for two players.
- **It doesn't know the match-up.** A centre-back facing a quick winger could be a much bigger risk than the average.
- **It ignores suspensions.** A red card also costs future matches.
- **It can't say which period fits your league.** The only full seasons of men's top-league football in the data are from 2015/16. If you coach at that level, try both settings under "Base the risk on".
""")
