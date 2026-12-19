"""Portfolio tracker — positions stored locally, valued with live quotes (US + NGX)."""

from __future__ import annotations

from pathlib import Path
from datetime import date

import numpy as np
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from core import auth
from core import data as d
from core import ui

st.set_page_config(page_title="Portfolio — Stock God", page_icon="💼", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
cfg = d.market_cfg(market)
ui.page_header(
    "Portfolio",
    f"{cfg['exchange']} positions valued at real quotes. Stored locally in data/portfolio.csv.",
    "💼",
)

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = auth.user_dir() / "portfolio.csv"
LEGACY_CSV = ROOT / "data" / "portfolio.csv"
COLS = ["Ticker", "Market", "Shares", "Avg Cost", "Date"]


def load() -> pd.DataFrame:
    if not CSV_PATH.exists():
        return pd.DataFrame(columns=COLS)
    try:
        df = pd.read_csv(CSV_PATH)
        for c in COLS:
            if c not in df.columns:
                df[c] = "US" if c == "Market" else ""
        df["Ticker"] = df["Ticker"].astype(str).str.strip().str.upper()
        df["Market"] = df["Market"].astype(str).str.upper().replace("", "US")
        df["Shares"] = pd.to_numeric(df["Shares"], errors="coerce").fillna(0.0)
        df["Avg Cost"] = pd.to_numeric(df["Avg Cost"], errors="coerce").fillna(0.0)
        return df[COLS]
    except Exception:
        return pd.DataFrame(columns=COLS)


def save(df: pd.DataFrame) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CSV_PATH, index=False)


if "portfolio" not in st.session_state:
    st.session_state["portfolio"] = load()

all_positions = st.session_state["portfolio"]
pf = all_positions[all_positions["Market"] == market].reset_index(drop=True)

# ---------------------------------------------------------------- add / remove
with st.expander("Add or remove a position"):
    with st.form("add_position", clear_on_submit=True):
        a, b, c, dd = st.columns(4)
        with a:
            sym = st.text_input("Ticker", placeholder="DANGCEM" if market == "NGX" else "AAPL").strip().upper()
        with b:
            shares = st.number_input("Shares", 0.0, 10_000_000.0, 10.0, step=1.0)
        with c:
            cost = st.number_input(f"Average cost ({cfg['symbol']})", 0.0, 10_000_000.0, 100.0, step=1.0)
        with dd:
            bought = st.date_input("Date", value=date.today())
        if st.form_submit_button("Add position", use_container_width=True):
            clean = d.ngx.normalize(sym) if market == "NGX" else sym
            if clean and shares > 0 and cost > 0:
                if d.is_valid_ticker(clean):
                    st.session_state["portfolio"] = pd.concat([
                        all_positions,
                        pd.DataFrame([{"Ticker": clean, "Market": market, "Shares": shares,
                                       "Avg Cost": cost, "Date": str(bought)}]),
                    ], ignore_index=True)
                    save(st.session_state["portfolio"])
                    st.rerun()
                else:
                    st.error(f"No real data found for {clean} on {cfg['exchange']}.")
            else:
                st.error("Enter a valid ticker, shares, and cost.")

    if not pf.empty:
        rem = st.selectbox("Remove position", ["—"] + pf["Ticker"].tolist())
        if rem != "—" and st.button("Remove selected", use_container_width=True):
            keep = ~((all_positions["Market"] == market) & (all_positions["Ticker"] == rem))
            st.session_state["portfolio"] = all_positions[keep].reset_index(drop=True)
            save(st.session_state["portfolio"])
            st.rerun()

if not CSV_PATH.exists() and LEGACY_CSV.exists():
    st.caption("A portfolio from before accounts existed was found on this computer.")
    if st.button("Import my previous portfolio into this account"):
        CSV_PATH.write_bytes(LEGACY_CSV.read_bytes())
        st.rerun()

if pf.empty:
    st.info(f"No {cfg['exchange']} positions yet. Add one above or load a sample portfolio.")
    label = ("Load sample (DANGCEM, GTCO, MTNN, ZENITHBANK)" if market == "NGX"
             else "Load sample (AAPL, MSFT, NVDA, SPY)")
    if st.button(label):
        if market == "NGX":
            sample = pd.DataFrame([
                {"Ticker": "DANGCEM", "Market": "NGX", "Shares": 100, "Avg Cost": 900.0, "Date": "2025-06-12"},
                {"Ticker": "GTCO", "Market": "NGX", "Shares": 2000, "Avg Cost": 75.0, "Date": "2025-08-20"},
                {"Ticker": "MTNN", "Market": "NGX", "Shares": 50, "Avg Cost": 600.0, "Date": "2025-09-05"},
                {"Ticker": "ZENITHBANK", "Market": "NGX", "Shares": 1500, "Avg Cost": 80.0, "Date": "2025-10-14"},
            ])
        else:
            sample = pd.DataFrame([
                {"Ticker": "AAPL", "Market": "US", "Shares": 25, "Avg Cost": 180.0, "Date": "2025-01-15"},
                {"Ticker": "MSFT", "Market": "US", "Shares": 12, "Avg Cost": 340.0, "Date": "2025-02-10"},
                {"Ticker": "NVDA", "Market": "US", "Shares": 40, "Avg Cost": 95.0, "Date": "2025-03-05"},
                {"Ticker": "SPY", "Market": "US", "Shares": 30, "Avg Cost": 520.0, "Date": "2025-04-01"},
            ])
        st.session_state["portfolio"] = pd.concat([all_positions, sample], ignore_index=True)
        save(st.session_state["portfolio"])
        st.rerun()
    st.stop()

# ---------------------------------------------------------------- valuation
quotes = d.get_quotes(tuple(pf["Ticker"].tolist()))
qmap = {row["Ticker"]: row for _, row in quotes.iterrows()} if not quotes.empty else {}

rows = []
for _, p in pf.iterrows():
    sym = p["Ticker"]
    q = qmap.get(sym)
    price = float(q["Price"]) if q is not None and pd.notna(q["Price"]) else float("nan")
    shares, cost = float(p["Shares"]), float(p["Avg Cost"])
    value, basis = shares * price, shares * cost
    pnl = value - basis
    today = (float(q["Change"]) * shares) if q is not None and pd.notna(q["Change"]) else float("nan")
    rows.append({
        "Ticker": sym, "Shares": shares, "Avg Cost": cost, "Date": p["Date"],
        "Last Price": price, "Market Value": value, "Cost Basis": basis,
        "Unrealized P&L": pnl, "P&L %": (pnl / basis * 100) if basis else float("nan"),
        "Today P&L": today,
    })
snap = pd.DataFrame(rows)
cash = st.number_input(f"Cash balance ({cfg['symbol']})", 0.0, 100_000_000.0, 0.0, step=1000.0)
sym_cur = cfg["symbol"]

total_value = snap["Market Value"].sum() + cash
total_basis = snap["Cost Basis"].sum()
total_pnl = snap["Unrealized P&L"].sum()
total_today = snap["Today P&L"].sum()
total_ret = total_pnl / total_basis * 100 if total_basis else 0.0

row = st.columns(4)
row[0].markdown(ui.card("Portfolio value", f"{sym_cur}{total_value:,.2f}", f"cash {sym_cur}{cash:,.0f}"),
                unsafe_allow_html=True)
row[1].markdown(ui.card("Unrealized P&L", f"{sym_cur}{total_pnl:+,.2f}", f"{total_ret:+.2f}% on cost",
                        "#00d68f" if total_pnl >= 0 else "#ff4d6d"), unsafe_allow_html=True)
row[2].markdown(ui.card("Today's P&L", f"{sym_cur}{total_today:+,.2f}", "from latest quote changes",
                        "#00d68f" if total_today >= 0 else "#ff4d6d"), unsafe_allow_html=True)
row[3].markdown(ui.card("Positions", str(len(snap)), f"cost basis {sym_cur}{total_basis:,.2f}"),
                unsafe_allow_html=True)

ui.divider()
st.subheader("Positions")
show = snap.copy()
for col in ("Avg Cost", "Last Price", "Market Value", "Cost Basis", "Unrealized P&L", "Today P&L"):
    show[col] = show[col].map(lambda v: f"{sym_cur}{v:,.2f}" if pd.notna(v) else "—")
show["P&L %"] = show["P&L %"].map(lambda v: f"{v:+.2f}%" if pd.notna(v) else "—")
show["Weight %"] = snap["Market Value"].map(
    lambda v: f"{v / total_value * 100:.1f}%" if total_value else "—")
st.dataframe(show, hide_index=True)

c1, c2 = st.columns(2)
with c1:
    labels = snap["Ticker"].tolist() + (["Cash"] if cash > 0 else [])
    values = snap["Market Value"].tolist() + ([cash] if cash > 0 else [])
    pie = go.Figure(go.Pie(labels=labels, values=values, hole=0.45, textinfo="label+percent"))
    pie.update_layout(title="Allocation", height=340, template="plotly_dark",
                      paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(pie, config={"displayModeBar": False})
with c2:
    bar = go.Figure(go.Bar(
        x=snap["Ticker"], y=snap["Unrealized P&L"],
        marker_color=["#00d68f" if v >= 0 else "#ff4d6d" for v in snap["Unrealized P&L"]],
        text=snap["Unrealized P&L"].map(lambda v: f"{sym_cur}{v:,.0f}"), textposition="outside",
    ))
    bar.update_layout(title=f"Unrealized P&L by position ({sym_cur})", height=340,
                      template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", yaxis_title=sym_cur)
    st.plotly_chart(bar, config={"displayModeBar": False})

ui.divider()
st.subheader("Risk analytics")
prices = {}
for sym in pf["Ticker"]:
    h = d.get_history(sym, period="1y", interval="1d")
    if not h.empty:
        prices[sym] = h["Close"]
if len(prices) < 2:
    st.caption("Add at least two positions to see correlation and diversification.")
else:
    rets = pd.DataFrame(prices).pct_change().dropna()
    corr = rets.corr()
    weights = (snap.set_index("Ticker")["Market Value"]
               / snap["Market Value"].sum()).reindex(corr.columns).fillna(0)
    hhi = float((weights ** 2).sum())
    effective = 1 / hhi if hhi > 0 else 0.0
    vals = corr.values
    avg_corr = float(vals[np.triu_indices_from(vals, 1)].mean())
    div_score = float(np.clip((1 - avg_corr) * 100 * min(1, effective / 5), 0, 100))
    r1, r2, r3, r4 = st.columns(4)
    r1.markdown(ui.card("Concentration (HHI)", f"{hhi:.2f}",
                        "1.0 = everything in one stock"), unsafe_allow_html=True)
    r2.markdown(ui.card("Effective positions", f"{effective:.1f}",
                        f"of {len(prices)} holdings"), unsafe_allow_html=True)
    r3.markdown(ui.card("Avg. correlation", f"{avg_corr:.2f}",
                        "1y daily returns"), unsafe_allow_html=True)
    r4.markdown(ui.card("Diversification score", f"{div_score:.0f}/100",
                        "#00d68f" if div_score >= 60 else "#f5c542" if div_score >= 35 else "#ff4d6d"),
                unsafe_allow_html=True)
    heat = go.Figure(go.Heatmap(
        z=corr.values, x=corr.columns, y=corr.index,
        colorscale=[[0, "#00d68f"], [0.5, "#1b2030"], [1, "#ff4d6d"]],
        zmin=-1, zmax=1, text=corr.values, texttemplate="%{text:.2f}", textfont={"size": 10},
        colorbar={"title": "corr"},
    ))
    heat.update_layout(title="Correlation of daily returns (1 year)", height=380,
                       template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(heat, config={"displayModeBar": False})
    st.caption("Score = (1 − average correlation) × 100 × min(1, effective positions / 5). "
               "Higher is better: independent holdings protect you more than several stocks that move together.")

ui.download_csv(snap, f"{market.lower()}_portfolio_snapshot.csv", "Download current snapshot")
ui.disclaimer("Portfolio data is kept in a local CSV under data/ and separated by market. Cash is session-only.")
