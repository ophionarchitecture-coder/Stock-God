"""Causal technical indicators. All are backward-looking only (no future data)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=window).mean()


def ema(series: pd.Series, span: int) -> pd.Series:
    return series.ewm(span=span, adjust=False, min_periods=span).mean()


def rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return 100 - (100 / (1 + rs))


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    line = ema(close, fast) - ema(close, slow)
    sig = line.ewm(span=signal, adjust=False, min_periods=signal).mean()
    return pd.DataFrame({"MACD": line, "MACD_signal": sig, "MACD_hist": line - sig})


def bollinger(close: pd.Series, window: int = 20, std: float = 2.0) -> pd.DataFrame:
    mid = sma(close, window)
    sd = close.rolling(window, min_periods=window).std()
    upper, lower = mid + std * sd, mid - std * sd
    width = (upper - lower) / mid.replace(0, np.nan)
    pct = (close - lower) / (upper - lower).replace(0, np.nan)
    return pd.DataFrame({
        "BB_upper": upper, "BB_mid": mid, "BB_lower": lower,
        "BB_width": width, "BB_pct": pct,
    })


def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.DataFrame:
    prev = close.shift(1)
    tr = pd.concat([
        high - low,
        (high - prev).abs(),
        (low - prev).abs(),
    ], axis=1).max(axis=1)
    value = tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    return pd.DataFrame({"ATR": value, "ATR_pct": value / close.replace(0, np.nan) * 100})


def stochastic(high: pd.Series, low: pd.Series, close: pd.Series,
               k: int = 14, d: int = 3) -> pd.DataFrame:
    lowest = low.rolling(k, min_periods=k).min()
    highest = high.rolling(k, min_periods=k).max()
    pct_k = (close - lowest) / (highest - lowest).replace(0, np.nan) * 100
    return pd.DataFrame({"STOCH_K": pct_k, "STOCH_D": pct_k.rolling(d, min_periods=d).mean()})


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    direction = np.sign(close.diff()).fillna(0)
    return (direction * volume).cumsum()


def vwap(high: pd.Series, low: pd.Series, close: pd.Series,
         volume: pd.Series, window: int = 20) -> pd.Series:
    typical = (high + low + close) / 3
    pv = (typical * volume).rolling(window, min_periods=window).sum()
    v = volume.rolling(window, min_periods=window).sum()
    return pv / v.replace(0, np.nan)


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Append the full indicator stack to an OHLCV dataframe."""
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    close, high, low, vol = out["Close"], out["High"], out["Low"], out["Volume"]
    out["SMA20"] = sma(close, 20)
    out["SMA50"] = sma(close, 50)
    out["SMA200"] = sma(close, 200)
    out["EMA12"] = ema(close, 12)
    out["EMA26"] = ema(close, 26)
    out["RSI14"] = rsi(close, 14)
    for col, val in macd(close).items():
        out[col] = val
    for col, val in bollinger(close).items():
        out[col] = val
    for col, val in atr(high, low, close).items():
        out[col] = val
    for col, val in stochastic(high, low, close).items():
        out[col] = val
    out["OBV"] = obv(close, vol)
    out["VWAP20"] = vwap(high, low, close, vol)
    out["ret_1d"] = close.pct_change()
    out["ret_5d"] = close.pct_change(5)
    out["ret_21d"] = close.pct_change(21)
    out["ret_63d"] = close.pct_change(63)
    out["vol_20d"] = close.pct_change().rolling(20, min_periods=20).std() * np.sqrt(252)
    out["vol_ratio"] = vol / vol.rolling(20, min_periods=20).mean().replace(0, np.nan)
    return out
