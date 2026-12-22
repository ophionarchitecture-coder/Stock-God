"""Market data access for the US (yfinance) and Nigeria / NGX (public S&P feed).

Every price comes from a real response. No values are invented.
All returned timestamps are timezone-aware in the selected exchange's timezone.
"""

from __future__ import annotations

import warnings
from datetime import datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests
import yfinance as yf
import streamlit as st

from . import ngx

MARKET_TZ = ZoneInfo("America/New_York")
TRADING_DAYS = 252

# yfinance 1.9 warns that fast_info is deprecated in favour of .info, but .info is
# substantially slower and more rate-limit-prone on the free tier. Keep fast_info.
warnings.filterwarnings("ignore", message=".*fast_info.*deprecated.*", category=DeprecationWarning)

MARKETS = {
    "US": {
        "label": "🇺🇸 US / Global (Yahoo Finance)",
        "exchange": "NYSE / NASDAQ",
        "tz": MARKET_TZ,
        "open": time(9, 30), "close": time(16, 0),
        "pre": time(4, 0), "post": time(20, 0),
        "symbol": "$",
        "currency": "USD",
        "default_watch": ["AAPL", "MSFT", "NVDA", "TSLA", "SPY", "QQQ"],
        "pulse": ("SPY", "QQQ", "DIA", "IWM", "^VIX", "^TNX", "GLD", "TLT"),
    },
    "NGX": {
        "label": "🇳🇬 Nigeria (NGX / Lagos)",
        "exchange": "Nigerian Exchange",
        "tz": ngx.TZ,
        "open": time(10, 0), "close": time(14, 20),
        "pre": time(9, 30), "post": time(15, 0),
        "symbol": "₦",
        "currency": "NGN",
        "default_watch": ["DANGCEM", "GTCO", "ZENITHBANK", "MTNN", "BUACEMENT", "FIRSTHOLDCO"],
        "pulse": ("DANGCEM", "GTCO", "ZENITHBANK", "MTNN", "BUACEMENT", "SEPLAT"),
    },
}

PERIODS = ["1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"]
INTERVALS = ["1d", "1wk", "1mo", "1h", "30m", "15m"]
NGX_PERIODS = ["1mo", "3mo", "6mo", "1y", "2y", "5y", "max"]
NGX_INTERVALS = ["1d", "1wk", "1mo"]

_PERIOD_DAYS = {
    "1d": 1, "5d": 5, "1mo": 30, "3mo": 90, "6mo": 180,
    "1y": 365, "2y": 730, "5y": 1825, "10y": 3650, "max": 10000,
}
_INTRADAY_CAP = {"1h": 730, "30m": 60, "15m": 60, "5m": 60, "1m": 30}

_FALLBACK_TICKERS = {
    "AAPL": "Apple Inc.", "MSFT": "Microsoft Corporation", "NVDA": "NVIDIA Corporation",
    "AMZN": "Amazon.com, Inc.", "GOOGL": "Alphabet Inc.", "META": "Meta Platforms, Inc.",
    "TSLA": "Tesla, Inc.", "BRK-B": "Berkshire Hathaway Inc.", "JPM": "JPMorgan Chase & Co.",
    "V": "Visa Inc.", "SPY": "SPDR S&P 500 ETF Trust", "QQQ": "Invesco QQQ Trust",
    "DIA": "SPDR Dow Jones Industrial Average ETF", "IWM": "iShares Russell 2000 ETF",
    "GLD": "SPDR Gold Shares", "TLT": "iShares 20+ Year Treasury Bond ETF",
    "AMD": "Advanced Micro Devices, Inc.", "NFLX": "Netflix, Inc.", "COIN": "Coinbase Global, Inc.",
    "PLTR": "Palantir Technologies Inc.", "SOFI": "SoFi Technologies, Inc.",
}


# ---------------------------------------------------------------- market context
def market_key_from_value(value) -> str:
    """Accept either a market key ('NGX') or its displayed label from a bound widget."""
    if value in MARKETS:
        return value
    for key, cfg in MARKETS.items():
        if value == cfg["label"]:
            return key
    return "US"


def get_market() -> str:
    return market_key_from_value(st.session_state.get("market", "US"))


def market_cfg(market: str | None = None) -> dict:
    return MARKETS[market or get_market()]


def market_label(market: str | None = None) -> str:
    return market_cfg(market)["label"]


def normalize_period(period: str, interval: str, market: str | None = None) -> str:
    """Cap the period so intraday requests don't fail on Yahoo limits."""
    if interval in _INTRADAY_CAP and (market or get_market()) == "US":
        wanted = _PERIOD_DAYS.get(period, 365)
        cap = _INTRADAY_CAP[interval]
        if wanted > cap:
            return "60d" if cap <= 60 else "730d"
    return period


# ---------------------------------------------------------------- history
def _history_us(ticker: str, period: str, interval: str) -> pd.DataFrame:
    symbol = (ticker or "").strip().upper()
    if not symbol:
        return pd.DataFrame()
    period = normalize_period(period, interval, "US")
    # Yahoo's free endpoint intermittently returns empty for a requested window.
    # Fall back to shorter windows so a page never fails on a transient throttle.
    candidates = [period] + [p for p in ("2y", "1y", "6mo") if p != period]
    for candidate in candidates:
        try:
            df = yf.Ticker(symbol).history(
                period=candidate, interval=interval, auto_adjust=True, actions=True, repair=True
            )
        except Exception:
            continue
        if df is None or df.empty:
            continue
        df = df.copy()
        df.index = pd.to_datetime(df.index)
        df.index = (
            df.index.tz_localize(MARKET_TZ)
            if df.index.tz is None
            else df.index.tz_convert(MARKET_TZ)
        )
        df.index.name = "Date"
        return df
    return pd.DataFrame()


def _resample_ngx(df: pd.DataFrame, interval: str) -> pd.DataFrame:
    if interval == "1d" or df.empty:
        return df
    rule = "W-FRI" if interval == "1wk" else "ME"
    out = df.resample(rule).agg({
        "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum",
    }).dropna(subset=["Close"])
    out.index.name = "Date"
    return out


def _history_ngx(ticker: str, period: str, interval: str) -> pd.DataFrame:
    if interval not in NGX_INTERVALS:
        return pd.DataFrame()
    days = _PERIOD_DAYS.get(period, 365)
    ng_range = "1Y" if days <= 365 else "5Y"
    df = ngx.history(ngx.normalize(ticker), range_=ng_range)
    if df.empty:
        return df
    # The public NGX feed publishes 5 years of real OHLCV; cap longer requests.
    if days < 3650:
        cutoff = df.index[-1] - pd.Timedelta(days=days)
        df = df[df.index >= cutoff]
    return _resample_ngx(df, interval)


def get_history(ticker: str, period: str = "1y", interval: str = "1d",
                market: str | None = None) -> pd.DataFrame:
    """Return OHLCV history for the selected market, indexed by exchange time."""
    market = market or get_market()
    if market == "NGX":
        return _history_ngx(ticker, period, interval)
    return _history_us(ticker, period, interval)


@st.cache_data(ttl=60, show_spinner=False)
def get_quotes(tickers: tuple[str, ...], market: str | None = None) -> pd.DataFrame:
    """Latest quote snapshot for the selected market."""
    market = market or get_market()
    if market == "NGX":
        return ngx.quotes(tuple(ngx.normalize(t) for t in tickers))
    rows = []
    for raw in tickers:
        symbol = (raw or "").strip().upper()
        if not symbol:
            continue
        try:
            fi = yf.Ticker(symbol).fast_info
            price = _num(getattr(fi, "last_price", None))
            prev = _num(getattr(fi, "previous_close", None))
            change = price - prev if price is not None and prev else np.nan
            pct = (change / prev * 100) if prev else np.nan
            rows.append({
                "Ticker": symbol, "Price": price, "Change": change, "Change %": pct,
                "Open": _num(getattr(fi, "open", None)),
                "Day High": _num(getattr(fi, "day_high", None)),
                "Day Low": _num(getattr(fi, "day_low", None)),
                "Volume": _num(getattr(fi, "last_volume", None)),
                "50D Avg": _num(getattr(fi, "fifty_day_average", None)),
                "200D Avg": _num(getattr(fi, "two_hundred_day_average", None)),
                "52W High": _num(getattr(fi, "year_high", None)),
                "52W Low": _num(getattr(fi, "year_low", None)),
                "Market Cap": _num(getattr(fi, "market_cap", None)),
                "Currency": getattr(fi, "currency", None) or "USD",
            })
        except Exception:
            continue
    return pd.DataFrame(rows)


@st.cache_data(ttl=86_400, show_spinner=False)
def get_info(ticker: str, market: str | None = None) -> dict:
    """Company fundamentals for the selected market."""
    market = market or get_market()
    if market == "NGX":
        return ngx.info(ngx.normalize(ticker))
    symbol = (ticker or "").strip().upper()
    out = {"symbol": symbol, "name": symbol, "sector": "—", "industry": "—",
           "market_cap": None, "currency": "USD", "website": None}
    try:
        info = yf.Ticker(symbol).info or {}
        out.update({
            "name": info.get("shortName") or info.get("longName") or symbol,
            "sector": info.get("sector") or "—",
            "industry": info.get("industry") or "—",
            "market_cap": info.get("marketCap") or _num(_safe_fi(symbol, "market_cap")),
            "currency": info.get("currency") or "USD",
            "website": info.get("website"),
        })
    except Exception:
        out["market_cap"] = _num(_safe_fi(symbol, "market_cap"))
    return out


@st.cache_data(ttl=86_400, show_spinner=False)
def get_fundamentals(ticker: str, market: str | None = None) -> dict:
    """Who the company is, how it makes money, and its real dividend record."""
    market = market or get_market()
    if market == "NGX":
        sym = ngx.normalize(ticker)
        prof, div = ngx.info(sym), ngx.dividends(sym)
        return {
            "name": prof["name"], "sector": prof["sector"], "industry": prof["industry"],
            "description": prof["description"], "website": prof["website"],
            "founded": prof["founded"], "employees": prof["employees"],
            "market_cap": prof["market_cap"], "currency": "NGN",
            "pe_ratio": prof["pe_ratio"], "analysts": prof["analysts"],
            "annual_dividend": div["annual"], "dividend_yield_pct": div["yield_pct"],
            "frequency": div["frequency"], "payout_pct": div["payout_pct"],
            "last_ex": div["last_ex"], "last_record": div["last_record"],
            "last_pay": div["last_pay"], "dividend_history": div["history"],
            "dividend_summary": div["summary"],
        }
    return _fundamentals_us(ticker)


@st.cache_data(ttl=86_400, show_spinner=False)
def _fundamentals_us(ticker: str) -> dict:
    symbol = (ticker or "").strip().upper()
    out = {
        "name": symbol, "sector": "—", "industry": "—", "description": "",
        "website": None, "founded": None, "employees": None, "market_cap": None,
        "currency": "USD", "pe_ratio": None, "analysts": None,
        "annual_dividend": None, "dividend_yield_pct": None, "frequency": None,
        "payout_pct": None, "last_ex": None, "last_record": None, "last_pay": None,
        "dividend_history": pd.DataFrame(), "dividend_summary": "",
    }
    try:
        info = yf.Ticker(symbol).info or {}
    except Exception:
        info = {}
    out.update({
        "name": info.get("shortName") or info.get("longName") or symbol,
        "sector": info.get("sector") or "—",
        "industry": info.get("industry") or "—",
        "description": info.get("longBusinessSummary") or "",
        "website": info.get("website"),
        "employees": info.get("fullTimeEmployees"),
        "market_cap": info.get("marketCap") or _num(_safe_fi(symbol, "market_cap")),
        "currency": info.get("currency") or "USD",
        "pe_ratio": info.get("trailingPE"),
    })
    price = _num(_safe_fi(symbol, "last_price"))
    annual = _num(info.get("dividendRate") or info.get("trailingAnnualDividendRate"))
    out["annual_dividend"] = annual if annual > 0 else None
    # Compute from the real per-share amount and last price: yfinance's dividendYield
    # field is inconsistently reported as a fraction or a percentage across tickers.
    yld = None
    if out["annual_dividend"] and np.isfinite(price) and price > 0:
        yld = out["annual_dividend"] / price * 100
    if not yld:
        yld = _num(info.get("dividendYield"))
    out["dividend_yield_pct"] = yld if yld and yld > 0 else None
    payout = _num(info.get("payoutRatio"))
    out["payout_pct"] = payout * 100 if payout and payout < 1 else (payout or None)
    ex = info.get("exDividendDate")
    if isinstance(ex, (int, float)) and ex > 0:
        out["last_ex"] = pd.to_datetime(ex, unit="s").strftime("%Y-%m-%d")
    try:
        series = yf.Ticker(symbol).dividends
        if series is not None and not series.empty:
            df = pd.DataFrame({
                "Ex-Date": pd.to_datetime(series.index).strftime("%Y-%m-%d"),
                "Amount": pd.to_numeric(series.values, errors="coerce"),
            }).sort_values("Ex-Date", ascending=False)
            out["dividend_history"] = df
            out["last_ex"] = out["last_ex"] or df["Ex-Date"].iloc[0]
            years = df.groupby(df["Ex-Date"].str[:4])["Amount"].sum()
            per_year = len(df) / max(len(years), 1)
            freq = ("Quarterly" if per_year >= 3.5
                    else "Semi-Annual" if per_year >= 1.8 else "Annual")
            out["frequency"] = f"{freq} · {len(years)}y"
    except Exception:
        pass
    if out["dividend_yield_pct"]:
        out["dividend_summary"] = (
            f"{out['name']} pays an estimated {out['annual_dividend']:.2f} {out['currency']} "
            f"per share annually, a {out['dividend_yield_pct']:.2f}% yield."
        )
    return out


def _safe_fi(symbol: str, attr: str):
    try:
        return getattr(yf.Ticker(symbol).fast_info, attr, None)
    except Exception:
        return None


def _num(value):
    try:
        if value is None or (isinstance(value, float) and np.isnan(value)):
            return np.nan
        return float(value)
    except Exception:
        return np.nan


@st.cache_data(ttl=600, show_spinner=False)
def get_fx_usdngn() -> float | None:
    """Real USD/NGN rate (naira per dollar) from Yahoo's NGN=X pair."""
    try:
        h = yf.Ticker("NGN=X").history(period="5d")
        if h is not None and not h.empty:
            return float(h["Close"].iloc[-1])
    except Exception:
        pass
    return None


@st.cache_data(ttl=600, show_spinner=False)
def get_fx_rates() -> dict:
    """Real FX rates as naira per 1 unit of each currency (Yahoo, 10-min cache)."""
    def last(symbol: str) -> float | None:
        try:
            h = yf.Ticker(symbol).history(period="5d")
            return float(h["Close"].iloc[-1]) if not h.empty else None
        except Exception:
            return None

    usdngn = last("NGN=X")
    gbpusd = last("GBPUSD=X")
    eurusd = last("EURUSD=X")
    rates = {"USD": usdngn}
    if usdngn and gbpusd:
        rates["GBP"] = usdngn * gbpusd
    if usdngn and eurusd:
        rates["EUR"] = usdngn * eurusd
    return {k: v for k, v in rates.items() if v}


@st.cache_data(ttl=86_400, show_spinner=False)
def get_inflation(country: str = "NG", years: int = 12) -> pd.DataFrame:
    """Official annual CPI inflation (%) from the World Bank API (no key)."""
    try:
        end = datetime.now().year
        url = (f"https://api.worldbank.org/v2/country/{country}/indicator/"
               f"FP.CPI.TOTL.ZG?format=json&per_page=60&date={end - years}:{end}")
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=25)
        rows = [(int(x["date"]), float(x["value"]))
                for x in (r.json()[1] or []) if x.get("value") is not None]
        return pd.DataFrame(sorted(rows), columns=["Year", "Inflation"]).set_index("Year")
    except Exception:
        return pd.DataFrame(columns=["Inflation"])


@st.cache_data(ttl=1800, show_spinner=False)
def get_news(ticker: str, market: str | None = None) -> list[dict]:
    """Latest headlines for the selected market."""
    market = market or get_market()
    if market == "NGX":
        return ngx.news(ngx.normalize(ticker))
    out = []
    try:
        for item in (yf.Ticker((ticker or "").strip().upper()).news or [])[:10]:
            c = item.get("content", item)
            provider = c.get("provider") or {}
            canonical = c.get("canonicalUrl")
            out.append({
                "title": c.get("title") or "",
                "publisher": provider.get("displayName") if isinstance(provider, dict) else str(provider or ""),
                "link": canonical.get("url") if isinstance(canonical, dict) else (canonical or c.get("link") or ""),
                "when": str(c.get("displayTime") or c.get("pubDate") or "")[:16].replace("T", " "),
            })
    except Exception:
        pass
    return out


def search_tickers(query: str, limit: int = 8, market: str | None = None) -> list[dict]:
    """Symbol search in the selected market."""
    market = market or get_market()
    if market == "NGX":
        return ngx.search(query, limit)
    q = (query or "").strip()
    if not q:
        return []
    search_fn = getattr(yf, "search", None)
    if callable(search_fn):
        try:
            results = search_fn(q, max_results=limit) or []
            out = []
            for r in results:
                sym = r.get("symbol")
                if sym:
                    out.append({"symbol": sym,
                                "name": r.get("shortname") or r.get("longname") or sym,
                                "exchange": r.get("exchange") or "",
                                "type": r.get("quoteType") or ""})
            if out:
                return out[:limit]
        except Exception:
            pass
    ql = q.lower()
    return [
        {"symbol": s, "name": n, "exchange": "", "type": ""}
        for s, n in _FALLBACK_TICKERS.items()
        if ql in s.lower() or ql in n.lower()
    ][:limit]


def is_valid_ticker(ticker: str, market: str | None = None) -> bool:
    market = market or get_market()
    if market == "NGX":
        return ngx.is_valid(ticker)
    return not _history_us(ticker, "5d", "1d").empty


# ---------------------------------------------------------------- clock & format
def market_clock(now: datetime | None = None, market: str | None = None) -> dict:
    """Accurate exchange clock in the selected market's timezone (DST-aware)."""
    cfg = market_cfg(market)
    tz = cfg["tz"]
    now = now or datetime.now(tz)
    if now.tzinfo is None:
        now = now.replace(tzinfo=tz)
    now = now.astimezone(tz)
    weekday, t = now.weekday(), now.time()
    is_weekday = weekday < 5
    if is_weekday and cfg["open"] <= t < cfg["close"]:
        status, color = "REGULAR SESSION OPEN", "#00d68f"
    elif is_weekday and cfg["pre"] <= t < cfg["open"]:
        status, color = "PRE-MARKET", "#f5c542"
    elif is_weekday and cfg["close"] <= t < cfg["post"]:
        status, color = "AFTER HOURS", "#f5c542"
    else:
        status, color = "MARKET CLOSED", "#8b93a7"
    stamp = now.strftime("%Y-%m-%d %H:%M:%S %Z")
    return {
        "status": status, "color": color,
        "time_et": stamp, "time_local": stamp,
        "date_et": now.strftime("%A, %B %d, %Y"),
        "exchange": cfg["exchange"], "weekday": weekday,
    }


def data_as_of(df: pd.DataFrame) -> str:
    """When the last real bar was stamped (proves data freshness)."""
    if df is None or df.empty:
        return "no data"
    last = pd.to_datetime(df.index[-1])
    if last.hour == 0 and last.minute == 0:
        return last.strftime("%Y-%m-%d %Z")
    return last.strftime("%Y-%m-%d %H:%M %Z")


def fmt_price(value, market: str | None = None) -> str:
    v = _num(value)
    if np.isnan(v):
        return "—"
    return f"{market_cfg(market)['symbol']}{v:,.2f}"


def fmt_pct(value) -> str:
    v = _num(value)
    return "—" if np.isnan(v) else f"{v:+.2f}%"


def fmt_num(value, decimals: int = 2) -> str:
    v = _num(value)
    return "—" if np.isnan(v) else f"{v:,.{decimals}f}"


def fmt_market_cap(value, market: str | None = None) -> str:
    v = _num(value)
    if np.isnan(v):
        return "—"
    sym = market_cfg(market)["symbol"]
    for div, suffix in ((1e12, "T"), (1e9, "B"), (1e6, "M")):
        if abs(v) >= div:
            return f"{sym}{v / div:.2f}{suffix}"
    return f"{sym}{v:,.0f}"


def sparkline(series: pd.Series, color: str = "#00d68f", height: int = 60):
    """Small line chart for quote cards."""
    import plotly.graph_objects as go

    s = pd.Series(series).dropna()
    fig = go.Figure(go.Scatter(
        x=s.index, y=s.values, mode="lines", line={"color": color, "width": 2},
        fill="tozeroy", fillcolor="rgba(0,214,143,0.08)", hoverinfo="skip",
    ))
    fig.update_layout(
        height=height, margin={"l": 0, "r": 0, "t": 4, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        xaxis={"visible": False}, yaxis={"visible": False},
        showlegend=False, hovermode=False,
    )
    return fig
