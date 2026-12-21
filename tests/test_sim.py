"""Simulation engine: splits, FIFO, cash reconciliation, dividends."""

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from pflab.data.synthetic import market
from pflab.sim.costs import EquityCosts
from pflab.sim.engine import Prices, simulate

T = pd.Timestamp


# ------------------------------------------------------------------ prices/splits
def _flat(n_days=30, split_day=10, ratio=2.0):
    idx = pd.bdate_range("2020-01-01", periods=n_days)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    close.iloc[split_day:] = 100.0 / ratio
    prev = close.shift(1)
    prev.iloc[split_day] = 100.0 / ratio  # NSE-style adjusted previous close
    return close, prev


def test_split_conserves_wealth():
    close, prev = _flat()
    px = Prices(close, prev)
    d0 = close.index[0]
    res = simulate(
        "t",
        px,
        [d0],
        lambda k, h: pd.Series({"A": 1.0}),
        100_000,
        lambda s: EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0, dp_per_scrip_sell_day=0),
        whole_shares=False,
        cash_buffer=0.0,
    )
    assert res.wealth.max() - res.wealth.min() < 1e-6
    assert res.taxes == pytest.approx(0, abs=1e-6)


# ------------------------------------------------------------------ FIFO
def test_fifo_consumes_oldest_lot():
    idx = pd.bdate_range("2021-01-01", "2023-06-30")
    price = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    close = pd.DataFrame({"A": price})
    px = Prices(close, close.shift(1))
    d1, d2, d3 = T("2021-01-04"), T("2022-03-01"), T("2022-09-01")
    w = {0: 0.5, 1: 1.0, 2: 0.5}
    res = simulate(
        "t",
        px,
        [d1, d2, d3],
        lambda k, h: pd.Series({"A": w[k]}),
        100_000,
        lambda s: EquityCosts(),
        whole_shares=True,
        cash_buffer=0.0,
        band=0.0,
    )
    at_d3 = [c for d, g, c in res.realised if d == d3]
    # FIFO: the d1 lot (held > 1y) is consumed before the d2 lot (< 1y) -> only LT gains at d3
    assert at_d3 and set(at_d3) == {"lt"}


# ------------------------------------------------------------------ cash reconciliation
@settings(max_examples=25, deadline=None)
@given(seed=st.integers(0, 10_000), cap=st.floats(50_000, 2_000_000))
def test_cash_reconciles(seed, cap):
    close, prev, tv = market(n=40, start="2019-01-01", end="2021-12-31", seed=seed)
    px = Prices(close, prev, tv)
    rng = np.random.default_rng(seed)
    dates = list(close.index[::60])

    def tf(k, held):
        names = rng.choice(close.columns, 5, replace=False)
        return pd.Series(0.2, index=names)

    res = simulate("t", px, dates, tf, cap, lambda s: EquityCosts())
    t = res.trades
    flow = -(t.shares * t.price).sum() - t.cost.sum()
    assert res.post_tax_final == pytest.approx(cap + flow - res.taxes, rel=1e-9, abs=1e-4)


def test_unadjusted_split_detected_and_conserves_wealth():
    idx = pd.bdate_range("2020-01-01", periods=30)
    close = pd.DataFrame({"A": 1000.0}, index=idx)
    close.iloc[10:] = 100.0  # 1:10 split
    prev = close.shift(1)  # NOT adjusted: prev on split day = 1000
    px = Prices(close, prev)
    assert px.split_events == [(idx[10], "A", 10.0)]
    assert abs(px.ret.iloc[10, 0]) < 1e-9
    res = simulate(
        "t",
        px,
        [idx[0]],
        lambda k, h: pd.Series({"A": 1.0}),
        100_000,
        lambda s: EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0, dp_per_scrip_sell_day=0),
        whole_shares=False,
        cash_buffer=0.0,
    )
    assert res.wealth.max() - res.wealth.min() < 1e-6


def test_real_crash_not_treated_as_split():
    idx = pd.bdate_range("2020-01-01", periods=30)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    close.iloc[10:] = 63.0  # -37%: not near any standard ratio, above 0.70 cutoff anyway
    px = Prices(close, close.shift(1))
    assert px.split_events == []


def test_dividend_proxy_accrues_and_is_taxed():
    idx = pd.bdate_range("2020-01-01", periods=21)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    px = Prices(close, close.shift(1))
    y = pd.Series(0.001, index=idx)

    def nc(s):
        return EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0, dp_per_scrip_sell_day=0)

    r0 = simulate(
        "t",
        px,
        [idx[0]],
        lambda k, h: pd.Series({"A": 1.0}),
        100_000,
        nc,
        whole_shares=False,
        cash_buffer=0.0,
        div_yield=y,
        div_tax=0.0,
        tax_enabled=False,
    )
    r3 = simulate(
        "t",
        px,
        [idx[0]],
        lambda k, h: pd.Series({"A": 1.0}),
        100_000,
        nc,
        whole_shares=False,
        cash_buffer=0.0,
        div_yield=y,
        div_tax=0.3,
        tax_enabled=False,
    )
    invested = 100_000 / 1.002  # engine keeps a 0.2% buffer when buying
    assert r0.post_tax_final == pytest.approx(100_000 + invested * 0.001 * 21)
    assert r3.post_tax_final - 100_000 == pytest.approx(0.7 * invested * 0.001 * 21)
