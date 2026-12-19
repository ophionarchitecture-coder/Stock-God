"""Backtester — causal strategy engine with a full trade log and honest metrics."""

from __future__ import annotations

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core import data as d
from core import backtest as bt
from core import signals as sg
from core import ui

st.set_page_config(page_title="Backtester — Stock God", page_icon="📈", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
ui.page_header(
    "Backtester",
    f"{d.market_cfg(market)['exchange']} · signals act on the next bar's open. Every trade and metric is computed from the real series.",
    "📈",
)

c1, c2 = st.columns([1, 1])
with c1:
    ticker = ui.ticker_input("bt", default={"US": "AAPL", "NGX": "DANGCEM"})
with c2:
    strategy = st.selectbox("Strategy", bt.STRATEGIES, index=1)
c3, c4, c5 = st.columns([1, 1, 1])
with c3:
    period, interval = ui.period_interval_inputs("bt_pi", default_period="5y")
with c4:
    persona = st.selectbox("AI persona", list(sg.PERSONAS.keys()), index=0)
with c5:
    st.write("")
    st.caption("Signals execute at the next bar's open, with commission and slippage on both sides.")

with st.expander("Parameters & trading costs"):
    p1, p2, p3, p4 = st.columns(4)
    with p1:
        capital = st.number_input("Initial capital ($)", 100.0, 10_000_000.0, 10_000.0, step=1000.0)
        fast = st.number_input("SMA fast", 2, 200, 20)
    with p2:
        commission = st.number_input("Commission (each side %)", 0.0, 2.0, 0.05, step=0.01) / 100
        slow = st.number_input("SMA slow", 3, 400, 50)
    with p3:
        slippage = st.number_input("Slippage (each side %)", 0.0, 2.0, 0.02, step=0.01) / 100
        rsi_buy = st.number_input("RSI buy below", 5, 49, 30)
    with p4:
        buy = st.number_input("AI buy score ≥", 50, 95, 62)
        sell = st.number_input("AI sell score ≤", 5, 50, 38)
        rsi_sell = st.number_input("RSI sell above", 51, 95, 70)

hist = d.get_history(ticker, period=period, interval=interval)
if hist.empty:
    st.error(f"No real data for **{ticker}**.")
    st.stop()
if fast >= slow:
    st.error("SMA fast must be smaller than SMA slow.")
    st.stop()

result = bt.run_backtest(
    hist, strategy=strategy, initial_capital=capital, commission=commission,
    slippage=slippage, fast=int(fast), slow=int(slow), rsi_buy=int(rsi_buy),
    rsi_sell=int(rsi_sell), buy=float(buy), sell=float(sell), persona=persona,
)
m = result["metrics"]
st.caption(f"{len(hist):,} real bars · {d.data_as_of(hist)} · "
           f"costs: {commission*100:.3f}% commission + {slippage*100:.3f}% slippage per side")

# ---------------------------------------------------------------- metrics
blue, green, red = "#5aa9ff", "#00d68f", "#ff4d6d"
row1 = st.columns(4)
row1[0].markdown(ui.card("Strategy total return", f"{m['total_return_pct']:+.1f}%",
                         f"ending value ${m['final_equity']:,.0f}",
                         green if m["total_return_pct"] >= 0 else red), unsafe_allow_html=True)
row1[1].markdown(ui.card("Buy & hold return", f"{m['benchmark_return_pct']:+.1f}%",
                         "same period, same capital", blue), unsafe_allow_html=True)
row1[2].markdown(ui.card("CAGR", f"{m['cagr_pct']:+.1f}%",
                         f"{m['test_days']:,} calendar days"), unsafe_allow_html=True)
row1[3].markdown(ui.card("Max drawdown", f"{m['max_drawdown_pct']:.1f}%",
                         f"Calmar {m['calmar']:.2f}", red), unsafe_allow_html=True)

row2 = st.columns(4)
row2[0].markdown(ui.card("Sharpe ratio", f"{m['sharpe']:.2f}", f"Sortino {m['sortino']:.2f}"),
                 unsafe_allow_html=True)
row2[1].markdown(ui.card("Win rate", f"{m['win_rate_pct']:.1f}%",
                         f"{m['num_trades']} closed trades"), unsafe_allow_html=True)
row2[2].markdown(ui.card("Profit factor",
                         "∞" if np.isinf(m["profit_factor"]) else f"{m['profit_factor']:.2f}",
                         f"avg trade {m['avg_trade_pct']:+.2f}%"), unsafe_allow_html=True)
row2[3].markdown(ui.card("Market exposure", f"{m['exposure_pct']:.1f}%",
                         f"avg hold {m['avg_hold_days']:.0f} days"), unsafe_allow_html=True)

ui.divider()

# ---------------------------------------------------------------- curves
st.subheader("Equity curve & drawdown")
eq = result["equity"]
bench = result["benchmark"]
dd = eq / eq.cummax() - 1
fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.05,
                    row_heights=[0.72, 0.28], subplot_titles=("Portfolio value", "Drawdown"))
fig.add_trace(go.Scatter(x=eq.index, y=eq, name=strategy, line={"color": "#f5c542", "width": 2}),
              row=1, col=1)
fig.add_trace(go.Scatter(x=bench.index, y=bench, name="Buy & hold",
                         line={"color": "#5aa9ff", "width": 1.4, "dash": "dot"}), row=1, col=1)
fig.add_trace(go.Scatter(x=dd.index, y=dd * 100, name="Drawdown %", fill="tozeroy",
                         line={"color": "#ff4d6d", "width": 1}), row=2, col=1)
fig.update_layout(height=560, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                  plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified",
                  legend={"orientation": "h", "y": 1.02})
fig.update_yaxes(title_text="$", row=1, col=1)
fig.update_yaxes(title_text="%", row=2, col=1)
st.plotly_chart(fig)

# ---------------------------------------------------------------- comparison
with st.expander("Compare every strategy on this same data"):
    comp = bt.compare_strategies(
        hist, initial_capital=capital, commission=commission, slippage=slippage,
        fast=int(fast), slow=int(slow), rsi_buy=int(rsi_buy), rsi_sell=int(rsi_sell),
        buy=float(buy), sell=float(sell), persona=persona,
    )
    if not comp.empty:
        st.dataframe(comp, hide_index=True)
        st.caption("Identical data, costs, and capital for each row — the only difference is the entry/exit rule.")

ui.divider()

# ---------------------------------------------------------------- trade log
st.subheader("Trade log — every entry and exit")
trades = result["trades"]
if trades.empty:
    st.info("No trades were triggered by these parameters on this data.")
else:
    st.dataframe(trades, hide_index=True)
    c1, c2 = st.columns(2)
    with c1:
        hist_fig = go.Figure(go.Histogram(x=trades["Return %"], nbinsx=30,
                                          marker_color="#5aa9ff"))
        hist_fig.update_layout(title="Distribution of trade returns (%)", height=300,
                               template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                               plot_bgcolor="rgba(0,0,0,0)", xaxis_title="Return %",
                               yaxis_title="Trades")
        st.plotly_chart(hist_fig, config={"displayModeBar": False})
    with c2:
        st.markdown("**Trade statistics**")
        st.write(f"- Best trade: **{m['best_trade_pct']:+.2f}%**")
        st.write(f"- Worst trade: **{m['worst_trade_pct']:+.2f}%**")
        st.write(f"- Average trade: **{m['avg_trade_pct']:+.2f}%**")
        st.write(f"- Average hold: **{m['avg_hold_days']:.0f}** bars")
        st.write(f"- Win rate: **{m['win_rate_pct']:.1f}%**")
        st.write(f"- Profit factor: **{'∞' if np.isinf(m['profit_factor']) else round(m['profit_factor'], 2)}**")
    ui.download_csv(trades, f"{ticker}_{strategy.replace(' ', '_')}_trades.csv", "Download trade log")

ui.disclaimer("The final open position is closed at the last bar's close (marked CLOSED (EOT)). "
              "Hypothetical results; taxes and borrow costs are not modeled.")
