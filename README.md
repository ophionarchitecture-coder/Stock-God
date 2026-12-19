# 👑 Stock God

A Python + Streamlit market terminal built on **real** free market data (Yahoo Finance via `yfinance`).
Every number on screen is computed from the actual downloaded OHLCV series — including the trade log,
equity curves, forward-return studies, and risk metrics. No fabricated predictions.

## Run it

```bash
cd C:\Users\HomePC\stock
pip install -r requirements.txt
python -m streamlit run app.py
```

(`python -m streamlit ...` avoids PATH issues on Windows where the `streamlit` script
is installed outside PATH.) Then open http://localhost:8501.

## What's inside

| Page | What it does |
|---|---|
| **app.py** — Command Center | Live watchlist quotes with sparklines, index/VIX/TNX pulse, quick God Score, accurate US market clock (America/New_York, DST-aware), watchlist management. |
| **1_AI_Advisor** | Weighted "God Score" (0–100) with BUY/HOLD/SELL, factor-by-factor contribution table, price/SMA/Bollinger/RSI/MACD charts, and a historical forward-return study that shows how the same signals actually performed. |
| **2_Backtester** | Causal strategy engine (AI Score, SMA crossover, RSI reversion, MACD, buy & hold) with next-bar-open execution, full trade log, equity curve, drawdown, and 15+ metrics. Includes a side-by-side strategy comparison on identical data. |
| **3_Portfolio** | Local portfolio saved to `data/portfolio.csv`, valued at live quotes with P&L, allocation pie, and per-position P&L. |
| **4_Data_Explorer** | Pull the full historical tape, integrity checks, raw OHLCV table + CSV download, candlestick chart, monthly returns heatmap, and return distribution. For NGX it also charts the full adjusted-close history. |
| **5_Deep_Dive** | **Who is paying you and how the business makes money** (company description, sector, P/E, market cap, staff), a plain-English **why this stock** explanation built from real factor scores and price CAGR, **dividend profile** (annual per share, yield, frequency, payout ratio, ex/record/pay dates and full payment history), and an **investment calculator**: how much your money buys, cash left over, projected price/dividend returns over 1–10 years, with optional dividend reinvestment. |
| **6_NGX_Picks** | Search **all 142 NGX-listed companies by name or symbol**, screen the market by capitalisation, and get ranked ideas with **type** (industry + dividend/growth), **why**, **how much** to invest, **how long** to hold, **expected return** scenarios, and **how dividends are paid and how much you would receive**. |
| **7_Compare** | Compare any two stocks side by side — even one US and one NGX name — on a currency-neutral indexed chart, with real stats per stock and a naira/dollar converter. |
| **8_Alerts** | Set price or God Score alerts per market, check them against real quotes, and optionally send triggered alerts to Telegram. Stored locally in `data/alerts.json`. |

## 🇳🇬 Nigeria / NGX support

Use the **Market** switch in the sidebar on every page: **🇺🇸 US / Global** or **🇳🇬 Nigeria (NGX)**.
Switching markets swaps ticker search, watchlists, defaults, the market clock and the currency symbol.

| | US / Global | Nigeria / NGX |
|---|---|---|
| Data source | Yahoo Finance (`yfinance`) | StockAnalysis public NGX feed (S&P Global Market Intelligence) — **no API key** |
| Exchange clock | `America/New_York`, 09:30–16:00 ET | `Africa/Lagos`, 10:00–14:20 WAT |
| Currency | USD ($) | NGN (₦) |
| History | up to `max`, intraday available | ~5 years of real daily OHLCV; full adjusted-close history since listing; weekly/monthly bars aggregated from daily |

Ticker search covers **all 142 NGX-listed companies by company name or symbol** (e.g. "Dangote", "Zenith", "bank"). Popular symbols are also preloaded: `DANGCEM`, `GTCO`, `ZENITHBANK`, `MTNN`, `BUACEMENT`, `BUAFOODS`, `FIRSTHOLDCO`, `UBA`, `NESTLE`, `SEPLAT`, `NGXGROUP`, `NB`, `INTBREW`, `OANDO`, `NEM`, `AIICO`. Type a company name in the ticker box to search.

The portfolio CSV carries a `Market` column so US and NGX holdings never mix currencies; each page shows only the selected market's positions. Your market choice is bound to the URL automatically, so it survives a refresh and can be shared.

## 🧠 Deep Dive: dividends and your return

The Deep Dive page answers, using only published data:

- **Who pays you** — the company itself, through its registrar/transfer agent, out of profits; your broker credits the cash.
- **How it makes money** — the company's own business description from its data profile (plus sector, industry, P/E, market cap, employees).
- **Why this stock** — the God Score factor readings, the real 5-year price CAGR, volatility, drawdown, dividend yield and valuation, written out in plain English.
- **How dividends pay** — annual amount per share, yield, frequency, payout ratio, last ex/record/pay dates, the full real payment history and a yearly dividend chart, plus an explanation of what ex-date and pay date mean for you.
- **What your money could do** — enter the amount you want to invest and your available cash; the app shows how many whole shares you can buy (with commission), leftover cash, and projected value/ROI over 1–10 years using a growth assumption that defaults to the **actual historical CAGR**. Dividends can be included and optionally reinvested. This is a scenario, not a forecast.

Dividend data sources: `yfinance` dividends + company info (US); StockAnalysis NGX dividend endpoint (Nigeria, no key).

## Why the numbers are "real proof"

- **Accurate time:** market status uses `zoneinfo("America/New_York")` with real exchange hours (09:30–16:00 ET, weekdays). Every dataset prints the timestamp of its last real bar.
- **No lookahead:** indicators are causal; a signal formed at bar `t` is executed at bar `t+1`'s open. Commission and slippage are applied to both sides.
- **Trade-level evidence:** the backtester records entry/exit dates, prices, share counts, holding periods, and P&L for every trade. Metrics are derived from that log.
- **Signal study:** the advisor computes forward returns (`Close(t+h)/Close(t)-1`) grouped by the signal issued at `t`, including sample sizes and win rates — so you can see when a rule worked and when it didn't.

## Honest limitations

- Yahoo's free feed can be delayed ~15–20 minutes; historical bars are end-of-day. The UI discloses this.
- `auto_adjust=True` means OHLC are split/dividend-adjusted — appropriate for total-return style backtests, but not identical to raw exchange prints.
- Free-tier intraday history is capped (1h ≈ 730 days; 30m/15m ≈ 60 days). The app auto-caps requests.
- Overlapping forward-return windows and small samples can exaggerate apparent performance. That's why sample counts are displayed.
- This is educational software, **not financial advice**.

## Publish to GitHub

The repository is initialized locally and `data/portfolio.csv` (your personal holdings) is
ignored, along with caches and secrets. To publish:

```bash
git remote add origin https://github.com/<your-username>/<your-repo>.git
git branch -M main
git push -u origin main
```

Anyone cloning can then run:

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

No API keys are required — both market data sources are free/keyless.

## Project layout

```
app.py                 dashboard
core/data.py           yfinance access, caching, market clock
core/indicators.py     causal technical indicators
core/signals.py        God Score engine + signal performance study
core/backtest.py       backtesting engine and metrics
core/ui.py             shared Streamlit styling/helpers
pages/                 feature pages
data/portfolio.csv     created when you add your first position
```
