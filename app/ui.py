"""Shared pieces of the app: styling, the verdict card, the scale and the inputs."""
import json
from html import escape

import pandas as pd
import streamlit as st

from yellow import DATA, ROOT
from yellow.decision import POSITIONS, SEASON, Params, decide

INK, MUTED, RULE = "#1D2433", "#566072", "#C9D0DB"
YELLOW, RED, BLUE = "#FFD21F", "#C8102E", "#1F4FB8"

SCORES = {"Losing": -1, "Level": 0, "Winning": 1}
FOULS = ["0", "1", "2", "3", "4", "5+"]
RATES = {"Matches since 2016": False, "Men's top leagues, 2015/16": True}
DEFAULTS = dict(position="Centre-back", booked=30, fouls="2", score="Level", gap=2.0, rates="Matches since 2016")
SCALE_MAX = 6.0

CSS = f"""
<style>
.block-container {{ max-width: 1080px; padding-top: 4.5rem; }}
h1, h2, h3 {{ font-stretch: 78%; letter-spacing: -0.01em !important; text-wrap: balance; }}
h1 {{ font-weight: 800 !important; font-size: clamp(2.1rem, 5vw, 3.2rem) !important; line-height: 1.02 !important; }}
.lede {{ font-size: 1.12rem; line-height: 1.5; color: {MUTED}; max-width: 62ch; margin: -.4rem 0 .6rem; }}

/* The verdict is a yellow card. The red one is right behind it. */
.cards {{ position: relative; margin: .5rem 1.6rem 1.4rem .2rem; }}
.cards::before {{ content: ""; position: absolute; inset: 0; background: {RED}; border-radius: 16px;
  transform: rotate(3.2deg) translate(14px, 4px); }}
.card {{ position: relative; background: {YELLOW}; color: {INK}; border-radius: 16px; min-height: 21rem;
  padding: 1.9rem 1.8rem 1.6rem; display: flex; flex-direction: column; justify-content: space-between; gap: 1.6rem; }}
.verdict {{ font-stretch: 68%; font-weight: 800; font-size: clamp(3rem, 7.2vw, 4.9rem); line-height: .92;
  letter-spacing: -.015em; text-wrap: balance; }}
.why {{ font-size: 1.14rem; line-height: 1.42; font-weight: 500; max-width: 34ch; }}

/* Where this replacement falls between the two answers */
.scale {{ margin: 3rem 0 .5rem; }}
.track {{ position: relative; display: flex; height: 2.7rem; border-radius: 6px; overflow: hidden; }}
.off {{ background: {INK}; }}
.mid {{ background: repeating-linear-gradient(135deg, #8791a3 0 4px, #a9b1bf 4px 8px); }}
.on {{ background: #fff; flex: 1; }}
.key {{ display: flex; flex-wrap: wrap; gap: .3rem 1.6rem; margin-top: .9rem; font-weight: 600; }}
.key span {{ display: flex; align-items: center; gap: .5rem; }}
.key i {{ width: 1.1rem; height: 1.1rem; border-radius: 3px; flex: none; }}
.pin {{ position: relative; height: 0; }}
.pin span {{ position: absolute; bottom: .45rem; font-weight: 600; white-space: nowrap; }}
.pin i {{ position: absolute; top: -.35rem; width: 3px; height: 3.4rem; background: {BLUE}; z-index: 2; margin-left: -1.5px; }}
.ends {{ display: flex; justify-content: space-between; color: {MUTED}; font-size: .92rem; margin-top: .5rem; gap: 1rem; }}
.note {{ color: {MUTED}; font-size: .95rem; line-height: 1.5; max-width: 72ch; }}

dl.facts {{ padding: 0 !important; display: grid; grid-template-columns: max-content 1fr; gap: .45rem 1.4rem; margin: .4rem 0 1rem !important; }}
.facts dt {{ color: {MUTED}; }} .facts dd {{ margin: 0; font-weight: 600; }}
.credit {{ border-top: 1px solid {RULE}; margin-top: 3rem; padding-top: 1rem; }}
@media (max-width: 640px) {{ .card {{ min-height: 15rem; }} dl.facts {{ grid-template-columns: 1fr; gap: 0; }}
  .facts dd {{ margin-bottom: .5rem; }} }}
</style>
"""


@st.cache_resource
def params():
    return Params.load()


@st.cache_data
def report(name):
    return json.loads((ROOT / "reports" / f"{name}.json").read_text())


@st.cache_data
def replays():
    return pd.read_parquet(DATA / "replays.parquet")


def setup_state():
    """Keep inputs when the user moves between pages; Streamlit drops them otherwise."""
    for k, v in DEFAULTS.items():
        st.session_state[k] = st.session_state.get(k, v)


def card(verdict, why):
    st.html(f'<div class="cards"><div class="card" role="status"><div class="verdict">{escape(verdict)}</div>'
            f'<div class="why">{escape(why)}</div></div></div>')


def scale(even, gap):
    """Bar from "as good" to "much worse", split where the answer changes. Goals a season."""
    lo, hi = (100 * min(x * SEASON, SCALE_MAX) / SCALE_MAX for x in (even[0], even[2]))
    pin = 100 * min(gap, SCALE_MAX) / SCALE_MAX
    side = f"left:{pin:.2f}%" if pin < 60 else f"right:{100 - pin:.2f}%"
    st.html(
        f'<div class="scale"><div class="pin"><span style="{side}">Your replacement</span>'
        f'<i style="left:{pin:.2f}%"></i></div><div class="track">'
        f'<div class="off" style="width:{lo:.2f}%"></div>'
        f'<div class="mid" style="width:{hi - lo:.2f}%"></div>'
        f'<div class="on"></div></div>'
        f'<div class="ends"><span>Just as good</span><span>{SCALE_MAX:.0f} goals a season worse</span></div>'
        '<div class="key"><span><i class="off"></i>Take him off</span><span><i class="mid"></i>Too close to call</span>'
        '<span><i class="on"></i>Leave him on</span></div></div>')


def situation_inputs():
    st.selectbox("Position", POSITIONS, key="position")
    st.slider("Minute he was booked", 1, 45, key="booked")
    st.segmented_control("Fouls he has committed", FOULS, key="fouls", required=True,
                         help="Count every foul so far, including the one he was booked for.")
    st.segmented_control("Your team is", list(SCORES), key="score", required=True)


    if not params().use_model:
        st.info("These details don't change the answer. They didn't predict second yellows better than an "
                "average, so the average is used for everyone.")


def gap_input():
    st.slider("How much worse is the replacement?", 0.0, SCALE_MAX, step=0.1, key="gap",
              format="%.1f goals a season",
              help="Goals your team would lose over a 38-game season if the replacement started every "
                   "match instead of him. 0 means just as good.")


def rate_input():
    st.selectbox("Base the risk on", list(RATES), key="rates",
                 help="Second yellows were almost twice as common in the 2015/16 men's leagues as in "
                      "the matches since.")


def call_at(now=45.0):
    s = st.session_state
    return decide(params(), s.position, s.booked, int(s.fouls[0]), SCORES[s.score], s.gap / SEASON,
                  now=now, old=RATES[s.rates])


def credit():
    st.html('<div class="credit"></div>')
    left, right = st.columns([1, 3], vertical_alignment="center")
    left.image(str(ROOT / "assets" / "statsbomb-logo.png"), width=190)
    right.markdown("Match data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). "
                   "The analysis is this project's own and not StatsBomb's.")
