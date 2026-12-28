"""Stock God REST API.

Wraps the existing pure-Python core modules (real Yahoo/NGX data, God Score,
backtester, accounts) in FastAPI. No mock data: every endpoint calls core.
"""

from __future__ import annotations

import base64
from contextlib import asynccontextmanager
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

import pandas as pd
import numpy as np
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from core import auth, data as d, ngx, signals as sg, backtest as bt, platforms as plats, ai, store

ROOT = Path(__file__).resolve().parents[1]


def _load_secret() -> str:
    """Auth signing secret: env first (AUTH_SECRET), then local secrets.toml, else dev default."""
    for name in ("AUTH_SECRET", "STOCK_GOD_SECRET"):
        if os.environ.get(name):
            return os.environ[name]
    try:
        import tomllib

        path = ROOT / ".streamlit" / "secrets.toml"
        if path.exists():
            cfg = tomllib.loads(path.read_text(encoding="utf-8"))
            value = cfg.get("AUTH_SECRET") or (cfg.get("auth", {}) or {}).get("cookie_secret")
            if value:
                return str(value)
    except Exception:
        pass
    if os.environ.get("RENDER"):
        raise RuntimeError("AUTH_SECRET must be set in the Render environment")
    return "stock-god-local-secret"  # local dev only; set AUTH_SECRET in production


SECRET = _load_secret()
TOKEN_TTL = 7 * 24 * 3600

@asynccontextmanager
async def lifespan(_app: FastAPI):
    _bootstrap_user()
    yield


app = FastAPI(title="Stock God API", version="1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)


# ---------------------------------------------------------------- sessions
def _sign(payload: str) -> str:
    return hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()


def issue_token(username: str) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"u": username, "exp": int(time.time()) + TOKEN_TTL}).encode()
    ).decode()
    return f"{payload}.{_sign(payload)}"


def read_token(token: str) -> str:
    try:
        payload, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(sig, _sign(payload)):
            raise ValueError
        body = json.loads(base64.urlsafe_b64decode(payload))
        if body["exp"] < time.time():
            raise ValueError
        return body["u"]
    except Exception:
        raise HTTPException(401, "Invalid or expired session")


def current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in required")
    return read_token(authorization[7:])


def user_dir(username: str) -> Path:
    path = ROOT / "data" / "users" / username
    path.mkdir(parents=True, exist_ok=True)
    return path


def _records(df: pd.DataFrame) -> list[dict]:
    """DataFrame -> JSON-safe records (NaN becomes null instead of invalid JSON)."""
    if df is None or df.empty:
        return []
    return df.astype(object).where(pd.notna(df), None).to_dict(orient="records")


def _load_users() -> dict:
    return store.load_users() if store.enabled() else auth._load()


def _save_users(users: dict) -> None:
    if store.enabled():
        store.save_users(users)
    else:
        auth._save(users)


def _bootstrap_user() -> None:
    """Seed the first account from env on a fresh database (no signup UI in the app)."""
    name = os.environ.get("BOOTSTRAP_USER", "").strip().lower()
    password = os.environ.get("BOOTSTRAP_PASSWORD", "")
    if not (name and password and auth.valid_username(name) and len(password) >= 6):
        return
    try:
        users = _load_users()
        if not users:
            salt = os.urandom(16).hex()
            users[name] = {"salt": salt, "hash": auth._hash(password, salt)}
            _save_users(users)
    except Exception as exc:
        print(f"[bootstrap] could not seed initial user: {exc}")


class Credentials(BaseModel):
    username: str
    password: str


class Alert(BaseModel):
    market: str
    ticker: str
    condition: str
    threshold: float
    note: str = ""


class Position(BaseModel):
    market: str
    ticker: str
    shares: float
    avg_cost: float
    date: str = ""


POSITION_COLS = ["Ticker", "Market", "Shares", "Avg Cost", "Date"]


def _positions(user: str) -> pd.DataFrame:
    if store.enabled():
        return pd.DataFrame(store.load_positions(user), columns=POSITION_COLS)
    path = user_dir(user) / "portfolio.csv"
    if not path.exists() or path.stat().st_size == 0:
        return pd.DataFrame(columns=POSITION_COLS)
    df = pd.read_csv(path)
    for col in POSITION_COLS:
        if col not in df.columns:
            df[col] = "US" if col == "Market" else ""
    return df[POSITION_COLS]


def _persist_positions(user: str, df: pd.DataFrame) -> None:
    if store.enabled():
        store.replace_positions(user, _records(df))
    else:
        df.to_csv(user_dir(user) / "portfolio.csv", index=False)


# ---------------------------------------------------------------- auth
@app.post("/api/auth/signup")
def signup(creds: Credentials):
    name = creds.username.strip().lower()
    users = _load_users()
    if not auth.valid_username(name):
        raise HTTPException(400, "Username must be 3-24 characters (letters, numbers, _ or -)")
    if name in users:
        raise HTTPException(409, "Username already taken")
    if len(creds.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")
    salt = os.urandom(16).hex()
    users[name] = {"salt": salt, "hash": auth._hash(creds.password, salt)}
    _save_users(users)
    return {"token": issue_token(name), "user": name}


@app.post("/api/auth/login")
def login(creds: Credentials):
    name = creds.username.strip().lower()
    record = _load_users().get(name)
    if not record or auth._hash(creds.password, record["salt"]) != record["hash"]:
        raise HTTPException(401, "Wrong username or password")
    return {"token": issue_token(name), "user": name}


@app.post("/api/auth/change-password")
def change_password(body: dict, user: str = Depends(current_user)):
    users = _load_users()
    record = users.get(user)
    old, new = body.get("old", ""), body.get("new", "")
    if not record or auth._hash(old, record["salt"]) != record["hash"]:
        raise HTTPException(400, "Current password is wrong.")
    if len(new) < 6:
        raise HTTPException(400, "New password must be at least 6 characters")
    salt = os.urandom(16).hex()
    users[user] = {"salt": salt, "hash": auth._hash(new, salt)}
    _save_users(users)
    return {"message": "Password changed. Remembered devices were signed out."}


@app.get("/api/auth/me")
def me(user: str = Depends(current_user)):
    return {"user": user}


# ---------------------------------------------------------------- market
@app.get("/api/market/clock")
def clock(market: str = "US"):
    return d.market_clock(market=market)


@app.get("/api/market/config")
def market_config():
    return {k: {kk: vv for kk, vv in v.items()
                if kk in ("label", "exchange", "symbol", "currency", "default_watch", "pulse")}
            for k, v in d.MARKETS.items()}


@app.get("/api/quotes")
def quotes(symbols: str, market: str = "US"):
    return _records(d.get_quotes(tuple(s.strip() for s in symbols.split(",") if s.strip()),
                                market=market))


@app.get("/api/history/{symbol}")
def history(symbol: str, period: str = "1y", interval: str = "1d", market: str = "US"):
    df = d.get_history(symbol, period=period, interval=interval, market=market)
    if df.empty:
        raise HTTPException(404, f"No real data for {symbol}")
    out = df.reset_index()
    out["Date"] = out["Date"].astype(str)
    return out[["Date", "Open", "High", "Low", "Close", "Volume"]].to_dict(orient="records")


@app.get("/api/info/{symbol}")
def info(symbol: str, market: str = "US"):
    return d.get_info(symbol, market=market)


@app.get("/api/fundamentals/{symbol}")
def fundamentals(symbol: str, market: str = "US"):
    f = d.get_fundamentals(symbol, market=market)
    f = dict(f)
    if hasattr(f.get("dividend_history"), "to_dict"):
        f["dividend_history"] = f["dividend_history"].to_dict(orient="records")
    return f


@app.get("/api/fx")
def fx():
    return {"usd_ngn": d.get_fx_usdngn(), "rates": d.get_fx_rates()}


@app.get("/api/inflation")
def inflation(country: str = "NG"):
    df = d.get_inflation(country)
    return {"country": country,
            "series": [{"year": int(y), "inflation": float(v)} for y, v in df["Inflation"].items()]}


# ---------------------------------------------------------------- scores & strategies
@app.get("/api/score/{symbol}")
def score(symbol: str, market: str = "US", persona: str = "Balanced", buy: float = 62, sell: float = 38):
    hist = d.get_history(symbol, period="2y", interval="1d", market=market)
    if hist.empty:
        raise HTTPException(404, f"No real data for {symbol}")
    res = sg.compute_signals(hist, persona=persona, buy=buy, sell=sell)
    return {
        "score": res["latest_score"], "label": res["latest_label"],
        "conviction": res["conviction"], "agreement": res["agreement"],
        "explanation": sg.explain(res),
        "factors": res["factor_table"].to_dict(orient="records"),
        "proof": sg.signal_proof(hist, res).to_dict(orient="records"),
    }


@app.get("/api/backtest/{symbol}")
def backtest(symbol: str, market: str = "US", strategy: str = "AI Score",
             capital: float = 10_000, commission: float = 0.0005, slippage: float = 0.0002):
    hist = d.get_history(symbol, period="5y", interval="1d", market=market)
    if hist.empty:
        raise HTTPException(404, f"No real data for {symbol}")
    r = bt.run_backtest(hist, strategy=strategy, initial_capital=capital,
                        commission=commission, slippage=slippage)
    return {"strategy": strategy, "metrics": r["metrics"],
            "trades": r["trades"].to_dict(orient="records"),
            "equity": [{"date": str(i), "value": float(v)} for i, v in r["equity"].items()],
            "benchmark": [{"date": str(i), "value": float(v)} for i, v in r["benchmark"].items()]}


@app.get("/api/backtest/{symbol}/compare")
def backtest_compare(symbol: str, market: str = "US", capital: float = 10_000):
    hist = d.get_history(symbol, period="5y", interval="1d", market=market)
    if hist.empty:
        raise HTTPException(404, f"No real data for {symbol}")
    return bt.compare_strategies(hist, initial_capital=capital).to_dict(orient="records")


class AdvisorRequest(BaseModel):
    symbol: str
    market: str = "US"
    persona: str = "Balanced"


@app.post("/api/advisor")
def advisor(body: AdvisorRequest, user: str = Depends(current_user)):
    """AI explanation grounded in the real score, price and this user's holdings."""
    hist = d.get_history(body.symbol, period="2y", interval="1d", market=body.market)
    if hist.empty:
        raise HTTPException(404, f"No real data for {body.symbol}")
    res = sg.compute_signals(hist, persona=body.persona)
    price = float(hist["Close"].iloc[-1])
    positions = _positions(user)
    holding = positions[positions["Ticker"].str.upper() == body.symbol.upper()]
    holdings = holding.to_dict(orient="records") if not holding.empty else []
    watch = _read_json(user, "watchlist.json", {})
    prompt = (
        f"Stock {body.symbol} ({body.market}). Price {price:,.2f}. "
        f"God Score {res['latest_score']:.1f}/100 ({res['latest_label']}), "
        f"conviction {res['conviction']:.0f}%, factor agreement {res['agreement']:.0f}%. "
        f"Top factor: {res['factor_table'].iloc[0]['Factor']} "
        f"({res['factor_table'].iloc[0]['Reading']}). "
        f"The user already holds: {holdings or 'nothing in this stock'}. "
        f"Their stored watchlists: {watch or 'none'}. "
        "In 4 short sentences: what this means for them, the main risk, and what to consider. "
        "Use only these numbers; never invent prices or returns."
    )
    return {
        "symbol": body.symbol, "score": res["latest_score"], "label": res["latest_label"],
        "provider": ai.provider(), "answer": ai.explain(prompt),
        "context": {"price": price, "holdings": holdings, "watchlist": watch},
        "factors": res["factor_table"].to_dict(orient="records"),
    }


# ---------------------------------------------------------------- NGX
@app.get("/api/ngx/universe")
def ngx_universe():
    return _records(ngx.universe())


@app.get("/api/ngx/search")
def ngx_search(q: str):
    return ngx.search(q)


@app.get("/api/ngx/dividends/{symbol}")
def ngx_dividends(symbol: str):
    out = dict(ngx.dividends(symbol))
    out["history"] = out["history"].to_dict(orient="records")
    return out


@app.get("/api/ngx/news/{symbol}")
def ngx_news(symbol: str):
    return ngx.news(symbol)


@app.get("/api/news/{symbol}")
def news(symbol: str, market: str = "US"):
    return d.get_news(symbol, market=market)


@app.get("/api/platforms")
def platforms():
    return plats.PLATFORMS


@app.get("/api/search")
def search(q: str, market: str = "US"):
    return d.search_tickers(q, market=market)


# ---------------------------------------------------------------- per-user data
_STORE_KINDS = {"watchlist.json": "watchlist", "alerts.json": "alerts"}


def _read_json(username: str, filename: str, default):
    if store.enabled():
        return store.get_json(username, _STORE_KINDS[filename], default)
    path = user_dir(username) / filename
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _write_json(username: str, filename: str, payload) -> None:
    if store.enabled():
        store.set_json(username, _STORE_KINDS[filename], payload)
        return
    (user_dir(username) / filename).write_text(json.dumps(payload, indent=2), encoding="utf-8")


@app.get("/api/watchlist")
def get_watchlist(user: str = Depends(current_user)):
    return _read_json(user, "watchlist.json", {})


@app.put("/api/watchlist")
def put_watchlist(body: dict, user: str = Depends(current_user)):
    _write_json(user, "watchlist.json", body)
    return body


@app.get("/api/alerts")
def get_alerts(user: str = Depends(current_user)):
    return _read_json(user, "alerts.json", [])


@app.post("/api/alerts")
def add_alert(alert: Alert, user: str = Depends(current_user)):
    alerts = _read_json(user, "alerts.json", [])
    alerts.append(alert.model_dump())
    _write_json(user, "alerts.json", alerts)
    return alerts


@app.delete("/api/alerts/{index}")
def delete_alert(index: int, user: str = Depends(current_user)):
    alerts = _read_json(user, "alerts.json", [])
    if 0 <= index < len(alerts):
        alerts.pop(index)
        _write_json(user, "alerts.json", alerts)
    return alerts


@app.get("/api/alerts/evaluate")
def evaluate_alerts(user: str = Depends(current_user)):
    results = []
    for alert in _read_json(user, "alerts.json", []):
        hist = d.get_history(alert["ticker"], period="2y", interval="1d", market=alert["market"])
        if hist.empty:
            continue
        price = float(hist["Close"].iloc[-1])
        score = sg.compute_signals(hist)["latest_score"] if len(hist) >= 30 else None
        metric = price if alert["condition"].startswith("Price") else score
        above = alert["condition"].endswith("above")
        hit = metric is not None and ((metric >= alert["threshold"]) if above else (metric <= alert["threshold"]))
        results.append({**alert, "current": metric, "hit": bool(hit)})
    return results


@app.get("/api/portfolio")
def get_portfolio(user: str = Depends(current_user)):
    return _records(_positions(user))


@app.post("/api/portfolio")
def add_position(position: Position, user: str = Depends(current_user)):
    df = _positions(user)
    row = pd.DataFrame([{
        "Ticker": position.ticker.strip().upper(),
        "Market": position.market.strip().upper(),
        "Shares": position.shares,
        "Avg Cost": position.avg_cost,
        "Date": position.date,
    }])
    df = pd.concat([df, row], ignore_index=True) if not df.empty else row
    _persist_positions(user, df)
    return _records(df)


@app.delete("/api/portfolio/{index}")
def delete_position(index: int, user: str = Depends(current_user)):
    df = _positions(user)
    if 0 <= index < len(df):
        df = df.drop(index=index).reset_index(drop=True)
        _persist_positions(user, df)
    return _records(df)


@app.get("/api/compare")
def compare(a: str, b: str, ma: str = "US", mb: str = "NGX", period: str = "2y"):
    ha = d.get_history(a, period=period, interval="1d", market=ma)
    hb = d.get_history(b, period=period, interval="1d", market=mb)
    if ha.empty or hb.empty:
        raise HTTPException(404, "No real data for one of the symbols")
    sa, sb = ha["Close"].copy(), hb["Close"].copy()
    sa.index = pd.to_datetime(sa.index).tz_localize(None).normalize()
    sb.index = pd.to_datetime(sb.index).tz_localize(None).normalize()
    aligned = pd.concat([sa.rename("A"), sb.rename("B")], axis=1, sort=True).dropna()
    if len(aligned) < 10:
        raise HTTPException(400, "Not enough overlapping trading sessions")
    norm = aligned / aligned.iloc[0] * 100

    def stats(series: pd.Series) -> dict:
        years = max((series.index[-1] - series.index[0]).days / 365.25, 0.1)
        rets = series.pct_change().dropna()
        return {
            "last": float(series.iloc[-1]),
            "total_return_pct": float((series.iloc[-1] / series.iloc[0] - 1) * 100),
            "cagr_pct": float(((series.iloc[-1] / series.iloc[0]) ** (1 / years) - 1) * 100),
            "vol_pct": float(rets.std() * np.sqrt(252) * 100),
            "max_dd_pct": float((series / series.cummax() - 1).min() * 100),
            "sessions": int(len(series)),
        }

    return {
        "a": {"symbol": a, "market": ma, **stats(aligned["A"])},
        "b": {"symbol": b, "market": mb, **stats(aligned["B"])},
        "series": [{"date": str(i.date()), "a": float(x), "b": float(y)}
                   for i, x, y in zip(norm.index, norm["A"], norm["B"])],
    }


@app.get("/api/health")
def health():
    return {"status": "ok"}


# ---------------------------------------------------------------- static frontend (single-service hosting)
FRONTEND_DIST = ROOT / "frontend" / "dist"

# Paths owned by the API/docs routes or by the PWA shell (manifest, service
# worker, icons). The catch-all SPA route must never answer with index.html
# for these; only real files may be served for them.
_NON_APP_ROOTS = {"api", "docs", "redoc", "sw.js", "manifest.json"}


def _is_non_app_path(full_path: str) -> bool:
    top = full_path.split("/", 1)[0]
    if top in _NON_APP_ROOTS or full_path == "openapi.json":
        return True
    return full_path.startswith("icon") and full_path.endswith((".png", ".svg"))


def _dist_file(full_path: str):
    """Resolve a path against the built frontend dist; None if outside dist or missing."""
    dist = FRONTEND_DIST.resolve()
    candidate = (dist / full_path).resolve()
    if not candidate.is_relative_to(dist):
        return None
    return candidate if candidate.is_file() else None


@app.get("/{full_path:path}")
def spa(full_path: str):
    """Serve the built React app: real files first (assets, manifest, sw.js), else index.html."""
    if _is_non_app_path(full_path):
        # API/docs paths and PWA shell files: serve only real files, never index.html.
        if full_path:
            candidate = _dist_file(full_path)
            if candidate is not None:
                headers = {"Cache-Control": "no-cache"} if candidate.name in ("sw.js", "manifest.json") else None
                return FileResponse(candidate, headers=headers)
        raise HTTPException(404, "Not found")
    if full_path:
        candidate = _dist_file(full_path)
        if candidate is not None:
            return FileResponse(candidate)
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    raise HTTPException(404, "Frontend not built yet — run: cd frontend && npm run build")
