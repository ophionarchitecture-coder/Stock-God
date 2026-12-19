"""Causal backtesting engine: signals executed at the NEXT bar's open.

No lookahead. Every trade is logged with real entry/exit prices and the metrics
are computed from that trade log and the resulting equity curve.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .indicators import add_indicators
from .signals import compute_signals

STRATEGIES = ["AI Score", "SMA Crossover", "RSI Reversion", "MACD", "Buy & Hold"]


def add_sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=window).mean()


def _targets(df: pd.DataFrame, strategy: str, fast: int, slow: int,
             rsi_buy: int, rsi_sell: int, buy: float, sell: float,
             persona: str) -> tuple[pd.Series, dict | None]:
    ind = add_indicators(df)
    sig_result = None
    if strategy == "AI Score":
        sig_result = compute_signals(ind, persona=persona, buy=buy, sell=sell)
        target = sig_result["target"]
    elif strategy == "SMA Crossover":
        fast_sma = add_sma(ind["Close"], fast)
        slow_sma = add_sma(ind["Close"], slow)
        target = (fast_sma > slow_sma).astype(float)
    elif strategy == "RSI Reversion":
        raw = pd.Series(np.nan, index=ind.index, dtype=float)
        raw[ind["RSI14"] < rsi_buy] = 1.0
        raw[ind["RSI14"] > rsi_sell] = 0.0
        target = raw.ffill().fillna(0.0)
    elif strategy == "MACD":
        target = (ind["MACD"] > ind["MACD_signal"]).astype(float)
    else:
        target = pd.Series(1.0, index=ind.index)
    return target.fillna(0.0), sig_result


def run_backtest(df: pd.DataFrame, strategy: str = "AI Score",
                 initial_capital: float = 10_000.0, commission: float = 0.0005,
                 slippage: float = 0.0002, fast: int = 20, slow: int = 50,
                 rsi_buy: int = 30, rsi_sell: int = 70,
                 buy: float = 62, sell: float = 38,
                 persona: str = "Balanced") -> dict:
    if df is None or df.empty or "Open" not in df.columns:
        return {}
    close = df["Close"].astype(float)
    open_ = df["Open"].astype(float)
    target, sig_result = _targets(df, strategy, fast, slow, rsi_buy, rsi_sell,
                                  buy, sell, persona)

    n = len(df)
    cash, shares = float(initial_capital), 0.0
    entry_idx = entry_price = None
    equity = np.zeros(n)
    position = np.zeros(n)
    trades: list[dict] = []

    for i in range(n):
        if i > 0 and np.isfinite(open_.iloc[i]) and open_.iloc[i] > 0:
            sig = float(target.iloc[i - 1])  # yesterday's signal
            px = float(open_.iloc[i]) * (1 + slippage)
            if sig >= 1 and shares <= 0:
                shares = cash * (1 - commission) / px
                cash = 0.0
                entry_idx, entry_price = i, px
            elif sig < 1 and shares > 0:
                cash = shares * px * (1 - commission)
                _log_trade(trades, df, entry_idx, entry_price, i, px,
                           shares, commission, slippage, "CLOSED")
                shares, entry_idx, entry_price = 0.0, None, None
        equity[i] = cash + shares * float(close.iloc[i])
        position[i] = 1.0 if shares > 0 else 0.0

    if shares > 0:
        px = float(close.iloc[-1]) * (1 - slippage)
        cash = shares * px * (1 - commission)
        _log_trade(trades, df, entry_idx, entry_price, n - 1, px,
                   shares, commission, slippage, "CLOSED (EOT)")
        equity[n - 1] = cash
        position[n - 1] = 0.0

    equity_s = pd.Series(equity, index=df.index, name="Strategy Equity")
    position_s = pd.Series(position, index=df.index, name="Position")
    trades_df = pd.DataFrame(trades)

    # Benchmark: buy at the first available open, hold to the end.
    first_open = open_.iloc[0]
    bh_shares = initial_capital * (1 - commission) / first_open if first_open > 0 else 0
    benchmark = pd.Series(bh_shares * close, index=df.index, name="Buy & Hold")

    return {
        "equity": equity_s,
        "benchmark": benchmark,
        "position": position_s,
        "target": target,
        "trades": trades_df,
        "metrics": _metrics(equity_s, benchmark, trades_df, position_s, df, initial_capital),
        "signal_result": sig_result,
        "strategy": strategy,
        "assumptions": {
            "initial_capital": initial_capital,
            "commission": commission,
            "slippage": slippage,
        },
    }


def _log_trade(trades, df, entry_idx, entry_price, exit_idx, exit_price,
               shares, commission, slippage, status):
    if entry_idx is None or entry_price is None:
        return
    entry_cost = entry_price * (1 + commission)
    exit_net = exit_price * (1 - commission)
    ret = (exit_net - entry_cost) / entry_cost
    trades.append({
        "#": len(trades) + 1,
        "Entry Date": df.index[entry_idx].strftime("%Y-%m-%d"),
        "Entry Price": round(entry_price, 4),
        "Exit Date": df.index[exit_idx].strftime("%Y-%m-%d"),
        "Exit Price": round(exit_price, 4),
        "Shares": round(shares, 4),
        "Hold (days)": int(exit_idx - entry_idx),
        "P&L ($)": round(shares * (exit_net - entry_cost), 2),
        "Return %": round(ret * 100, 2),
        "Status": status,
    })


def _metrics(equity: pd.Series, benchmark: pd.Series, trades: pd.DataFrame,
             position: pd.Series, df: pd.DataFrame, capital: float) -> dict:
    final = float(equity.iloc[-1])
    total_ret = final / capital - 1
    bench_ret = float(benchmark.iloc[-1]) / capital - 1
    days = (df.index[-1] - df.index[0]).days
    years = max(days / 365.25, 1 / 365.25)
    cagr = (final / capital) ** (1 / years) - 1 if final > 0 else -1.0

    rets = equity.pct_change().replace([np.inf, -np.inf], np.nan).dropna()
    vol = float(rets.std())
    sharpe = float(rets.mean() / vol * np.sqrt(252)) if vol > 0 else 0.0
    downside = rets[rets < 0]
    dvol = float(downside.std())
    sortino = float(rets.mean() / dvol * np.sqrt(252)) if dvol > 0 else 0.0

    curve = equity / equity.cummax() - 1
    max_dd = float(curve.min())
    calmar = float(cagr / abs(max_dd)) if max_dd < 0 else 0.0

    if trades.empty:
        win = pf = avg = best = worst = hold = 0.0
    else:
        r = trades["Return %"].astype(float)
        wins, losses = r[r > 0], r[r <= 0]
        win = float((r > 0).mean() * 100)
        pf = float(wins.sum() / abs(losses.sum())) if losses.sum() != 0 else np.inf
        avg, best, worst = float(r.mean()), float(r.max()), float(r.min())
        hold = float(trades["Hold (days)"].mean())

    return {
        "final_equity": final,
        "total_return_pct": total_ret * 100,
        "benchmark_return_pct": bench_ret * 100,
        "cagr_pct": cagr * 100,
        "sharpe": sharpe,
        "sortino": sortino,
        "max_drawdown_pct": max_dd * 100,
        "calmar": calmar,
        "win_rate_pct": win,
        "profit_factor": pf,
        "num_trades": int(len(trades)),
        "avg_trade_pct": avg,
        "best_trade_pct": best,
        "worst_trade_pct": worst,
        "avg_hold_days": hold,
        "exposure_pct": float(position.mean() * 100),
        "test_days": int(days),
    }


def compare_strategies(df: pd.DataFrame, **kwargs) -> pd.DataFrame:
    """Run every strategy on the same data for an apples-to-apples comparison."""
    rows = []
    for name in STRATEGIES:
        r = run_backtest(df, strategy=name, **kwargs)
        if not r:
            continue
        m = r["metrics"]
        rows.append({
            "Strategy": name,
            "Total Return %": round(m["total_return_pct"], 2),
            "CAGR %": round(m["cagr_pct"], 2),
            "Sharpe": round(m["sharpe"], 2),
            "Max DD %": round(m["max_drawdown_pct"], 2),
            "Win Rate %": round(m["win_rate_pct"], 1),
            "Trades": m["num_trades"],
        })
    return pd.DataFrame(rows)
