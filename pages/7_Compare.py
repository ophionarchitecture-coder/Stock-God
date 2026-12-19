"""Compare two stocks side by side, even across markets (US vs NGX)."""

from __future__ import annotations

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from core import data as d
from core import ui

st.set_page_config(page_title="Compare — Stock God", page_icon="⚖️", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
ui.market_selector()
ui.market_banner()
ui.page_header("Compare", "Two stocks, one chart — compare US and Nigerian names on equal footing.", "⚖️")

market_keys = list(d.MARKETS)
labels = {k: d.MARKETS[k]["label"] for k in market_keys}


def picker(col, prefix: str, default_market: str, default_ticker: str):
    with col:
        market = st.selectbox(f"Market {prefix}", market_keys, index=market_keys.index(default_market),
                              format_func=lambda k: labels[k], key=f"{prefix}_market")
        ticker = ui.ticker_input(f"{prefix}", default=default_ticker, market=market)
        return market, ticker


c1, c2 = st.columns(2)
market_a, ticker_a = picker(c1, "A", d.get_market(), "DANGCEM" if d.get_market() == "NGX" else "AAPL")
market_b, ticker_b = picker(c2, "B", "NGX" if market_a == "US" else "US", "DANGCEM" if market_a == "US" else "AAPL")

period = st.selectbox("History period", ["1y", "2y", "5y", "max"], index=1)

if ticker_a == ticker_b and market_a == market_b:
    st.info("Pick two different stocks to compare.")
    st.stop()

data = {}
with st.spinner("Downloading real history for both stocks…"):
    for prefix, market, ticker in (("A", market_a, ticker_a), ("B", market_b, ticker_b)):
        hist = d.get_history(ticker, period=period, interval="1d", market=market)
        if hist.empty:
            st.error(f"No real data for {ticker} on {d.MARKETS[market]['exchange']}.")
            st.stop()
        info = d.get_info(ticker, market)
        data[prefix] = {"market": market, "ticker": ticker, "hist": hist, "info": info,
                        "cur": d.MARKETS[market]["symbol"]}

# Align on common trading dates (Nigerian and US holidays differ, and the two
# feeds stamp bars in different exchange timezones, so compare calendar dates).
a = data["A"]["hist"]["Close"].copy()
b = data["B"]["hist"]["Close"].copy()
a.index = pd.to_datetime(a.index).tz_localize(None).normalize()
b.index = pd.to_datetime(b.index).tz_localize(None).normalize()
aligned = pd.concat([a.rename("A"), b.rename("B")], axis=1, sort=True).dropna()
if len(aligned) < 10:
    st.error("Not enough overlapping trading days between these two stocks.")
    st.stop()
norm = aligned / aligned.iloc[0] * 100

fig = go.Figure()
fig.add_trace(go.Scatter(x=norm.index, y=norm["A"], name=f"{data['A']['ticker']} ({market_a})",
                         line={"color": "#f5c542", "width": 2}))
fig.add_trace(go.Scatter(x=norm.index, y=norm["B"], name=f"{data['B']['ticker']} ({market_b})",
                         line={"color": "#00d68f", "width": 2}))
fig.add_hline(y=100, line_dash="dot", line_color="#8b93a7")
fig.update_layout(title=f"Growth of {data['A']['cur']}100 (currency-neutral, {len(aligned)} shared sessions)",
                  height=420, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                  plot_bgcolor="rgba(0,0,0,0)", hovermode="x unified", yaxis_title="Index (start = 100)")
st.plotly_chart(fig)
st.caption(f"Both series start at 100 on {aligned.index[0].strftime('%d %b %Y')}, so different currencies do not distort the comparison. "
           "Only shared trading days are used.")


def stats(key: str) -> dict:
    close = data[key]["hist"]["Close"]
    rets = close.pct_change().dropna()
    years = max((close.index[-1] - close.index[0]).days / 365.25, 0.1)
    return {
        "Market": d.MARKETS[data[key]["market"]]["exchange"],
        "Last price": f"{data[key]['cur']}{float(close.iloc[-1]):,.2f}",
        "Total return": f"{(close.iloc[-1] / close.iloc[0] - 1) * 100:+.1f}%",
        "CAGR": f"{((close.iloc[-1] / close.iloc[0]) ** (1 / years) - 1) * 100:+.1f}%",
        "Volatility": f"{rets.std() * np.sqrt(252) * 100:.1f}%",
        "Max drawdown": f"{float((close / close.cummax() - 1).min()) * 100:.1f}%",
        "Data as of": d.data_as_of(data[key]["hist"]),
    }


table = pd.DataFrame({"A": stats("A"), "B": stats("B")}).rename(columns={
    "A": f"{data['A']['ticker']} ({market_a})", "B": f"{data['B']['ticker']} ({market_b})"})
st.dataframe(table, hide_index=True)

with st.expander("Currency converter (real USD/NGN rate)"):
    rate = d.get_fx_usdngn()
    if rate:
        amount = st.number_input("Amount", 0.0, 1e12, 100_000.0, step=1000.0)
        st.write(f"₦{amount:,.2f} ≈ **${amount / rate:,.2f}** at ₦{rate:,.2f} per dollar")
    else:
        st.caption("Live rate unavailable right now.")

ui.disclaimer()
