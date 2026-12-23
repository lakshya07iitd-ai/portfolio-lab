"""Red flags for one company: the rules of docs/design/Analyser-Plan.md section 5, limits from flags.toml.

"fact" flags state something true about the accounts. "watch" flags use untested limits: something to look
into, not proof of trouble. A flag that cannot be checked is "unknown", never "clear".
"""

from __future__ import annotations

import re
import tomllib
from importlib.resources import files

import pandas as pd

from ..data.indianapi import Company
from .metrics import KNOWN, NOT_MEANINGFUL, YEAR, ratios, show

LIMITS = tomllib.loads(files(__package__).joinpath("flags.toml").read_text())
RAISED, HIGH, CLEAR, UNKNOWN, EXEMPT = "LOOK", "HIGH", "clear", "unknown", "not applied"
COLUMNS = ["flag", "kind", "status", "evidence", "trial"]


def _exempt(c: Company, rule: dict) -> bool:
    return "exempt_industry" in rule and bool(re.search(rule["exempt_industry"], c.industry, re.I))


def _days_up(c: Company, column: str, rule: dict) -> tuple[str, str]:
    y, end = c.years, c.years.index[-1]
    if _exempt(c, rule):
        return EXEMPT, f"not useful for this industry ({c.industry})"
    days = {}
    for back in range(4):
        now, before = (end - b * YEAR + pd.offsets.MonthEnd(0) for b in (back, back + 1))
        if now not in y.index or before not in y.index or not y.revenue[now] > 0:
            return UNKNOWN, "needs five year-ends in a row"
        days[back] = 365 * (y.at[now, column] + y.at[before, column]) / 2 / y.revenue[now]
    if pd.isna(list(days.values())).any():
        return UNKNOWN, "a year's figure is missing"
    usual = float(pd.Series([days[1], days[2], days[3]]).median())
    up = days[0] - usual >= rule["rise_days"] and days[0] > usual * (1 + rule["rise_percent"] / 100)
    return RAISED if up else CLEAR, f"{days[0]:.0f} days; {usual:.0f} is usual for the 3 years before"


NO_INTEREST_DATA, NO_CASH_DATA = "interest or profit figures missing", "cash flow or profit figures missing"


def check(c: Company, opinion: str | None = None, table: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per flag. `opinion` is the auditor's statement in the company's own yearly filing, if held.

    `table` is the result of ratios(c), for a caller that already has it.
    """
    facts, watch = LIMITS["facts"], LIMITS["watch"]
    y, end = c.years, c.years.index[-1]
    now = y.loc[end]
    r = (ratios(c) if table is None else table).set_index(["metric", "period"])
    out: list[tuple] = []

    def add(flag: str, kind: str, status: str, evidence: str, trial: bool | None = None) -> None:
        out.append((flag, kind, status, evidence, trial))

    def ratio(name: str, unit: str = "x") -> tuple[float, str, str]:
        v = r.loc[(name, end)]
        return v.value, v.why, show(v.value, v.why, unit)

    # facts
    cover, why, text = ratio("Interest cover (approx.)")
    no_interest = why == NOT_MEANINGFUL
    status = UNKNOWN if why and not no_interest else RAISED if cover < facts["cover_below"] else CLEAR
    add(
        "Profit does not cover interest",
        "fact",
        status,
        "no interest paid" if no_interest else NO_INTEREST_DATA if why else f"cover {text}",
    )

    equity = [now.equity_owners, now.equity_owners + now.equity_minority]
    status = UNKNOWN if pd.isna(equity).any() else RAISED if min(equity) <= facts["equity_at_or_below"] else CLEAR
    add(
        "Negative equity",
        "fact",
        status,
        f"owners' equity Rs {equity[0]:,.0f} crore" if status != UNKNOWN else "owners' equity missing",
    )

    n = facts["cash_drain_years"]
    ends = [end - b * YEAR + pd.offsets.MonthEnd(0) for b in range(n)]
    last = y.reindex(ends)
    left = last.cfo - last.interest_paid
    if left.isna().any() or last.profit.isna().any():
        add("Cash drain", "fact", UNKNOWN, NO_CASH_DATA)
    else:
        drain = (left < 0).all() and last.profit.sum() > 0
        add(
            "Cash drain",
            "fact",
            RAISED if drain else CLEAR,
            "operating cash after interest, Rs crore, latest year first: " + ", ".join(f"{v:,.0f}" for v in left),
        )

    said = (opinion or "").strip().lower()
    status = CLEAR if said == "declaration of unmodified opinion" else RAISED if "impact of audit" in said else UNKNOWN
    add("Modified audit opinion", "fact", status, opinion if said else "no yearly filing held")
    add(
        "Auditor resigned, default, going concern",
        "fact",
        UNKNOWN,
        "not in this data: check the annual report and news",
    )
    add("Data problem", "fact", RAISED if c.warnings else CLEAR, " ".join(c.warnings) or "the accounts add up")

    # things to look into
    rule = watch["cash_conversion"]
    conversion, why, text = ratio("Cash conversion, 3 years")
    three = y.profit.reindex([end - b * YEAR + pd.offsets.MonthEnd(0) for b in range(3)])
    if why == NOT_MEANINGFUL or (three.notna().all() and (three > 0).sum() < rule["profitable_years"]):
        weak, evidence = EXEMPT, "too many loss years for this test"
    else:
        weak = UNKNOWN if why else RAISED if conversion < rule["below"] else CLEAR
        evidence = NO_CASH_DATA if why else f"{text} of profit became operating cash over 3 years"
    add(
        "Weak cash conversion",
        "watch",
        weak,
        evidence,
        conversion < rule["trial_below"] if weak in (RAISED, CLEAR) else None,
    )

    accrual, why, text = ratio("Accrual gap", "%")
    status = UNKNOWN if why else CLEAR
    if not why and accrual > watch["accrual_gap"]["above_percent"]:
        status = {RAISED: RAISED, UNKNOWN: UNKNOWN}.get(weak, CLEAR)
        text += " (above the limit, but counts only with weak cash conversion)" if status == CLEAR else ""
    add("High accrual gap", "watch", status, NO_CASH_DATA if why else text)

    add("Receivable days up", "watch", *_days_up(c, "receivables", watch["receivable_days"]))
    add("Inventory days up", "watch", *_days_up(c, "inventory", watch["inventory_days"]))

    rule = watch["cover"]
    cover, why, text = ratio("Interest cover (approx.)")
    if why:
        add(
            "Thin interest cover",
            "watch",
            CLEAR if no_interest else UNKNOWN,
            "no interest paid" if no_interest else NO_INTEREST_DATA,
        )
    else:
        thin = facts["cover_below"] <= cover < rule["below"]
        note = " (see the first flag)" if cover < facts["cover_below"] else ""
        status = EXEMPT if note else RAISED if thin else CLEAR
        add("Thin interest cover", "watch", status, f"cover {text}{note}", bool(cover < rule["trial_below"]))

    rule = watch["net_debt_to_ebitda"]
    debt, why, text = ratio("Net debt / EBITDA")
    if _exempt(c, rule):
        add("High debt", "watch", EXEMPT, f"{text}; the limit does not suit this industry ({c.industry})")
    elif why == NOT_MEANINGFUL:
        owes = now.debt > now.cash
        add("High debt", "watch", HIGH if owes else CLEAR, "net debt with no EBITDA" if owes else "no net debt")
    else:
        status = UNKNOWN if why else HIGH if debt > rule["high_above"] else RAISED if debt > rule["above"] else CLEAR
        add("High debt", "watch", status, "debt or profit figures missing" if why else f"net debt is {text} EBITDA")
    add("Pledged shares", "watch", UNKNOWN, "not in this data: see the shareholding filing")
    table = pd.DataFrame(out, columns=COLUMNS)
    if c.symbol in KNOWN["owns_a_lender"]:
        lending = table.flag.isin(["Cash drain", "Weak cash conversion", "High accrual gap", "High debt"])
        table.loc[lending & table.status.isin([RAISED, HIGH]), "evidence"] += "; includes its lending business"
    return table
