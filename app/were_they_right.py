import pandas as pd
import streamlit as st

from app import ui
from yellow.decision import CLOSE, LEAVE, OFF, SEASON, verdict
from yellow.words import one_in

ANY = "All competitions"
FIRST = ("Robin Le Normand", "Germany")  # the example shown first

d = ui.replays()
st.title("Were they right?")
st.html(f'<p class="lede">{len(d):,} real half-time decisions on booked starters. Each is judged on what was known at '
        'the break, by a model that never saw that match.</p>')

a, b = st.columns(2, gap="large")
order = ["UEFA Euro", "FIFA World Cup", "UEFA Women's Euro", "Women's World Cup"]
comps = order + sorted(set(d.competition) - set(order))
comp = a.selectbox("Competition", [ANY] + comps, index=1)
choice = b.segmented_control("The manager", ["Either", "Took him off", "Left him on"], default="Either", required=True)

pick = d if comp == ANY else d[d.competition == comp]
if choice != "Either":
    pick = pick[pick.taken_off == (choice == "Took him off")]
if pick.empty:
    st.info("No decisions match. Choose another competition, or set the manager to Either.")
    st.stop()
pick = pick.sort_values(["date", "team", "player"], ascending=[False, True, True])
first = pick.index[(pick.player == FIRST[0]) & (pick.opponent == FIRST[1])]
options = list(pick.index)


def label(i):
    r = d.loc[i]
    return f"{r.player}, {r.team} v {r.opponent}, {r.date.day} {r.date:%b %Y}"


i = st.selectbox("Player (type a name or team to search)", options, format_func=label,
                 index=options.index(first[0]) if len(first) else 0)
r = d.loc[i]
gap = st.session_state.gap / SEASON
v = verdict(r.even_low, r.even_high, gap)
did = "took him off" if r.taken_off else "left him on"
agrees = (v == OFF) == bool(r.taken_off)

left, right = st.columns([5, 6], gap="large")
with left:
    minute = f"45+{r.booked - 45}" if r.booked > 45 else r.booked
    st.html(f"""<dl class="facts">
      <dt>Match</dt><dd>{r.home} v {r.away}, {r.competition} {r.season}{"" if r.stage == "Regular Season" else ", " + r.stage.lower()}</dd>
      <dt>Position</dt><dd>{r.group}</dd>
      <dt>Booked</dt><dd>Minute {minute}</dd>
      <dt>Fouls by half-time</dt><dd>{r.fouls}</dd>
      <dt>Half-time score</dt><dd>{r.team} {r.ht_for}, {r.opponent} {r.ht_against}</dd>
      <dt>The manager</dt><dd>{did.capitalize()}{f" for {r.replacement}" if r.taken_off else ""}</dd></dl>""")
    ui.gap_input()
    st.html('<p class="note">Nobody outside the club knows how good the replacement was, so set that yourself.</p>')
    if st.toggle("Show what happened next"):
        if pd.notna(r.second_yellow_minute):
            next_ = f"He got a second yellow in minute {int(r.second_yellow_minute) + 1}."
        elif r.taken_off:
            next_ = "He was off the pitch, so we can't know whether he would have been sent off."
        elif pd.notna(r.off_minute):
            next_ = f"No second yellow. He was replaced by {r.replacement} in minute {int(r.off_minute) + 1}."
        else:
            next_ = "No second yellow. He stayed on to the end or left without being replaced."
        st.markdown(f"{next_} It finished {r.home} {r.home_score}, {r.away} {r.away_score}. "
                    "One result doesn't make the decision right or wrong.")
with right:
    even = f"{r.even * SEASON:.1f} goals a season"
    why = f"The manager {did}. "
    if v == CLOSE:
        why += f"With this replacement it could go either way: the break-even is about {even}."
    else:
        why += f"With this replacement, the numbers {'back' if agrees else 'do not back'} that. "
        why += f"A change was worth it only for someone within about {even} of him."
    ui.card(v, why)
    st.html(f'<p class="note">Chance of a second yellow if he stayed on to the end: about {one_in(r.chance)}.</p>')

st.subheader("All the decisions in this list")
calls = pick.apply(lambda x: verdict(x.even_low, x.even_high, gap), axis=1)
table = pd.crosstab(pick.taken_off.map({True: "Taken off", False: "Left on"}), calls)
table = table.reindex(index=["Left on", "Taken off"], columns=[LEAVE, CLOSE, OFF], fill_value=0)
st.markdown("\n".join(["| Manager | " + " | ".join(f"Tool: {c[0].lower() + c[1:]}" for c in table.columns) + " |",
                       "|---|---:|---:|---:|"]
                      + [f"| {k} | " + " | ".join(f"{n:,}" for n in row) + " |" for k, row in zip(table.index, table.values)]))
st.html(f'<p class="note">This assumes every replacement was {st.session_state.gap:.1f} goals a season worse. '
        'Move the slider to see how much the answer depends on that.</p>')
