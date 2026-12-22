"""Currency & Inflation — real FX rates, official inflation and what they do to your money."""

from __future__ import annotations

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from core import data as d
from core import ui

st.set_page_config(page_title="Currency & Inflation — Stock God", page_icon="💱", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
ui.market_selector()
ui.market_banner()
ui.page_header("Currency & Inflation", "Real exchange rates and official inflation — and what they do to your money.",
               "💱")

# ---------------------------------------------------------------- converter
rates = d.get_fx_rates()
st.subheader("Currency converter")
if rates:
    names = {"USD": "US Dollar ($)", "GBP": "British Pound (£)", "EUR": "Euro (€)"}
    c1, c2, c3, c4 = st.columns([2, 2, 2, 1])
    with c1:
        amount = st.number_input("Amount", 0.0, 1e12, 100_000.0, step=1000.0, key="fx_amount")
    with c2:
        src = st.selectbox("From", list(rates), format_func=lambda k: names.get(k, f"{k} (₦)") if k != "NGN" else k)
    with c3:
        options = ["NGN"] + [k for k in rates if k != "NGN"]
        dst = st.selectbox("To", options, index=1 if len(options) > 1 else 0)
    with c4:
        st.write("")
        if st.button("Refresh", help="Clear the 10-minute cache"):
            d.get_fx_rates.clear()
            st.rerun()
    ngn_value = amount if src == "NGN" else amount * rates[src]
    converted = ngn_value if dst == "NGN" else ngn_value / rates[dst]
    st.metric(f"{amount:,.2f} {src} =", f"{converted:,.2f} {dst}")
    st.markdown(" · ".join(f"**1 {k} = ₦{v:,.2f}**" for k, v in rates.items()))
    st.caption("Rates from Yahoo Finance, cached 10 minutes. Cross-rates go through the naira.")
else:
    st.warning("The live FX feed is unavailable right now.")

# ---------------------------------------------------------------- naira trend
ui.divider()
st.subheader("Naira vs dollar — what is happening right now")
fx_hist = d.get_history("NGN=X", period="1y", interval="1d")
if not fx_hist.empty:
    close = fx_hist["Close"]
    change = (close.iloc[-1] / close.iloc[0] - 1) * 100
    c1, c2, c3 = st.columns(3)
    c1.markdown(ui.card("Now", f"₦{close.iloc[-1]:,.2f} / $1", d.data_as_of(fx_hist)),
                unsafe_allow_html=True)
    c2.markdown(ui.card("1 year ago", f"₦{close.iloc[0]:,.2f} / $1"), unsafe_allow_html=True)
    c3.markdown(ui.card("Naira change (1y)", f"{change:+.1f}%",
                        "more naira per dollar = naira weaker",
                        "#ff4d6d" if change > 0 else "#00d68f"), unsafe_allow_html=True)
    fig = go.Figure(go.Scatter(x=close.index, y=close.values, mode="lines",
                               line={"color": "#f5c542", "width": 2}, fill="tozeroy",
                               fillcolor="rgba(245,197,66,0.08)"))
    fig.update_layout(title="Naira per US dollar (Yahoo NGN=X, real daily closes)",
                      height=320, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", yaxis_title="₦ per $1")
    st.plotly_chart(fig, config={"displayModeBar": False})
else:
    st.caption("FX history unavailable right now.")

# ---------------------------------------------------------------- inflation
ui.divider()
st.subheader("Inflation")
infl_ng = d.get_inflation("NG")
infl_us = d.get_inflation("US")
c1, c2, c3 = st.columns(3)
if not infl_ng.empty:
    last_ng = infl_ng["Inflation"].iloc[-1]
    c1.markdown(ui.card("Nigeria", f"{last_ng:.1f}%",
                        f"official CPI, {infl_ng.index[-1]}", "#ff4d6d"),
                unsafe_allow_html=True)
else:
    last_ng = 20.0
    c1.markdown(ui.card("Nigeria", "unavailable", "World Bank feed"), unsafe_allow_html=True)
if not infl_us.empty:
    c2.markdown(ui.card("United States", f"{infl_us['Inflation'].iloc[-1]:.1f}%",
                        f"official CPI, {infl_us.index[-1]}"), unsafe_allow_html=True)
c3.markdown(ui.card("Which figure is used below",
                    f"{last_ng:.1f}%", "Nigeria's latest official inflation"), unsafe_allow_html=True)

if not infl_ng.empty or not infl_us.empty:
    fig = go.Figure()
    if not infl_ng.empty:
        fig.add_trace(go.Scatter(x=infl_ng.index, y=infl_ng["Inflation"], name="Nigeria",
                                 line={"color": "#ff4d6d", "width": 2}, mode="lines+markers"))
    if not infl_us.empty:
        fig.add_trace(go.Scatter(x=infl_us.index, y=infl_us["Inflation"], name="United States",
                                 line={"color": "#5aa9ff", "width": 2}, mode="lines+markers"))
    fig.update_layout(title="Annual CPI inflation % (World Bank, official data)",
                      height=340, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", yaxis_title="% per year")
    st.plotly_chart(fig, config={"displayModeBar": False})
    st.caption("Inflation is published monthly by the NBS (Nigeria) and BLS (US); the World Bank "
               "series shown is the official annual average. FX moves above are the closest real-time proxy.")

why, impact = st.columns(2)
with why:
    with st.expander("Why does inflation happen?", expanded=True):
        st.markdown(
            "- **More money chasing the same goods** — money supply grows faster than output.\n"
            "- **Currency depreciation** — a weaker naira makes imports (fuel, machinery, medicine) cost more.\n"
            "- **Supply shocks** — fuel subsidy removal, energy costs, insecurity, logistics.\n"
            "- **Demand and wages** — higher spending power without matching production.\n"
            "- **Expectations** — if people expect rising prices, they buy early and push prices higher."
        )
with impact:
    with st.expander("What it does to you and to stocks", expanded=True):
        st.markdown(
            "- **Cash loses value**: savings in naira buy less every year.\n"
            "- **Fixed income suffers**: a 15% bond return with 23% inflation is a real loss.\n"
            "- **Stocks can hedge**: companies can raise prices; dividends give cash income.\n"
            "- **Imports get pricier**: everything priced in dollars costs more naira.\n"
            "- **Debt gets cheaper in real terms** for the borrower."
        )

# ---------------------------------------------------------------- calculators
ui.divider()
st.subheader("What inflation does to your money")
m1, m2, m3 = st.columns(3)
with m1:
    money = st.number_input("Amount", 0.0, 1e12, 100_000.0, step=1000.0, key="infl_amount")
with m2:
    years = st.slider("Years", 1, 30, 5)
with m3:
    infl = st.slider("Inflation % per year", 0.0, 60.0, float(np.clip(last_ng, 0, 60)), 0.5)

future_cost = money * (1 + infl / 100) ** years
buying_power = money / (1 + infl / 100) ** years
r1, r2, r3 = st.columns(3)
r1.markdown(ui.card("Today", f"₦{money:,.0f}", "what you have"), unsafe_allow_html=True)
r2.markdown(ui.card(f"Needed in {years}y for the same goods",
                    f"₦{future_cost:,.0f}", "prices compound"), unsafe_allow_html=True)
r3.markdown(ui.card("Your cash's real worth then",
                    f"₦{buying_power:,.0f}",
                    f"lost ₦{money - buying_power:,.0f} of value", "#ff4d6d"),
            unsafe_allow_html=True)

ui.divider()
st.subheader("Inflation vs your stock returns")
nominal = st.slider("Your nominal annual return %", -30.0, 80.0, 15.0, 0.5)
real = ((1 + nominal / 100) / (1 + infl / 100) - 1) * 100
st.metric("Real return after inflation", f"{real:+.2f}% per year",
          delta=f"{real - nominal:+.2f}% vs nominal",
          delta_color="normal" if real >= 0 else "inverse")
st.caption("Real return = (1 + nominal) / (1 + inflation) − 1. If it is negative, your money is "
           "losing purchasing power even when the balance grows.")

ui.disclaimer("FX from Yahoo Finance; inflation from the World Bank API. Educational only.")
