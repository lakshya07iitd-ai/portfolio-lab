"""The competitor finder, on invented companies."""

import numpy as np
import pandas as pd

from pflab.analyser import finder, rivals

DATES = [f"{t:%Y-%m-%d}" for t in pd.date_range("2024-01-05", periods=120, freq="W-FRI")]


def firm(symbol, text="", moves=None, peers=(), industry="", name=None):
    close = None if moves is None else {"dates": DATES, "close": list(100 * np.exp(np.cumsum(moves)))}
    clues = {"text": text, "peers": list(peers)}
    return {"symbol": symbol, "name": name or f"{symbol} Ltd", "industry": industry, "clues": clues, "prices": close}


def market():
    rng = np.random.default_rng(0)
    paint, bank, noise = (rng.normal(0, 0.03, 120) for _ in range(3))
    return [
        firm("AAA", "Makes decorative paint, enamel and primer", paint + rng.normal(0, 0.01, 120), ["BBB"], "Paint"),
        firm("BBB", "Paint, enamel and primer for homes", paint + rng.normal(0, 0.01, 120), ["AAA"], "Paint"),
        firm("CCC", "Runs hospitals and clinics", bank, [], "Health"),
        firm("DDD", "Runs hospitals, clinics and pharmacies", bank + rng.normal(0, 0.01, 120), [], "Health"),
        firm("EEE", "Grows shrimp", noise, [], "Food"),
    ]


def test_finds_the_competitor_and_says_why():
    found = finder.find(market())
    assert [found[s][0]["symbol"] for s in ("AAA", "BBB", "CCC", "DDD")] == ["BBB", "AAA", "DDD", "CCC"]
    why = "; ".join(found["AAA"][0]["why"])
    assert found["AAA"][0]["sure"] and "enamel" in why and "named as a peer" in why and "same industry" in why


def test_says_nothing_when_no_company_is_close():
    assert finder.find(market())["EEE"] == []
    assert finder.find(market()[:1]) == {"AAA": []}


def test_a_missing_clue_is_left_out_not_counted_as_zero():
    docs = market()
    docs[0]["clues"] = {"text": "", "peers": []}
    assert finder.find(docs)["AAA"][0]["symbol"] == "BBB"
    docs[0]["prices"] = None  # neither text nor prices: the industry label alone is not enough
    assert finder.find(docs)["AAA"] == []


def test_sister_companies_are_not_competitors():
    docs = market()
    docs[0]["name"], docs[1]["name"] = "Adani Paint", "Adani Colours Ltd"
    assert "BBB" not in [p["symbol"] for p in finder.find(docs)["AAA"]]
    assert finder.sisters("Bharat Electronics", "Bharat Petroleum") is False


def test_names_match_across_spellings():
    assert finder.plain("Bharat Forge Ltd.") == finder.plain("The Bharat Forge Company Limited")


def test_groups_made_by_hand_win_over_the_finder(monkeypatch):
    called = []
    monkeypatch.setattr(finder, "find", lambda docs: called.append(1) or {})
    from test_rivals import doc

    rivals.add([doc("TITAN"), doc("SENCO")])
    assert not called


def test_page_explains_an_automatic_pick(monkeypatch):
    from pflab.report import company
    from test_rivals import doc

    docs = [doc("NEW1"), doc("TITAN")]
    pick = {"symbol": "TITAN", "score": 0.4, "sure": True, "why": ["both describe: gold"]}
    monkeypatch.setattr(finder, "find", lambda d: {"NEW1": [pick]})
    rivals.add(docs)
    html = company.page(docs[0], {d["symbol"]: d for d in docs})
    assert "Against its likely rivals" in html and "(likely): both describe: gold" in html
