"""Company results filed with NSE/BSE (XBRL) -> facts table.

You download the filings by hand; nothing here touches the network.

  import_filings(folder)  copy new .xml/.zip files into the raw store (never edited), then rebuild the facts
  asof(facts, day)        what was public on `day`: the newest version of each filing

One fact = one number: company, item, period, consolidated or standalone, and `public_from`, the first
day a decision may use it. A file that fails a check is refused as a whole and listed with the reason.
Supported: Ind AS results of non-financial companies. Banks, NBFCs and insurers are refused.
"""

from __future__ import annotations

import hashlib
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .sources import ROOT

STORE = ROOT / "filings"
MAX_BYTES = 20_000_000

# item -> tag. The 2020 (NSE/BSE) and 2025/2026 (SEBI) formats use the same names for these.
FLOWS = {
    "revenue": "RevenueFromOperations",
    "other_income": "OtherIncome",
    "total_income": "Income",
    "materials": "CostOfMaterialsConsumed",
    "traded_goods": "PurchasesOfStockInTrade",
    "inventory_change": "ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade",
    "employee_cost": "EmployeeBenefitExpense",
    "finance_cost": "FinanceCosts",
    "depreciation": "DepreciationDepletionAndAmortisationExpense",
    "other_expenses": "OtherExpenses",
    "expenses": "Expenses",
    "pbt_before_exceptional": "ProfitBeforeExceptionalItemsAndTax",
    "exceptional": "ExceptionalItemsBeforeTax",
    "pbt": "ProfitBeforeTax",
    "tax": "TaxExpense",
    "regulatory_movement": (
        "NetMovementInRegulatoryDeferralAccountBalancesRelatedToProfitOrLossAndTheRelatedDeferredTaxMovement"
    ),
    "associates": "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod",
    "discontinued": "ProfitLossFromDiscontinuedOperationsAfterTax",
    "pat": "ProfitLossForPeriod",
    "pat_owners": "ProfitOrLossAttributableToOwnersOfParent",
    "pat_minority": "ProfitOrLossAttributableToNonControllingInterests",
    "eps_basic": "BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations",
    "eps_diluted": "DilutedEarningsLossPerShareFromContinuingAndDiscontinuedOperations",
    "paid_up_capital": "PaidUpValueOfEquityShareCapital",
    "face_value": "FaceValueOfEquityShareCapital",
    "cfo": "CashFlowsFromUsedInOperatingActivities",
    "cfi": "CashFlowsFromUsedInInvestingActivities",
    "cff": "CashFlowsFromUsedInFinancingActivities",
    "cash_change": "IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges",
    "capex_tangible": "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    "capex_intangible": "PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities",
}
BALANCES = {
    "assets": "Assets",
    "current_assets": "CurrentAssets",
    "ppe": "PropertyPlantAndEquipment",
    "inventories": "Inventories",
    "receivables": "TradeReceivablesCurrent",
    "receivables_noncurrent": "TradeReceivablesNoncurrent",
    "cash": "CashAndCashEquivalents",
    "bank_balances": "BankBalanceOtherThanCashAndCashEquivalents",
    "current_investments": "CurrentInvestments",
    "equity": "Equity",
    "equity_owners": "EquityAttributableToOwnersOfParent",
    "equity_minority": "NonControllingInterest",
    "borrowings": "BorrowingsNoncurrent",
    "borrowings_current": "BorrowingsCurrent",
    "current_liabilities": "CurrentLiabilities",
    "liabilities": "Liabilities",
    "equity_and_liabilities": "EquityAndLiabilities",
}
PER_SHARE = {"eps_basic", "eps_diluted", "face_value"}
FINANCIAL_TAGS = {
    "InterestEarned",
    "FeesAndCommissionIncome",
    "ImpairmentOnFinancialInstruments",
    "NonFinancialAssets",
    "GrossPremiumIncome",
    "NetPremiumIncome",
    "PercentageOfGrossNpa",
}
UNITS = {"crore": 1e7, "million": 1e6, "lakh": 1e5, "thousand": 1e3, "hundred": 1e2}
FACT_COLUMNS = [
    "symbol",
    "isin",
    "company",
    "basis",
    "period_start",
    "period_end",
    "item",
    "value",
    "audited",
    "doubtful",
    "public_from",
    "public_estimated",
    "filing_no",
    "filing",
]


class Refused(ValueError):
    """The file cannot be trusted or is not supported; the message says why."""


@dataclass
class Filing:
    facts: pd.DataFrame
    warnings: list[str] = field(default_factory=list)


# ------------------------------------------------------------------ one file


def _name(el: ET.Element) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _day(text: str | None, what: str) -> pd.Timestamp:
    try:
        return pd.Timestamp(pd.to_datetime(str(text).strip(), format="%Y-%m-%d"))
    except ValueError:
        raise Refused(f"{what} is not a date: {text!r}") from None


def _read(raw: bytes) -> tuple[dict, dict]:
    """-> facts {(tag, context): [texts]}, contexts without a breakdown {id: (start or None, end)}."""
    if len(raw) > MAX_BYTES:
        raise Refused("file is too large")
    if b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise Refused("file contains a document type or entity, which filings never need")
    try:
        root = ET.fromstring(raw)
    except ET.ParseError as e:
        raise Refused(f"not valid XML: {e}") from None
    if _name(root) != "xbrl":
        raise Refused("not an XBRL filing")
    values, contexts, units = {}, {}, {}
    for el in root:
        n = _name(el)
        if n == "context":
            parts = {_name(x): (x.text or "").strip() for x in el.iter()}
            if "explicitMember" in parts or "typedMember" in parts:
                continue
            start, end = parts.get("startDate"), parts.get("endDate") or parts.get("instant")
            contexts[el.get("id")] = (_day(start, "period start") if start else None, _day(end, "period end"))
        elif n == "unit":
            units[el.get("id")] = [(x.text or "").strip() for x in el.iter() if (x.text or "").strip()]
        elif el.get("contextRef") and (el.text or "").strip():
            values.setdefault((n, el.get("contextRef")), []).append(el.text.strip())
    money = {u for names in units.values() for u in names if u.startswith("iso4217:")}
    if money - {"iso4217:INR"}:
        raise Refused(f"amounts are not in rupees: {sorted(money)}")
    return values, contexts


def _public_date(filename: str, board: pd.Timestamp, period_end: pd.Timestamp, annual: bool):
    """-> (first usable day, was it estimated?, filing number).

    NSE names end in <number>_<ddmmyyyyhhmmss>. The clock has no am/pm, so only the date is used and the
    filing counts as known from the next day. Without a date in the name: the frozen 60/90 day lag.
    """
    m = re.search(r"_(\d{4,})_(\d{8})\d{6}(?!\d)", filename)
    if m:
        d = pd.to_datetime(m[2], format="%d%m%Y", errors="coerce")
        if pd.isna(d):
            raise Refused(f"no valid date in the file name {filename}")
        if d < board:
            raise Refused(f"file name says {d:%d %b %Y}, before the board meeting on {board:%d %b %Y}")
        return d + pd.Timedelta(days=1), False, int(m[1])
    lag = period_end + pd.Timedelta(days=90 if annual else 60)
    return max(lag, board) + pd.Timedelta(days=1), True, 0


def _check(it: dict[str, float], label: str, unit: float) -> list[str]:
    """Raise if the statement does not add up; return warnings for what is odd but usable."""

    def adds_up(what, total, *parts):
        if total not in it or not all(p.lstrip("-") in it for p in parts[:1]):
            return
        s = sum(-it.get(p[1:], 0.0) if p.startswith("-") else it.get(p, 0.0) for p in parts)
        sizes = [abs(it.get(p.lstrip("-"), 0.0)) for p in (total, *parts)]
        if abs(s - it[total]) > max(1e-3 * max(sizes), 3 * unit):
            raise Refused(f"{label}: {what} do not add up ({s:,.0f} against {it[total]:,.0f})")

    adds_up("revenue and other income", "total_income", "revenue", "other_income")
    if "expenses" in it:
        adds_up("income and expenses", "pbt_before_exceptional", "total_income", "-expenses")
    adds_up("exceptional items", "pbt", "pbt_before_exceptional", "exceptional")
    adds_up("tax and profit", "pat", "pbt", "-tax", "regulatory_movement", "associates", "discontinued")
    adds_up("the two sides of the balance sheet", "assets", "equity_and_liabilities")
    if "cash_change" in it and {"cfi", "cff"} <= it.keys():
        adds_up("the cash flows", "cash_change", "cfo", "cfi", "cff")

    warn = []
    if it.get("eps_basic") is not None and it.get("face_value", 0) > 0 and it.get("paid_up_capital", 0) > 0:
        own = it["eps_basic"]
        calc = it.get("pat_owners") or it.get("pat", 0.0)
        calc /= it["paid_up_capital"] / it["face_value"]
        big, small = max(abs(own), abs(calc)), min(abs(own), abs(calc))
        if big > 1 and big > 20 * small:
            raise Refused(f"{label}: EPS {own:g} but profit / shares gives {calc:.4g}; the scale looks wrong")
        # weighted share counts, trusts and part-year issues explain about 10%
        if abs(own - calc) > max(0.0051, 0.1 * big):
            warn.append(f"{label}: EPS {own:g} but profit / shares gives {calc:.4g}")
    return warn


def parse(raw: bytes, filename: str) -> Filing:
    values, contexts = _read(raw)
    tags = {t for t, _ in values}
    if tags & FINANCIAL_TAGS or re.search(r"NBFC|BANK|INSURANCE", filename.upper()):
        raise Refused("bank, NBFC or insurer: not supported yet")
    if "RevenueFromOperations" not in tags:
        raise Refused("no revenue line: not an Ind AS results filing")

    def text(tag: str, ctx: str | None = None) -> str | None:
        got = {v for (t, c), vs in values.items() if t == tag and ctx in (None, c) for v in vs}
        if len(got) > 1:
            raise Refused(f"{tag} has more than one value: {sorted(got)[:3]}")
        return got.pop() if got else None

    symbol = (text("Symbol") or "").upper()
    if not re.fullmatch(r"[A-Z0-9&\-]+", symbol) or symbol in {"NOTLISTED", "NA"}:
        raise Refused(f"no NSE symbol in the file ({symbol or 'empty'})")
    basis = {(v or "").strip().lower() for (t, _), vs in values.items() if t.startswith("NatureOfReport") for v in vs}
    if len(basis) != 1 or not basis <= {"consolidated", "standalone"}:
        raise Refused(f"cannot tell consolidated from standalone: {sorted(basis)}")
    board = _day(text("DateOfBoardMeetingWhenFinancialResultsWereApproved"), "board meeting date")
    year_start = _day(text("DateOfStartOfFinancialYear"), "start of the financial year")
    # the label never scales the numbers (they are in full rupees); it only sets the rounding we tolerate
    label = (text("LevelOfRounding") or text("LevelOfRoundingUsedInFinancialStatements") or "").lower()
    unit = next((v for k, v in UNITS.items() if k in label), 1.0)

    def number(tag: str, ctx: str) -> float | None:
        s = text(tag, ctx)
        if s is None:
            return None
        try:
            x = float(s.replace(",", ""))
        except ValueError:
            raise Refused(f"{tag} is not a number: {s!r}") from None
        if x != x or abs(x) == float("inf"):
            raise Refused(f"{tag} is not a number: {s!r}")
        return x

    periods: dict[tuple, dict] = {}
    warnings: list[str] = []
    for ctx, (tag_start, tag_end) in contexts.items():
        names = BALANCES if tag_start is None else FLOWS
        items = {k: v for k, t in names.items() if (v := number(t, ctx)) is not None}
        if not items or (tag_start is None and "assets" not in items):
            continue
        start, end = tag_start, tag_end
        if tag_start is not None:
            # the filing states each column's period as a fact; the technical tag is sometimes wrong
            said_start, said_end = text("DateOfStartOfReportingPeriod", ctx), text("DateOfEndOfReportingPeriod", ctx)
            start = _day(said_start, "reporting period start") if said_start else tag_start
            end = _day(said_end, "reporting period end") if said_end else tag_end
            if end != tag_end:
                raise Refused(f"period end is {end:%Y-%m-%d} in the text but {tag_end:%Y-%m-%d} in the tag")
            if start != tag_start:
                warnings.append(f"period tag starts {tag_start:%Y-%m-%d}; used the stated {start:%Y-%m-%d}")
            months = (end + pd.Timedelta(days=1)).to_period("M").ordinal - start.to_period("M").ordinal
            if start.day != 1 or not end.is_month_end or months not in (3, 6, 9, 12):
                raise Refused(f"unusual period {start:%Y-%m-%d} to {end:%Y-%m-%d}")
            if months > 3 and start != year_start:
                raise Refused(f"year-to-date period starts {start:%Y-%m-%d}, not on {year_start:%Y-%m-%d}")
        if (start, end) in periods:
            if periods[start, end]["items"] != items:
                raise Refused(f"two different columns for {start} to {end:%Y-%m-%d}")
            continue
        audited = (text("WhetherResultsAreAuditedOrUnaudited", ctx) or "").lower() == "audited"
        name = f"{start:%b %Y} to {end:%b %Y}" if start is not None else f"balance sheet {end:%b %Y}"
        found = _check(items, name, unit)
        warnings += found
        periods[start, end] = {"items": items, "audited": audited, "eps_doubtful": bool(found)}

    flows = {k: p for k, p in periods.items() if k[0] is not None}
    if not flows:
        raise Refused("no profit and loss column found")
    ends = {end for _, end in periods}
    if len(ends) > 1:
        raise Refused(f"columns end on different dates: {sorted(f'{e:%Y-%m-%d}' for e in ends)}")
    end = ends.pop()
    if end >= board:
        raise Refused("board approved the results before the period ended")
    annual = any((e - s).days > 360 for s, e in flows)
    public, estimated, number_ = _public_date(filename, board, end, annual)
    if estimated:
        warnings.append(f"no filing date in the file name; assumed public from {public:%d %b %Y}")
    for (s, _), p in periods.items():
        if s is None:
            p["audited"] = any(q["audited"] for q in flows.values())

    rows = [
        (symbol, text("ISIN"), text("NameOfTheCompany"), basis.copy().pop(), s, e, item, v, p["audited"])
        + (p["eps_doubtful"] and item.startswith("eps"), public, estimated, number_, filename)
        for (s, e), p in periods.items()
        for item, v in p["items"].items()
    ]
    return Filing(pd.DataFrame(rows, columns=FACT_COLUMNS), warnings)


# ------------------------------------------------------------------ the store


def _incoming(folder: Path):
    """Every .xml in the folder, and inside its .zip files -> (name, bytes)."""
    for p in sorted(folder.rglob("*")):
        if p.suffix.lower() == ".xml":
            yield p.name, p.read_bytes()
        elif p.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(p) as z:
                    for info in z.infolist():
                        if info.filename.lower().endswith(".xml"):
                            if info.file_size > MAX_BYTES:
                                raise Refused(f"{p.name}: {info.filename} is too large")
                            yield Path(info.filename.replace("\\", "/")).name, z.read(info)
            except zipfile.BadZipFile:
                raise Refused(f"{p.name} is not a readable zip file") from None


def import_filings(folder: Path | str, store: Path | None = None) -> tuple[int, pd.DataFrame, pd.DataFrame]:
    """-> (new files, facts, log of every stored file with its status)."""
    folder = Path(folder).expanduser()
    if not folder.is_dir():
        raise FileNotFoundError(f"no such folder: {folder}")
    raw_dir = (store or STORE) / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    have = {p.name.split("__", 1)[0] for p in raw_dir.glob("*.xml")}
    new = 0
    for name, raw in _incoming(folder):
        sha = hashlib.sha256(raw).hexdigest()[:16]
        if sha not in have:
            (raw_dir / f"{sha}__{name}").write_bytes(raw)
            have.add(sha)
            new += 1
    facts, log = rebuild(store)
    return new, facts, log


def rebuild(store: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Facts are always made afresh from the raw files, so a parser fix reaches old filings too."""
    base = store or STORE
    parts, log = [], []
    for p in sorted((base / "raw").glob("*.xml")):
        name = p.name.split("__", 1)[1]
        try:
            f = parse(p.read_bytes(), name)
            parts.append(f.facts)
            r = f.facts.iloc[0]
            log.append((name, "ok", r.symbol, r.basis, r.period_end, "; ".join(f.warnings)))
        except Refused as e:
            log.append((name, "refused", None, None, pd.NaT, str(e)))
    facts = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=FACT_COLUMNS)
    for c in ("period_start", "period_end", "public_from"):
        facts[c] = pd.to_datetime(facts[c])
    logged = pd.DataFrame(log, columns=["filing", "status", "symbol", "basis", "period_end", "notes"])
    facts.to_parquet(base / "facts.parquet", index=False)
    logged.to_csv(base / "log.csv", index=False)
    return facts, logged


def load_facts(store: Path | None = None) -> pd.DataFrame:
    p = (store or STORE) / "facts.parquet"
    if not p.exists():
        raise FileNotFoundError("no filings yet: run `pflab import-filings FOLDER` first")
    return pd.read_parquet(p)


def asof(facts: pd.DataFrame, day) -> pd.DataFrame:
    """Facts public on `day`. If a period was filed twice, only the newest filing counts, as a whole."""
    f = facts[facts.public_from <= pd.Timestamp(day)]
    key = ["symbol", "basis", "period_start", "period_end"]
    order = f.sort_values(["public_from", "filing_no", "filing"], kind="stable")
    newest = order.groupby(key, dropna=False)["filing"].transform("last")
    return order[order.filing == newest].reset_index(drop=True)


def table(facts: pd.DataFrame, symbol: str, basis: str = "consolidated") -> pd.DataFrame:
    """One company, items down and periods across, in Rs crore (per-share items in Rs): for checking by eye."""
    f = facts[(facts.symbol == symbol.upper()) & (facts.basis == basis)].copy()
    if f.empty:
        have = sorted(set(facts.symbol + " (" + facts.basis + ")"))
        raise KeyError(f"no {basis} filings for {symbol.upper()}; have: {', '.join(have) or 'none'}")
    months = ((f.period_end - f.period_start).dt.days / 30.4).round()
    span = months.map(lambda m: "balance" if m != m else f"{m:.0f}m")
    f["column"] = f.period_end.dt.strftime("%Y-%m ") + span
    f["value"] = f.value.where(f.item.isin(PER_SHARE), f.value / 1e7)
    order = [*FLOWS, *BALANCES]
    t = f.pivot(index="item", columns="column", values="value")
    return t.reindex([i for i in order if i in t.index]).sort_index(axis=1)
