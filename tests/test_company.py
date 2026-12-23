"""The company page draws only company.json, and never hides what is missing."""

import json

import pytest

from pflab import cli
from pflab.data import indianapi, sources, xbrl
from pflab.data.indianapi import parse
from pflab.report import company
from test_ratios import BAL, CAS, INC, answer, period

YEARS = [f"{y}-03-31" for y in (2026, 2025, 2024, 2023, 2022)]


def made(first=None, name="ABC Ltd", **more):
    periods = [first or period(YEARS[0]), *[period(e) for e in YEARS[1:]]]
    return company.document(parse(answer(periods, **more) | {"companyName": name}, "ABC"), None, ["not compared"])


def test_page_needs_only_the_json():
    d = made()
    again = json.loads(json.dumps(d, allow_nan=False))
    assert company.page(again) == company.page(d)


def test_missing_numbers_are_null_with_a_reason_and_shown():
    d = made(period(YEARS[0], bal={k: v for k, v in BAL.items() if k != "TotalDebt"}))
    cell = next(r for r in d["ratios"] if r["name"] == "ROCE")["values"][-1]
    assert cell == {"period": "2026-03-31", "value": None, "why": "unknown"}
    assert d["accounts"]["net_debt"][-1] is None
    assert "Net debt: unknown" in company.page(d)


def test_headline_names_flags_and_says_what_was_not_checked():
    quiet = company.page(made())
    assert "No red flag raised" in quiet and "3 of 13 checks could not be done" in quiet
    loud = company.page(made(period(YEARS[0], cas=CAS | {"CashInterestPaid": 150})))
    assert "<h2>Thin interest cover</h2>" in loud and "1 to look into" in loud


def test_page_always_states_its_limits():
    html = company.page(made())
    for line in (
        "have not been compared with the annual report",
        "Private use only",
        "They are not advice, and must not be shared",
    ):
        assert line in html


def test_names_from_the_source_cannot_become_code():
    html = company.page(made(name="<script>alert(1)</script>", industry='"><img src=x>'))
    assert "<script>alert" not in html and "<img" not in html


def test_losses_and_net_cash_draw_below_the_line():
    loss = INC | {"IncomeAvailabletoComExclExtraOrd": -300}
    html = company.page(made(period(YEARS[0], loss, BAL | {"TotalDebt": 0})))
    assert "Profit: Rs −295 crore" in html and "Net debt: Rs −60 crore" in html


@pytest.mark.parametrize(
    "value, text",
    [(1075675, "10,75,675"), (999, "999"), (1000, "1,000"), (-100000, "−1,00,000"), (-0.2, "0"), (0, "0")],
)
def test_indian_digit_groups(value, text):
    assert company.rupees(value) == text


@pytest.mark.parametrize("low, high", [(0, 0.03), (0, 7), (-1079, 5590), (0, 10.76), (-5, 0), (0, 100)])
def test_axis_covers_the_data_with_few_ticks(low, high):
    t = company._ticks(low, high)
    assert t[0] <= low and t[-1] >= high and 2 <= len(t) <= 7 and any(abs(x) < 1e-9 for x in t)


def test_command_writes_both_files(tmp_path, monkeypatch):
    monkeypatch.setattr(indianapi, "STORE", tmp_path)
    monkeypatch.setattr(xbrl, "STORE", tmp_path)
    monkeypatch.setattr(sources, "ROOT", tmp_path)
    monkeypatch.setattr(indianapi, "prices", lambda *a: None)
    (tmp_path / "ABC__2026-12-23.json").write_text(json.dumps(answer([period(e) for e in YEARS])))
    cli.main(["analyse", "ABC"])
    d = json.loads((tmp_path / "site" / "ABC.json").read_text())
    assert d["schema"] == company.SCHEMA and d["source"]["fetched"] == "2026-12-23"
    assert (tmp_path / "site" / "ABC.html").read_text() == company.page(d, {"ABC": d})
    assert d["mark"]["word"] == "No mark" and d["prices"] is None


def test_a_flag_that_did_not_fire_cannot_be_misread():
    html = company.page(made())
    assert "Not found: Profit does not cover interest" in html and "Unknown: Pledged shares" in html


def test_newest_year_comes_first_in_every_table_row():
    first = INC | {"TotalRevenue": 1200, "TotalOperatingExpense": 1020}
    html = company.page(made(period(YEARS[0], first)))
    head, revenue = html.split("<thead>")[1], html.split('<th scope="row">Revenue</th>')[1]
    assert head.index("Now") < head.index("Mar 2026") < head.index("Mar 2025")
    assert revenue.startswith("<td></td><td>1,200</td><td>1,000</td>")


def test_large_axis_labels_switch_to_lakh_crore_before_they_are_cut_off():
    html = company._chart("Revenue", ["2026-03-31"], [("Revenue", [87584])], "cr")
    assert "Rs lakh crore" in html and "100,000" not in html and "1,00,000" not in html


def test_a_lender_inside_the_group_is_explained_on_the_page_and_beside_the_flag():
    d = answer([period(YEARS[0], bal=BAL | {"TotalDebt": 900}), *[period(e) for e in YEARS[1:]]], code="M&M")
    page = company.page(company.document(parse(d, "M&M"), None, []))
    assert "Know this first" in page and "Mahindra Finance" in page and "includes its lending business" in page
    plain = company.page(made(period(YEARS[0], INC | {"UnusualExpense(Income)": 0})))
    assert "Know this first" not in plain


def test_december_year_ends_are_named_as_such():
    years = [period(f"{y}-12-31") for y in range(2025, 2020, -1)]
    html = company.page(company.document(parse(answer(years), "ABC"), None, []))
    assert "year to December" in html and "Dec 2025" in html and "March" not in html
