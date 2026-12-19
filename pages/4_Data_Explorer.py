"""Data Explorer — search the full historical tape and inspect the raw numbers."""

from __future__ import annotations

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from core import data as d
from core import ui

st.set_page_config(page_title="Data Explorer — Stock God", page_icon="🔍", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
ui.page_header(
    "Data Explorer",
    f"{d.market_cfg(market)['exchange']} · pull the real historical record, check its integrity, and inspect every bar.",
    "🔍",
)

c1, c2, c3 = st.columns([2, 2, 2])
with c1:
    ticker = ui.ticker_input("ex", default={"US": "SPY", "NGX": "DANGCEM"})
with c2:
    period, interval = ui.period_interval_inputs("ex_pi", default_period="max")
with c3:
    st.write("")
    st.caption("Intraday intervals are capped by Yahoo's free tier "
               "(1h ≈ 730d, 30m/15m ≈ 60d).")

hist = d.get_history(ticker, period=period, interval=interval)
if hist.empty:
    st.error(f"No real data for **{ticker}** with this period/interval combination.")
    st.stop()

close = hist["Close"]
rets = close.pct_change().dropna()
years = max((hist.index[-1] - hist.index[0]).days / 365.25, 1 / 365.25)
total_ret = (close.iloc[-1] / close.iloc[0] - 1) * 100
cagr = ((close.iloc[-1] / close.iloc[0]) ** (1 / years) - 1) * 100
vol = rets.std() * np.sqrt(252) * 100
dd = (close / close.cummax() - 1) * 100

r = st.columns(5)
r[0].markdown(ui.card("Bars returned", f"{len(hist):,}", f"{interval} intervals"),
              unsafe_allow_html=True)
r[1].markdown(ui.card("Total return", f"{total_ret:+.1f}%", f"{years:.1f} years",
                      "#00d68f" if total_ret >= 0 else "#ff4d6d"), unsafe_allow_html=True)
r[2].markdown(ui.card("CAGR", f"{cagr:+.1f}%"), unsafe_allow_html=True)
r[3].markdown(ui.card("Annualized volatility", f"{vol:.1f}%"), unsafe_allow_html=True)
r[4].markdown(ui.card("Max drawdown", f"{dd.min():.1f}%", color="#ff4d6d"),
              unsafe_allow_html=True)

r2 = st.columns(4)
r2[0].markdown(ui.card("Best bar", f"{rets.max()*100:+.2f}%",
                       rets.idxmax().strftime("%Y-%m-%d")), unsafe_allow_html=True)
r2[1].markdown(ui.card("Worst bar", f"{rets.min()*100:+.2f}%",
                       rets.idxmin().strftime("%Y-%m-%d")), unsafe_allow_html=True)
r2[2].markdown(ui.card("Avg volume", f"{hist['Volume'].mean():,.0f}"), unsafe_allow_html=True)
sym_cur = d.market_cfg(market)["symbol"]
r2[3].markdown(ui.card("52W range", f"{sym_cur}{hist['Low'].tail(252).min():,.2f}–"
                                    f"{sym_cur}{hist['High'].tail(252).max():,.2f}"), unsafe_allow_html=True)

ui.divider()
st.subheader("The raw tape")
with st.expander("Data integrity check"):
    integrity = pd.DataFrame({
        "Check": ["First bar", "Last bar", "Rows", "Missing OHLCV cells",
                  "Duplicate timestamps", "Non-positive closes", "Price adjustment"],
        "Value": [
            hist.index[0].strftime("%Y-%m-%d %H:%M %Z"),
            d.data_as_of(hist),
            f"{len(hist):,}",
            f"{int(hist[['Open','High','Low','Close','Volume']].isna().sum().sum())}",
            f"{int(hist.index.duplicated().sum())}",
            f"{int((hist['Close'] <= 0).sum())}",
            "auto_adjust=True (splits & dividends applied to OHLC)",
        ],
    })
    st.dataframe(integrity, hide_index=True)
    st.caption("These columns come straight from the yfinance response — nothing is synthesized.")

st.dataframe(hist[["Open", "High", "Low", "Close", "Volume"]].round(4))
ui.download_csv(hist, f"{ticker}_{interval}_history.csv", "Download full history (CSV)")

ui.divider()
st.subheader("Candles & volume")
fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.04,
                    row_heights=[0.78, 0.22], subplot_titles=("OHLC", "Volume"))
fig.add_trace(go.Candlestick(
    x=hist.index, open=hist["Open"], high=hist["High"], low=hist["Low"], close=hist["Close"],
    increasing_line_color="#00d68f", decreasing_line_color="#ff4d6d", name="OHLC"),
    row=1, col=1)
fig.add_trace(go.Bar(x=hist.index, y=hist["Volume"],
                     marker_color=["#00d68f66" if c >= o else "#ff4d6d66"
                                   for c, o in zip(hist["Close"], hist["Open"])],
                     name="Volume"), row=2, col=1)
fig.update_layout(height=620, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                  plot_bgcolor="rgba(0,0,0,0)", xaxis_rangeslider_visible=False,
                  hovermode="x unified")
st.plotly_chart(fig)

ui.divider()
st.subheader("Monthly returns (all history)")
monthly = close.resample("ME").last().pct_change().dropna() * 100
if not monthly.empty:
    mdf = pd.DataFrame({"Year": monthly.index.year, "Month": monthly.index.month,
                        "Return": monthly.values})
    pivot = mdf.pivot(index="Year", columns="Month", values="Return")
    pivot.columns = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                     "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][:len(pivot.columns)]
    heat = go.Figure(go.Heatmap(
        z=pivot.values, x=pivot.columns, y=pivot.index.astype(str),
        colorscale=[[0, "#ff4d6d"], [0.5, "#1b2030"], [1, "#00d68f"]],
        zmid=0, text=pivot.values, texttemplate="%{text:.1f}",
        textfont={"size": 9}, colorbar={"title": "%"},
    ))
    heat.update_layout(height=max(320, 26 * len(pivot)), template="plotly_dark",
                       paper_bgcolor="rgba(0,0,0,0)", title="Monthly return % by year")
    st.plotly_chart(heat, config={"displayModeBar": False})

    dist = go.Figure(go.Histogram(x=rets * 100, nbinsx=60, marker_color="#5aa9ff"))
    dist.update_layout(title="Distribution of per-bar returns (%)", height=300,
                       template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                       plot_bgcolor="rgba(0,0,0,0)", xaxis_title="Return %")
    st.plotly_chart(dist, config={"displayModeBar": False})

if market == "NGX":
    with st.expander(f"Full NGX adjusted-close history for {ticker} (longer than the 5-year OHLCV feed)"):
        full = d.ngx.chart(d.ngx.normalize(ticker))
        if full.empty:
            st.caption("No longer-history series was returned for this symbol.")
        else:
            st.caption(
                f"{len(full):,} real adjusted closes · {full.index[0].date()} → {full.index[-1].date()}. "
                "This series is close-only; OHLCV above comes from the 5-year table endpoint."
            )
            ffig = go.Figure(go.Scatter(x=full.index, y=full, mode="lines",
                                        line={"color": "#5aa9ff", "width": 1.4}))
            ffig.update_layout(height=320, template="plotly_dark",
                               paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                               yaxis_title=sym_cur)
            st.plotly_chart(ffig, config={"displayModeBar": False})

ui.disclaimer("Free-tier feeds can be delayed or partial; NGX intraday is not available on the free source.")
