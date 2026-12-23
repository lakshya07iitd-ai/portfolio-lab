"""Buy / Hold / Sell from two things only: red flags and where the price stands against its 200-day average.

The owner asked for this mark on 23 Dec 2026 for private use. The rule was committed before it was tested.
It knows nothing about valuation, news or the owner's needs, and must not be shown to other people.
"""

from __future__ import annotations

import pandas as pd

from .flags import HIGH, RAISED, UNKNOWN

BUY, HOLD, SELL, NONE = "Buy", "Hold", "Sell", "No mark"
ALWAYS_UNKNOWN = 3  # audit opinion, auditor events and pledged shares are not in this source
WEEKS = 40  # a 200-day average needs about 40 weeks of prices


def business_flags(flags: list[dict]) -> list[str]:
    """Raised flags that speak about the business: not data problems, not debt that belongs to an in-group lender."""
    return [
        f["flag"]
        for f in flags
        if f["status"] in (RAISED, HIGH) and f["flag"] != "Data problem" and "lending business" not in f["evidence"]
    ]


def mark(flags: list[dict], prices: pd.DataFrame | None) -> dict:
    """Above the average with no flag: Buy. Below it with a flag: Sell. Anything else: Hold."""
    if prices is None or len(prices) < WEEKS or prices[["close", "average"]].iloc[-1].isna().any():
        return {"word": NONE, "why": "Less than 200 trading days of prices."}
    above = prices.close.iloc[-1] > prices.average.iloc[-1]
    raised = business_flags(flags)
    word = BUY if above and not raised else SELL if raised and not above else HOLD
    side = "above" if above else "below"
    count = "no red flag" if not raised else "1 red flag" if len(raised) == 1 else f"{len(raised)} red flags"
    why = f"Price is {side} its 200-day average, with {count}."
    missing = sum(f["status"] == UNKNOWN for f in flags)
    if missing > ALWAYS_UNKNOWN:
        why += f" But {missing} of {len(flags)} checks could not be done, so a problem may be hidden."
    return {"word": word, "why": why}
