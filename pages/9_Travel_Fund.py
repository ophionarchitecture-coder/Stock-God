"""Travel Fund — plan a trip with real prices and real stock returns.

Books nothing: it compares live fares via links and does the saving math
(lump sum or monthly contribution) with real historical returns.
"""

from __future__ import annotations

from urllib.parse import quote_plus

import numpy as np
import streamlit as st
import pandas as pd

from core import data as d
from core import ngx
from core import platforms as plats
from core import ui

st.set_page_config(page_title="Travel Fund — Stock God", page_icon="✈️", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
cfg = d.market_cfg(market)
sym_cur = cfg["symbol"]
ui.page_header("Travel Fund", f"{cfg['exchange']} · find the best flight price and plan the money to pay for it with real stocks.",
               "✈️")

# ---------------------------------------------------------------- flights
st.subheader("1 · Find the best flight price")
f1, f2, f3 = st.columns(3)
with f1:
    origin = st.text_input("From", value="Lagos")
with f2:
    dest = st.text_input("To", value="London")
with f3:
    depart = st.date_input("Departure")
route = f"Flights from {origin} to {dest} on {depart}"
st.markdown(
    f"- [Google Flights — compare fares](https://www.google.com/travel/flights?q={quote_plus(route)}) "
    f"(opens a live search for “{route}”)\n"
    f"- [Skyscanner](https://www.skyscanner.net/) · [Kayak](https://www.kayak.com/) for price alerts\n"
)
st.caption("Fares change constantly. I can open these searches but cannot book the flight for you.")

c1, c2 = st.columns(2)
with c1:
    flight_cost = st.number_input(f"Flight cost ({sym_cur})", 0.0, 1e9,
                                  850_000.0 if market == "NGX" else 900.0, step=1000.0)
with c2:
    months = st.slider("Months until the trip", 1, 60, 12)

# ---------------------------------------------------------------- saving math
st.subheader("2 · How much to invest to cover it")
r1, r2, r3 = st.columns(3)
with r1:
    platform = st.selectbox("Trading platform", list(plats.PLATFORMS),
                            index=list(plats.PLATFORMS).index(plats.DEFAULT_PLATFORM), key="travel_platform")
    platform_min = plats.minimum(platform, market) or 0.0
with r2:
    custom_min = st.number_input(f"Platform minimum ({sym_cur})", 0.0, 1e9,
                                 float(platform_min), step=100.0, key="travel_min")
with r3:
    rate_annual = st.slider("Assumed annual return (%)", -10.0, 50.0, 15.0, 0.5,
                           help="Default 15% ≈ long-run NGX/US equity return; use each stock's real CAGR below for a better estimate.")

r = rate_annual / 100
r_m = (1 + r) ** (1 / 12) - 1
lump_now = flight_cost / ((1 + r) ** (months / 12)) if flight_cost else 0.0
if months > 0 and r_m != 0:
    monthly = flight_cost * r_m / ((1 + r_m) ** months - 1)
else:
    monthly = flight_cost / max(months, 1)

m1, m2, m3 = st.columns(3)
m1.markdown(ui.card("Invest today (one-off)", f"{sym_cur}{lump_now:,.2f}",
                    f"grows to {sym_cur}{flight_cost:,.0f} in {months} months"), unsafe_allow_html=True)
m2.markdown(ui.card("Or save monthly", f"{sym_cur}{monthly:,.2f}",
                    f"each month for {months} months"), unsafe_allow_html=True)
m3.markdown(ui.card("Platform minimum", f"{sym_cur}{custom_min:,.0f}",
                    platform, "#f5c542"), unsafe_allow_html=True)
if custom_min > 0 and monthly < custom_min:
    months_to_min = int(np.ceil(custom_min / max(monthly, 0.01)))
    st.warning(f"Your monthly amount is below the {platform} minimum of {sym_cur}{custom_min:,.0f}. "
               f"Invest every {months_to_min} month(s) as a lump sum instead, or pick a platform with a lower minimum.")
st.caption(plats.note(platform) + " Minimums change often — confirm in your app.")

# ---------------------------------------------------------------- shareholder part
st.subheader("3 · Become a shareholder in airlines / travel companies")
st.caption("Owning shares does NOT normally discount your ticket. What it does is let you earn from the "
           "company's profits and dividends, which can fund the trip. Shareholder perks exist only when a "
           "company offers them (e.g. annual meeting gifts) — check each company's investor page.")

US_AIRLINES = ["DAL", "UAL", "AAL", "LUV", "JBLU", "RYAAY"]
if market == "NGX":
    univ = ngx.universe()
    hits = univ[univ["Name"].str.contains("air|aviation|transport|travel", case=False, na=False)]
    symbols = hits["Symbol"].tolist()[:6]
    st.markdown("NGX-listed companies matching aviation/transport/travel (from the full listed universe):")
else:
    symbols = US_AIRLINES
    st.markdown("Major listed airline stocks:")

rows = []
for symbol in symbols:
    h = d.get_history(symbol, period="1y", interval="1d")
    if h.empty:
        continue
    close = h["Close"]
    info = d.get_info(symbol)
    div = d.get_fundamentals(symbol)
    shares_with_min = int(custom_min // (float(close.iloc[-1]) * 1.0005)) if custom_min else 0
    rows.append({
        "Symbol": symbol,
        "Company": info["name"],
        "Price": float(close.iloc[-1]),
        "1Y return %": float((close.iloc[-1] / close.iloc[0] - 1) * 100),
        "Div yield %": div.get("dividend_yield_pct") or 0.0,
        "Shares at minimum": shares_with_min,
        "1Y value of minimum": shares_with_min * float(close.iloc[-1]),
    })
if rows:
    df = pd.DataFrame(rows)
    show = df.copy()
    show["Price"] = show["Price"].map(lambda v: f"{sym_cur}{v:,.2f}")
    show["1Y return %"] = show["1Y return %"].map(lambda v: f"{v:+.1f}%")
    show["Div yield %"] = show["Div yield %"].map(lambda v: f"{v:.2f}%")
    show["1Y value of minimum"] = show["1Y value of minimum"].map(lambda v: f"{sym_cur}{v:,.2f}")
    st.dataframe(show, hide_index=True)
    st.caption(f"“Shares at minimum” uses {sym_cur}{custom_min:,.0f} on {platform} "
               f"with 0.05% commission. Real prices from the latest session.")
else:
    st.caption("No matching companies returned real data right now.")

ui.disclaimer("Saving math is a scenario at your assumed return; it is not a forecast. "
              "Airline stocks can fall sharply. Not financial advice.")
