"""Alerts — price and God Score alerts, checked against real market data."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import requests
import streamlit as st
import pandas as pd

from core import auth
from core import data as d
from core import signals as sg
from core import ui

st.set_page_config(page_title="Alerts — Stock God", page_icon="🔔", layout="wide")
ui.apply_theme()
st.sidebar.markdown("## 👑 Stock God")
market = ui.market_selector()
ui.market_banner()
ui.page_header("Alerts", "Set price or God Score alerts. They are checked whenever the app runs.",
               "🔔")

ROOT = Path(__file__).resolve().parents[1]
ALERTS_PATH = auth.user_dir() / "alerts.json"


def load_alerts() -> list[dict]:
    if not ALERTS_PATH.exists():
        return []
    try:
        return json.loads(ALERTS_PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_alerts(alerts: list[dict]) -> None:
    ALERTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    ALERTS_PATH.write_text(json.dumps(alerts, indent=2), encoding="utf-8")


if "alerts" not in st.session_state:
    st.session_state["alerts"] = load_alerts()
alerts = st.session_state["alerts"]

with st.expander("Add an alert", expanded=not alerts):
    c1, c2, c3, c4 = st.columns([2, 1, 2, 2])
    with c1:
        ticker = ui.ticker_input("alert_t", default={"US": "AAPL", "NGX": "DANGCEM"})
    with c2:
        condition = st.selectbox("Condition", ["Price above", "Price below",
                                               "God score above", "God score below"])
    with c3:
        threshold = st.number_input("Threshold", 0.0, 1e9, 100.0, step=1.0)
    with c4:
        note = st.text_input("Note (optional)", placeholder="why you set this")
    if st.button("Add alert", width="stretch"):
        alerts.append({"market": market, "ticker": ticker.strip().upper(),
                       "condition": condition, "threshold": float(threshold), "note": note})
        save_alerts(alerts)
        st.rerun()

if not alerts:
    st.info("No alerts yet. Add one above.")
    st.stop()

if st.button("Check all alerts now"):
    st.session_state["checked"] = True

results = []
for a in alerts:
    hist = d.get_history(a["ticker"], period="2y", interval="1d", market=a["market"])
    price = float(hist["Close"].iloc[-1]) if not hist.empty else np.nan
    score = sg.compute_signals(hist)["latest_score"] if len(hist) >= 30 else np.nan
    metric = price if a["condition"].startswith("Price") else score
    above = a["condition"].endswith("above")
    hit = bool(np.isfinite(metric) and ((metric >= a["threshold"]) if above else (metric <= a["threshold"])))
    results.append({**a, "Current": metric, "Hit": hit,
                    "As of": d.data_as_of(hist) if not hist.empty else "no data"})

res_df = pd.DataFrame(results)
cur = {"US": d.MARKETS["US"]["symbol"], "NGX": d.MARKETS["NGX"]["symbol"]}
show = res_df.copy()
show["Threshold"] = [f"{cur[m]}{t:,.2f}" for m, t in zip(show["market"], show["threshold"])]
show["Current"] = [f"{cur[m]}{v:,.2f}" if np.isfinite(v) else "—"
                   for m, v in zip(show["market"], show["Current"])]
show["Status"] = ["🔔 TRIGGERED" if h else "waiting" for h in show["Hit"]]
show["Market"] = show["market"]
st.dataframe(show[["Market", "ticker", "condition", "Threshold", "Current", "Status", "note", "As of"]],
             hide_index=True)

hit_alerts = res_df[res_df["Hit"]]
st.caption(f"{len(hit_alerts)} of {len(res_df)} alerts are triggered right now. "
           "Alerts are evaluated only while the app is running.")

with st.expander("Send triggered alerts to Telegram"):
    st.caption("Create a bot with @BotFather, then paste its token and your chat id. "
               "Credentials are kept in this session only.")
    t1, t2 = st.columns(2)
    with t1:
        token = st.text_input("Bot token", type="password")
    with t2:
        chat_id = st.text_input("Chat ID")
    if st.button("Send triggered alerts", disabled=hit_alerts.empty):
        if not token or not chat_id:
            st.error("Enter both the bot token and the chat id.")
        else:
            lines = [f"🔔 {r['ticker']} ({r['market']}): {r['condition']} {r['threshold']:,.2f} "
                     f"(now {r['Current']:,.2f})" for _, r in hit_alerts.iterrows()]
            try:
                resp = requests.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    data={"chat_id": chat_id, "text": "Stock God alerts\n" + "\n".join(lines)},
                    timeout=20,
                )
                if resp.ok:
                    st.success("Sent to Telegram.")
                else:
                    st.error(f"Telegram responded {resp.status_code}: {resp.text[:200]}")
            except Exception as exc:
                st.error(f"Could not reach Telegram: {exc}")

with st.expander("Delete alerts"):
    options = [f"{i}: {a['ticker']} {a['condition']} {a['threshold']:,.2f}" for i, a in enumerate(alerts)]
    chosen = st.selectbox("Alert", options)
    if st.button("Delete selected"):
        del alerts[int(chosen.split(":")[0])]
        save_alerts(alerts)
        st.rerun()

ui.disclaimer("Alerts are stored locally in data/alerts.json and only fire while the app is running.")
