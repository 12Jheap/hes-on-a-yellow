import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app import ui

MINUTES = np.arange(45, 86)
even = np.array([ui.call_at(float(t)).break_even for t in MINUTES])
gap = ui.gap()

st.title("The later it gets, the better the replacement has to be")
st.html(f'<p class="lede">At half-time, a replacement pays off if he is within about {even[0, 1]:.3f} goals per 90 '
        f'of the starter. By the 75th minute he has to be within {even[30, 1]:.3f}, because there is less time left '
        f'for a red card to hurt you.</p>')

# Keep the break-even readable: a replacement far off either end is drawn at the edge and labelled.
top = max(0.032, even[:, 2].max() * 1.15, min(gap, 0.08) * 1.15)
line = min(max(gap, 0), top)
fig = go.Figure()
fig.add_scatter(x=MINUTES, y=even[:, 2], line=dict(width=0), hoverinfo="skip", showlegend=False)
fig.add_scatter(x=MINUTES, y=even[:, 0], line=dict(width=0), fill="tonexty", fillcolor="rgba(31,79,184,.18)",
                hoverinfo="skip", name="Too close to call (95% range)")
fig.add_scatter(x=MINUTES, y=even[:, 1], line=dict(color=ui.BLUE, width=2.5), name="Break-even",
                customdata=even[:, [0, 2]],
                hovertemplate="Break-even %{y:.3f} goals per 90<br>Range %{customdata[0]:.3f} to "
                              "%{customdata[1]:.3f}<extra></extra>")
fig.add_scatter(x=MINUTES, y=np.full(len(MINUTES), line), line=dict(color=ui.INK, width=2, dash="dot"),
                name="Your replacement" if line == gap else f"Your replacement ({gap:.2f}, off the chart)",
                hovertemplate=f"Your replacement {gap:.2f}<extra></extra>")
fig.add_annotation(x=84.5, y=top * .97, text="<b>Leave him on</b>", showarrow=False, xanchor="right", yanchor="top",
                   font=dict(size=17))
fig.add_annotation(x=46, y=even[0, 0] * .45, text="<b>Take him off</b>", showarrow=False, xanchor="left",
                   font=dict(size=17))
fig.update_layout(
    height=460, margin=dict(l=68, r=24, t=48, b=64), hovermode="x unified", paper_bgcolor="#fff", plot_bgcolor="#fff",
    font=dict(family="Archivo, sans-serif", size=15, color=ui.INK),
    legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal"),
    xaxis=dict(title=dict(text="Minute of the decision", standoff=12), dtick=5, range=[45, 85.2], showgrid=False, ticks="outside",
               tickcolor=ui.RULE, linecolor=ui.RULE),
    yaxis=dict(title=dict(text="Goals per 90 worse than the starter", standoff=12), range=[0, top], gridcolor="#E4E8EE", zeroline=False),
)
st.plotly_chart(fig, theme=None, config=dict(displayModeBar=False))

a, b = st.columns(2, gap="large")
with a:
    ui.situation_inputs()
with b:
    ui.gap_input()
    ui.rate_input()
with st.expander("Show the numbers"):
    t = pd.DataFrame(even[::5], columns=["Low", "Break-even", "High"]).round(3)
    t.insert(0, "Minute", MINUTES[::5])
    st.dataframe(t, hide_index=True)
