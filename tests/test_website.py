"""The website is built from company.json files alone. Its behaviour in a browser is checked by hand."""

import json
import re

from pflab.report import website
from test_company import YEARS, made
from test_ratios import CAS, period


def two():
    a = made()
    b = made(period(YEARS[0], cas=CAS | {"CashInterestPaid": 150}), name="Beta Ltd") | {"symbol": "B&M"}
    return [b, a]


def data(html):
    return json.loads(re.search(r'id="data">(.*?)</script>', html, re.S)[1])


def test_built_from_json_files_only(tmp_path):
    for d in two():
        (tmp_path / f"{d['symbol']}.json").write_text(json.dumps(d))
    (tmp_path / "OLD.json").write_text(json.dumps({"schema": 0}))
    assert website.build(tmp_path) == 2
    saved = [json.loads(p.read_text()) for p in sorted(tmp_path.glob("*.json"))]
    built = [d for d in saved if d["schema"] == website.SCHEMA]
    assert all("rivals" in d for d in built)
    assert (tmp_path / "index.html").read_text() == website.website(built)


def test_list_shows_flags_and_unchecked_counts():
    html = website.website(two())
    assert "1 to look into" in html and "None raised" in html and "3 not checked" in html
    assert [c["name"] for c in data(html)] == ["ABC Ltd", "Beta Ltd"]
    assert 'data-s="B&amp;M"' in html and 'id="page-B&amp;M"' in html


def test_missing_numbers_stay_unknown_and_unsorted():
    d = made(period(YEARS[0], cas={}))
    c = data(website.website([d]))[0]
    cell = next(x for x in c["cells"] if x["name"] == "Cash conversion, 3 years")
    assert (cell["text"], cell["gap"], c["sort"]["Cash conversion, 3 years"]) == ("unknown", True, None)


def test_names_cannot_break_out_of_the_data_block():
    html = website.website([made(name="</script><script>alert(1)</script>")])
    assert "<script>alert" not in html and data(html)[0]["name"].startswith("</script>")


def test_empty_site_still_builds():
    assert "0 companies" in website.website([])


def test_a_rule_that_was_not_applied_is_mentioned():
    html = website.website([made(industry="Electric Utilities")])
    assert "3 not checked, 1 not applied" in html
