"""Company accounts and latest price from indianapi.in (owner's free key, private use).

A snapshot of today, not history as it was known: the response has no usable filing dates, and per-share
figures are restated for later splits. Backtests must never use it. Money is in Rs crore.

The key is sent from $INDIANAPI_KEY. In the cloud environment the network proxy adds it instead.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
import requests

from .sources import ROOT

URL = "https://stock.indianapi.in"
STORE = ROOT / "indianapi"

LENDER = re.compile(r"bank|insur|financ|capital markets|invest", re.I)

# our name: (statement, their name). "Revenue" and "NetIncomeAfterTaxes" are avoided on purpose: for NTPC the
# first leaves out part of the sales and the second leaves out joint-venture profit.
FIELDS = {
    "revenue": ("INC", "TotalRevenue"),
    "operating_income": ("INC", "OperatingIncome"),
    "one_offs": ("INC", "UnusualExpense(Income)"),
    "owners_profit": ("INC", "IncomeAvailabletoComExclExtraOrd"),
    "minority_share": ("INC", "MinorityInterest"),
    "depreciation": ("INC", "Depreciation/Amortization"),
    "assets": ("BAL", "TotalAssets"),
    "equity_owners": ("BAL", "TotalEquity"),
    "equity_minority": ("BAL", "MinorityInterest"),
    "debt": ("BAL", "TotalDebt"),
    "cash": ("BAL", "Cash"),
    "cash_equivalents": ("BAL", "CashEquivalents"),
    "short_investments": ("BAL", "ShortTermInvestments"),
    "receivables": ("BAL", "AccountsReceivable-TradeNet"),
    "inventory": ("BAL", "TotalInventory"),
    "current_assets": ("BAL", "TotalCurrentAssets"),
    "current_liabilities": ("BAL", "TotalCurrentLiabilities"),
    "shares": ("BAL", "TotalCommonSharesOutstanding"),
    "cfo": ("CAS", "CashfromOperatingActivities"),
    "capex": ("CAS", "CapitalExpenditures"),
    "interest_paid": ("CAS", "CashInterestPaid"),
}
# the source drops empty lines, so these being absent means "none reported", not "unknown"
ZERO_IF_ABSENT = ("one_offs", "minority_share", "equity_minority", "short_investments")
COLUMNS = [*FIELDS, "ebit", "profit"]


class Unusable(ValueError):
    """The response cannot be used for this company; the message says why."""


@dataclass
class Company:
    symbol: str
    name: str
    industry: str
    isin: str
    price: float
    market_cap: float
    price_date: str
    years: pd.DataFrame  # one row per financial year end
    quarters: pd.DataFrame  # one row per quarter end
    warnings: list[str] = field(default_factory=list)
    fetched: str = ""  # day the response was saved
    description: str = ""
    peers: list[str] = field(default_factory=list)  # names the source gives as peers


NO_PRICE_RATIOS = "P/E, P/B and EV / EBIT are left out."


def _number(v) -> float:
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return float("nan")


def _statement(period: dict, name: str) -> dict[str, float]:
    rows = (period.get("stockFinancialMap") or {}).get(name) or []
    return {r["key"]: _number(r["value"]) for r in rows}


def _checked(period: dict, label: str, warnings: list[str]) -> dict[str, dict[str, float]]:
    """The three statements; one that contradicts itself is held back, with a warning."""
    inc, bal, cas = (_statement(period, s) for s in ("INC", "BAL", "CAS"))

    def off(size: str, st: dict, *signed: tuple[int, str]) -> bool:
        return abs(sum(sign * st.get(k, 0.0) for sign, k in signed)) > max(2.0, 0.002 * abs(st.get(size, 0.0)))

    if inc and off("TotalRevenue", inc, (1, "TotalRevenue"), (-1, "TotalOperatingExpense"), (-1, "OperatingIncome")):
        warnings.append(f"The source's profit figures for the {label} do not add up, so they are left out.")
        inc = {}
    if bal and off("TotalAssets", bal, (1, "TotalAssets"), (-1, "TotalLiabilities"), (-1, "TotalEquity")):
        warnings.append(f"The source's balance sheet for the {label} does not balance, so it is left out.")
        bal = {}
    if cas and off(
        "CashfromOperatingActivities",
        cas,
        (1, "CashfromOperatingActivities"),
        (1, "CashfromInvestingActivities"),
        (1, "CashfromFinancingActivities"),
        (1, "ForeignExchangeEffects"),
        (-1, "NetChangeinCash"),
    ):
        warnings.append(f"The source's cash flow figures for the {label} do not add up, so they are left out.")
        cas = {}
    return {"INC": inc, "BAL": bal, "CAS": cas}


def _frame(periods: list[dict], kind: str, months: int, warnings: list[str]) -> pd.DataFrame:
    rows, seen = {}, {}
    for p in periods:
        if p.get("Type") != kind:
            continue
        end = pd.Timestamp(p["EndDate"])
        if not _statement(p, "INC").get("TotalRevenue", 1) and not _statement(p, "BAL").get("TotalDebt"):
            continue  # an empty company before a split-off gave it a business
        figures = {(s, k): v for s in ("INC", "BAL") for k, v in _statement(p, s).items() if pd.notna(v)}
        earlier = seen.setdefault(end, figures)
        if earlier is not figures and all(v == earlier.get(k, v) for k, v in figures.items()):
            continue  # listed twice, once under each financial year, when a company moves its year-end
        if end in rows:
            raise Unusable(f"two {kind.lower()} periods end on {end:%Y-%m-%d}")
        length = _statement(p, "INC").get("periodLength", months)
        if length != months:
            warnings.append(
                f"The accounts to {end:%b %Y} cover {length:.0f} months instead of {months}, so they are left out."
            )
            continue
        if kind == "Interim":  # quarterly cash flows are year-to-date and never used
            p = p | {"stockFinancialMap": (p.get("stockFinancialMap") or {}) | {"CAS": []}}
        st = _checked(p, f"{'year' if months == 12 else 'quarter'} to {end:%b %Y}", warnings)
        row = {k: st[s].get(t, float("nan")) for k, (s, t) in FIELDS.items()}
        for k in ZERO_IF_ABSENT:
            if st[FIELDS[k][0]] and FIELDS[k][1] not in st[FIELDS[k][0]]:
                row[k] = 0.0
        # some companies report one combined cash line: absent is zero only if the other half is there
        if pd.isna(row["cash"]) != pd.isna(row["cash_equivalents"]):
            row["cash"], row["cash_equivalents"] = (
                0.0 if pd.isna(row[k]) else row[k] for k in ("cash", "cash_equivalents")
            )
        row["cash"] += row.pop("cash_equivalents")
        if pd.isna(row["depreciation"]):
            row["depreciation"] = (
                st["CAS"].get("Depreciation/Depletion", float("nan")) if months == 12 else row["depreciation"]
            )
        row["ebit"] = row["operating_income"] + row["one_offs"]
        row["profit"] = row["owners_profit"] - row["minority_share"]  # the source shows the minority share as negative
        rows[end] = row
    return pd.DataFrame.from_dict(
        rows, orient="index", columns=[c for c in COLUMNS if c != "cash_equivalents"]
    ).sort_index()


def parse(data: dict, symbol: str) -> Company:
    if data.get("error"):
        raise Unusable(f"{symbol}: {data['error']}")
    profile, quote = data.get("companyProfile") or {}, data.get("stockDetailsReusableData") or {}
    if profile.get("exchangeCodeNse") != symbol:
        raise Unusable(f"asked for {symbol} but got {data.get('companyName')} ({profile.get('exchangeCodeNse')})")
    periods = data.get("financials") or []
    industry = data.get("industry") or ""
    annual = [p for p in periods if p.get("Type") == "Annual"]
    if not annual:
        raise Unusable(f"{symbol}: no yearly accounts")
    newest = max(annual, key=lambda p: p["EndDate"])
    bank_lines = _statement(newest, "INC").keys() & {"InterestIncomeBank", "NetInterestIncome"}
    if LENDER.search(industry) or bank_lines or "TotalCurrentAssets" not in _statement(newest, "BAL"):
        raise Unusable(f"{symbol}: bank, lender or insurer ({industry}): not supported, these ratios do not suit it")

    warnings: list[str] = []
    years = _frame(periods, "Annual", 12, warnings)
    quarters = _frame(periods, "Interim", 3, warnings)
    price, cap = _number(quote.get("price")), _number(quote.get("marketCap"))
    shares = pd.concat([years.shares, quarters.shares]).sort_index(kind="stable").dropna()
    # share counts are rounded to 0.01 crore, so allow that on top of 5%
    if not (price > 0 and cap > 0 and len(shares) and abs(cap / price - shares.iloc[-1]) <= 0.05 * cap / price + 0.005):
        warnings.append(
            "The market value does not match price times shares, as can happen after a bonus issue. " + NO_PRICE_RATIOS
        )
        cap = float("nan")
    low, high = _number(quote.get("ylow")), _number(quote.get("yhigh"))
    if price < 0.8 * low or price > 1.2 * high:  # false when the range is missing
        warnings.append(
            "The price is far outside its own 52-week range, as can happen after a split. " + NO_PRICE_RATIOS
        )
        cap = float("nan")
    return Company(
        symbol=symbol,
        name=data["companyName"],
        industry=industry,
        isin=profile.get("isInId") or "",
        price=price,
        market_cap=cap,
        price_date=quote.get("date") or "",
        years=years,
        quarters=quarters,
        warnings=warnings,
        description=profile.get("companyDescription") or "",
        peers=[p["companyName"] for p in profile.get("peerCompanyList") or [] if p.get("companyName")],
    )


def _get(what: str, symbol: str, params: dict) -> dict:
    key = os.environ.get("INDIANAPI_KEY")
    try:
        r = requests.get(f"{URL}/{what}", params=params, headers={"X-Api-Key": key} if key else {}, timeout=40)
    except requests.RequestException as e:
        raise Unusable(f"{symbol}: indianapi.in did not answer ({type(e).__name__}); try again") from e
    if r.status_code in (401, 403):
        raise Unusable("indianapi.in refused the key: set INDIANAPI_KEY, or save the key in the cloud environment")
    if r.status_code == 429:
        raise Unusable("indianapi.in: credits used up or too many requests; try later")
    if not r.ok:
        raise Unusable(f"{symbol}: indianapi.in answered with error {r.status_code}")
    return r.json()


def load(symbol: str, refresh: bool = False, store: Path | None = None) -> Company:
    """Newest saved response for the symbol, fetched only when there is none (each fetch uses one credit)."""
    symbol = symbol.upper()
    if not re.fullmatch(r"[A-Z0-9&-]+", symbol):
        raise Unusable(f"not an NSE symbol: {symbol!r}")
    store = store or STORE
    saved = sorted(store.glob(f"{symbol}__*.json"))
    if saved and not refresh:
        company = parse(json.loads(saved[-1].read_text()), symbol)
        company.fetched = saved[-1].stem.split("__")[1]
        return company
    data = _get("stock", symbol, {"name": symbol})
    company = parse(data, symbol)  # only usable responses are saved
    company.fetched = f"{pd.Timestamp.now():%Y-%m-%d}"
    store.mkdir(parents=True, exist_ok=True)
    (store / f"{symbol}__{company.fetched}.json").write_text(json.dumps(data))
    return company


def load_by_name(name: str, store: Path | None = None) -> Company:
    """Fetch a company the source names as a peer, whose NSE symbol we do not know yet (one credit), and save it."""
    data = _get("stock", name, {"name": name})
    symbol = (data.get("companyProfile") or {}).get("exchangeCodeNse") or ""
    if not re.fullmatch(r"[A-Z0-9&-]+", symbol):
        raise Unusable(f"{name}: no NSE symbol")
    company = parse(data, symbol)
    company.fetched = f"{pd.Timestamp.now():%Y-%m-%d}"
    store = store or STORE
    store.mkdir(parents=True, exist_ok=True)
    (store / f"{symbol}__{company.fetched}.json").write_text(json.dumps(data))
    return company


def prices(symbol: str, refresh: bool = False, store: Path | None = None) -> pd.DataFrame | None:
    """Five years of weekly closes with the 200-day average (one credit when fetched); None if there are none.

    The source adjusts them for splits and bonus issues. Dividends are not included.
    """
    store = (store or STORE) / "prices"
    saved = sorted(store.glob(f"{symbol}__*.json"))
    if saved and not refresh:
        data = json.loads(saved[-1].read_text())
    else:
        data = _get("historical_data", symbol, {"stock_name": symbol, "period": "5yr", "filter": "price"})
    columns = {}
    for metric, name in (("Price", "close"), ("DMA200", "average")):
        rows = next((d["values"] for d in data.get("datasets") or [] if d.get("metric") == metric), [])
        columns[name] = pd.Series({pd.Timestamp(r[0]): _number(r[1]) for r in rows}, dtype=float)
    table = pd.DataFrame(columns).sort_index()
    table = table[table.close > 0]
    if table.empty:
        return None
    if not saved or refresh:
        store.mkdir(parents=True, exist_ok=True)
        (store / f"{symbol}__{pd.Timestamp.now():%Y-%m-%d}.json").write_text(json.dumps(data))
    return table


def against_filings(c: Company, facts: pd.DataFrame) -> list[str]:
    """Differences above 1% from the company's own filings, for years we hold. Empty list = none found."""
    f = facts[(facts.symbol == c.symbol) & (facts.basis == "consolidated")]
    out = []
    for end, y in c.years.iterrows():
        g = f[f.period_end == end]
        flow = g[(g.period_end - g.period_start).dt.days > 300].set_index("item").value / 1e7
        bal = g[g.period_start.isna()].set_index("item").value / 1e7
        if flow.empty:
            continue
        march = c.quarters.loc[end] if end in c.quarters.index else y
        filed_ebit = flow["pbt_before_exceptional"] + flow.get("finance_cost", 0) - flow.get("other_income", 0)
        pairs = {
            "revenue": (y.revenue, flow.get("revenue")),
            "profit": (y.profit, flow.get("pat")),
            "EBIT": (y.ebit, filed_ebit),
            "operating cash flow": (y.cfo, flow.get("cfo")),
            "receivables": (march.receivables, bal.get("receivables")),
            "inventory": (march.inventory, bal.get("inventories")),
        }
        for what, (api, filed) in pairs.items():
            if filed is None or pd.isna(filed) or pd.isna(api):
                continue
            if abs(api - filed) > max(0.02, 0.01 * abs(filed)):
                out.append(f"{end:%b %Y} {what}: source {api:,.2f}, filing {filed:,.2f}")
    return out
