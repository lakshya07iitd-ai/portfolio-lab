"""Red flags on invented accounts: each rule at both sides of its limit, and unknown when data is missing."""

import json

import pytest

from pflab import cli
from pflab.analyser import flags
from pflab.data import indianapi, xbrl
from pflab.data.indianapi import parse
from test_ratios import BAL, CAS, INC, answer, period

YEARS = [f"{y}-03-31" for y in (2026, 2025, 2024, 2023, 2022)]


def company(inc=None, bal=None, cas=None, industry="Paper", every=False, years=YEARS, extra=None):
    """Five equal years; the changes apply to the newest, or to all of them."""

    def fix(i, base, change):
        return base | (change or {}) if every or i == 0 else base

    periods = [period(e, fix(i, INC, inc), fix(i, BAL, bal), fix(i, CAS, cas)) for i, e in enumerate(years)]
    return parse(answer(periods + (extra or []), industry=industry), "ABC")


def status(c, flag, opinion=None):
    return flags.check(c, opinion).set_index("flag").status[flag]


def cash(cfo, interest=25):
    """Cash flow lines that still add up."""
    return CAS | {"CashfromOperatingActivities": cfo, "NetChangeinCash": cfo - 130, "CashInterestPaid": interest}


def test_healthy_company_is_clear_or_unknown_only():
    t = flags.check(company())
    assert set(t.status) == {flags.CLEAR, flags.UNKNOWN}
    # what this source cannot show must never look clean
    unknown = set(t.flag[t.status == flags.UNKNOWN])
    assert unknown == {"Modified audit opinion", "Auditor resigned, default, going concern", "Pledged shares"}


@pytest.mark.parametrize(
    "interest, fact, thin",
    [
        (201, flags.RAISED, flags.EXEMPT),  # EBIT is 200
        (200, flags.CLEAR, flags.RAISED),
        (134, flags.CLEAR, flags.RAISED),  # 1.49
        (133, flags.CLEAR, flags.CLEAR),  # 1.504
    ],
)
def test_interest_cover(interest, fact, thin):
    c = company(cas=cash(150, interest))
    assert (status(c, "Profit does not cover interest"), status(c, "Thin interest cover")) == (fact, thin)


def test_no_debt_is_clear_but_debt_without_interest_is_unknown():
    free = company(bal={"TotalDebt": 0}, cas=cash(150, 0))
    assert status(free, "Profit does not cover interest") == status(free, "Thin interest cover") == flags.CLEAR
    odd = company(cas=cash(150, 0))
    assert status(odd, "Profit does not cover interest") == status(odd, "Thin interest cover") == flags.UNKNOWN


def test_trial_limit_is_recorded_without_raising():
    t = flags.check(company(cas=cash(150, 100))).set_index("flag")  # cover 2.0
    assert (t.status["Thin interest cover"], t.trial["Thin interest cover"]) == (flags.CLEAR, True)


def test_negative_equity():
    assert status(company(bal={"TotalEquity": -10, "TotalLiabilities": 1510}), "Negative equity") == flags.RAISED


def test_cash_drain_needs_two_years():
    assert status(company(cas=cash(10)), "Cash drain") == flags.CLEAR
    assert status(company(cas=cash(10), every=True), "Cash drain") == flags.RAISED
    assert status(company(years=YEARS[:1]), "Cash drain") == flags.UNKNOWN


@pytest.mark.parametrize("cfo, expected", [(79, flags.RAISED), (80, flags.CLEAR)])
def test_cash_conversion(cfo, expected):
    c = company(cas=cash(cfo), every=True)  # profit is 100 a year
    assert status(c, "Weak cash conversion") == expected


def test_cash_conversion_is_not_applied_after_two_loss_years():
    def y(end, owners):
        return period(end, INC | {"IncomeAvailabletoComExclExtraOrd": owners})

    c = parse(answer([y(YEARS[0], 900), y(YEARS[1], -50), y(YEARS[2], -50), *map(period, YEARS[3:])]), "ABC")
    assert status(c, "Weak cash conversion") == flags.EXEMPT


def test_accrual_gap_counts_only_with_weak_cash_conversion():
    # newest year: profit 400, cash 150, assets 1500 -> 16.7%
    high = INC | {"IncomeAvailabletoComExclExtraOrd": 395}
    assert status(company(inc=high), "High accrual gap") == flags.RAISED  # 450 / 600 = 0.75
    rich = [period(YEARS[0], high), *[period(e, cas=cash(400)) for e in YEARS[1:]]]
    c = flags.check(parse(answer(rich), "ABC")).set_index("flag")
    assert c.status["High accrual gap"] == flags.CLEAR and "above the limit" in c.evidence["High accrual gap"]


@pytest.mark.parametrize(
    "base, newest, expected",
    [
        (110, 166, flags.RAISED),  # 40.15 -> 50.37 days: +25.5%, +10.2
        (110, 164, flags.CLEAR),  # 50.005 days: +9.9 days
        (200, 290, flags.CLEAR),  # 73 -> 89.4 days: +16.4 but only 22.5%
        (20, 40, flags.CLEAR),  # +50% but only 3.7 days
    ],
)
def test_receivable_days_need_both_rises(base, newest, expected):
    key = "AccountsReceivable-TradeNet"
    bals = [BAL | {key: newest}, *[BAL | {key: base}] * 4]
    c = parse(answer([period(e, bal=b) for e, b in zip(YEARS, bals, strict=True)]), "ABC")
    assert status(c, "Receivable days up") == expected


def test_days_use_one_definition_for_all_years():
    """A narrower March-quarter figure must not hide or invent a rise."""
    march = [period(e, {}, BAL | {"TotalInventory": 20}, {}, "Interim", 3) for e in YEARS[:2]]
    t = flags.check(company(extra=march)).set_index("flag")
    assert t.evidence["Inventory days up"].startswith("73 days; 73")


def test_days_need_five_year_ends():
    assert status(company(years=YEARS[:4]), "Receivable days up") == flags.UNKNOWN


@pytest.mark.parametrize(
    "debt, expected", [(810, flags.CLEAR), (811, flags.RAISED), (1060, flags.RAISED), (1061, flags.HIGH)]
)
def test_debt_levels(debt, expected):
    assert status(company(bal={"TotalDebt": debt}), "High debt") == expected  # cash 60, EBITDA 250


def test_debt_without_ebitda_is_high_and_power_is_exempt():
    loss = {"TotalOperatingExpense": 1200, "OperatingIncome": -200}
    assert status(company(inc=loss), "High debt") == flags.HIGH
    assert status(company(inc=loss, bal={"TotalDebt": 10}), "High debt") == flags.CLEAR
    assert status(company(bal={"TotalDebt": 2000}, industry="Electric Utilities"), "High debt") == flags.EXEMPT


def test_inventory_is_not_judged_for_software():
    assert status(company(industry="Software & Programming"), "Inventory days up") == flags.EXEMPT


@pytest.mark.parametrize(
    "said, expected",
    [
        ("Declaration of unmodified opinion", flags.CLEAR),
        ("Statement on Impact of Audit Qualification", flags.RAISED),
        ("Not applicable", flags.UNKNOWN),
        (None, flags.UNKNOWN),
    ],
)
def test_audit_opinion(said, expected):
    assert status(company(), "Modified audit opinion", said) == expected


def test_contradicting_accounts_raise_a_data_flag_and_leave_unknowns():
    c = company(bal={"TotalEquity": 900})
    assert status(c, "Data problem") == flags.RAISED
    assert status(c, "Negative equity") == status(c, "High debt") == flags.UNKNOWN


def test_command_uses_the_opinion_in_the_filing_log(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(indianapi, "STORE", tmp_path)
    monkeypatch.setattr(xbrl, "STORE", tmp_path)
    (tmp_path / "ABC__2026-12-23.json").write_text(json.dumps(answer([period(e) for e in YEARS])))
    (tmp_path / "log.csv").write_text(
        "filing,status,symbol,basis,period_end,opinion,auditor,notes\n"
        "a.xml,ok,ABC,consolidated,2026-03-31,Declaration of unmodified opinion,X,\n"
    )
    cli.main(["flags", "ABC"])
    out = capsys.readouterr().out
    assert "clear       Modified audit opinion" in out and "unknown     Pledged shares" in out
