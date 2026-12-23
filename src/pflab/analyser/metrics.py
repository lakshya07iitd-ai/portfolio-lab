"""The ratios of docs/design/Analyser-Plan.md section 4, from yearly and quarterly accounts in Rs crore.

A number that cannot be worked out is NaN with a reason: "unknown" (data missing) or "not meaningful"
(for example a zero or negative denominator). It is never replaced by zero.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pandas as pd

from ..data.indianapi import Company

YEAR = pd.DateOffset(years=1)
UNKNOWN, NOT_MEANINGFUL = "unknown", "not meaningful"

# name: (unit, headline?) in display order
METRICS = {
    "ROCE": ("%", True),
    "Cash conversion, 3 years": ("x", True),
    "Interest cover (approx.)": ("x", True),
    "Net debt / EBITDA": ("x", True),
    "Cash left after capex and interest": ("cr", True),
    "EV / EBIT": ("x", True),
    "EBIT margin": ("%", True),
    "Revenue growth": ("%", True),
    "Receivable days": ("days", True),
    "P/E": ("x", True),
    "Revenue growth, 3 years a year": ("%", False),
    "Profit growth": ("%", False),
    "EBITDA margin": ("%", False),
    "Net margin": ("%", False),
    "ROE": ("%", False),
    "Debt / equity": ("x", False),
    "Net debt / EBITDA, less short-term investments": ("x", False),
    "Cash left after capex and interest, 3 years": ("cr", False),
    "Accrual gap": ("%", False),
    "Inventory days, on sales": ("days", False),
    "Current ratio": ("x", False),
    "P/B": ("x", False),
}
KNOWN = tomllib.loads(Path(__file__).with_name("companies.toml").read_text(encoding="utf-8"))
LATEST = "latest"  # price ratios: last four quarters if available, else the last full year


def _div(a: float, b: float, times: float = 1.0) -> tuple[float, str]:
    if pd.isna(a) or pd.isna(b):
        return float("nan"), UNKNOWN
    if b <= 0:
        return float("nan"), NOT_MEANINGFUL
    return times * a / b, ""


def _value(x: float) -> tuple[float, str]:
    return x, UNKNOWN if pd.isna(x) else ""


def _growth(now: float, before: float, years: int = 1) -> tuple[float, str]:
    if pd.isna(now) or pd.isna(before):
        return float("nan"), UNKNOWN
    if before <= 0 or now <= 0:
        return float("nan"), NOT_MEANINGFUL  # to or from a loss: a percentage would mislead
    return 100 * ((now / before) ** (1 / years) - 1), ""


def _year(rows: dict, blank: tuple, q: pd.DataFrame, end: pd.Timestamp) -> dict[str, tuple[float, str]]:
    """`rows` holds the yearly accounts by year end, as plain tuples: far faster to read than a table."""

    def at(back: int) -> tuple:
        return rows.get(end - back * YEAR + pd.offsets.MonthEnd(0), blank)

    now, prev = at(0), at(1)
    three = [now, prev, at(2)]

    def average(col: str) -> float:
        # the March quarter matches the filing better than the yearly page does; never mix the two in one average
        ends = [end, end - YEAR + pd.offsets.MonthEnd(0)]
        if col in ("receivables", "inventory") and all(d in q.index and pd.notna(q.at[d, col]) for d in ends):
            return q.loc[ends, col].mean()
        return (getattr(now, col) + getattr(prev, col)) / 2

    ebitda = now.ebit + now.depreciation
    net_debt = now.debt - now.cash
    left = [r.cfo - abs(r.capex) - r.interest_paid for r in three]
    capital = [r.equity_owners + r.equity_minority + r.debt for r in (now, prev)]
    cover = _div(now.ebit, now.interest_paid)
    if now.interest_paid == 0 and now.debt > 0:
        cover = float("nan"), UNKNOWN  # debt but no interest line
    return {
        "ROCE": _div(now.ebit, sum(capital) / 2, 100),
        "Cash conversion, 3 years": _div(sum(r.cfo for r in three), sum(r.profit for r in three)),
        "Interest cover (approx.)": cover,
        "Net debt / EBITDA": _div(net_debt, ebitda),
        "Cash left after capex and interest": _value(left[0]),
        "EBIT margin": _div(now.ebit, now.revenue, 100),
        "Revenue growth": _growth(now.revenue, prev.revenue),
        "Receivable days": _div(average("receivables"), now.revenue, 365),
        "Revenue growth, 3 years a year": _growth(now.revenue, at(3).revenue, 3),
        "Profit growth": _growth(now.owners_profit, prev.owners_profit),
        "EBITDA margin": _div(ebitda, now.revenue, 100),
        "Net margin": _div(now.profit, now.revenue, 100),
        "ROE": _div(now.owners_profit, (now.equity_owners + prev.equity_owners) / 2, 100),
        "Debt / equity": _div(now.debt, now.equity_owners + now.equity_minority),
        "Net debt / EBITDA, less short-term investments": _div(net_debt - now.short_investments, ebitda),
        "Cash left after capex and interest, 3 years": _value(sum(left)),
        "Accrual gap": _div(now.profit - now.cfo, (now.assets + prev.assets) / 2, 100),
        "Inventory days, on sales": _div(average("inventory"), now.revenue, 365),
        "Current ratio": _div(now.current_assets, now.current_liabilities),
    }


INCOME = ["ebit", "owners_profit", "one_offs"]


def last_twelve_months(c: Company) -> tuple[pd.Series, str]:
    """EBIT, owners' profit and one-offs of the last four quarters; the last full year if a quarter is missing."""
    q = c.quarters
    if len(q):
        ends = [(q.index[-1] - pd.DateOffset(months=3 * i)) + pd.offsets.MonthEnd(0) for i in range(4)]
        if q.index[-1] > c.years.index[-1] and all(e in q.index for e in ends):
            four = q.loc[ends, INCOME].sum(skipna=False)
            if four[["ebit", "owners_profit"]].notna().all():
                return four, f"four quarters to {q.index[-1]:%b %Y}"
    return c.years.iloc[-1][INCOME], f"year to {c.years.index[-1]:%b %Y}"


def ratios(c: Company) -> pd.DataFrame:
    """Long table: metric, period (year end or "latest"), value, why (empty when there is a value)."""
    years = list(c.years.itertuples(index=False))
    by_end = dict(zip(c.years.index, years, strict=True))
    blank = years[0]._make([float("nan")] * len(c.years.columns))
    rows = [(m, end, *v) for end in c.years.index for m, v in _year(by_end, blank, c.quarters, end).items()]
    income, _ = last_twelve_months(c)
    sheets = pd.concat([c.years, c.quarters]).sort_index(kind="stable").dropna(subset=["debt", "cash", "equity_owners"])
    b = sheets.iloc[-1] if len(sheets) else pd.Series(float("nan"), index=c.years.columns)
    pe = _div(c.market_cap, income.owners_profit)
    if income.owners_profit > 0 >= income.owners_profit + income.one_offs:
        pe = float("nan"), NOT_MEANINGFUL  # the profit is a one-off gain (one-offs are before tax; a gain is negative)
    ev = c.market_cap + b.debt + b.equity_minority - b.cash
    rows += [
        ("EV / EBIT", LATEST, *_div(ev, income.ebit)),
        ("P/E", LATEST, *pe),
        ("P/B", LATEST, *_div(c.market_cap, b.equity_owners)),
    ]
    return pd.DataFrame(rows, columns=["metric", "period", "value", "why"])


def context(c: Company) -> list[str]:
    """What to know about this company before reading its figures."""
    out = [k["text"].format(k[c.symbol]) for k in KNOWN.values() if c.symbol in k]
    income, when = last_twelve_months(c)
    if abs(income.one_offs) > 0.2 * abs(income.owners_profit):
        result = "Loss" if income.owners_profit < 0 else "Profit"
        kind = "gains" if income.one_offs < 0 else "losses"
        out.append(
            f"{result} of Rs {abs(income.owners_profit):,.0f} crore for the {when} includes one-off {kind} of "
            f"Rs {abs(income.one_offs):,.0f} crore before tax, so P/E is a poor guide."
        )
    return out


def notes(c: Company) -> list[str]:
    """Limits of these figures for this company, in plain words."""
    out = [f"P/E and EV / EBIT use the {last_twelve_months(c)[1]}."]
    both = c.years.index.intersection(c.quarters.index)
    for col, name in (("receivables", "Receivable"), ("inventory", "Inventory")):
        a, b = c.years.loc[both, col], c.quarters.loc[both, col]
        if len(both) and ((a - b).abs() > 0.05 * b.abs()).any():
            first = both[b.notna()].min()
            out.append(
                f"{name} days up to the year to {first:%b %Y} use a wider definition: do not compare with later years."
            )
    year = c.years.index[-1]
    ends = [(year - pd.DateOffset(months=3 * i)) + pd.offsets.MonthEnd(0) for i in range(4)]
    if all(e in c.quarters.index for e in ends):
        total, y = c.quarters.loc[ends, "ebit"].sum(skipna=False), c.years.ebit.iloc[-1]
        if abs(total - y) > 0.05 * abs(y):
            out.append(f"EBIT is {y:,.0f} for the year but {total:,.0f} over its four quarters: treat it with care.")
    return out


def show(value: float, why: str, unit: str) -> str:
    if why:
        return "n.m." if why == NOT_MEANINGFUL else "unknown"
    value = round(value, 2 if unit == "x" else 1 if unit == "%" else 0) + 0.0  # +0.0 turns -0.0 into 0.0
    return {"%": f"{value:.1f}%", "x": f"{value:.2f}x", "days": f"{value:.0f}", "cr": f"{value:,.0f}"}[unit]


def table(c: Company, headline: bool, years: int = 5) -> pd.DataFrame:
    """Metrics down, years across, as text."""
    r = ratios(c)
    r["text"] = [show(v, w, METRICS[m][0]) for m, v, w in zip(r.metric, r.value, r.why, strict=True)]
    r["column"] = [p if p == LATEST else f"{p:%b %Y}" for p in r.period]
    keep = [f"{e:%b %Y}" for e in c.years.index[-years:]] + [LATEST]
    names = [m for m, (_, h) in METRICS.items() if h == headline]
    return r.pivot(index="metric", columns="column", values="text").reindex(index=names, columns=keep).fillna("")
