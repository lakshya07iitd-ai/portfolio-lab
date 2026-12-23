"""Rivals, the price history and the short overview."""

import json
import re

import pandas as pd
import pytest

from pflab.analyser import rivals
from pflab.data import indianapi
from pflab.report import company
from test_company import YEARS
from test_ratios import INC, answer, period


def history(slope=1.0, weeks=265):
    t = pd.date_range(end="2026-12-18", periods=weeks, freq="W-FRI")
    close = pd.Series([100 + slope * i + (i % 5) for i in range(weeks)], index=t, dtype=float)
    return pd.DataFrame({"close": close, "average": close.rolling(40, min_periods=1).mean()})


def doc(symbol, cost=820, prices=None):
    inc = INC | {"TotalOperatingExpense": cost, "OperatingIncome": 1000 - cost}
    years = [period(YEARS[0], inc), *[period(y) for y in YEARS[1:]]]
    c = indianapi.parse(answer(years, code=symbol) | {"companyName": f"{symbol} Ltd"}, symbol)
    return company.document(c, None, [], history() if prices is None else prices)


def group(*costs):
    docs = [doc(s, k) for s, k in zip(("TITAN", "KALYANKJIL", "SENCO"), costs, strict=True)]
    rivals.add(docs)
    return docs


def test_each_figure_is_set_against_the_rivals_without_the_company_itself():
    margin = {d["symbol"]: d["rivals"]["figures"][1] for d in group(700, 800, 900)}
    # margins after 20 of one-offs: 32, 22, 12
    assert (margin["TITAN"]["middle"], margin["TITAN"]["result"]) == (17, "ahead")
    assert (margin["SENCO"]["middle"], margin["SENCO"]["result"]) == (27, "behind")
    assert margin["KALYANKJIL"]["result"] == "level"


def test_page_shows_rivals_overview_price_and_what_the_test_found():
    docs = group(700, 800, 900)
    html = company.page(docs[2], {d["symbol"]: d for d in docs})
    for text in (
        "Against its rivals: jewellery",
        "KALYANKJIL Ltd",
        "Middle of its rivals",
        "Behind them on",
        "written by AI",
    ):
        assert text in html
    assert "no better afterwards" in html and "Share price" in html and "200-day average: Rs" in html


def test_company_without_rivals_says_why():
    d = doc("LT")
    rivals.add([d])
    assert "No other Indian builder" in company.page(d)


def test_weak_points_come_from_the_figures():
    bad = doc("SENCO", 1100)
    rivals.add([bad])
    assert any("Operating margin slipped" in w for w in bad["weak"]) and "does not cover interest" in bad["weak"][0]


def test_price_change_needs_the_whole_period():
    assert set(doc("TITAN")["price_change"]) == {"1 year", "5 years"}
    assert set(doc("TITAN", prices=history(weeks=100))["price_change"]) == {"1 year"}


def test_groups_are_consistent():
    members = [s for g in rivals.MAP["groups"].values() for s in g]
    assert len(members) == len(set(members)) and not set(members) & set(rivals.MAP["alone"])
    assert set(members) | set(rivals.MAP["alone"]) == set(rivals.ABOUT)
    assert set(rivals.MAP["note"]) <= set(rivals.MAP["groups"])
    assert all(len(a) == 3 and not re.search("[—“”]", "".join(a)) for a in rivals.ABOUT.values())


def test_prices_are_saved_once_and_bad_rows_dropped(tmp_path, monkeypatch):
    rows = {
        "Price": [["2026-12-18", "12.5"], ["2026-12-11", "10"], ["2026-12-04", "0"]],
        "DMA200": [["2026-12-18", "11"]],
    }
    calls = []
    data = {"datasets": [{"metric": k, "values": v} for k, v in rows.items()]}
    monkeypatch.setattr(indianapi, "_get", lambda *a: calls.append(a) or data)
    for _ in range(2):
        p = indianapi.prices("ABC", store=tmp_path)
        assert list(p.close) == [10, 12.5] and p.average.iloc[-1] == 11
    assert len(calls) == 1 and json.loads(next((tmp_path / "prices").iterdir()).read_text()) == data


def test_no_prices_is_none_and_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(indianapi, "_get", lambda *a: {"datasets": []})
    assert indianapi.prices("ABC", store=tmp_path) is None and not (tmp_path / "prices").exists()


@pytest.mark.parametrize(
    "value, others, better, result",
    [(None, [1], 1, ""), (1, [], 1, ""), (5, [1, 2], 0, "higher"), (1, [3], -1, "ahead"), (-0.1, [-2], -1, "level")],
)
def test_result_words(value, others, better, result):
    assert rivals._against(value, others, better)[1] == result


def test_says_what_is_still_to_be_written_by_hand():
    left = rivals.unwritten(["TITAN", "NEW1"])
    assert list(left.values()) == [["NEW1"], ["NEW1"]]
