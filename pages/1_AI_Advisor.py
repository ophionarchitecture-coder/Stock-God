"""AI Advisor — God Score with full factor-by-factor proof and historical outcomes."""

from __future__ import annotations

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core import data as d
from core import signals as sg
from core import backtest as bt
from core import ui

st.set_page_config(page_title="AI Advisor — Stock God", page_icon="🤖", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
ui.page_header(
    "AI Advisor",
    f"{d.market_cfg(market)['exchange']} · a transparent composite score and the actual historical results of the same signals.",
    "🤖",
)

c1, c2 = st.columns([1, 1])
with c1:
    ticker = ui.ticker_input("adv", default={"US": "NVDA", "NGX": "DANGCEM"})
with c2:
    persona = st.selectbox("Strategy persona", list(sg.PERSONAS.keys()), index=0)
c3, c4 = st.columns([1, 1])
with c3:
    period, interval = ui.period_interval_inputs("adv_pi", default_period="2y")
with c4:
    st.write("")
    st.caption("Scores use only causal indicators; the historical study below is the same rule applied to past bars.")

with st.expander("Score thresholds & assumptions"):
    b1, b2 = st.columns(2)
    with b1:
        buy = st.slider("Buy at score ≥", 55, 85, 62)
    with b2:
        sell = st.slider("Sell at score ≤", 15, 45, 38)

hist = d.get_history(ticker, period=period, interval=interval)
if hist.empty:
    st.error(f"No real data returned for **{ticker}**. Check the symbol or try again.")
    st.stop()

res = sg.compute_signals(hist, persona=persona, buy=buy, sell=sell)
ind = res["indicators"]
label = res["latest_label"]
score = res["latest_score"]
info = d.get_info(ticker)

st.markdown(
    f"### {info['name']} <span style='color:#9aa5bd;font-size:1rem'>({ticker} · "
    f"{info['sector']} · {info['currency']})</span> " + ui.badge(label, ui.ACCENT[label]),
    unsafe_allow_html=True,
)
st.caption(f"{len(hist):,} real bars · {d.data_as_of(hist)} · market cap {d.fmt_market_cap(info['market_cap'], market)}")

# ---------------------------------------------------------------- score panel
gcol1, gcol2, gcol3 = st.columns([1.2, 1.6, 3.4])
with gcol1:
    gauge = go.Figure(go.Indicator(
        mode="gauge+number", value=score,
        number={"suffix": " / 100", "font": {"size": 26}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
            "bar": {"color": ui.ACCENT[label]},
            "steps": [
                {"range": [0, 38], "color": "rgba(255,77,109,0.18)"},
                {"range": [38, 62], "color": "rgba(245,197,66,0.18)"},
                {"range": [62, 100], "color": "rgba(0,214,143,0.18)"},
            ],
        },
    ))
    gauge.update_layout(height=240, margin={"l": 30, "r": 30, "t": 30, "b": 10},
                        paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(gauge, config={"displayModeBar": False})
with gcol2:
    st.markdown(
        ui.card("Signal", label, f"Conviction {res['conviction']:.0f}%", ui.ACCENT[label]),
        unsafe_allow_html=True,
    )
    st.markdown(
        ui.card("Factor agreement", f"{res['agreement']:.0f}%",
                "share of active factors aligned with the signal"),
        unsafe_allow_html=True,
    )
with gcol3:
    st.markdown("**Why this score — every input, computed from the tape**")
    st.markdown(sg.explain(res))

ui.divider()

# ---------------------------------------------------------------- price + indicators
st.subheader("Price, trend & momentum (real bars)")
fig = make_subplots(
    rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.03,
    row_heights=[0.50, 0.10, 0.18, 0.22],
    subplot_titles=("Price · SMA · Bollinger", "Volume", "RSI (14)", "MACD"),
)
fig.add_trace(go.Candlestick(
    x=ind.index, open=ind["Open"], high=ind["High"], low=ind["Low"],
    close=ind["Close"], name="OHLC", increasing_line_color="#00d68f",
    decreasing_line_color="#ff4d6d"), row=1, col=1)
for col, color, name in (("SMA20", "#5aa9ff", "SMA20"),
                         ("SMA50", "#f5c542", "SMA50"),
                         ("SMA200", "#c58cff", "SMA200")):
    fig.add_trace(go.Scatter(x=ind.index, y=ind[col], mode="lines", name=name,
                             line={"color": color, "width": 1.5}), row=1, col=1)
fig.add_trace(go.Scatter(x=ind.index, y=ind["BB_upper"], mode="lines", name="BB upper",
                         line={"color": "#8892b0", "width": 1, "dash": "dot"}), row=1, col=1)
fig.add_trace(go.Scatter(x=ind.index, y=ind["BB_lower"], mode="lines", name="BB lower",
                         line={"color": "#8892b0", "width": 1, "dash": "dot"}), row=1, col=1)
colors = ["#00d68f66" if c >= o else "#ff4d6d66" for c, o in zip(ind["Close"], ind["Open"])]
fig.add_trace(go.Bar(x=ind.index, y=ind["Volume"], name="Volume", marker_color=colors),
              row=2, col=1)
fig.add_trace(go.Scatter(x=ind.index, y=ind["RSI14"], mode="lines", name="RSI14",
                         line={"color": "#f5c542"}), row=3, col=1)
for level in (30, 70):
    fig.add_hline(y=level, line_dash="dot", line_color="#8892b0", row=3, col=1)
fig.add_trace(go.Bar(x=ind.index, y=ind["MACD_hist"], name="MACD hist",
                     marker_color=["#00d68f" if v >= 0 else "#ff4d6d" for v in ind["MACD_hist"]]),
              row=4, col=1)
fig.add_trace(go.Scatter(x=ind.index, y=ind["MACD"], mode="lines", name="MACD",
                         line={"color": "#5aa9ff"}), row=4, col=1)
fig.add_trace(go.Scatter(x=ind.index, y=ind["MACD_signal"], mode="lines", name="Signal",
                         line={"color": "#c58cff"}), row=4, col=1)
fig.update_layout(
    height=720, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)", xaxis_rangeslider_visible=False,
    legend={"orientation": "h", "y": 1.02, "x": 0}, hovermode="x unified",
)
st.plotly_chart(fig)

# ---------------------------------------------------------------- factor proof
ui.divider()
st.subheader("Factor breakdown — the exact contributions")
tbl = res["factor_table"].copy()
for col in ("Score", "Weight", "Contribution"):
    tbl[col] = tbl[col].map(lambda v: f"{v:+.3f}")
st.dataframe(tbl, hide_index=True)

barchart = go.Figure(go.Bar(
    x=res["factor_table"]["Contribution"],
    y=res["factor_table"]["Factor"],
    orientation="h",
    marker_color=["#00d68f" if v >= 0 else "#ff4d6d" for v in res["factor_table"]["Contribution"]],
))
barchart.update_layout(height=240, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                       plot_bgcolor="rgba(0,0,0,0)", xaxis_title="Weighted contribution to score",
                       margin={"l": 0, "r": 20, "t": 10, "b": 0})
st.plotly_chart(barchart, config={"displayModeBar": False})
st.caption("Weighted contributions sum to the score offset from 50. Weights come from the selected persona.")

# ---------------------------------------------------------------- proof
ui.divider()
st.subheader("Proof: did these signals actually work here?")
proof = sg.signal_proof(hist, res)
if not proof.empty:
    show = proof.copy()
    for col in ("Win Rate", "Avg Return", "Median", "Best", "Worst"):
        show[col] = show[col].map(lambda v: f"{v:+.2f}%")
    st.dataframe(show, hide_index=True)
    pivot = proof[proof["Signal"].isin(["BUY", "SELL", "ALL BARS"])]
    pfig = go.Figure()
    for sig, color in (("BUY", "#00d68f"), ("SELL", "#ff4d6d"), ("ALL BARS", "#5aa9ff")):
        sub = pivot[pivot["Signal"] == sig]
        if not sub.empty:
            pfig.add_trace(go.Bar(x=sub["Horizon"], y=sub["Avg Return"], name=sig,
                                  marker_color=color))
    pfig.update_layout(title="Average forward return after each signal (%)",
                       barmode="group", height=320, template="plotly_dark",
                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                       yaxis_title="Average forward return %")
    st.plotly_chart(pfig, config={"displayModeBar": False})
    st.caption("Forward return = Close(t+h)/Close(t)-1, using only data through bar t to form the signal. "
               "Overlapping windows and small sample sizes can distort these figures — that is exactly why they are shown.")

with st.expander("Equity curve: following this score vs. simply holding"):
    r = bt.run_backtest(hist, strategy="AI Score", persona=persona, buy=buy, sell=sell)
    if r:
        eq = go.Figure()
        eq.add_trace(go.Scatter(x=r["equity"].index, y=r["equity"], name="AI Score strategy",
                                line={"color": "#f5c542", "width": 2}))
        eq.add_trace(go.Scatter(x=r["benchmark"].index, y=r["benchmark"], name="Buy & hold",
                                line={"color": "#5aa9ff", "width": 1.5, "dash": "dot"}))
        eq.update_layout(height=360, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                         plot_bgcolor="rgba(0,0,0,0)", yaxis_title="Portfolio value ($)")
        st.plotly_chart(eq)
        m = r["metrics"]
        st.write(f"Strategy {m['total_return_pct']:+.1f}% vs buy & hold {m['benchmark_return_pct']:+.1f}% "
                 f"over {m['test_days']:,} days · {m['num_trades']} trades · "
                 f"max drawdown {m['max_drawdown_pct']:.1f}%")

with st.expander("Download the computed signal history"):
    out = ind[["Close", "SMA20", "SMA50", "RSI14", "MACD_hist", "BB_pct"]].copy()
    out["God Score"] = res["score"]
    out["Signal"] = res["label"]
    ui.download_csv(out, f"{ticker}_god_signals.csv")

ui.disclaimer("Backtested results are hypothetical and do not include taxes or all real-world costs.")
