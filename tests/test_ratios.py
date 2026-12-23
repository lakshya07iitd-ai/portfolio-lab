"""Ratios from indianapi.in responses. All figures are invented; the expected answers were worked out by hand."""

import json
from pathlib import Path

import pandas as pd
import pytest

from pflab import cli
from pflab.analyser import metrics
from pflab.data import indianapi
from pflab.data.indianapi import Unusable, parse

INC = {
    "TotalRevenue": 1000,
    "TotalOperatingExpense": 820,
    "OperatingIncome": 180,
    "UnusualExpense(Income)": 20,
    "IncomeAvailabletoComExclExtraOrd": 95,
    "MinorityInterest": -5,
    "Depreciation/Amortization": 50,
}
BAL = {
    "TotalAssets": 1500,
    "TotalLiabilities": 700,
    "TotalEquity": 800,
    "MinorityInterest": 40,
    "TotalDebt": 360,
    "Cash": 50,
    "CashEquivalents": 10,
    "ShortTermInvestments": 100,
    "AccountsReceivable-TradeNet": 110,
    "TotalInventory": 200,
    "TotalCurrentAssets": 600,
    "TotalCurrentLiabilities": 400,
    "TotalCommonSharesOutstanding": 10,
}
CAS = {
    "CashfromOperatingActivities": 150,
    "CashfromInvestingActivities": -90,
    "CashfromFinancingActivities": -40,
    "NetChangeinCash": 20,
    "CapitalExpenditures": -80,
    "CashInterestPaid": 25,
}
# the years before: less revenue, smaller balances
INC0 = INC | {"TotalRevenue": 800, "TotalOperatingExpense": 620, "IncomeAvailabletoComExclExtraOrd": 76}
BAL0 = BAL | {"TotalAssets": 1300, "TotalLiabilities": 600, "TotalEquity": 700, "MinorityInterest": 20}
BAL0 |= {"TotalDebt": 280, "AccountsReceivable-TradeNet": 90}
QUARTER = {k: v / 4 for k, v in INC.items()}


def period(end, inc=INC, bal=BAL, cas=CAS, kind="Annual", months=12):
    def rows(d):
        return [{"key": k, "value": str(v)} for k, v in d.items()]

    inc = inc | {"periodLength": months, "periodType": "Months"} if inc else {}
    return {"EndDate": end, "Type": kind, "stockFinancialMap": {"INC": rows(inc), "BAL": rows(bal), "CAS": rows(cas)}}


def quarter(end, inc=QUARTER, bal=None):
    return period(end, inc, bal or {}, {}, "Interim", 3)


THREE = [period("2026-03-31"), period("2025-03-31", INC0, BAL0), period("2024-03-31", INC0, BAL0)]


def answer(periods=THREE, price=190, cap=1900, industry="Paper", code="ABC", **more):
    return {
        "companyName": "ABC Ltd",
        "industry": industry,
        "companyProfile": {"exchangeCodeNse": code, "isInId": "INE000A01010"},
        "stockDetailsReusableData": {"price": str(price), "marketCap": str(cap), "date": "23 Dec 2026"},
        "financials": periods,
    } | more


def get(data, metric, end="2026-03-31"):
    r = metrics.ratios(parse(data, "ABC")).set_index(["metric", "period"])
    return r.loc[(metric, end if end == metrics.LATEST else pd.Timestamp(end))]


@pytest.mark.parametrize(
    "metric, expected",
    [
        ("ROCE", 100 * 200 / 1100),  # EBIT 180+20; capital (800+40+360) and (700+20+280), average 1100
        ("Cash conversion, 3 years", 450 / (100 + 81 + 81)),
        ("Interest cover (approx.)", 8),
        ("Net debt / EBITDA", 300 / 250),
        ("Cash left after capex and interest", 45),
        ("Cash left after capex and interest, 3 years", 135),
        ("EBIT margin", 20),
        ("Revenue growth", 25),
        ("Receivable days", 36.5),
        ("Profit growth", 25),
        ("EBITDA margin", 25),
        ("Net margin", 10),  # minority profit counts: 95 + 5
        ("ROE", 100 * 95 / 750),
        ("Debt / equity", 360 / 840),
        ("Net debt / EBITDA, less short-term investments", 200 / 250),
        ("Accrual gap", 100 * (100 - 150) / 1400),
        ("Inventory days, on sales", 73),
        ("Current ratio", 1.5),
    ],
)
def test_worked_example(metric, expected):
    r = get(answer(), metric)
    assert r.value == pytest.approx(expected) and r.why == ""


def test_price_ratios_use_the_last_full_year_without_quarters():
    assert get(answer(), "P/E", "latest").value == pytest.approx(20)
    assert get(answer(), "P/B", "latest").value == pytest.approx(1900 / 800)
    assert get(answer(), "EV / EBIT", "latest").value == pytest.approx((1900 + 360 + 40 - 60) / 200)


def test_price_ratios_use_four_quarters_only_when_all_four_exist():
    better = QUARTER | {"IncomeAvailabletoComExclExtraOrd": 50}
    ends = ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31"]
    q = [quarter(e, better) for e in ends]
    assert get(answer(THREE + q), "P/E", "latest").value == pytest.approx(1900 / 200)
    assert get(answer(THREE + q[:1] + q[2:]), "P/E", "latest").value == pytest.approx(20)
    # a quarter with no profit lines (seen for Vikas Lifecare) is missing, not zero
    assert get(answer(THREE + q[:3] + [quarter(ends[3], {})]), "P/E", "latest").value == pytest.approx(20)


def test_newest_balance_sheet_is_used_for_enterprise_value():
    q = [quarter("2026-09-30", bal={k: v for k, v in BAL.items() if k != "Cash"} | {"TotalDebt": 460})]
    assert get(answer(THREE + q), "EV / EBIT", "latest").value == pytest.approx((1900 + 460 + 40 - 10) / 200)


def test_three_year_growth_needs_the_year_three_years_back():
    assert get(answer(), "Revenue growth, 3 years a year").why == metrics.UNKNOWN
    old = INC0 | {"TotalRevenue": 512, "TotalOperatingExpense": 332}
    four = [*THREE, period("2023-03-31", old, BAL0)]
    assert get(answer(four), "Revenue growth, 3 years a year").value == pytest.approx(25)


def test_a_missing_year_gives_unknown_not_a_two_year_change():
    gap = answer([THREE[0], THREE[2]])
    for m in ("Revenue growth", "ROCE", "Receivable days", "Cash conversion, 3 years"):
        assert get(gap, m).why == metrics.UNKNOWN


@pytest.mark.parametrize(
    "key, metric", [("TotalDebt", "Debt / equity"), ("AccountsReceivable-TradeNet", "Receivable days")]
)
def test_missing_lines_are_unknown_never_zero(key, metric):
    bal = {k: v for k, v in BAL.items() if k != key}
    assert get(answer([period("2026-03-31", bal=bal), *THREE[1:]]), metric).why == metrics.UNKNOWN


def test_missing_interest_with_debt_is_unknown():
    for cas in ({k: v for k, v in CAS.items() if k != "CashInterestPaid"}, CAS | {"CashInterestPaid": 0}):
        assert (
            get(answer([period("2026-03-31", cas=cas), *THREE[1:]]), "Interest cover (approx.)").why == metrics.UNKNOWN
        )


def test_losses_are_not_meaningful():
    loss = INC | {"IncomeAvailabletoComExclExtraOrd": -400}
    data = answer([period("2026-03-31", loss), *THREE[1:]])
    for m, end in (("P/E", "latest"), ("Profit growth", "2026-03-31"), ("Cash conversion, 3 years", "2026-03-31")):
        assert get(data, m, end).why == metrics.NOT_MEANINGFUL


def test_joint_venture_profit_and_other_sales_are_counted():
    """NTPC: "Revenue" and "NetIncomeAfterTaxes" are both short of the filed totals."""
    inc = INC | {"Revenue": 900, "NetIncomeAfterTaxes": 60}
    c = parse(answer([period("2026-03-31", inc)]), "ABC")
    assert (c.years.revenue.iloc[-1], c.years.profit.iloc[-1]) == (1000, 100)


def test_march_quarter_balances_are_used_only_when_both_ends_have_them():
    march = BAL | {"AccountsReceivable-TradeNet": 50}
    one = THREE + [quarter("2026-03-31", bal=march)]
    assert get(answer(one), "Receivable days").value == pytest.approx(36.5)
    assert get(answer(one + [quarter("2025-03-31", bal=march)]), "Receivable days").value == pytest.approx(18.25)
    assert any("wider definition" in n for n in metrics.notes(parse(answer(one), "ABC")))


@pytest.mark.parametrize(
    "change, metric",
    [
        ({"inc": INC | {"OperatingIncome": 300}}, "EBIT margin"),
        ({"bal": BAL | {"TotalEquity": 900}}, "ROE"),
        ({"cas": CAS | {"NetChangeinCash": 90}}, "Cash conversion, 3 years"),
    ],
)
def test_statements_that_contradict_themselves_are_held_back(change, metric):
    data = answer([period("2026-03-31", **change), *THREE[1:]])
    assert get(data, metric).why == metrics.UNKNOWN
    assert any("left out" in w for w in parse(data, "ABC").warnings)


def test_a_15_month_year_is_left_out():
    c = parse(answer([period("2026-03-31", months=15), *THREE[1:]]), "ABC")
    assert list(c.years.index.year) == [2024, 2025] and "15 months" in c.warnings[0]


@pytest.mark.parametrize(
    "data, message",
    [
        (answer(code="XYZ"), "asked for ABC"),
        (answer(industry="Regional Banks"), "not supported"),
        (answer(industry="Consumer Financial Services"), "not supported"),
        (
            answer([period("2026-03-31", bal={k: v for k, v in BAL.items() if k != "TotalCurrentAssets"})]),
            "not supported",
        ),
        (answer([]), "no yearly accounts"),
        (answer([THREE[0], period("2026-03-31", INC | {"TotalRevenue": 1001})]), "two annual periods"),
        ({"error": "Stock not found"}, "Stock not found"),
    ],
)
def test_unusable_answers_are_refused(data, message):
    with pytest.raises(Unusable, match=message):
        parse(data, "ABC")


def test_market_value_that_does_not_fit_the_price_blocks_price_ratios():
    assert get(answer(cap=3800), "P/E", "latest").why == metrics.UNKNOWN


class Reply:
    def __init__(self, data, status=200):
        self.data, self.status_code, self.ok = data, status, status == 200

    def json(self):
        return self.data


def test_saved_copy_saves_credits(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(indianapi.requests, "get", lambda *a, **k: calls.append(k) or Reply(answer()))
    indianapi.load("abc", store=tmp_path)
    indianapi.load("ABC", store=tmp_path)
    assert len(calls) == 1
    indianapi.load("ABC", refresh=True, store=tmp_path)
    assert len(calls) == 2


def test_failures_are_not_saved_and_bad_symbols_not_sent(tmp_path, monkeypatch):
    monkeypatch.setattr(indianapi.requests, "get", lambda *a, **k: Reply({"error": "Stock not found"}))
    with pytest.raises(Unusable):
        indianapi.load("ABC", store=tmp_path)
    monkeypatch.setattr(indianapi.requests, "get", lambda *a, **k: Reply({}, 401))
    with pytest.raises(Unusable, match="key"):
        indianapi.load("ABC", store=tmp_path)
    assert not list(tmp_path.iterdir())
    with pytest.raises(Unusable, match="not an NSE symbol"):
        indianapi.load("../ABC", store=tmp_path)


def test_differences_from_filings_are_listed():
    end = pd.Timestamp("2026-03-31")
    items = {
        "revenue": 1000,
        "pat": 90,
        "pbt_before_exceptional": 190,
        "finance_cost": 30,
        "other_income": 20,
        "cfo": 150,
    }
    facts = pd.DataFrame(
        [("ABC", "consolidated", pd.Timestamp("2025-04-01"), end, k, v * 1e7) for k, v in items.items()],
        columns=["symbol", "basis", "period_start", "period_end", "item", "value"],
    )
    assert indianapi.against_filings(parse(answer(), "ABC"), facts) == ["Mar 2026 profit: source 100.00, filing 90.00"]


def test_command_shows_missing_numbers_and_refuses_banks(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(indianapi, "STORE", tmp_path)
    (tmp_path / "ABC__2026-12-23.json").write_text(json.dumps(answer()))
    (tmp_path / "BNK__2026-12-23.json").write_text(json.dumps(answer(code="BNK", industry="Regional Banks")))
    cli.main(["ratios", "ABC", "BNK"])
    out = capsys.readouterr().out
    assert "20.00x" in out and "unknown" in out and "BNK: bank, lender or insurer" in out


def test_snapshot_never_reaches_a_backtest():
    src = Path(indianapi.__file__).parents[1]
    files = [src / "backtest.py", *(src / "signals").glob("*.py"), *(src / "sim").glob("*.py")]
    assert not [f.name for f in files if "indianapi" in f.read_text() or "analyser" in f.read_text()]


def test_a_quarter_listed_twice_with_the_same_figures_is_used_once():
    q = quarter("2026-06-30")
    again = q | {"stockFinancialMap": q["stockFinancialMap"] | {"BAL": []}}
    c = parse(answer([*THREE, q, again]), "ABC")
    assert list(c.quarters.index) == [pd.Timestamp("2026-06-30")]


def test_price_after_a_split_is_held_back():
    d = answer()
    d["stockDetailsReusableData"] |= {"ylow": str(10 * float(d["stockDetailsReusableData"]["price"])), "yhigh": "1e9"}
    c = parse(d, "ABC")
    assert "52-week range" in c.warnings[0] and pd.isna(c.market_cap)
    d["stockDetailsReusableData"]["ylow"] = str(1.1 * float(d["stockDetailsReusableData"]["price"]))
    assert not parse(d, "ABC").warnings  # an ordinary new low


def test_pe_is_not_shown_when_the_profit_is_a_one_off_gain():
    gain = INC | {"UnusualExpense(Income)": -300}
    r = metrics.ratios(parse(answer([period("2026-03-31", gain), *THREE[1:]]), "ABC"))
    assert r[r.metric == "P/E"].why.item() == "not meaningful"


def test_big_one_offs_are_explained_and_small_ones_are_not():
    c = parse(answer([period("2026-03-31", INC | {"UnusualExpense(Income)": -30}), *THREE[1:]]), "ABC")
    assert "one-off gains of Rs 30 crore" in metrics.context(c)[0]
    c = parse(answer([period("2026-03-31", INC | {"UnusualExpense(Income)": 5}), *THREE[1:]]), "ABC")
    assert metrics.context(c) == []


def test_years_before_a_split_off_company_had_a_business_are_dropped():
    empty = period("2023-03-31", {"TotalRevenue": 0, "TotalOperatingExpense": 0, "OperatingIncome": 0}, {}, {})
    assert pd.Timestamp("2023-03-31") not in parse(answer([*THREE, empty]), "ABC").years.index


def test_no_answer_from_the_service_is_reported_not_a_crash(tmp_path, monkeypatch):
    def fail(*a, **k):
        raise indianapi.requests.ConnectionError

    monkeypatch.setattr(indianapi.requests, "get", fail)
    with pytest.raises(Unusable, match="did not answer"):
        indianapi.load("ABC", store=tmp_path)


def test_companies_are_loaded_together_but_come_back_in_order(monkeypatch, capsys):
    import time

    from pflab import cli

    def load(symbol, refresh):
        time.sleep(0.05 if symbol == "AAA" else 0)
        if symbol == "BAD":
            raise indianapi.Unusable("BAD: no accounts")
        return symbol

    monkeypatch.setattr(indianapi, "load", load)
    assert list(cli.each(["AAA", "BAD", "CCC"], False)) == ["AAA", "CCC"]
    assert "BAD: no accounts" in capsys.readouterr().out
