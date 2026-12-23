"""The Buy / Hold / Sell rule."""

import pandas as pd
import pytest

from pflab.analyser.mark import mark


def prices(last, weeks=60):
    return pd.DataFrame({"close": [100.0] * (weeks - 1) + [last], "average": 100.0})


FLAG = [{"flag": "High debt", "status": "LOOK", "evidence": "net debt is 3.50x EBITDA"}]
LENDER = [{"flag": "High debt", "status": "HIGH", "evidence": "4.50x; includes its lending business"}]
DATA = [{"flag": "Data problem", "status": "LOOK", "evidence": "15 months"}]


@pytest.mark.parametrize(
    "flags, last, word",
    [
        ([], 110, "Buy"),
        ([], 90, "Hold"),
        (FLAG, 110, "Hold"),
        (FLAG, 90, "Sell"),
        (LENDER, 110, "Buy"),
        (DATA, 90, "Hold"),
    ],
)
def test_rule(flags, last, word):
    assert mark(flags, prices(last))["word"] == word


def test_no_mark_without_enough_prices():
    assert mark([], None)["word"] == mark([], prices(110, 30))["word"] == "No mark"


def test_says_so_when_many_checks_are_missing():
    flags = [{"flag": f"F{i}", "status": "unknown", "evidence": ""} for i in range(5)]
    assert "5 of 5 checks could not be done" in mark(flags, prices(120))["why"]
    assert "could not be done" not in mark(flags[:3], prices(120))["why"]
