"""Filings parser. All files here are invented; the traps are ones seen in real filings."""

import re
import zipfile

import pandas as pd
import pytest

from pflab.data import xbrl
from pflab.data.xbrl import Refused, asof, import_filings, parse, table

CR = 1e7
NAME = "INTEGRATED_FILING_INDAS_1500000_06052026075712_WEB.xml"

PNL = dict(
    RevenueFromOperations=1000, OtherIncome=20, Income=1020, FinanceCosts=10,
    DepreciationDepletionAndAmortisationExpense=40, Expenses=900, ProfitBeforeExceptionalItemsAndTax=120,
    ExceptionalItemsBeforeTax=0, ProfitBeforeTax=120, TaxExpense=30, ProfitLossForPeriod=90,
    ProfitOrLossAttributableToOwnersOfParent=90, PaidUpValueOfEquityShareCapital=10,
)  # fmt: skip
CASH = dict(
    CashFlowsFromUsedInOperatingActivities=80, CashFlowsFromUsedInInvestingActivities=-50,
    CashFlowsFromUsedInFinancingActivities=-20,
    IncreaseDecreaseInCashAndCashEquivalentsBeforeEffectOfExchangeRateChanges=10,
)  # fmt: skip
SHEET = dict(Assets=2000, EquityAndLiabilities=2000, Equity=1500, Liabilities=500, Inventories=100)


def column(ctx, start, end, crores, eps=90.0, said=None, **raw):
    said = said or (start, end)
    facts = {k: f"{v * CR:.0f}" for k, v in crores.items()}
    facts |= {
        "BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations": eps,
        "FaceValueOfEquityShareCapital": 10,
        "DateOfStartOfReportingPeriod": said[0],
        "DateOfEndOfReportingPeriod": said[1],
        "NatureOfReportStandaloneConsolidated": "Consolidated",
        "WhetherResultsAreAuditedOrUnaudited": "Audited",
    } | raw
    return ctx, f"<x:startDate>{start}</x:startDate><x:endDate>{end}</x:endDate>", facts


def balance(end="2026-03-31", **kw):
    crores = SHEET | kw
    return "OneI", f"<x:instant>{end}</x:instant>", {k: f"{v * CR:.0f}" for k, v in crores.items()}


Q4 = ("2026-01-01", "2026-03-31")
FY = ("2025-04-01", "2026-03-31")


def make(*columns, head="", money="INR", tail="", entity="500001", **general):
    columns = columns or (column("OneD", *Q4, PNL), column("FourD", *FY, PNL | CASH), balance())
    general = {
        "Symbol": "DEMO", "ISIN": "INE000A01010", "NameOfTheCompany": "Demo Limited", "LevelOfRounding": "Crores",
        "DateOfStartOfFinancialYear": "2025-04-01", "DateOfBoardMeetingWhenFinancialResultsWereApproved": "2026-05-06",
    } | general  # fmt: skip
    out = [
        head,
        '<x:xbrl xmlns:x="http://www.xbrl.org/2003/instance" xmlns:f="http://www.sebi.gov.in/xbrl/2026-01-31/in-capmkt">',
    ]
    out.append(f'<x:unit id="INR"><x:measure>iso4217:{money}</x:measure></x:unit>')
    out.append('<x:unit id="PS"><x:divide><x:unitNumerator><x:measure>iso4217:INR</x:measure></x:unitNumerator>')
    out.append("<x:unitDenominator><x:measure>x:shares</x:measure></x:unitDenominator></x:divide></x:unit>")
    for ctx, period, _ in columns:
        who = f"<x:entity><x:identifier>{entity}</x:identifier></x:entity>"
        out.append(f'<x:context id="{ctx}">{who}<x:period>{period}</x:period></x:context>')
    for k, v in general.items():
        out.append(f'<f:{k} contextRef="OneD">{v}</f:{k}>')
    for ctx, _, facts in columns:
        for k, v in facts.items():
            unit = "PS" if "PerShare" in k or k.startswith("FaceValue") else "INR"
            unit = f' unitRef="{unit}"' if re.fullmatch(r"-?[\d.,]+", str(v)) else ""
            out.append(f'<f:{k} contextRef="{ctx}"{unit}>{v}</f:{k}>')
    return "".join([*out, tail, "</x:xbrl>"]).encode()


def get(f, item, months):
    d = f[f.item == item]
    span = (d.period_end - d.period_start).dt.days
    return d[span.isna()] if months == 0 else d[(span / 30.4).round() == months]


def test_quarter_year_and_balance_sheet_are_separated():
    p = parse(make(), NAME)
    assert p.warnings == []
    f = p.facts
    assert (
        set(f.symbol) == {"DEMO"} and set(f.basis) == {"consolidated"} and set(f.assurance) == {"audited", "not stated"}
    )
    assert len(get(f, "revenue", 3)) == len(get(f, "revenue", 12)) == len(get(f, "assets", 0)) == 1
    assert get(f, "cfo", 3).empty and get(f, "cfo", 12).value.item() == 80 * CR


@pytest.mark.parametrize("label", ["Crores", "Lakhs", "Actual"])
def test_rounding_label_never_scales_the_numbers(label):
    f = parse(make(LevelOfRounding=label), NAME).facts
    assert get(f, "revenue", 12).value.item() == 1000 * CR


def test_quarter_without_balance_sheet_has_no_invented_values():
    f = parse(make(column("OneD", *Q4, PNL)), NAME).facts
    assert not set(f.item) & {"assets", "cfo", "borrowings", "inventories"}


def test_stated_period_beats_a_wrong_tag():
    half = column("FourD", "2025-07-01", "2025-09-30", PNL | CASH, said=("2025-04-01", "2025-09-30"))
    raw = make(
        column("OneD", "2025-07-01", "2025-09-30", PNL),
        half,
        balance("2025-09-30"),
        DateOfBoardMeetingWhenFinancialResultsWereApproved="2025-10-22",
    )
    p = parse(raw, "INDAS_113070_1285679_23102025010704.xml")
    assert get(p.facts, "cfo", 6).period_start.item() == pd.Timestamp("2025-04-01")
    assert any("period tag" in w for w in p.warnings)


def test_period_end_conflict_is_refused():
    with pytest.raises(Refused, match="period end"):
        parse(make(column("OneD", *Q4, PNL, said=("2026-01-01", "2026-02-28"))), NAME)


def test_two_columns_for_one_period_must_agree():
    with pytest.raises(Refused, match="two different columns"):
        parse(make(column("OneD", *Q4, PNL), column("X", *Q4, PNL, eps=89.0)), NAME)


def test_eps_that_contradicts_profit_is_marked_doubtful():
    p = parse(make(column("OneD", *Q4, PNL, eps=-90.0)), NAME)
    assert set(p.facts[p.facts.doubtful].item) == {"eps_basic"} and p.warnings


def test_wrong_scale_is_refused():
    with pytest.raises(Refused, match="scale"):
        parse(
            make(column("OneD", *Q4, {k: v / 100 for k, v in PNL.items()} | {"PaidUpValueOfEquityShareCapital": 10})),
            NAME,
        )


@pytest.mark.parametrize(
    "change, columns",
    [
        ("revenue", lambda: [column("OneD", *Q4, PNL | {"OtherIncome": 200})]),
        ("tax", lambda: [column("OneD", *Q4, PNL | {"TaxExpense": 60})]),
        ("balance", lambda: [column("OneD", *Q4, PNL), balance(EquityAndLiabilities=1900)]),
        ("cash", lambda: [column("OneD", *Q4, PNL), column("FourD", *FY, PNL | CASH | {next(iter(CASH)): 180})]),
    ],
)
def test_statements_must_add_up(change, columns):
    with pytest.raises(Refused, match="add up"):
        parse(make(*columns()), NAME)


def test_share_of_associates_counts_in_profit():
    extra = {
        "ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": 20,
        "ProfitLossForPeriod": 110,
        "ProfitOrLossAttributableToOwnersOfParent": 110,
    }
    assert parse(make(column("OneD", *Q4, PNL | extra, eps=110)), NAME).warnings == []


@pytest.mark.parametrize(
    "raw, name, why",
    [
        (make(InterestEarned=5), NAME, "bank"),
        (make(), NAME.replace("INDAS", "NBFC_INDAS"), "bank"),
        (make(money="USD"), NAME, "rupees"),
        (make(Symbol="NOTLISTED"), NAME, "symbol"),
        (make(head='<!DOCTYPE x [<!ENTITY a "b">]>'), NAME, "entity"),
        (b"<html>blocked</html>", NAME, "not an XBRL"),
        (b"oops", NAME, "not valid XML"),
        (make(), NAME.replace("06052026", "05052026"), "before the board"),
    ],
)
def test_unsupported_or_suspicious_files_are_refused(raw, name, why):
    with pytest.raises(Refused, match=why):
        parse(raw, name)


def test_usable_only_from_the_day_after_filing():
    f = parse(make(), NAME).facts
    assert asof(f, "2026-05-06").empty and len(asof(f, "2026-05-07")) == len(f)


def test_missing_filing_date_uses_the_frozen_lag():
    p = parse(make(), "results.xml")
    assert asof(p.facts, "2030-01-01", estimated=False).empty
    assert p.facts.public_from.iloc[0] == pd.Timestamp("2026-06-30") and p.facts.public_estimated.all()


def test_restatement_replaces_the_old_filing_only_once_public(tmp_path):
    first = make(column("OneD", *Q4, PNL | {"EmployeeBenefitExpense": 100}))
    changed = {"RevenueFromOperations": 950, "Income": 970, "ProfitBeforeExceptionalItemsAndTax": 70}
    changed |= {"ProfitBeforeTax": 70, "ProfitLossForPeriod": 40, "ProfitOrLossAttributableToOwnersOfParent": 40}
    (tmp_path / NAME).write_bytes(first)
    second = "INTEGRATED_FILING_INDAS_1600000_01082026100000_WEB.xml"
    (tmp_path / second).write_bytes(make(column("OneD", *Q4, PNL | changed, eps=40)))
    _, facts, _ = import_filings(tmp_path, tmp_path / "store")
    before, after = asof(facts, "2026-07-31"), asof(facts, "2026-08-02")
    assert get(before, "revenue", 3).value.item() == 1000 * CR
    assert get(after, "revenue", 3).value.item() == 950 * CR
    assert "employee_cost" not in set(after.item)  # never mixes two versions
    old = facts[facts.public_from <= "2026-07-31"]
    pd.testing.assert_frame_equal(before, asof(old, "2026-07-31"))  # later filings change nothing earlier


def test_import_is_repeatable_reads_zip_and_reports_refusals(tmp_path):
    inbox = tmp_path / "in"
    inbox.mkdir()
    with zipfile.ZipFile(inbox / "many.zip", "w") as z:
        z.writestr("../../" + NAME, make())
        z.writestr("bad.xml", "<html/>")
    store = tmp_path / "store"
    new, facts, log = import_filings(inbox, store)
    assert new == 2 and sorted(log.status) == ["ok", "refused"]
    again, facts2, _ = import_filings(inbox, store)
    assert again == 0
    pd.testing.assert_frame_equal(facts, facts2)
    pd.testing.assert_frame_equal(facts, xbrl.load_facts(store))
    assert not (tmp_path / NAME).exists()
    t = table(facts, "demo")
    assert t.loc["revenue", "2026-03 12m"] == 1000 and t.loc["eps_basic", "2026-03 3m"] == 90


# ------------------------------------------------------------------ failures found in the outside review, 23 Dec 2026

Q = column("OneD", *Q4, PNL)
NO_REVENUE = column("OneD", *Q4, {k: v for k, v in PNL.items() if k != "RevenueFromOperations"})
AGAIN = """<x:context id="OneD"><x:period><x:startDate>2025-10-01</x:startDate>
<x:endDate>2025-12-31</x:endDate></x:period></x:context>"""
OTHER = """<x:context id="Z"><x:entity><x:identifier>999999</x:identifier></x:entity>
<x:period><x:instant>2026-03-31</x:instant></x:period></x:context>"""
REV = "RevenueFromOperations"


@pytest.mark.parametrize(
    "raw, why",
    [
        (make(Q, tail=AGAIN), "same id"),
        (make(Q, tail=OTHER), "more than one company"),
        (make(Q, tail='<f:NatureOfReport contextRef="ghost">Consolidated</f:NatureOfReport>'), "unknown context"),
        (make(Q).replace(b"http://www.sebi.gov.in/xbrl/", b"http://example.org/"), "unknown format"),
        (make(Q, DateOfBoardMeetingWhenFinancialResultsWereApproved="NaT"), "not a date"),
        (make(column("OneD", *Q4, PNL, RevenueFromOperations="1,2")), "not a number"),
        (make(Q).replace(b'unitRef="INR"', b'unitRef="bad"'), "rupees"),
        (make(NO_REVENUE, tail=f'<f:{REV} contextRef="OneD"/>'), "revenue"),
        (make(column("OneD", *Q4, {k: v for k, v in PNL.items() if k != "TaxExpense"})), "tax"),
        (make(column("OneD", *Q4, PNL | {"ProfitOrLossAttributableToNonControllingInterests": 50})), "add up"),
        (make(column("OneD", "2026-02-01", "2026-04-30", PNL)), "unusual period"),
    ],
)  # fmt: skip
def test_review_cases_are_refused(raw, why):
    with pytest.raises(Refused, match=why):
        parse(raw, NAME)


def test_small_company_labelled_crores_gets_no_crore_sized_tolerance():
    tiny = {k: v / 1e5 for k, v in PNL.items()} | {"Income": 0.5}
    with pytest.raises(Refused, match="add up"):
        parse(make(column("OneD", *Q4, tiny)), NAME)


def test_real_rounding_differences_are_accepted():
    p = PNL | {"Income": 1020.01, "ProfitLossForPeriod": 90.01}
    assert parse(make(column("OneD", *Q4, p | {"Expenses": 900.02})), NAME)


def test_associates_shown_above_profit_before_tax():
    top = {"ShareOfProfitLossOfAssociatesAndJointVenturesAccountedForUsingEquityMethod": -20, "ProfitBeforeTax": 100}
    top |= {"ProfitLossForPeriod": 70, "ProfitOrLossAttributableToOwnersOfParent": 70}
    assert parse(make(column("OneD", *Q4, PNL | top, eps=70)), NAME).warnings == []


def test_eps_check_uses_zero_owner_profit_and_catches_tiny_wrong_signs():
    zero = {"ProfitOrLossAttributableToOwnersOfParent": 0, "ProfitOrLossAttributableToNonControllingInterests": 90}
    with pytest.raises(Refused, match="scale"):
        parse(make(column("OneD", *Q4, PNL | zero, eps=90)), NAME)
    small = PNL | {"PaidUpValueOfEquityShareCapital": 1e6}  # profit per share 0.0009
    assert parse(make(column("OneD", *Q4, small, eps="-0.0009")), NAME).facts.doubtful.any()


def test_eps_built_on_comprehensive_income_is_named():
    p = PNL | {"ComprehensiveIncomeForThePeriodAttributableToOwnersOfParent": 200}
    assert "comprehensive income" in parse(make(column("OneD", *Q4, p, eps=200)), NAME).warnings[0]


def test_same_number_written_twice_is_not_a_conflict():
    again = f'<f:{REV} contextRef="OneD" unitRef="INR">{1000 * CR:.2f}</f:{REV}>'
    assert get(parse(make(Q, tail=again), NAME).facts, "revenue", 3).value.item() == 1000 * CR


def test_doubtful_file_names_never_give_a_date():
    for name in ("a_1234_02082026999999_copy_5678_09092026120000.xml", NAME.replace("075712", "997712")):
        assert parse(make(), name).facts.public_estimated.all()
    assert not parse(make(), NAME.replace(".xml", " (1).xml")).facts.public_estimated.any()


def test_a_bank_in_the_name_of_an_industrial_company_is_fine():
    assert parse(make(), "BANKNOTE_PAPER_" + NAME)


def test_dated_copy_of_the_same_file_wins(tmp_path):
    inbox, store = tmp_path / "in", tmp_path / "store"
    inbox.mkdir()
    (inbox / "copy.xml").write_bytes(make())
    import_filings(inbox, store)
    (inbox / NAME).write_bytes(make())
    _, facts, log = import_filings(inbox, store)
    assert not facts.public_estimated.any() and sorted(log.status) == ["duplicate", "ok"]


def test_two_versions_without_an_order_are_both_refused(tmp_path):
    for d, eps in (("a", 90.0), ("b", 90.5)):
        (tmp_path / d).mkdir()
        (tmp_path / d / NAME).write_bytes(make(column("OneD", *Q4, PNL, eps=eps)))
    _, facts, log = import_filings(tmp_path, tmp_path / "store")
    assert facts.empty and set(log.status) == {"refused"} and log.notes.str.contains("which is newer").all()


def test_partial_refiling_never_borrows_from_the_old_one(tmp_path):
    (tmp_path / NAME).write_bytes(make())
    second = "INTEGRATED_FILING_INDAS_1600000_01082026100000_WEB.xml"
    (tmp_path / second).write_bytes(make(Q))
    _, facts, _ = import_filings(tmp_path, tmp_path / "store")
    assert "assets" in set(asof(facts, "2026-07-31").item) and "assets" not in set(asof(facts, "2026-08-02").item)


def test_upper_case_extension_is_read(tmp_path):
    (tmp_path / NAME.replace(".xml", ".XML")).write_bytes(make())
    assert not import_filings(tmp_path, tmp_path / "store")[1].empty


def test_older_comparison_column_is_left_out_not_fatal():
    old = column("PY", "2025-01-01", "2025-03-31", PNL)
    p = parse(make(Q, old), NAME)
    assert p.facts.period_end.nunique() == 1 and any("older" in w for w in p.warnings)
