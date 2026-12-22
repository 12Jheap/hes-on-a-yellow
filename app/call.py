import streamlit as st

from app import ui
from yellow.words import explain

st.title("He's on a yellow. Do you take him off at half-time?")
left, right = st.columns([5, 6], gap="large")
with left:
    ui.situation_inputs()
    ui.gap_input()
    ui.rate_input()

call = ui.call_at()
with right:
    ui.card(call.verdict, explain(call))
ui.scale(call.break_even, ui.gap())

lo, _, hi = call.break_even
cost = f"costs {call.replacement_cost:.3f}" if call.replacement_cost >= 0 else f"gains {-call.replacement_cost:.3f}"
st.html(f'<p class="note">Taking him off pays only if the replacement is less than about {lo:.3f} goals per 90 worse. '
        f'Above {hi:.3f}, leave him on. In between, the evidence is too thin to say. On average, the risk of a second '
        f'yellow costs {call.risk_cost[1]:.3f} goals here and the replacement {cost}, counted over the second half.</p>')
if st.session_state.position in ("Centre-back", "Full-back") and st.session_state.conceded == 0:
    st.html('<p class="note"><b>Goals and assists say little about a defender.</b> If the replacement defends less well, '
            'add the extra goals you expect to concede, or this answer will be too quick to take the starter off.</p>')
