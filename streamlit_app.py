"""He's On a Yellow: should you take off a booked player at half-time?

    streamlit run streamlit_app.py
"""
import streamlit as st

from app import ui

st.set_page_config(page_title="He's On a Yellow", page_icon="🟨", layout="wide")
st.html(ui.CSS)
ui.setup_state()

page = st.navigation(
    [
        st.Page("app/call.py", title="Make the call", default=True),
        st.Page("app/break_even.py", title="Through the match", url_path="through-the-match"),
        st.Page("app/were_they_right.py", title="Were they right?", url_path="were-they-right"),
        st.Page("app/method.py", title="How it works", url_path="how-it-works"),
    ],
    position="top",
)
page.run()
ui.credit()
