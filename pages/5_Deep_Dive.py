"""Deep Dive — who pays you, how the business makes money, dividends and return math."""

from __future__ import annotations

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from core import ai
from core import data as d
from core import platforms as plats
from core import signals as sg
from core import ui

st.set_page_config(page_title="Deep Dive — Stock God", page_icon="🧠", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
cfg = d.market_cfg(market)
sym_cur = cfg["symbol"]
ui.page_header(
    "Deep Dive",
    f"{cfg['exchange']} · why this stock, who pays you, how the business earns, and what your money could do.",
    "🧠",
)

c1, c2 = st.columns([1, 2])
with c1:
    ticker = ui.ticker_input("deep", default={"US": "AAPL", "NGX": "DANGCEM"})
with c2:
    st.write("")
    st.caption("Every figure below is derived from the real quote, price history and dividend record for this symbol.")

hist = d.get_history(ticker, period="5y", interval="1d")
fund = d.get_fundamentals(ticker)
if hist.empty:
    st.error(f"No real data for **{ticker}** on {cfg['exchange']}.")
    st.stop()

res = sg.compute_signals(hist)
last = hist["Close"].iloc[-1]
price = float(last)
years_data = max((hist.index[-1] - hist.index[0]).days / 365.25, 0.1)
cagr_hist = ((hist["Close"].iloc[-1] / hist["Close"].iloc[0]) ** (1 / years_data) - 1) * 100
rets = hist["Close"].pct_change().dropna()
vol_hist = float(rets.std() * np.sqrt(252) * 100)
dd_hist = float((hist["Close"] / hist["Close"].cummax() - 1).min() * 100)

div_yield = fund.get("dividend_yield_pct")
annual_div = fund.get("annual_dividend")
has_div = bool(div_yield and div_yield > 0) or not fund["dividend_history"].empty

# ---------------------------------------------------------------- who pays you
st.subheader("Who is paying you — and how they make money")
f1, f2, f3, f4 = st.columns(4)
f1.markdown(ui.card("Company", str(fund["name"]), f"{fund['sector']} · {fund['industry']}"),
            unsafe_allow_html=True)
pe_text = f"{float(fund['pe_ratio']):.2f}" if fund["pe_ratio"] else "—"
f2.markdown(ui.card("Market cap", d.fmt_market_cap(fund["market_cap"], market),
                    f"P/E {pe_text}"), unsafe_allow_html=True)
f3.markdown(ui.card("Founded / staff",
                    f"{fund['founded'] or '—'}", f"{fund['employees'] or '—'} employees"),
            unsafe_allow_html=True)
f4.markdown(ui.card("Dividend yield", f"{div_yield:.2f}%" if div_yield else "No dividend",
                    f"{annual_div:.2f} {fund['currency']}/share" if annual_div else "price-only return",
                    "#00d68f" if div_yield else "#9aa5bd"),
            unsafe_allow_html=True)

if fund["description"]:
    st.markdown("**In its own words:** " + fund["description"])
else:
    st.caption("No business description was published by the data source for this symbol.")
st.info(
    f"**Who pays you:** when you buy {ticker}, you own a slice of **{fund['name']}**. "
    "The company's registrar/transfer agent pays dividends out of profits, and your broker "
    "credits the cash to your account. You can also make money if the share price rises and "
    "you sell to another investor. There is no guaranteed payment — profits, and therefore "
    "dividends, can fall."
)

# ---------------------------------------------------------------- why this stock
ui.divider()
st.subheader("Why this stock — the explanation behind the signal")
st.markdown(sg.explain(res))

why = [
    f"- **Price trend:** close {sym_cur}{price:,.2f} versus SMA20 / SMA50 / SMA200. "
    f"The trend factor scores **{res['factor_table'].set_index('Factor').loc['Trend', 'Score']:+.2f}** "
    "on a −1 to +1 scale.",
    f"- **Momentum:** RSI14 and MACD are measured from real closes; momentum scores "
    f"**{res['factor_table'].set_index('Factor').loc['Momentum', 'Score']:+.2f}**.",
    f"- **Long-run record:** over the {years_data:.1f} years shown, the price compounded at "
    f"**{cagr_hist:+.2f}% a year**, with **{vol_hist:.1f}%** annualised volatility and a "
    f"**{dd_hist:.1f}%** worst drawdown.",
]
if div_yield:
    why.append(
        f"- **Income:** the current annual dividend is {sym_cur}{annual_div:,.2f} per share, "
        f"a **{div_yield:.2f}%** yield, paid **{fund['frequency'] or 'periodically'}** "
        f"with a {fund['payout_pct']:.1f}% payout ratio."
        if fund["payout_pct"] else
        f"- **Income:** the current annual dividend is {sym_cur}{annual_div:,.2f} per share, "
        f"a **{div_yield:.2f}%** yield, paid **{fund['frequency'] or 'periodically'}**."
    )
else:
    why.append("- **Income:** no dividend is recorded, so your return depends entirely on price changes.")
if fund["pe_ratio"]:
    why.append(f"- **Valuation:** trailing P/E is **{pe_text}** — compare it with peers before deciding.")
st.markdown("\n".join(why))
st.caption("The God Score is a technical composite; it is not a recommendation. These readings explain what the numbers say, not what will happen next.")

with st.expander("Ask AI to explain this in simple words"):
    st.caption(f"AI provider: {ai.provider()}")
    if st.button("Explain with AI", key="ai_explain"):
        context = (
            f"Stock {ticker} ({fund['name']}), price {sym_cur}{price:,.2f}, "
            f"God Score {res['latest_score']:.1f} ({res['latest_label']}), "
            f"5y price CAGR {cagr_hist:+.1f}%, volatility {vol_hist:.1f}%, "
            f"worst drawdown {dd_hist:.1f}%, dividend yield "
            f"{(div_yield or 0):.2f}%, annual dividend {(annual_div or 0):,.2f}. "
            "Explain in 4 short sentences: what this means, the main risk, and who it suits."
        )
        st.markdown(ai.explain(context))
    st.caption("The free endpoint sends only these numbers to a third-party AI service. "
               "A free Gemini or Groq key in secrets gives faster, higher-quality answers.")

# ---------------------------------------------------------------- dividends
ui.divider()
st.subheader("Dividends — how and when it pays")
if has_div:
    d1, d2, d3, d4 = st.columns(4)
    d1.markdown(ui.card("Annual per share", f"{sym_cur}{annual_div:,.2f}" if annual_div else "—"),
                unsafe_allow_html=True)
    d2.markdown(ui.card("Yield", f"{div_yield:.2f}%" if div_yield else "—"),
                unsafe_allow_html=True)
    d3.markdown(ui.card("Frequency", str(fund["frequency"] or "—"),
                        f"payout ratio {fund['payout_pct']:.1f}%" if fund["payout_pct"] else ""),
                unsafe_allow_html=True)
    d4.markdown(ui.card("Last ex-date", str(fund["last_ex"] or "—"),
                        f"paid {fund['last_pay']}" if fund["last_pay"] else ""),
                unsafe_allow_html=True)

    dh = fund["dividend_history"].copy()
    if not dh.empty:
        st.markdown("**Dividend history (real declared payments)**")
        show_div = dh.copy()
        show_div["Amount"] = show_div["Amount"].map(
            lambda v: f"{sym_cur}{v:,.3f}" if pd.notna(v) else "—")
        st.dataframe(show_div, hide_index=True)
        yearly = dh.copy()
        yearly["Year"] = yearly["Ex-Date"].astype(str).str[:4]
        per_year = yearly.groupby("Year")["Amount"].sum().sort_index()
        bar = go.Figure(go.Bar(x=per_year.index, y=per_year.values, marker_color="#f5c542",
                               text=per_year.values, texttemplate=f"{sym_cur}%{{y:,.2f}}"))
        bar.update_layout(title=f"Dividend per share by year ({fund['currency']})", height=300,
                          template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                          plot_bgcolor="rgba(0,0,0,0)", yaxis_title=fund["currency"])
        st.plotly_chart(bar, config={"displayModeBar": False})

    st.info(
        "**How a payment works:** the **ex-dividend date** is the last day you can own the shares "
        "and still receive the coming payment. The **record date** is when the company lists "
        "eligible shareholders. On the **pay date**, cash is credited — amount per share × the "
        "number of shares you own. Example: 100 shares × "
        f"{sym_cur}{annual_div:,.2f} = {sym_cur}{100 * annual_div:,.2f} before any withholding tax."
        if annual_div else "Dividend data is incomplete for this symbol."
    )
else:
    st.info("No dividend is recorded for this stock. Any return must come from a higher sale price.")

# ---------------------------------------------------------------- calculator
ui.divider()
st.subheader("Investment calculator — your money, the real numbers")
a1, a2, a3 = st.columns(3)
with a1:
    amount = st.number_input(f"Money you want to invest ({sym_cur})", 0.0, 1e9,
                            100_000.0 if market == "NGX" else 10_000.0, step=100.0)
with a2:
    cash = st.number_input(f"Cash available ({sym_cur})", 0.0, 1e9, amount, step=100.0)
with a3:
    years = st.slider("Holding period (years)", 1, 10, 5)
b1, b2, b3 = st.columns(3)
with b1:
    default_growth = float(np.clip(round(cagr_hist, 1), -30.0, 50.0))
    growth = st.slider("Assumed annual price growth (%)", -30.0, 50.0, default_growth, 0.5)
with b2:
    include_div = st.checkbox("Include dividends in projection", value=has_div, disabled=not has_div)
with b3:
    reinvest = st.checkbox("Reinvest dividends (compound)", value=True, disabled=not (has_div and include_div))
p1, p2 = st.columns(2)
with p1:
    platform = st.selectbox("Trading platform", list(plats.PLATFORMS),
                            index=list(plats.PLATFORMS).index(plats.DEFAULT_PLATFORM))
with p2:
    published_min = plats.minimum(platform, market) or 0.0
    minimum = st.number_input(f"Platform minimum ({sym_cur})", 0.0, 1e9,
                              float(published_min), step=100.0,
                              help="Prefilled with the platform's published minimum; override it with your own value.")
st.caption(plats.note(platform) + " Minimums change often — confirm inside your app.")

cost_per_share = price * (1 + 0.0005)  # same commission assumption as the backtester
investable = min(amount, cash)
if minimum > 0 and investable < minimum:
    st.warning(f"{sym_cur}{investable:,.0f} is below the {sym_cur}{minimum:,.0f} minimum for "
               f"{platform}. You can start from {sym_cur}{minimum:,.0f}.")
    investable = 0.0
shares = int(investable // cost_per_share) if cost_per_share > 0 else 0
spent = shares * cost_per_share
leftover = investable - spent

annual_cash_div = shares * annual_div if (include_div and annual_div) else 0.0
rows = []
portfolio_shares = float(shares)
cum_div = 0.0
for y in range(1, years + 1):
    proj_price = price * (1 + growth / 100) ** y
    dividend = portfolio_shares * annual_div if (include_div and annual_div) else 0.0
    cum_div += dividend
    if reinvest and dividend > 0 and proj_price > 0:
        portfolio_shares += dividend / proj_price
    value = portfolio_shares * proj_price + (0 if reinvest else cum_div)
    rows.append({
        "Year": y,
        "Projected Price": proj_price,
        "Shares Held": portfolio_shares,
        "Dividends Received": dividend,
        "Portfolio Value": value,
    })
proj = pd.DataFrame(rows)
final_value = float(proj["Portfolio Value"].iloc[-1])
profit = final_value - spent
roi = (profit / spent * 100) if spent > 0 else 0.0
annualised = ((final_value / spent) ** (1 / years) - 1) * 100 if spent > 0 and final_value > 0 else 0.0

m1, m2, m3, m4 = st.columns(4)
m1.markdown(ui.card("Can be invested", f"{sym_cur}{investable:,.2f}",
                    f"you asked for {sym_cur}{amount:,.0f}", "#f5c542"), unsafe_allow_html=True)
m2.markdown(ui.card("Shares affordable", f"{shares:,}",
                    f"at {sym_cur}{cost_per_share:,.2f} incl. costs"), unsafe_allow_html=True)
m3.markdown(ui.card("Cash left over", f"{sym_cur}{leftover:,.2f}",
                    "after whole shares"), unsafe_allow_html=True)
profit_text = f"{'+' if profit >= 0 else '-'}{sym_cur}{abs(profit):,.2f}"
m4.markdown(ui.card("Projected value", f"{sym_cur}{final_value:,.2f}",
                    f"profit {profit_text}",
                    "#00d68f" if profit >= 0 else "#ff4d6d"), unsafe_allow_html=True)

n1, n2, n3 = st.columns(3)
n1.markdown(ui.card("Total return", f"{roi:+.1f}%", f"{years}-year projected"), unsafe_allow_html=True)
n2.markdown(ui.card("Annualised", f"{annualised:+.1f}%", "compound annual growth"), unsafe_allow_html=True)
n3.markdown(ui.card("Year-1 dividend cash", f"{sym_cur}{annual_cash_div:,.2f}",
                    f"yield on cost {(annual_cash_div / spent * 100) if spent else 0:.2f}%"),
            unsafe_allow_html=True)

show_proj = proj.copy()
for col in ("Projected Price", "Portfolio Value", "Dividends Received"):
    show_proj[col] = show_proj[col].map(lambda v: f"{sym_cur}{v:,.2f}")
show_proj["Shares Held"] = show_proj["Shares Held"].map(lambda v: f"{v:,.4f}")
with st.expander("Year-by-year projection table"):
    st.dataframe(show_proj, hide_index=True)

pfig = go.Figure()
pfig.add_trace(go.Scatter(x=proj["Year"], y=proj["Portfolio Value"], mode="lines+markers",
                          name="Projected portfolio", line={"color": "#f5c542", "width": 2}))
pfig.add_hline(y=spent, line_dash="dot", line_color="#5aa9ff",
               annotation_text=f"Invested {sym_cur}{spent:,.0f}")
pfig.update_layout(title="Projected portfolio value", height=320, template="plotly_dark",
                   paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                   xaxis_title="Year", yaxis_title=sym_cur)
st.plotly_chart(pfig, config={"displayModeBar": False})

st.caption(
    f"Projection uses the real last price ({sym_cur}{price:,.2f}) and a growth assumption of "
    f"{growth:+.1f}%/year. The default assumption is the actual {years_data:.1f}-year price CAGR "
    f"of {cagr_hist:+.1f}% from the downloaded history. Dividends use the real trailing annual "
    f"amount of {sym_cur}{annual_div:,.2f}. This is a scenario, not a forecast or guarantee; "
    "taxes, fees beyond the 0.05% commission, and currency effects are excluded."
)

ui.divider()
st.subheader("Naira ↔ dollar converter")
rate = d.get_fx_usdngn()
if rate:
    f1, f2, f3 = st.columns(3)
    with f1:
        naira = st.number_input("Naira (₦)", 0.0, 1e12, 100_000.0, step=1000.0)
    with f2:
        dollars = st.number_input("Dollars ($)", 0.0, 1e9, 100.0, step=10.0)
    with f3:
        st.write("")
        st.markdown(ui.card("Live rate", f"₦{rate:,.2f} / $1",
                            "Yahoo NGN=X, 10 min cache", "#f5c542"), unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    c1.metric("Your naira in dollars", f"${naira / rate:,.2f}")
    c2.metric("Your dollars in naira", f"₦{dollars * rate:,.2f}")
else:
    st.caption("Live USD/NGN rate is unavailable right now.")

ui.divider()
st.subheader(f"Latest news for {ticker}")
headlines = d.get_news(ticker)
if not headlines:
    st.caption("No headlines returned for this symbol right now.")
else:
    for item in headlines[:8]:
        title = item["title"]
        meta = " · ".join(x for x in (item.get("publisher"), item.get("when")) if x)
        if item.get("link"):
            st.markdown(f"- [{title}]({item['link']})" + (f"  \n  <span style='color:#7b849c;font-size:0.8rem'>{meta}</span>" if meta else ""),
                        unsafe_allow_html=True)
        else:
            st.markdown(f"- {title}" + (f" ({meta})" if meta else ""))

ui.disclaimer("Dividend dates and amounts are the latest published by the data source and may change.")
