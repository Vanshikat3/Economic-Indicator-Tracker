"""
app.py
======
India Macro Tracker — Streamlit frontend.

    streamlit run app.py

Reads everything from data/macro.db (populated by the ingestion runner). One
tab per category, an institutional dark-mode Plotly theme, a global chart-range
selector, and a stat strip (Latest / Prior / YoY) per indicator that mirrors the
reference dashboard. Series with no data yet (the `manual` ones) render an
"awaiting ingestion" note instead of erroring.
"""

import datetime as dt

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from config.indicators import CATEGORIES, by_category
from storage import db

# ---------------------------------------------------------------------------
st.set_page_config(page_title="India Macro Tracker", layout="wide",
                   initial_sidebar_state="collapsed")

# ---- institutional dark theme (CSS + Plotly template) ---------------------
BG = "#0e1117"
CARD = "#161a23"
ACCENT = "#e8543f"
GRID = "#252b36"
TEXT = "#c9d1d9"

st.markdown(f"""
<style>
  .stApp {{ background:{BG}; }}
  .block-container {{ padding-top:1.2rem; max-width:1500px; }}
  h1,h2,h3,h4 {{ color:{TEXT}; font-family:'IBM Plex Mono',monospace; letter-spacing:.02em; }}
  .metric-card {{ background:{CARD}; border:1px solid {GRID}; border-radius:8px;
                  padding:10px 14px; }}
  .metric-name {{ color:#8b949e; font-size:.72rem; text-transform:uppercase;
                  letter-spacing:.05em; }}
  .metric-val  {{ color:{TEXT}; font-size:1.35rem; font-weight:600;
                  font-family:'IBM Plex Mono',monospace; }}
  .metric-sub  {{ color:#6e7681; font-size:.7rem; }}
  .up {{ color:#2ea043; }} .down {{ color:{ACCENT}; }}
</style>
""", unsafe_allow_html=True)


def plotly_template() -> go.layout.Template:
    t = go.layout.Template()
    t.layout = go.Layout(
        paper_bgcolor=BG, plot_bgcolor=BG,
        font=dict(color=TEXT, family="IBM Plex Mono, monospace", size=12),
        xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
        yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
        margin=dict(l=40, r=20, t=30, b=30),
        colorway=[ACCENT, "#58a6ff", "#2ea043", "#d29922", "#a371f7"],
        hovermode="x unified",
    )
    return t


RANGE_YEARS = {"6M": 0.5, "1Y": 1, "2Y": 2, "3Y": 3, "5Y": 5, "MAX": 100}


def clip_range(df: pd.DataFrame, years: float) -> pd.DataFrame:
    if df.empty or years >= 100:
        return df
    cutoff = pd.Timestamp(dt.date.today()) - pd.DateOffset(days=int(365 * years))
    return df[df.index >= cutoff]


# ---- header ---------------------------------------------------------------
left, right = st.columns([3, 1])
with left:
    st.markdown("## ■ INDIA · MACRO TRACKER")
    st.caption("Equity-research macro dashboard · sourced from FRED · NOAA · "
               "RBI · MOSPI · markets")
with right:
    cov = db.coverage()
    last = cov["fetched_at"].max() if not cov.empty else "—"
    st.markdown(f"<div class='metric-sub' style='text-align:right'>last sync<br>"
                f"<b style='color:{ACCENT}'>{last}</b></div>", unsafe_allow_html=True)

chart_range = st.radio("Chart range", list(RANGE_YEARS), index=2,
                       horizontal=True, label_visibility="collapsed")
years = RANGE_YEARS[chart_range]

st.divider()


# ---- per-indicator render --------------------------------------------------
def stat_strip(ind, df: pd.DataFrame):
    if df.empty:
        latest = prior = yoy = None
    else:
        latest = df["value"].iloc[-1]
        prior = df["value"].iloc[-2] if len(df) > 1 else None
        yoy_ref = df["value"].shift(12).iloc[-1] if len(df) > 12 else None
        yoy = yoy_ref

    def fmt(v):
        return "—" if v is None or pd.isna(v) else f"{v:,.2f}"

    arrow = ""
    if latest is not None and prior is not None and not pd.isna(prior):
        cls = "up" if latest >= prior else "down"
        arrow = f"<span class='{cls}'>{'▲' if latest>=prior else '▼'}</span>"

    st.markdown(f"""
    <div class='metric-card'>
      <div class='metric-name'>{ind.name} <span class='metric-sub'>· {ind.unit}</span></div>
      <div class='metric-val'>{fmt(latest)} {arrow}</div>
      <div class='metric-sub'>prior {fmt(prior)} &nbsp;|&nbsp; 1Y ago {fmt(yoy)}</div>
    </div>""", unsafe_allow_html=True)


def line_chart(ind, df: pd.DataFrame):
    if df.empty:
        st.info(f"⏳ {ind.name}: awaiting ingestion "
                f"({'manual source — needs parser' if ind.source=='manual' else ind.source})")
        return
    df = clip_range(df, years)
    fig = go.Figure(template=plotly_template())
    fig.add_trace(go.Scatter(x=df.index, y=df["value"], mode="lines",
                             name=ind.name, line=dict(width=2)))
    if ind.unit.startswith("%") or ind.transform in ("yoy", "mom"):
        fig.add_hline(y=0, line_dash="dot", line_color=GRID)
    fig.update_layout(height=260, title=dict(text=ind.name, font=dict(size=13)))
    st.plotly_chart(fig, use_container_width=True,
                    config={"displayModeBar": False})


# ---- tabs (one per category) ----------------------------------------------
tabs = st.tabs([c for c in CATEGORIES])
for tab, category in zip(tabs, CATEGORIES):
    with tab:
        inds = by_category(category)
        # stat strip row
        cols = st.columns(min(4, len(inds)) or 1)
        for i, ind in enumerate(inds):
            with cols[i % len(cols)]:
                stat_strip(ind, db.read(ind.key))
        st.markdown("###")
        # chart grid, two across
        for i in range(0, len(inds), 2):
            c1, c2 = st.columns(2)
            with c1:
                line_chart(inds[i], db.read(inds[i].key))
            if i + 1 < len(inds):
                with c2:
                    line_chart(inds[i + 1], db.read(inds[i + 1].key))

st.divider()
st.caption("Data is for personal research only. Verify against primary "
           "sources (MOSPI, RBI) before acting on it.")
