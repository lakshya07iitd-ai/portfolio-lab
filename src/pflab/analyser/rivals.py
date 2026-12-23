"""Compares each company with its rivals, and finds which other shares moved with it.

Groups are kept by hand in rivals.toml; a company in none of them gets its rivals from finder.py. Each figure is
set against the median of the rivals, leaving the company itself out. Works on the saved company data, so every
company in a group must be saved first.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pandas as pd

from . import finder
from .mark import business_flags

HERE = Path(__file__)
MAP = tomllib.loads(HERE.with_name("rivals.toml").read_text(encoding="utf-8"))
ABOUT = tomllib.loads(HERE.with_name("about.toml").read_text(encoding="utf-8"))
GROUP = {s: g for g, members in MAP["groups"].items() for s in members}

# figure: +1 more is better, -1 less is better, 0 neither
FIGURES = {
    "ROCE": 1,
    "EBIT margin": 1,
    "Revenue growth, 3 years a year": 1,
    "Cash conversion, 3 years": 1,
    "Net debt / EBITDA": -1,
    "P/E": 0,
}
SAME = 0.05  # within 5% of the rivals' median counts as level
WEEKS = 52  # shortest shared history for a correlation


def _latest(d: dict) -> dict[str, float | None]:
    return {r["name"]: r["values"][-1]["value"] if r["values"] else None for r in d["ratios"]}


def _against(value: float | None, others: list[float], better: int) -> tuple[float | None, str]:
    if not others:
        return None, ""
    middle = float(pd.Series(others).median())
    if value is None:
        return middle, ""
    if abs(value - middle) <= SAME * abs(middle) or (better < 0 and max(value, middle) <= 0):  # both have net cash
        return middle, "level"
    more = value > middle
    return middle, ("higher" if more else "lower") if not better else "ahead" if more == (better > 0) else "behind"


def _weak(d: dict) -> list[str]:
    """Where the accounts look weak now, in sentences built from the figures."""
    out = []
    ratio = {r["name"]: [v["value"] for v in r["values"]] for r in d["ratios"]}
    flags = business_flags(d["flags"])
    if flags:
        out.append(f"Red flags: {', '.join(f.lower() for f in flags)}.")
    for name, what in (("Revenue growth", "Sales"), ("Profit growth", "Profit")):
        v = ratio[name][-1] if ratio[name] else None
        if v is not None and v < 0:
            out.append(f"{what} fell {-v:.1f}% in the last full year.")
    if d["accounts"]["profit"][-1] is not None and d["accounts"]["profit"][-1] < 0:
        out.append("It made a loss in the last full year.")
    margin = ratio["EBIT margin"]
    if len(margin) > 3 and None not in (margin[-1], margin[-4]) and margin[-4] - margin[-1] > 1:
        out.append(f"Operating margin slipped from {margin[-4]:.1f}% to {margin[-1]:.1f}% in three years.")
    behind = [f["name"] for f in d["rivals"]["figures"] if f["result"] == "behind"]
    if len(behind) >= 3:
        out.append(f"It is behind its rivals on {len(behind)} of 5 measures.")
    change = d["price_change"].get("1 year")
    if change is not None and change < -15:
        out.append(f"The share price is down {-change:.0f}% in a year.")
    return out[:4]


def unwritten(symbols: list[str]) -> dict[str, list[str]]:
    """What still has to be written by hand for these companies: an overview, and a place in rivals.toml."""
    return {
        "overview (about.toml)": [s for s in symbols if s not in ABOUT],
        "rival group (rivals.toml)": [s for s in symbols if s not in GROUP and s not in MAP["alone"]],
    }


def add(docs: list[dict]) -> None:
    """Fill in "rivals", "moves", "about" and "weak" for every company."""
    by = {d["symbol"]: d for d in docs}
    latest = {s: _latest(d) for s, d in by.items()}
    close = pd.DataFrame(
        {
            s: pd.Series(d["prices"]["close"], index=d["prices"]["dates"], dtype=float)
            for s, d in by.items()
            if d["prices"]
        }
    ).sort_index()
    together = close.pct_change(fill_method=None).corr(min_periods=WEEKS)
    unsorted = [s for s in by if s not in GROUP and s not in MAP["alone"]]
    found = finder.find(docs) if unsorted else {}
    for s, d in by.items():
        group = GROUP.get(s)
        others = [o for o in MAP["groups"].get(group, []) if o != s and o in by]
        picks = found[s] if s in unsorted else []
        others += [p["symbol"] for p in picks]
        nobody = "" if picks else "No saved company is close enough."
        figures = []
        for name, better in FIGURES.items():
            values = [latest[o][name] for o in others if latest[o][name] is not None]
            middle, result = _against(latest[s][name], values, better)
            figures.append({"name": name, "middle": middle, "result": result})
        corr = together[s].drop(s).dropna().sort_values() if s in together else pd.Series(dtype=float)
        d["rivals"] = {
            "group": group,
            "symbols": others,
            "figures": figures,
            "picks": picks,
            "note": MAP["note"].get(group, "") if group else MAP["alone"].get(s, nobody),
        }
        d["moves"] = {
            "rivals": {o: round(float(corr[o]), 2) for o in others if o in corr},
            "least": [[o, round(float(v), 2)] for o, v in corr.head(3).items()],
        }
        d["about"] = dict(zip(("does", "future", "people"), ABOUT[s], strict=True)) if s in ABOUT else None
        d["weak"] = _weak(d)
