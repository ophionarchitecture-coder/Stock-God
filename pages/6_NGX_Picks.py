"""NGX Picks — screen the whole Nigerian market and explain each idea.

Ideas are ranked from real prices, God Scores, historical returns and published dividends.
This is an idea generator, not financial advice.
"""

from __future__ import annotations

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from core import data as d
from core import ngx
from core import platforms as plats
from core import signals as sg
from core import ui

st.set_page_config(page_title="NGX Picks — Stock God", page_icon="🎯", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
ui.page_header(
    "NGX Picks",
    "Search every Nigerian listed company by name or symbol, then get ranked dividend and growth ideas with the why, how much, how long and expected return.",
    "🎯",
)

if market != "NGX":
    st.info("Switch the **Market** selector in the sidebar to **Nigeria (NGX)** to screen the Nigerian market.")
    st.stop()

sym_cur = d.market_cfg(market)["symbol"]
univ = ngx.universe()

# ---------------------------------------------------------------- name search
st.subheader("Search all Nigerian companies")
qcol1, qcol2 = st.columns([3, 2])
with qcol1:
    query = st.text_input("Company name or symbol", placeholder="e.g. Dangote Cement, Zenith Bank, Airtel").strip()
with qcol2:
    st.write("")
    st.caption(f"{len(univ):,} NGX-listed companies in the searchable universe.")
if query:
    hits = ngx.search(query, limit=8)
    if hits:
        for h in hits:
            st.markdown(f"- **{h['symbol']}** — {h['name']} ({h['exchange']})")
    else:
        st.caption("No company matched that name. Try a shorter word, e.g. 'bank' or 'cement'.")

ui.divider()

# ---------------------------------------------------------------- controls
c1, c2, c3 = st.columns(3)
with c1:
    amount = st.number_input(f"Money to invest ({sym_cur})", 0.0, 1e9, 100_000.0, step=1000.0)
with c2:
    style = st.selectbox("Investment style", ["Balanced", "Dividend income", "Growth", "Defensive"])
with c3:
    picks_n = st.slider("Number of ideas", 3, 8, 5)
c4, c5 = st.columns([2, 1])
with c4:
    type_filter = st.selectbox("Stock type", ["All types", "Dividend payers", "Growth / no dividend"])
with c5:
    universe_n = st.selectbox("Scan universe", [12, 25, 50], index=1)
st.caption("Tip: growth names often sit outside the biggest 12 — try a larger scan to see them.")
plat_col, min_col = st.columns(2)
with plat_col:
    platform = st.selectbox("Trading platform", list(plats.PLATFORMS),
                            index=list(plats.PLATFORMS).index(plats.DEFAULT_PLATFORM),
                            key="picks_platform")
with min_col:
    published_min = plats.minimum(platform, market) or 0.0
    minimum = st.number_input(f"Platform minimum ({sym_cur})", 0.0, 1e9,
                              float(published_min), step=100.0, key="picks_min")
if minimum > 0 and amount < minimum:
    st.warning(f"{sym_cur}{amount:,.0f} is below the {sym_cur}{minimum:,.0f} minimum for {platform}. "
               f"Raise the amount to at least {sym_cur}{minimum:,.0f} to invest there.")
st.caption(plats.note(platform) + " Minimums change often — confirm inside your app.")

WEIGHTS = {
    "Balanced": {"score": 0.45, "growth": 0.25, "income": 0.20, "safety": 0.10},
    "Dividend income": {"score": 0.25, "growth": 0.10, "income": 0.55, "safety": 0.10},
    "Growth": {"score": 0.35, "growth": 0.50, "income": 0.05, "safety": 0.10},
    "Defensive": {"score": 0.30, "growth": 0.10, "income": 0.30, "safety": 0.30},
}

# ---------------------------------------------------------------- screen
candidates = univ.sort_values("MarketCap", ascending=False).head(universe_n)
scanned = []
with st.spinner(f"Screening {len(candidates)} real NGX stocks…"):
    for sym in candidates["Symbol"].tolist():
        h = d.get_history(sym, period="2y", interval="1d")
        if len(h) < 60:
            continue  # newly listed names have too little real data to judge
        r = sg.compute_signals(h)
        close = h["Close"]
        yrs = max((h.index[-1] - h.index[0]).days / 365.25, 0.1)
        cagr = (close.iloc[-1] / close.iloc[0]) ** (1 / yrs) - 1
        rets = close.pct_change().dropna()
        vol = float(rets.std() * np.sqrt(252))
        dd = float((close / close.cummax() - 1).min())
        scanned.append({
            "Symbol": sym,
            "Score": r["latest_score"],
            "Signal": r["latest_label"],
            "CAGR": cagr * 100,
            "Vol": vol * 100,
            "Drawdown": dd * 100,
            "Price": float(close.iloc[-1]),
            "Bars": len(h),
            "Factors": r["factor_table"].copy(),
        })

if not scanned:
    st.warning("No stocks returned enough real history. Try a larger universe.")
    st.stop()

scan_df = pd.DataFrame([{k: v for k, v in s.items() if k != "Factors"} for s in scanned])
scan_df["PreRank"] = (
    scan_df["Score"]
    + np.clip(scan_df["CAGR"], -20, 60)
    - np.clip(scan_df["Vol"], 0, 100) / 2
)
if type_filter == "Growth / no dividend":
    base = scan_df.sort_values("CAGR", ascending=False)
else:
    base = scan_df.sort_values("PreRank", ascending=False)
short_syms = base.head(min(picks_n * 3, len(base)))["Symbol"].tolist()
if type_filter == "All types":
    # Guarantee growth representation alongside the income/trend leaders.
    short_syms += scan_df.sort_values("CAGR", ascending=False).head(picks_n)["Symbol"].tolist()
shortlist = scan_df[scan_df["Symbol"].isin(list(dict.fromkeys(short_syms)))]

# Dividend + company profile are only fetched for the shortlist (all values are real).
enriched = []
with st.spinner("Checking published dividends and company profiles…"):
    for row in shortlist.itertuples():
        sym = row.Symbol
        div = ngx.dividends(sym)
        inf = ngx.info(sym)
        yld = div["yield_pct"] or 0.0
        w = WEIGHTS[style]
        norm_growth = float(np.clip((row.CAGR + 20) / 80 * 100, 0, 100))
        norm_income = float(np.clip(yld / 10 * 100, 0, 100))
        norm_safety = float(np.clip(100 - row.Vol * 4, 0, 100))
        rank = (w["score"] * row.Score + w["growth"] * norm_growth
                + w["income"] * norm_income + w["safety"] * norm_safety)
        enriched.append({
            "Symbol": sym,
            "Company": inf["name"],
            "Type": inf["industry"] if inf["industry"] not in ("—", "") else "NGX equity",
            "Income type": "Dividend payer" if yld > 0 else "Growth / no dividend",
            "God Score": row.Score,
            "Signal": row.Signal,
            "Yield %": yld,
            "Annual/share": div["annual"],
            "CAGR %": row.CAGR,
            "Vol %": row.Vol,
            "Drawdown %": row.Drawdown,
            "Price": row.Price,
            "Rank": rank,
            "Dividend": div,
            "Info": inf,
            "Factors": next(s["Factors"] for s in scanned if s["Symbol"] == sym),
        })

all_enriched = pd.DataFrame(enriched).sort_values("Rank", ascending=False)
if type_filter == "Dividend payers":
    all_enriched = all_enriched[all_enriched["Yield %"] > 0]
elif type_filter == "Growth / no dividend":
    all_enriched = all_enriched[all_enriched["Yield %"] <= 0]
picks = all_enriched.head(picks_n).reset_index(drop=True)
if picks.empty:
    st.warning("No ideas matched this filter in the scanned universe. Try a larger scan or another stock type.")
    st.stop()

# ---------------------------------------------------------------- allocation
total_weight = picks["Rank"].sum() if picks["Rank"].sum() > 0 else 1
picks["Allocation"] = picks["Rank"] / total_weight * amount
picks["Shares"] = np.floor(picks["Allocation"] / (picks["Price"] * 1.0005)).astype(int)
picks["Invested"] = picks["Shares"] * picks["Price"] * 1.0005
picks["Base return %"] = picks["CAGR %"] + picks["Yield %"]
picks["Low return %"] = np.clip(picks["CAGR %"] - picks["Vol %"], -40, None)
picks["High return %"] = picks["CAGR %"] + picks["Vol %"] * 0.5 + picks["Yield %"]

# ---------------------------------------------------------------- summary
m1, m2, m3, m4 = st.columns(4)
m1.markdown(ui.card("Screened", f"{len(scanned)}", f"from {len(candidates)} by market cap"),
            unsafe_allow_html=True)
m2.markdown(ui.card("Ideas", str(len(picks)), style), unsafe_allow_html=True)
m3.markdown(ui.card("Capital to deploy", f"{sym_cur}{picks['Invested'].sum():,.0f}",
                    f"of {sym_cur}{amount:,.0f} requested"), unsafe_allow_html=True)
m4.markdown(ui.card("Avg dividend yield", f"{picks['Yield %'].mean():.2f}%",
                    "from published dividends"), unsafe_allow_html=True)

st.subheader("Ranked ideas")
show = picks[["Symbol", "Company", "Type", "Income type", "God Score", "Yield %",
              "CAGR %", "Vol %", "Price", "Shares", "Invested"]].copy()
for col in ("Price", "Invested"):
    show[col] = show[col].map(lambda v: f"{sym_cur}{v:,.2f}")
for col in ("Yield %", "CAGR %", "Vol %"):
    show[col] = show[col].map(lambda v: f"{v:.2f}%")
show["God Score"] = show["God Score"].map(lambda v: f"{v:.1f}")
show["Shares"] = show["Shares"].map(lambda v: f"{v:,}")
st.dataframe(show, hide_index=True)

fig = go.Figure(go.Bar(
    x=picks["Symbol"], y=picks["Base return %"],
    marker_color=["#00d68f" if v >= 0 else "#ff4d6d" for v in picks["Base return %"]],
    text=picks["Base return %"].map(lambda v: f"{v:+.0f}%"), textposition="outside",
))
fig.update_layout(title="Expected annual return — base scenario (history + dividends) %",
                  height=320, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                  plot_bgcolor="rgba(0,0,0,0)", yaxis_title="%")
st.plotly_chart(fig, config={"displayModeBar": False})

# ---------------------------------------------------------------- detail cards
ui.divider()
st.subheader("Why, how much, how long, expected return and dividend details")
for i, row in picks.iterrows():
    div = row["Dividend"]
    factors = row["Factors"].sort_values("Contribution", ascending=False)
    top_reasons = ", ".join(f"{f.Factor} ({f.Contribution:+.2f})" for f in factors.head(2).itertuples())
    weak = factors.iloc[-1]
    why = (
        f"God Score **{row['God Score']:.1f}/100** ({row['Signal']}). "
        f"Strongest real drivers: {top_reasons}. Weakest: {weak['Factor']} "
        f"({weak['Contribution']:+.2f}). Historical price CAGR **{row['CAGR %']:+.1f}%**, "
        f"annualised volatility **{row['Vol %']:.1f}%**, worst drawdown **{row['Drawdown %']:.1f}%**."
    )
    if row["Yield %"] > 0:
        how_paid = (
            f"**Dividend:** {sym_cur}{row['Annual/share']:,.2f} per share a year "
            f"(**{row['Yield %']:.2f}%** yield), paid **{div['frequency'] or 'periodically'}**. "
            f"Last ex-date **{div['last_ex'] or '—'}**, pay date **{div['last_pay'] or '—'}**. "
            f"With **{row['Shares']:,} shares** you would receive about "
            f"**{sym_cur}{row['Shares'] * (row['Annual/share'] or 0):,.2f} per year** "
            "before withholding tax. You must own the shares before the ex-date; "
            "your broker credits the cash on the pay date."
        )
    else:
        how_paid = ("**No dividend recorded.** Your return would come only from a higher sale price; "
                    "there is no cash payment to collect.")

    with st.expander(f"#{i + 1} {row['Symbol']} — {row['Company']} ({row['Type']}, {row['Income type']})"):
        st.markdown(f"**Why:** {why}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(
                f"**How much:** about **{sym_cur}{row['Invested']:,.2f}** → "
                f"**{row['Shares']:,} whole shares** at {sym_cur}{row['Price']:,.2f} "
                f"(0.05% commission included). That is "
                f"**{row['Allocation'] / amount * 100:.1f}%** of your {sym_cur}{amount:,.0f}."
            )
            if row["Yield %"] >= 3 and row["Signal"] in ("BUY", "HOLD"):
                holding = "12+ months — collect dividends while the trend holds"
            elif row["Signal"] == "BUY":
                holding = "6–12 months — momentum / trend following"
            elif row["Yield %"] > 0:
                holding = "12+ months — income focused"
            else:
                holding = "Watch 3–6 months — no dividend and no clear buy signal"
            st.markdown(f"**How long:** {holding}.")
        with c2:
            st.markdown(
                f"**Expected return (annualised scenario):** low **{row['Low return %']:+.1f}%**, "
                f"base **{row['Base return %']:+.1f}%**, high **{row['High return %']:+.1f}%**. "
                "Base = real historical CAGR + published dividend yield; low subtracts realised "
                "volatility; high adds half of it. These are scenarios, not forecasts."
            )
        st.markdown(how_paid)
        st.caption(f"Computed from {len(univ):,} listed NGX companies; "
                   f"data through {d.data_as_of(d.get_history(row['Symbol'], '2y', '1d'))}.")

with st.expander("How the ranking works (real inputs only)"):
    st.markdown(
        "1. Every candidate's **God Score** comes from causal indicators on real daily OHLCV. "
        "2. **Growth** is the actual 2-year price CAGR; **income** is the published dividend yield; "
        "**safety** is 100 minus annualised volatility. "
        f"3. Weights for **{style}**: " +
        ", ".join(f"{k} {v:.0%}" for k, v in WEIGHTS[style].items()) + ". "
        "4. Shares use the last real price plus 0.05% commission. No prices or returns are invented."
    )
    st.caption("Ideas from historical data can fail. This is educational, not financial advice.")

ui.disclaimer("NGX company list, prices and dividends come from the public StockAnalysis feed (S&P Global Market Intelligence).")
