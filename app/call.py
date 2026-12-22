import streamlit as st

from app import ui
from yellow.words import explain, per_season

st.title("He's on a yellow. Do you take him off at half-time?")
left, right = st.columns([5, 6], gap="large")
with left:
    ui.situation_inputs()
    ui.gap_input()
    ui.rate_input()

call = ui.call_at()
with right:
    ui.card(call.verdict, explain(call))
ui.scale(call.break_even, st.session_state.gap)

lo, _, hi = per_season(call.break_even)
st.html(f'<p class="note">Taking him off pays only if the replacement is less than about {lo:.1f} goals a season '
        f'worse. Above {hi:.1f}, leave him on. In between, the evidence is too thin to say. On average, a second '
        f'yellow costs {call.risk_cost[1]:.3f} goals here and the replacement costs {call.replacement_cost:.3f}, '
        f'counted over the second half.</p>')
