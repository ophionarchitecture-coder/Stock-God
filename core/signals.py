"""The 'God Score': a transparent, weighted technical scoring engine.

Every number produced here is computed from real price/volume history.
No predictions are fabricated; the score is a composite of causal factors and
the app separately shows how those same signals actually performed historically.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .indicators import add_indicators

FACTORS = ["Trend", "Momentum", "Mean Reversion", "Volume", "Performance", "Risk"]

PERSONAS = {
    "Balanced": {
        "Trend": 0.30, "Momentum": 0.25, "Mean Reversion": 0.15,
        "Volume": 0.15, "Performance": 0.10, "Risk": 0.05,
    },
    "Momentum Rider": {
        "Trend": 0.25, "Momentum": 0.40, "Mean Reversion": 0.05,
        "Volume": 0.20, "Performance": 0.10, "Risk": 0.00,
    },
    "Mean Reversion": {
        "Trend": 0.10, "Momentum": 0.05, "Mean Reversion": 0.55,
        "Volume": 0.15, "Performance": 0.05, "Risk": 0.10,
    },
    "Conservative": {
        "Trend": 0.25, "Momentum": 0.10, "Mean Reversion": 0.10,
        "Volume": 0.10, "Performance": 0.05, "Risk": 0.40,
    },
}


def _clip(s: pd.Series, lo: float = -1.0, hi: float = 1.0) -> pd.Series:
    return s.clip(lo, hi)


def _nanmean(df: pd.DataFrame) -> pd.Series:
    return df.mean(axis=1, skipna=True).fillna(0.0)


def factor_scores(df: pd.DataFrame) -> pd.DataFrame:
    """Per-bar factor scores in [-1, 1], each using only data up to that bar."""
    ind = add_indicators(df) if "RSI14" not in df.columns else df.copy()
    close, s20, s50, s200 = ind["Close"], ind["SMA20"], ind["SMA50"], ind["SMA200"]

    trend = _nanmean(pd.DataFrame({
        "px_vs_s20": np.sign(close - s20),
        "s20_vs_s50": np.sign(s20 - s50),
        "s50_vs_s200": np.sign(s50 - s200),
    }, index=ind.index))

    momentum = _nanmean(pd.DataFrame({
        "macd_hist": np.sign(ind["MACD_hist"]),
        "ema12_vs_26": np.sign(ind["EMA12"] - ind["EMA26"]),
        "rsi": _clip((ind["RSI14"] - 50) / 50),
    }, index=ind.index))

    meanrev = _nanmean(pd.DataFrame({
        "bb_pos": _clip(1 - 2 * ind["BB_pct"]),
        "rsi_extreme": _clip((50 - ind["RSI14"]) / 50),
    }, index=ind.index))

    volume = _nanmean(pd.DataFrame({
        "obv_10d": np.sign(ind["OBV"].diff(10)),
        "vol_surge": _clip((ind["vol_ratio"] - 1) / 2),
    }, index=ind.index))

    performance = _clip(ind["ret_63d"] / 0.15).fillna(0.0)
    risk = (-_clip(ind["ATR_pct"] / 5.0)).fillna(0.0)

    return pd.DataFrame({
        "Trend": trend, "Momentum": momentum, "Mean Reversion": meanrev,
        "Volume": volume, "Performance": performance, "Risk": risk,
    }, index=ind.index)


def compute_signals(df: pd.DataFrame, persona: str = "Balanced",
                    buy: float = 62, sell: float = 38) -> dict:
    """Compute God Score, labels, target position, and the latest factor breakdown."""
    if df is None or df.empty:
        return {}
    ind = add_indicators(df) if "RSI14" not in df.columns else df.copy()
    weights = PERSONAS.get(persona, PERSONAS["Balanced"])
    fs = factor_scores(ind)
    weighted = sum(fs[f] * w for f, w in weights.items())
    score = (50 + 50 * weighted).clip(0, 100).rename("God Score")

    label = pd.Series("HOLD", index=ind.index, dtype=object)
    label[score >= buy] = "BUY"
    label[score <= sell] = "SELL"

    target = pd.Series(np.nan, index=ind.index, dtype=float)
    target[score >= buy] = 1.0
    target[score <= sell] = 0.0
    target = target.ffill().fillna(0.0)

    last = ind.iloc[-1]
    latest_score = float(score.iloc[-1])
    row_fs = fs.iloc[-1]
    active = row_fs[row_fs.abs() > 0.02]
    sign = 1 if latest_score >= 50 else -1
    agreement = float((np.sign(active) == sign).mean() * 100) if len(active) else 50.0
    conviction = abs(latest_score - 50) * 2

    values = {
        "Trend": (
            f"Close {_arrow(last['Close'] - last['SMA20'])} SMA20 · "
            f"SMA20 {_arrow(last['SMA20'] - last['SMA50'])} SMA50 · "
            f"SMA50 {_arrow(last['SMA50'] - last['SMA200'])} SMA200"
        ),
        "Momentum": (
            f"MACD hist {last['MACD_hist']:+.3f} · RSI14 {last['RSI14']:.1f}"
        ),
        "Mean Reversion": (
            f"Bollinger position {last['BB_pct']:.0%} · RSI14 {last['RSI14']:.1f}"
        ),
        "Volume": (
            f"OBV 10d {_arrow(last['OBV'] - ind['OBV'].iloc[-11] if len(ind) > 10 else 0)} · "
            f"Vol ratio {last['vol_ratio']:.2f}x"
        ),
        "Performance": f"63-day return {last['ret_63d']:+.2%}",
        "Risk": f"ATR14 {last['ATR_pct']:.2f}% of price",
    }

    table = pd.DataFrame([{
        "Factor": f,
        "Reading": values[f],
        "Score": float(row_fs[f]),
        "Weight": weights[f],
        "Contribution": float(row_fs[f] * weights[f]),
    } for f in FACTORS])

    return {
        "score": score,
        "label": label,
        "target": target,
        "factor_scores": fs,
        "weights": weights,
        "latest_score": latest_score,
        "latest_label": str(label.iloc[-1]),
        "conviction": float(conviction),
        "agreement": float(agreement),
        "factor_table": table,
        "indicators": ind,
    }


def _arrow(delta) -> str:
    if pd.isna(delta):
        return "≈"
    return "above" if delta > 0 else ("below" if delta < 0 else "≈")


def signal_proof(df: pd.DataFrame, result: dict,
                 horizons: tuple[int, ...] = (5, 21, 63)) -> pd.DataFrame:
    """Real historical forward returns grouped by the signal the engine gave.

    Signal at bar t uses only data through t; forward return is Close(t+h)/Close(t)-1.
    """
    if not result:
        return pd.DataFrame()
    close = result["indicators"]["Close"]
    label = result["label"]
    rows = []
    for h in horizons:
        fwd = close.shift(-h) / close - 1
        for name in ("BUY", "HOLD", "SELL", "ALL BARS"):
            mask = fwd.notna() & (label == name if name != "ALL BARS" else fwd.notna())
            vals = fwd[mask].dropna()
            if vals.empty:
                continue
            rows.append({
                "Horizon": f"{h}d",
                "Signal": name,
                "Samples": int(len(vals)),
                "Win Rate": float((vals > 0).mean() * 100),
                "Avg Return": float(vals.mean() * 100),
                "Median": float(vals.median() * 100),
                "Best": float(vals.max() * 100),
                "Worst": float(vals.min() * 100),
            })
    return pd.DataFrame(rows)


def explain(result: dict) -> str:
    """Human-readable rationale built strictly from the computed factor numbers."""
    if not result:
        return "Not enough data."
    t = result["factor_table"].sort_values("Contribution", ascending=False)
    top, bottom = t.iloc[0], t.iloc[-1]
    return (
        f"**{result['latest_label']}** — God Score **{result['latest_score']:.1f}/100** "
        f"with {result['conviction']:.0f}% conviction and {result['agreement']:.0f}% factor agreement. "
        f"Strongest driver: **{top['Factor']}** ({top['Reading']}). "
        f"Weakest driver: **{bottom['Factor']}** ({bottom['Reading']}). "
        "These readings are computed directly from the historical OHLCV series shown on this page."
    )
