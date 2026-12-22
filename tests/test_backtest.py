"""Orchestration: prefilter look-ahead, membership timing, NAV execution, identity, report gates."""

import numpy as np
import pandas as pd
import pytest

from pflab import backtest as B
from pflab.data.sources import entity_at, link_entities, load_actions
from pflab.report import metrics as M
from pflab.report import render as R
from pflab.signals import lowvol as S
from pflab.sim.costs import FundCosts
from pflab.sim.engine import Prices, Result, simulate

T = pd.Timestamp


def test_extending_the_data_leaves_past_universes_unchanged():
    """Audit case: 201 names; more than half of the most-traded ones are too new to be eligible."""
    idx = pd.bdate_range("2018-01-01", periods=504)
    names = [f"S{i:03d}" for i in range(201)]
    close = pd.DataFrame(100.0, index=idx, columns=names)
    close.iloc[:100, :101] = np.nan  # the 101 most traded names list late
    tv = pd.DataFrame(np.tile(np.arange(201, 0, -1.0), (504, 1)), index=idx, columns=names).where(close.notna())
    early, late = idx[260], idx[503]

    def universe(decisions):
        syms = B.prefilter(close, tv, decisions)
        return list(S.universe(Prices(close[syms], close.shift(1)[syms], tv[syms]), early))

    full = list(S.universe(Prices(close, close.shift(1), tv), early))
    assert len(full) == 100
    assert universe([early]) == universe([early, late]) == full


def test_mid_month_decision_cannot_see_the_month_end_snapshot():
    m = {T("2020-05-31"): ["OLD"], T("2020-06-30"): ["NEW"]}
    assert S.members_asof(m, T("2020-06-15")) == ["OLD"]
    assert S.members_asof(m, T("2020-06-30")) == ["NEW"]
    assert S.members_asof({T("2024-02-29"): ["OLD"], T("2024-03-31"): ["NEW"]}, T("2024-03-28")) == ["NEW"]


def test_universe_cache_respects_min_cover():
    idx = pd.bdate_range("2018-01-01", periods=300)
    close = pd.DataFrame(100.0, index=idx, columns=["A", "B"])
    close.iloc[60:90, 1] = np.nan
    px = Prices(close, close.shift(1), close)
    assert list(S.universe(px, idx[-1], min_cover=0.5)) == ["A", "B"]
    assert list(S.universe(px, idx[-1], min_cover=0.95)) == ["A"]


def test_no_fund_order_on_a_session_without_nav():
    idx = pd.bdate_range("2020-01-01", periods=30)
    nav = pd.Series(np.linspace(10, 12, 30), index=idx)
    px = B.fund_prices({"f": nav.drop(idx[10])}, idx)
    targets = [{"f": 1.0}, {"f": 0.0}]
    r = simulate(
        "t", px, [idx[0], idx[10]], lambda k, h: pd.Series(targets[k]), 1e4, lambda s: FundCosts(), whole_shares=False
    )
    assert list(r.trades.date) == [idx[0], idx[11]] and r.trades.price.iloc[1] == nav.iloc[11]
    with pytest.raises(ValueError, match="NAV missing"):
        B.fund_prices({"f": nav.drop(idx[5:15])}, idx)


def test_dividend_on_a_missing_index_date_is_not_lost():
    idx = pd.bdate_range("2020-01-01", periods=10)
    price = pd.Series(100.0, index=idx)
    tri = price * np.where(np.arange(10) >= 5, 1.01, 1.0)
    y = B.dividend_rate(tri.drop(idx[5]), price.drop(idx[5]), idx)
    assert y.iloc[6] == pytest.approx(0.01) and y.sum() == pytest.approx(0.01)


# ------------------------------------------------------------------ identity
def _spell(sym, isin, start, end):
    return pd.DataFrame({"date": pd.bdate_range(start, end), "sym": sym, "isin": isin})


def test_entities_follow_renames_and_splits_but_not_reused_symbols():
    long = pd.concat(
        [
            _spell("OLDNAME", "INE1", "2020-01-01", "2020-06-30"),  # rename
            _spell("NEWNAME", "INE1", "2020-07-01", "2021-12-31"),
            _spell("NEWNAME", "INE1B", "2022-01-03", "2022-12-30"),  # face-value split
            _spell("ABC", "INE2", "2020-01-01", "2020-06-30"),  # delisted...
            _spell("ABC", "INE3", "2022-01-03", "2022-12-30"),  # ...symbol reused by another company
        ]
    )
    sp = link_entities(long)
    assert entity_at(sp, "OLDNAME", T("2020-03-31")) == entity_at(sp, "NEWNAME", T("2022-03-31")) == "NEWNAME"
    assert entity_at(sp, "ABC", T("2022-03-31")) == "ABC"
    assert entity_at(sp, "ABC", T("2020-03-31")) == "ABC~20200630"


def test_isin_change_confirms_a_split_and_price_alone_does_not():
    idx = pd.bdate_range("2015-01-01", periods=20)
    close = pd.DataFrame({"A": 100.0, "B": 100.0}, index=idx)
    close.iloc[10:] = 50.0
    isin = pd.DataFrame({"A": "X1", "B": "Y1"}, index=idx)
    isin.loc[idx[11] :, "A"] = "X2"  # record date: one session after the ex-date
    acts = load_actions(Prices(close, close.shift(1)), isin)
    assert [(a.date, a.sym, a.kind, a.ratio) for a in acts if a.date == idx[10]] == [(idx[10], "A", "split", 2)]


# ------------------------------------------------------------------ report gates
def test_tracking_reports_missing_benchmark_dates_and_rejects_big_gaps():
    idx = pd.bdate_range("2020-01-01", periods=300)
    w = pd.Series(np.linspace(1, 2, 300), index=idx)
    assert M.tracking(w, w.drop(idx[50]))["missing"] == [idx[50]]
    with pytest.raises(ValueError, match="benchmark lacks"):
        M.tracking(w, w.iloc[:250])


def _res(wealth, final=1.0, **kw):
    return Result("x", wealth, final, 0.0, 0.0, 0.0, pd.DataFrame(), **kw)


def test_equal_weight_pass_cannot_stand_in_for_variant_v():
    idx = pd.bdate_range("2019-01-01", periods=750)
    rng = np.random.default_rng(0)
    tri = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 750))), index=idx)
    noisy = tri * np.exp(np.cumsum(rng.normal(0, 0.004, 750)))
    repl = {"U1 Nifty 100, E + dividend proxy": _res(tri), R.GATE_VARIANT: _res(noisy)}
    assert not R.replication_gate(repl, (tri, tri))["pass"]
    assert R.replication_gate({R.GATE_VARIANT: _res(tri)}, (tri, tri))["pass"]


def _verdicts(tmp_path, diy_final, diy_cash=0.0, diy_issuer=0.03, below=90):
    idx = pd.bdate_range("2019-01-01", "2026-12-18")
    w = pd.Series(np.linspace(1, 2, len(idx)), index=idx)
    funds = {(k, 100): _res(w, 200.0) for k in ("nifty50", "lowvol30", "quality30", "70/30")}
    one = pd.Series([1.0])
    diy = _res(w, diy_final, cash_weight=one * diy_cash, max_weight=one * diy_issuer)
    placebo = [_res(w, 0.0 if i < below else 1e9) for i in range(100)]
    results = {**funds, ("DIY-E", 100): diy}
    R.report("t", results, {}, None, {}, placebo, {}, idx[0], idx[-1], out=tmp_path, capitals=[100], main_cap=100)
    rows = [x.split("|") for x in (tmp_path / "report_t.md").read_text().splitlines() if "✅" in x or "❌" in x]
    return {c[1].strip(): "✅" in c[2] for c in rows}


def test_report_thresholds(tmp_path):
    v = _verdicts(tmp_path, diy_final=204.0)  # +2% in total over 8 years
    assert v["Final after-tax wealth > 101% of best fund"]
    assert not v["After-tax return beats best fund by > 1% per year"]
    assert not v["Above 90th placebo percentile"]  # exactly the 90th
    assert v["Average cash after rebalance ≤ 10%"] and v["No issuer above 6% after a rebalance"]
    v = _verdicts(tmp_path, diy_final=250.0, diy_cash=0.11, diy_issuer=0.07, below=91)
    assert v["After-tax return beats best fund by > 1% per year"] and v["Above 90th placebo percentile"]
    assert not v["Average cash after rebalance ≤ 10%"] and not v["No issuer above 6% after a rebalance"]
