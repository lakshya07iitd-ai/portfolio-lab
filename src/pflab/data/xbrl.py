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
YEAR = pd.DateOffset(years=1)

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
    "comprehensive_owners": "ComprehensiveIncomeForThePeriodAttributableToOwnersOfParent",
    "interest_paid": "InterestPaidClassifiedAsFinancingActivities",
    "interest_paid_operating": "InterestPaidClassifiedAsOperatingActivities",
    "lease_paid": "PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities",
    "lease_paid_old": "PaymentsOfFinanceLeaseLiabilitiesClassifiedAsFinancingActivities",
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
    "payables": "TradePayablesCurrent",
    "liabilities": "Liabilities",
    "disposal_liabilities": "LiabilitiesDirectlyAssociatedWithAssetsInDisposalGroupClassifiedAsHeldForSale",
    "regulatory_credit": "RegulatoryDeferralAccountCreditBalancesAndRelatedDeferredTaxLiability",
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
# tags count only in the vocabularies seen in real filings
FORMATS = re.compile(r"http://www\.(sebi\.gov\.in/xbrl/[\d-]+/in-capmkt|bseindia\.com/xbrl/fin/[\d-]+/in-bse-fin)")
PROFIT_AND_LOSS = ("revenue", "total_income", "expenses", "pbt_before_exceptional", "pbt", "tax", "pat")
FACT_COLUMNS = [
    "symbol",
    "isin",
    "company",
    "basis",
    "period_start",
    "period_end",
    "item",
    "value",
    "assurance",
    "doubtful",
    "public_from",
    "public_estimated",
    "filing_no",
    "filing",
    "digest",
]


class Refused(ValueError):
    """The file cannot be trusted or is not supported; the message says why."""


@dataclass
class Filing:
    facts: pd.DataFrame
    warnings: list[str] = field(default_factory=list)
    opinion: str | None = None
    auditor: str | None = None


# ------------------------------------------------------------------ one file


def _name(el: ET.Element) -> str:
    return el.tag.rsplit("}", 1)[-1]


def _day(text: str | None, what: str) -> pd.Timestamp:
    t = str(text).strip()
    d = pd.to_datetime(t, format="%Y-%m-%d", errors="coerce") if re.fullmatch(r"\d{4}-\d\d-\d\d", t) else pd.NaT
    if pd.isna(d):
        raise Refused(f"{what} is not a date: {text!r}")
    return d


def _number(s: str, tag: str) -> float:
    if not re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)", s):
        raise Refused(f"{tag} is not a number: {s!r}")
    return float(s)


def _read(raw: bytes) -> tuple[dict, dict]:
    """-> facts {(tag, context): text or number}, contexts without a breakdown {id: (start or None, end)}."""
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
    contexts, known, companies, units, facts = {}, set(), set(), {}, []
    for el in root:
        n, id_ = _name(el), el.get("id")
        if n in ("context", "unit"):
            if (n, id_) in known:
                raise Refused(f"two {n}s with the same id {id_!r}")
            known.add((n, id_))
        if n == "context":
            parts = {_name(x): (x.text or "").strip() for x in el.iter()}
            companies.add(parts.get("identifier"))
            if "explicitMember" in parts or "typedMember" in parts:
                continue
            start, end = parts.get("startDate"), parts.get("endDate") or parts.get("instant")
            contexts[id_] = (_day(start, "period start") if start else None, _day(end, "period end"))
        elif n == "unit":
            units[id_] = [x.text.strip().rsplit(":", 1)[-1] for x in el.iter() if (x.text or "").strip()]
        elif el.get("contextRef"):
            facts.append((n, el))
    if len(companies) > 1:
        raise Refused(f"more than one company in the file: {sorted(map(str, companies))[:3]}")

    amounts = {t: k for k, t in {**FLOWS, **BALANCES}.items()}
    values: dict[tuple, object] = {}
    for tag, el in facts:
        ctx = el.get("contextRef")
        if ("context", ctx) not in known:
            raise Refused(f"{tag} refers to an unknown context {ctx!r}")
        if not FORMATS.match(el.tag[1:].split("}")[0]):
            raise Refused(f"unknown format: {el.tag[1:].split('}')[0]}")
        v = (el.text or "").strip()
        if tag in amounts and v:
            want = ["INR", "shares"] if amounts[tag] in PER_SHARE else ["INR"]
            if units.get(el.get("unitRef")) != want:
                raise Refused(f"{tag} is not in rupees{' per share' if len(want) > 1 else ''}")
            v = _number(v, tag)
        if (tag, ctx) in values and values[tag, ctx] != v:
            # only lines we use must agree; opening and closing cash, for one, share a context in old files
            if tag in amounts or tag.startswith(("DateOf", "NatureOf", "Symbol", "ISIN", "WhetherResults")):
                raise Refused(f"{tag} has more than one value: {values[tag, ctx]} and {v or 'empty'}")
        values[tag, ctx] = v
    return {k: v for k, v in values.items() if v != ""}, contexts


def _public_date(filename: str, board: pd.Timestamp, period_end: pd.Timestamp, annual: bool):
    """-> (first usable day, was it estimated?, filing number).

    NSE names end in <number>_<ddmmyyyyhhmmss>. The clock has no am/pm, so only the date is used and the
    filing counts as known from the next day. Any other name gives no date: then the frozen 60/90 day lag
    applies and the row is marked as estimated, because a late filer may have published after it.
    """
    m = re.fullmatch(r"\D*INDAS_(?:\d+_)?(\d{4,})_(\d{8})(\d{6})(?:_WEB)?(?: ?\(\d+\))?\.xml", filename, re.I)
    d = pd.to_datetime(m[2] + m[3], format="%d%m%Y%H%M%S", errors="coerce") if m else pd.NaT
    if not pd.isna(d):
        d = d.normalize()
        if d < board:
            raise Refused(f"file name says {d:%d %b %Y}, before the board meeting on {board:%d %b %Y}")
        return d + pd.Timedelta(days=1), False, int(m[1])
    lag = period_end + pd.Timedelta(days=90 if annual else 60)
    return max(lag, board) + pd.Timedelta(days=1), True, 0


def _check(it: dict[str, float], label: str) -> list[str]:
    """Raise if the statement does not add up; return warnings for what is odd but usable."""
    # rounding step of this statement, read from its own numbers (never from the "crores" label)
    whole = [round(abs(v)) for k, v in it.items() if k not in PER_SHARE and round(abs(v))]
    step = next((10**p for p in range(7, 0, -1) if all(v % 10**p == 0 for v in whole)), 1)

    def off(total: str, *parts: str) -> float:
        """How far the parts are from the total, beyond one rounding step per number."""
        got = sum(-it.get(p[1:], 0.0) if p[0] == "-" else it.get(p, 0.0) for p in parts)
        used = 1 + sum(it.get(p.lstrip("-"), 0.0) != 0 for p in parts)
        return max(0.0, abs(got - it[total]) - used * step)

    def adds_up(what: str, total: str, *parts: str) -> None:
        if off(total, *parts):
            raise Refused(f"{label}: {what} do not add up")

    warn = []
    if "revenue" in it:
        adds_up("revenue and other income", "total_income", "revenue", "other_income")
        adds_up("income and expenses", "pbt_before_exceptional", "total_income", "-expenses")
        # joint-venture profit sits above "profit before tax" in some layouts and below it in others
        above = it.get("associates") and off("pbt", "pbt_before_exceptional", "exceptional")
        adds_up(
            "items above profit before tax",
            "pbt",
            "pbt_before_exceptional",
            "exceptional",
            *["associates"][: bool(above)],
        )
        below = [] if above else ["associates"]
        adds_up("tax and profit", "pat", "pbt", "-tax", "regulatory_movement", "discontinued", *below)
        if "pat_owners" in it:
            adds_up("owners' and minority profit", "pat", "pat_owners", "pat_minority")
    if {"cash_change", "cfo", "cfi", "cff"} <= it.keys():
        adds_up("the cash flows", "cash_change", "cfo", "cfi", "cff")
    if "assets" in it:
        if "equity_and_liabilities" in it:
            adds_up("the two sides of the balance sheet", "assets", "equity_and_liabilities")
        extra = ("disposal_liabilities", "regulatory_credit")
        if {"equity", "liabilities"} <= it.keys():
            if off("assets", "equity", "liabilities") and off("assets", "equity", "liabilities", *extra):
                raise Refused(f"{label}: equity and liabilities do not add up to assets")
        else:
            warn.append(f"{label}: equity or liabilities missing, so the balance sheet is only partly checked")

    if "eps_basic" in it and it.get("face_value", 0) > 0 and it.get("paid_up_capital", 0) > 0:
        shares = it["paid_up_capital"] / it["face_value"]
        own = it["eps_basic"]
        calc = it.get("pat_owners", it["pat"]) / shares
        big, small = max(abs(own), abs(calc)), min(abs(own), abs(calc))
        if big > 1 and big > 20 * small:
            raise Refused(f"{label}: EPS {own:g} but profit / shares gives {calc:.4g}; the scale looks wrong")
        # filed EPS is rounded; weighted share counts, trusts and part-year issues explain about 10%
        places = max(2, len(f"{own:.10f}".rstrip("0").split(".")[1]))
        slack = 0.51 * 10**-places
        if abs(own - calc) > max(slack, 0.1 * big):
            why = ""
            total = it.get("comprehensive_owners")
            if total is not None and abs(own - total / shares) <= max(slack, 0.01 * abs(own)):
                why = "; it matches total comprehensive income instead of profit"
            warn.append(f"{label}: EPS {own:g} but profit / shares gives {calc:.4g}{why}")
    return warn


def parse(raw: bytes, filename: str) -> Filing:
    values, contexts = _read(raw)
    tags = {t for t, _ in values}
    if tags & FINANCIAL_TAGS or re.search(r"FILING_(?!INDAS)[A-Z]+_", filename.upper()):
        raise Refused("bank, NBFC or insurer: not supported yet")
    if "RevenueFromOperations" not in tags:
        raise Refused("no revenue line: not an Ind AS results filing")

    def text(tag: str, ctx: str | None = None) -> str | None:
        got = {v for (t, c), v in values.items() if t == tag and ctx in (None, c)}
        if len(got) > 1:
            raise Refused(f"{tag} has more than one value: {sorted(got)[:3]}")
        return got.pop() if got else None

    symbol = (text("Symbol") or "").upper()
    if not re.fullmatch(r"[A-Z0-9&\-]+", symbol) or symbol in {"NOTLISTED", "NA"}:
        raise Refused(f"no NSE symbol in the file ({symbol or 'empty'})")
    basis = {str(v).lower() for (t, _), v in values.items() if t.startswith("NatureOfReport")}
    if len(basis) != 1 or not basis <= {"consolidated", "standalone"}:
        raise Refused(f"cannot tell consolidated from standalone: {sorted(basis)}")
    board = _day(text("DateOfBoardMeetingWhenFinancialResultsWereApproved"), "board meeting date")
    year_start = _day(text("DateOfStartOfFinancialYear"), "start of the financial year")

    periods: dict[tuple, dict] = {}
    warnings: list[str] = []
    spans = [c for c in contexts.values() if c[0] is not None]
    latest = max(end for _, end in contexts.values())
    for ctx, (tag_start, tag_end) in contexts.items():
        names = BALANCES if tag_start is None else FLOWS
        items = {k: v for k, t in names.items() if (v := values.get((t, ctx))) is not None}
        if not items or (tag_start is None and "assets" not in items):
            continue
        if tag_end < latest:
            warnings.append(f"left out an older comparison column ({tag_end:%b %Y})")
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
                # believable only for a year-to-date column that was given the quarter's tag by mistake
                if start != year_start or spans.count((tag_start, tag_end)) < 2:
                    raise Refused(f"period starts {start:%Y-%m-%d} in the text but {tag_start:%Y-%m-%d} in the tag")
                warnings.append(f"period tag starts {tag_start:%Y-%m-%d}; used the stated {start:%Y-%m-%d}")
            months = (end + pd.Timedelta(days=1)).to_period("M").ordinal - start.to_period("M").ordinal
            if start.day != 1 or not end.is_month_end or months not in (3, 6, 9, 12) or start < year_start:
                raise Refused(f"unusual period {start:%Y-%m-%d} to {end:%Y-%m-%d}")
            if months > 3 and start != year_start:
                raise Refused(f"year-to-date period starts {start:%Y-%m-%d}, not on {year_start:%Y-%m-%d}")
            if (start.to_period("M").ordinal - year_start.to_period("M").ordinal) % 3 or end >= year_start + YEAR:
                raise Refused(f"unusual period {start:%Y-%m-%d} to {end:%Y-%m-%d} for this financial year")
            if missing := [k for k in PROFIT_AND_LOSS if k not in items]:
                raise Refused(f"incomplete profit and loss: no {', '.join(missing)}")
        # each section keeps the status it states itself; nothing is passed on from one to another
        assurance = str(text("WhetherResultsAreAuditedOrUnaudited", ctx) or "not stated").lower()
        if (start, end) in periods:
            if (periods[start, end]["items"], periods[start, end]["assurance"]) != (items, assurance):
                raise Refused(f"two different columns for {start} to {end:%Y-%m-%d}")
            continue
        name = f"{start:%b %Y} to {end:%b %Y}" if start is not None else f"balance sheet {end:%b %Y}"
        found = _check(items, name)
        warnings += found
        periods[start, end] = {"items": items, "assurance": assurance, "eps_doubtful": any("EPS" in w for w in found)}

    flows = {k: p for k, p in periods.items() if k[0] is not None}
    if not flows:
        raise Refused("no profit and loss column found")
    end = latest
    if end >= board:
        raise Refused("board approved the results before the period ended")
    annual = any((e - s).days > 360 for s, e in flows)
    public, estimated, number_ = _public_date(filename, board, end, annual)
    if estimated:
        warnings.append(f"no filing date in the file name; assumed public from {public:%d %b %Y}")
    year, quarter = max(flows, key=lambda k: k[1] - k[0]), min(flows, key=lambda k: k[1] - k[0])
    if flows[year]["items"]["revenue"] < flows[quarter]["items"]["revenue"]:
        raise Refused("year-to-date revenue is below the quarter's: the columns look swapped")

    digest = hashlib.sha256(raw).hexdigest()
    rows = [
        (symbol, text("ISIN"), text("NameOfTheCompany"), basis.copy().pop(), s, e, item, v, p["assurance"])
        + (p["eps_doubtful"] and item.startswith("eps"), public, estimated, number_, filename, digest)
        for (s, e), p in periods.items()
        for item, v in p["items"].items()
    ]
    opinion = next((v for (t, _), v in values.items() if t.startswith("DeclarationOfUnmodifiedOpinion")), None)
    auditors = sorted({v for (t, _), v in values.items() if t == "AuditorsFirmName"})
    return Filing(pd.DataFrame(rows, columns=FACT_COLUMNS), warnings, opinion, "; ".join(auditors) or None)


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
    have = {p.name for p in raw_dir.glob("*.xml")}
    new = 0
    for name, raw in _incoming(folder):
        # the same file under another name is kept too: only one of the names may carry the filing date
        stored = f"{hashlib.sha256(raw).hexdigest()[:16]}__{Path(name).stem}.xml"
        if stored not in have:
            (raw_dir / stored).write_bytes(raw)
            have.add(stored)
            new += 1
    facts, log = rebuild(store)
    return new, facts, log


def rebuild(store: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Facts are always made afresh from the raw files, so a parser fix reaches old filings too."""
    base = store or STORE
    read: list[tuple[str, Filing]] = []
    log = []

    def note(name, status, f=None, why=""):
        r = f.facts.iloc[0] if f else None
        info = (r.symbol, r.basis, r.period_end, f.opinion, f.auditor) if f else (None, None, pd.NaT, None, None)
        log.append((name, status, *info, why))

    for p in sorted((base / "raw").glob("*.xml")):
        name = p.name.split("__", 1)[1]
        try:
            read.append((name, parse(p.read_bytes(), name)))
        except Refused as e:
            note(name, "refused", why=str(e))

    def head(f: Filing):
        return f.facts.iloc[0]

    # the same bytes under several names: keep the one with a real, earliest date
    read.sort(key=lambda nf: (head(nf[1]).public_estimated, head(nf[1]).public_from, nf[0]))
    unique: dict[str, tuple[str, Filing]] = {}
    for name, f in read:
        if unique.setdefault(head(f).digest, (name, f))[1] is not f:
            note(name, "duplicate", f)
    # different versions of one period need an order, or nobody can say which is right
    slots: dict[tuple, list] = {}
    for name, f in unique.values():
        h = head(f)
        slots.setdefault((h.symbol, h.basis, h.period_end, h.public_from, h.filing_no), []).append((name, f))
    parts = []
    for same in slots.values():
        for name, f in same:
            if len(same) > 1:
                note(name, "refused", f, "two versions of this period, and nothing says which is newer")
            else:
                parts.append(f.facts)
                note(name, "ok", f, "; ".join(f.warnings))

    facts = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=FACT_COLUMNS)
    for c in ("period_start", "period_end", "public_from"):
        facts[c] = pd.to_datetime(facts[c])
    columns = ["filing", "status", "symbol", "basis", "period_end", "opinion", "auditor", "notes"]
    logged = pd.DataFrame(log, columns=columns).sort_values("filing", ignore_index=True)
    logged.to_csv(base / "log.csv", index=False)
    facts.to_parquet(base / "facts.tmp", index=False)
    (base / "facts.tmp").replace(base / "facts.parquet")  # never leaves a half-written table
    return facts, logged


def load_facts(store: Path | None = None) -> pd.DataFrame:
    p = (store or STORE) / "facts.parquet"
    if not p.exists():
        raise FileNotFoundError("no filings yet: run `pflab import-filings FOLDER` first")
    return pd.read_parquet(p)


def asof(facts: pd.DataFrame, day, estimated: bool = True) -> pd.DataFrame:
    """Facts public on `day`. If a period was filed twice, only the newest filing counts, as a whole:
    what it leaves out is then missing, never borrowed from the older version.

    Backtests must pass estimated=False, which drops filings whose publication date is only a guess.
    """
    f = facts[(facts.public_from <= pd.Timestamp(day)) & (estimated | ~facts.public_estimated.astype(bool))]
    order = f.sort_values(["public_from", "filing_no", "digest"], kind="stable")
    newest = order.groupby(["symbol", "basis", "period_end"])["digest"].transform("last")
    return order[order.digest == newest].reset_index(drop=True)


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
