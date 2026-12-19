"""Trading platform profiles: published minimum investment per market.

Minimums are what each platform publishes publicly (checked December 2026) and
change often; the UI always lets you override them with your own value.
"""

from __future__ import annotations

PLATFORMS = {
    "Bamboo": {"NGX": 5000.0, "US": 2.0,
               "note": "Bamboo: ₦5,000 for NGX stocks, $2 for fractional US stocks."},
    "Trove": {"NGX": 1000.0, "US": 10.0,
              "note": "Trove: from ₦1,000 for NGX, $10 for US."},
    "Hisa (Chaka)": {"NGX": 2000.0, "US": 1.0,
                     "note": "Hisa/Chaka: from about ₦2,000 for NGX, $1 for US."},
    "Cowrywise": {"NGX": 100.0, "US": None,
                  "note": "Cowrywise: from ₦100 (funds and stocks)."},
    "Risevest": {"NGX": None, "US": 1.0,
                 "note": "Risevest: from $1 for US portfolios."},
    "Traditional broker": {"NGX": None, "US": None,
                           "note": "Traditional NGX broker: minimums vary by broker."},
    "Other / custom": {"NGX": None, "US": None,
                       "note": "Enter your platform's minimum yourself."},
}

DEFAULT_PLATFORM = "Bamboo"


def minimum(platform: str, market: str) -> float | None:
    return (PLATFORMS.get(platform, {}) or {}).get(market)


def note(platform: str) -> str:
    return (PLATFORMS.get(platform, {}) or {}).get("note", "")
