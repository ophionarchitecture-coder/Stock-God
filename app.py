"""STOCK GOD — market command center (US + Nigeria/NGX)."""

from __future__ import annotations

import streamlit as st
import pandas as pd

from core import data as d
from core import signals as sg
from core import ui

st.set_page_config(page_title="Stock God", page_icon="👑", layout="wide",
                   initial_sidebar_state="expanded")
ui.apply_theme()

st.sidebar.markdown("## 👑 Stock God")
st.sidebar.caption("Real data · Real proof · No guesswork")
market = ui.market_selector()
cfg = d.market_cfg(market)
ui.market_banner()

# ---------------------------------------------------------------- watchlist state
if "watchlists" not in st.session_state:
    st.session_state["watchlists"] = {k: list(v["default_watch"]) for k, v in d.MARKETS.items()}

options = (
    ["DANGCEM", "GTCO", "ZENITHBANK", "MTNN", "BUACEMENT", "BUAFOODS", "FIRSTHOLDCO",
     "UBA", "NESTLE", "SEPLAT", "NGXGROUP", "NB", "INTBREW", "OANDO", "NEM", "AIICO"]
    if market == "NGX" else
    ["AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "SPY", "QQQ", "IWM",
     "AMD", "COIN", "PLTR", "GLD", "TLT"]
)
watch = st.session_state["watchlists"].setdefault(market, list(cfg["default_watch"]))

st.sidebar.markdown("### Watchlist")
with st.sidebar.form("watch_default"):
    chosen = st.multiselect("Symbols", options, default=watch)
    if st.form_submit_button("Set watchlist"):
        if chosen:
            st.session_state["watchlists"][market] = chosen
            st.rerun()

st.sidebar.markdown("### Manage")
new_ticker = st.sidebar.text_input("Add symbol", placeholder="DANGCEM" if market == "NGX" else "AMD").strip().upper()
if st.sidebar.button("Add", use_container_width=True) and new_ticker:
    sym = d.ngx.normalize(new_ticker) if market == "NGX" else new_ticker
    if d.is_valid_ticker(sym):
        if sym not in st.session_state["watchlists"][market]:
            st.session_state["watchlists"][market].append(sym)
            st.rerun()
    else:
        st.sidebar.error(f"No data found for {new_ticker}")

if watch:
    to_remove = st.sidebar.selectbox("Remove symbol", ["—"] + watch)
    if to_remove != "—" and st.sidebar.button("Remove", use_container_width=True):
        st.session_state["watchlists"][market] = [t for t in watch if t != to_remove]
        st.rerun()

st.sidebar.markdown("---")
clock = d.market_clock()
st.sidebar.markdown(
    f"**{cfg['exchange']} clock**\n\n{clock['status']}  \n{clock['time_local']}\n\n"
    f"Regular hours: {cfg['open'].strftime('%H:%M')}–{cfg['close'].strftime('%H:%M')} "
    f"({clock['time_local'].split()[-1]})."
)

ui.page_header(
    "Market Command Center",
    f"{cfg['exchange']} · live watchlist quotes, God Scores and the real tape — no stories, just numbers.",
    "👑",
)

# ---------------------------------------------------------------- watchlist cards
auto = st.toggle("Auto-refresh quotes every 60s", key="auto_refresh",
                 help="Reruns only the watchlist section on a timer.")


def _watchlist_section() -> None:
    st.subheader("Watchlist")
    quotes = d.get_quotes(tuple(watch)) if watch else pd.DataFrame()
    if quotes.empty:
        st.warning(f"No quote data returned for {cfg['exchange']}. Try again in a moment.")
        return
    tape_items = []
    for _, row in quotes.iterrows():
        up = (row["Change %"] or 0) >= 0
        tape_items.append(
            f"<span class='tick'>{row['Ticker']} "
            f"<b class='{'up' if up else 'dn'}'>{d.fmt_price(row['Price'], market)} "
            f"{d.fmt_pct(row['Change %'])}</b></span>"
        )
    tape = "".join(tape_items)
    st.html(f"<div class='sg-tape'><div class='sg-tape-track'>{tape}{tape}</div></div>")
    cols = st.columns(3)
    for i, row in quotes.reset_index(drop=True).iterrows():
        with cols[i % 3]:
            color = "#00d68f" if (row["Change %"] or 0) >= 0 else "#ff4d6d"
            st.markdown(
                ui.card(row["Ticker"], d.fmt_price(row["Price"], market),
                        f"{d.fmt_pct(row['Change %'])} · Vol {d.fmt_num(row['Volume'], 0)}", color),
                unsafe_allow_html=True,
            )
            hist = d.get_history(row["Ticker"], period="1mo", interval="1d")
            if not hist.empty:
                st.plotly_chart(d.sparkline(hist["Close"], color=color, height=64),
                                config={"displayModeBar": False})
                st.caption(f"last real bar: {d.data_as_of(hist)}")
            else:
                st.caption("no history available")

    with st.expander("Full quote table (raw values)"):
        st.dataframe(quotes, hide_index=True)


st.fragment(run_every="60s" if auto else None)(_watchlist_section)()

# ---------------------------------------------------------------- market pulse
ui.divider()
st.subheader("Market Pulse")
pulse = d.get_quotes(cfg["pulse"])
if not pulse.empty:
    pcols = st.columns(len(pulse))
    for col, (_, row) in zip(pcols, pulse.iterrows()):
        chg = row["Change %"]
        col.metric(row["Ticker"], d.fmt_price(row["Price"], market),
                   delta=(f"{chg:+.2f}%" if pd.notna(chg) else None))
else:
    st.caption("Snapshot unavailable right now.")

# ---------------------------------------------------------------- quick score
ui.divider()
st.subheader("Quick God Score")
left, right = st.columns([3, 4])
with left:
    focus = st.selectbox("Score a symbol", watch or list(cfg["default_watch"]),
                         key=f"focus_{market}")
    period, _ = ui.period_interval_inputs("dash_pi", default_period="2y")
with right:
    if focus:
        hist = d.get_history(focus, period=period, interval="1d")
        if hist.empty:
            st.warning(f"No history for {focus}.")
        else:
            res = sg.compute_signals(hist, persona="Balanced")
            label = res["latest_label"]
            col1, col2, col3 = st.columns(3)
            col1.metric("God Score", f"{res['latest_score']:.1f}/100")
            col2.metric("Signal", label)
            col3.metric("Conviction", f"{res['conviction']:.0f}%")
            st.markdown(sg.explain(res))
            info = d.get_info(focus)
            st.caption(
                f"Computed from {len(hist):,} real bars through {d.data_as_of(hist)} · "
                f"{info['name']} · {d.fmt_market_cap(info['market_cap'], market)}"
            )

ui.divider()


@st.fragment(run_every="300s" if st.session_state.get("auto_refresh") else None)
def _news_wire() -> None:
    st.subheader("Live news wire")
    st.caption("Headlines for the focus stock and your watchlist"
               + (" · refreshes every 5 min" if st.session_state.get("auto_refresh") else
                  " · turn on auto-refresh for 5-min updates"))
    symbols = list(dict.fromkeys([focus] + [s for s in watch if s != focus][:2]))
    seen, items = set(), []
    for sym in symbols:
        for item in d.get_news(sym)[:4]:
            if item["title"] and item["title"] not in seen:
                seen.add(item["title"])
                items.append({**item, "sym": sym})
    if not items:
        st.caption("No headlines returned right now.")
    for item in items[:12]:
        meta = " · ".join(x for x in (item.get("publisher"), item.get("when")) if x)
        line = (f"- **{item['sym']}** · [{item['title']}]({item['link']})"
                if item.get("link") else f"- **{item['sym']}** · {item['title']}")
        st.markdown(line + (f"  \n  <span style='color:#7b849c;font-size:0.8rem'>{meta}</span>" if meta else ""),
                    unsafe_allow_html=True)


_news_wire()

ui.disclaimer()
