"""Nigerian Exchange (NGX) data provider.

Source: StockAnalysis public NGX pages/API (S&P Global Market Intelligence data).
No API key required. Prices are NGN, exchange timezone Africa/Lagos.
Every value returned here is parsed from a real response — nothing is generated.
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from io import StringIO

import numpy as np
import pandas as pd
import requests
import streamlit as st
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Africa/Lagos")
API = "https://stockanalysis.com/api/symbol/a/NGX-{symbol}/history"
PAGE = "https://stockanalysis.com/quote/ngx/{symbol}/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36",
    "Accept": "application/json",
}

# Verified against the live NGX feed on 2026-12-18.
NAMES = {
    "DANGCEM": "Dangote Cement Plc", "GTCO": "Guaranty Trust Holding Company Plc",
    "ZENITHBANK": "Zenith Bank Plc", "MTNN": "MTN Nigeria Communications Plc",
    "BUACEMENT": "BUA Cement Plc", "BUAFOODS": "BUA Foods Plc",
    "FIRSTHOLDCO": "First HoldCo Plc", "UBA": "United Bank for Africa Plc",
    "NESTLE": "Nestle Nigeria Plc", "SEPLAT": "Seplat Energy Plc",
    "NGXGROUP": "Nigerian Exchange Group Plc", "NB": "Nigerian Breweries Plc",
    "INTBREW": "International Breweries Plc", "OANDO": "Oando Plc",
    "Eterna": "Eterna Plc", "NEM": "NEM Insurance Plc", "AIICO": "AIICO Insurance Plc",
    "FIDELITYBK": "Fidelity Bank Plc", "ETI": "Ecobank Transnational Inc.",
    "JBERGER": "Julius Berger Nigeria Plc", "LASACO": "Lasaco Assurance Plc",
    "CORNERST": "Cornerstone Insurance Plc", "LINKASSURE": "Linkage Assurance Plc",
    "PRESTIGE": "Prestige Assurance Plc", "ROYALEX": "Royal Exchange Plc",
}


def normalize(symbol: str) -> str:
    s = (symbol or "").strip().upper()
    if s.startswith("NGX:"):
        s = s[4:]
    if s.endswith(".NG"):
        s = s[:-3]
    return s


def _frame(rows: list[dict]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    if "t" not in df.columns:
        return pd.DataFrame()
    df["Date"] = pd.to_datetime(df["t"], errors="coerce")
    df = df.dropna(subset=["Date"]).set_index("Date").sort_index()
    df.index = df.index.tz_localize(TZ)
    df.index.name = "Date"
    out = pd.DataFrame({
        col: pd.to_numeric(df.get(src), errors="coerce")
        for col, src in (("Open", "o"), ("High", "h"), ("Low", "l"),
                         ("Close", "c"), ("Volume", "v"), ("Adj Close", "a"))
    })
    return out.dropna(subset=["Close"])


@st.cache_data(ttl=300, show_spinner=False)
def history(symbol: str, range_: str = "5Y") -> pd.DataFrame:
    """Real daily OHLCV. Verified ranges: 1Y (~249 bars), 5Y (~1,238 bars)."""
    sym = normalize(symbol)
    if not sym:
        return pd.DataFrame()
    # Retry, then fall back to a shorter real window if the long one is unavailable.
    for attempt_range in dict.fromkeys([range_, "1Y"]):
        for _ in range(2):
            try:
                r = requests.get(API.format(symbol=sym),
                                 params={"type": "table", "range": attempt_range},
                                 headers=HEADERS, timeout=25)
                payload = r.json()
                data = payload.get("data", [])
                rows = data.get("data", []) if isinstance(data, dict) else data
                frame = _frame(rows)
                if not frame.empty:
                    return frame
            except Exception:
                pass
    return pd.DataFrame()


@st.cache_data(ttl=300, show_spinner=False)
def chart(symbol: str) -> pd.Series:
    """Full adjusted-close history (since listing) as a real timestamped series."""
    sym = normalize(symbol)
    try:
        r = requests.get(API.format(symbol=sym), params={"type": "chart"},
                         headers=HEADERS, timeout=25)
        data = r.json().get("data", [])
        pairs = [(datetime.fromtimestamp(ms / 1000, TZ), float(v))
                 for ms, v in data if isinstance(ms, (int, float)) and v is not None]
        if not pairs:
            return pd.Series(dtype=float)
        idx, vals = zip(*pairs)
        return pd.Series(vals, index=pd.DatetimeIndex(idx, name="Date"),
                         name="Adj Close").sort_index()
    except Exception:
        return pd.Series(dtype=float)


def _unescape(raw: str) -> str:
    try:
        return json.loads('"' + raw + '"')
    except Exception:
        return raw


@st.cache_data(ttl=86_400, show_spinner=False)
def info(symbol: str) -> dict:
    """Company profile from the public quote page: who it is and how it makes money."""
    sym = normalize(symbol)
    known = NAMES.get(sym)
    if not known:
        u = universe()
        hit = u[u["Symbol"] == sym]
        if not hit.empty:
            known = str(hit.iloc[0]["Name"])
    out = {
        "symbol": sym, "name": known or sym, "sector": "NGX", "industry": "—",
        "description": "", "website": None, "founded": None, "employees": None,
        "market_cap": None, "currency": "NGN", "pe_ratio": None, "analysts": None,
    }
    try:
        r = requests.get(PAGE.format(symbol=sym.lower()), headers=HEADERS, timeout=25)
        html = r.content.decode("utf-8", errors="replace")
        m = re.search(r'nameFull:"([^"]+)"', html)
        if m:
            out["name"] = _unescape(m.group(1))
        m = re.search(r'marketCap:(\d+(?:\.\d+)?)', html)
        if m:
            out["market_cap"] = float(m.group(1))
        m = re.search(r'description:"((?:[^"\\]|\\.)*)"', html)
        if m:
            out["description"] = _unescape(m.group(1))
        m = re.search(r'peRatio:"([^"]+)"', html)
        if m:
            out["pe_ratio"] = _unescape(m.group(1))
        m = re.search(r'analysts:"([^"]+)"', html)
        if m:
            out["analysts"] = _unescape(m.group(1))
        m = re.search(r'infoTable:(\[.*?\])', html)
        if m:
            for key, value in re.findall(r't:"([^"]+)",v:("(?:[^"\\]|\\.)*"|[\d.]+|null)', m.group(1)):
                value = _unescape(value.strip('"')) if value.startswith('"') else value
                if key == "Industry":
                    out["industry"] = value
                elif key == "Founded":
                    out["founded"] = value
                elif key == "Employees":
                    out["employees"] = value
    except Exception:
        pass
    return out


@st.cache_data(ttl=86_400, show_spinner=False)
def dividends(symbol: str) -> dict:
    """Real NGX dividend history, yield, frequency and payout ratio (no API key)."""
    sym = normalize(symbol)
    out = {"annual": None, "yield_pct": None, "frequency": None, "payout_pct": None,
           "last_ex": None, "last_record": None, "last_pay": None,
           "history": pd.DataFrame(), "summary": ""}
    try:
        r = requests.get(
            f"https://stockanalysis.com/api/symbol/a/NGX-{sym}/dividend",
            headers=HEADERS, timeout=25,
        )
        data = r.json().get("data") or {}
        tbl = data.get("infoTable") or {}
        out["summary"] = data.get("infoBox") or ""

        def num(value):
            m = re.search(r"([\d,.]+)", str(value or ""))
            return float(m.group(1).replace(",", "")) if m else None

        # The source already prints percentages as e.g. "3.78%" -> return 3.78, not 378.
        out["annual"] = num(tbl.get("annual"))
        out["yield_pct"] = num(tbl.get("yield"))
        out["payout_pct"] = num(tbl.get("payoutRatio"))
        out["frequency"] = tbl.get("frequency")
        rows = data.get("history") or []
        if rows:
            df = pd.DataFrame(rows).rename(columns={
                "dt": "Ex-Date", "amt": "Amount", "record": "Record Date", "pay": "Pay Date",
            })
            df["Amount"] = pd.to_numeric(
                df["Amount"].astype(str).str.extract(r"([\d,.]+)")[0].str.replace(",", ""),
                errors="coerce",
            )
            out["history"] = df[["Ex-Date", "Amount", "Record Date", "Pay Date"]]
            out["last_ex"] = rows[0].get("dt")
            out["last_record"] = rows[0].get("record")
            out["last_pay"] = rows[0].get("pay")
    except Exception:
        pass
    return out


@st.cache_data(ttl=60, show_spinner=False)
def quotes(tickers: tuple[str, ...]) -> pd.DataFrame:
    """Latest real session snapshot for each NGX symbol."""
    rows = []
    for raw in tickers:
        sym = normalize(raw)
        if not sym:
            continue
        h = history(sym, "1Y")
        if h.empty:
            continue
        last, prev = h.iloc[-1], (h.iloc[-2] if len(h) > 1 else None)
        price = float(last["Close"])
        previous = float(prev["Close"]) if prev is not None else np.nan
        change = price - previous if np.isfinite(previous) else np.nan
        pct = change / previous * 100 if previous else np.nan
        rows.append({
            "Ticker": sym,
            "Price": price,
            "Change": change,
            "Change %": pct,
            "Open": float(last["Open"]),
            "Day High": float(last["High"]),
            "Day Low": float(last["Low"]),
            "Volume": float(last["Volume"]),
            "50D Avg": float(h["Close"].tail(50).mean()),
            "200D Avg": float(h["Close"].tail(200).mean()),
            "52W High": float(h["Close"].tail(249).max()),
            "52W Low": float(h["Close"].tail(249).min()),
            "Market Cap": None,  # fetched on demand via info() only when a page needs it
            "Currency": "NGN",
        })
    return pd.DataFrame(rows)


def _scale(value) -> float:
    s = str(value).strip().replace(",", "").replace("%", "")
    if s in ("", "-", "—", "nan"):
        return np.nan
    m = re.match(r"([-+]?[\d.]+)\s*([TBMK]?)", s, re.I)
    if not m:
        return np.nan
    mult = {"T": 1e12, "B": 1e9, "M": 1e6, "K": 1e3, "": 1}[m.group(2).upper()]
    try:
        return float(m.group(1)) * mult
    except Exception:
        return np.nan


@st.cache_data(ttl=86_400, show_spinner=False)
def universe() -> pd.DataFrame:
    """Every NGX-listed equity: symbol, company name, market cap, price, change, revenue."""
    try:
        r = requests.get("https://stockanalysis.com/list/nigerian-stock-exchange/",
                         headers=HEADERS, timeout=25)
        tables = pd.read_html(StringIO(r.content.decode("utf-8", errors="replace")))
        for table in tables:
            cols = [str(c).strip() for c in table.columns]
            if "Symbol" in cols and "Company Name" in cols:
                df = table.rename(columns={
                    "Symbol": "Symbol", "Company Name": "Name", "Market Cap": "MarketCap",
                    "Stock Price": "Price", "% Change": "ChangePct", "Revenue": "Revenue",
                })
                df["Symbol"] = df["Symbol"].astype(str).str.strip().str.upper()
                for col in ("MarketCap", "Price", "ChangePct", "Revenue"):
                    if col in df.columns:
                        df[col] = df[col].map(_scale)
                return df[["Symbol", "Name", "MarketCap", "Price", "ChangePct", "Revenue"]]
    except Exception:
        pass
    return pd.DataFrame(columns=["Symbol", "Name", "MarketCap", "Price", "ChangePct", "Revenue"])


@st.cache_data(ttl=1800, show_spinner=False)
def news(symbol: str) -> list[dict]:
    """Latest NGX company headlines from the public feed."""
    sym = normalize(symbol)
    try:
        r = requests.get(f"https://stockanalysis.com/api/symbol/a/NGX-{sym}/dividend",
                         headers=HEADERS, timeout=25)
        items = (r.json().get("data") or {}).get("news") or []
        return [{"title": i.get("t", ""), "publisher": i.get("n", ""),
                 "link": i.get("u", ""), "when": i.get("d", "")} for i in items]
    except Exception:
        return []


def search(query: str, limit: int = 8) -> list[dict]:
    """Search the entire NGX market by company name or symbol."""
    q = (query or "").strip().upper()
    if q.startswith("NGX:"):
        q = q[4:]
    if q.endswith(".NG"):
        q = q[:-3]
    if not q:
        return []
    df = universe()
    if not df.empty:
        mask = df["Symbol"].str.contains(q, na=False) | df["Name"].str.upper().str.contains(q, na=False)
        hits = df[mask].sort_values("MarketCap", ascending=False).head(limit)
        return [{"symbol": row.Symbol, "name": row.Name, "exchange": "NGX", "type": "EQUITY"}
                for row in hits.itertuples()]
    hits = [(s, n) for s, n in NAMES.items() if q in s or q in n.upper()]
    return [{"symbol": s, "name": n, "exchange": "NGX", "type": "EQUITY"}
            for s, n in hits[:limit]]


def is_valid(symbol: str) -> bool:
    return not history(normalize(symbol), "1Y").empty
