"""Shared Streamlit UI helpers and styling (US + NGX)."""

from __future__ import annotations

import streamlit as st

from . import auth
from . import data as d

ACCENT = {
    "BUY": "#00d68f",
    "SELL": "#ff4d6d",
    "HOLD": "#f5c542",
}


def apply_theme() -> None:
    st.markdown("""
    <style>
      .block-container { padding-top: 1.6rem; max-width: 1400px; }
      h1, h2, h3 { letter-spacing: -0.02em; }
      .sg-title {
        font-size: 2.4rem; font-weight: 800; letter-spacing: -0.04em;
        background: linear-gradient(90deg,#f5c542,#00d68f 60%,#5aa9ff);
        -webkit-background-clip: text; color: transparent; margin-bottom: 0;
      }
      .sg-sub { color:#9aa5bd; font-size:0.95rem; margin-top:0.2rem; }
      .sg-banner {
        border:1px solid rgba(255,255,255,0.08); border-radius:12px;
        padding:0.7rem 1rem; background:rgba(255,255,255,0.03);
        display:flex; justify-content:space-between; gap:1rem; flex-wrap:wrap;
        font-size:0.85rem; margin-bottom:1rem;
      }
      .sg-dot { display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; }
      .sg-badge { padding:0.15rem 0.55rem; border-radius:999px; font-weight:700; font-size:0.78rem; }
      .sg-card {
        border:1px solid rgba(255,255,255,0.08); border-radius:14px;
        padding:0.9rem 1rem; background:rgba(255,255,255,0.03); height:100%;
        transition: transform .15s ease, border-color .15s ease;
      }
      .sg-card:hover { transform: translateY(-2px); border-color: rgba(245,197,66,0.35); }
      .sg-card .label { color:#9aa5bd; font-size:0.78rem; text-transform:uppercase; letter-spacing:0.06em; }
      .sg-card .value { font-size:1.3rem; font-weight:700; margin-top:0.2rem; white-space:nowrap; }
      .sg-divider { border-top:1px solid rgba(255,255,255,0.08); margin:1.6rem 0 1.1rem; }
      .sg-tape {
        overflow:hidden; white-space:nowrap; border:1px solid rgba(255,255,255,0.08);
        border-radius:10px; padding:0.45rem 0; margin:0.2rem 0 0.9rem;
        background:rgba(255,255,255,0.02);
      }
      .sg-tape-track { display:inline-block; animation: sg-marquee 40s linear infinite; }
      .sg-tape .tick { margin:0 1.2rem; font-size:0.85rem; color:#9aa5bd; }
      .sg-tape .up { color:#00d68f; }
      .sg-tape .dn { color:#ff4d6d; }
      @keyframes sg-marquee { from { transform:translateX(0); } to { transform:translateX(-50%); } }
      .sg-wire { border-left:3px solid #f5c542; padding-left:0.8rem; }
      [data-testid="stMetric"] { border-radius:12px; }
      .stDataFrame { border-radius:12px; }
      .disclaimer { color:#7b849c; font-size:0.78rem; margin-top:1.5rem; }
      [data-testid="stForm"] {
        border:1px solid rgba(255,255,255,0.08); border-radius:16px;
        background:rgba(255,255,255,0.02); padding:1.2rem 1.4rem;
      }
      [data-testid="stSidebar"] h2 { letter-spacing:-0.03em; }
      @media (max-width: 640px) {
        .block-container { padding-left:0.6rem; padding-right:0.6rem; padding-top:0.8rem; }
        .sg-title { font-size:1.7rem; }
        .sg-sub { font-size:0.85rem; }
        .sg-card { padding:0.65rem 0.75rem; }
        .sg-card .value { font-size:1.05rem; white-space:normal; }
        .sg-banner { font-size:0.72rem; padding:0.5rem 0.6rem; }
        .sg-tape .tick { margin:0 0.6rem; font-size:0.75rem; }
        .sg-divider { margin:1rem 0 0.8rem; }
        [data-testid="stMetricValue"] { font-size:1.3rem; }
      }
    </style>
    """, unsafe_allow_html=True)


def page_header(title: str, subtitle: str = "", icon: str = "") -> None:
    st.markdown(f'<div class="sg-title">{icon} {title}</div>', unsafe_allow_html=True)
    if subtitle:
        st.markdown(f'<div class="sg-sub">{subtitle}</div>', unsafe_allow_html=True)


def market_selector() -> str:
    """Page setup: account gate, sidebar market switch (URL-bound), account footer."""
    auth.require_login()
    labels = [d.MARKETS[key]["label"] for key in d.MARKETS]
    chosen = st.sidebar.selectbox(
        "Market", labels, key="market", bind="query-params",
    )
    auth.sidebar_account()
    return d.market_key_from_value(chosen)


def market_banner() -> None:
    c = d.market_clock()
    st.markdown(
        f'<div class="sg-banner">'
        f'<span><span class="sg-dot" style="background:{c["color"]}"></span>'
        f'<b>{c["exchange"]} · {c["status"]}</b> · {c["time_local"]}</span>'
        f'<span>{c["date_et"]} · data shown is the latest <b>real</b> bar available</span>'
        f'</div>',
        unsafe_allow_html=True,
    )


def divider() -> None:
    st.markdown('<div class="sg-divider"></div>', unsafe_allow_html=True)


def badge(label: str, color: str | None = None) -> str:
    col = color or ACCENT.get(label.upper(), "#9aa5bd")
    return (
        f'<span class="sg-badge" style="color:{col};background:{col}22;'
        f'border:1px solid {col}55">{label}</span>'
    )


def card(label: str, value: str, note: str = "", color: str = "#e8ecf7") -> str:
    note_html = f'<div class="label" style="margin-top:0.35rem;text-transform:none">{note}</div>' if note else ""
    return (
        f'<div class="sg-card"><div class="label">{label}</div>'
        f'<div class="value" style="color:{color}">{value}</div>{note_html}</div>'
    )


def disclaimer(extra: str = "") -> None:
    market = d.get_market()
    if market == "NGX":
        source = (
            "Data: StockAnalysis NGX feed (S&P Global Market Intelligence), no key required. "
            "Prices are NGN, delayed to the last published session; free feed provides 5 years "
            "of real daily OHLCV."
        )
    else:
        source = (
            "Data: Yahoo Finance via yfinance (free tier, may be delayed 15–20 min; "
            "historical bars are end-of-day)."
        )
    st.markdown(
        f'<div class="disclaimer">{source} All figures are computed from the actual '
        'downloaded series. Educational use only — not financial advice.'
        + (f' {extra}' if extra else '') + '</div>',
        unsafe_allow_html=True,
    )


def ticker_input(key: str, default: str | dict | None = None, label: str = "Ticker symbol",
                 market: str | None = None) -> str:
    market = market or d.get_market()
    if default is None:
        default = "DANGCEM" if market == "NGX" else "AAPL"
    initial = default[market] if isinstance(default, dict) else default
    qkey = f"{key}_{market}_q"
    if qkey not in st.session_state:
        st.session_state[qkey] = initial
    query = st.text_input(
        label, key=qkey,
        help=("Search all 142 NGX companies by name (e.g. 'Dangote', 'Zenith', 'bank') or type a symbol."
              if market == "NGX" else "Type a symbol or company name; live matches appear below."),
    ).strip().upper()
    hits = d.search_tickers(query, limit=6) if query else []
    if hits:
        options = [h["symbol"] for h in hits]
        names = {h["symbol"]: h["name"] for h in hits}

        def _on_pick():
            st.session_state[qkey] = st.session_state[f"{key}_{market}_pick"]

        st.selectbox(
            "Matched symbol", options, key=f"{key}_{market}_pick",
            format_func=lambda s: f"{s} — {names.get(s, '')}",
            on_change=_on_pick,
        )
    return (st.session_state[qkey] or initial).strip().upper()


def period_interval_inputs(key: str = "pi", default_period: str = "2y"):
    market = d.get_market()
    periods = d.NGX_PERIODS if market == "NGX" else d.PERIODS
    intervals = d.NGX_INTERVALS if market == "NGX" else d.INTERVALS
    if default_period not in periods:
        default_period = "5y" if market == "NGX" else "2y"
    c1, c2 = st.columns([3, 2])
    with c1:
        period = st.selectbox("Period", periods, index=periods.index(default_period),
                              key=f"{key}_{market}_period")
    with c2:
        interval = st.selectbox("Interval", intervals, index=0, key=f"{key}_{market}_interval")
    if market == "NGX" and interval != "1d":
        st.caption("NGX weekly/monthly bars are aggregated from real daily OHLCV.")
    return period, interval


def download_csv(df, filename: str, label: str = "Download CSV") -> None:
    csv = df.to_csv().encode("utf-8")
    st.download_button(label, data=csv, file_name=filename, mime="text/csv")
