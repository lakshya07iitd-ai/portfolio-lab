"""Universe and low-vol selection: look-ahead poisoning, sizes, weights, schedule."""

import numpy as np
import pandas as pd
import pytest

from pflab.data.synthetic import market
from pflab.signals import lowvol as S
from pflab.sim.engine import Prices

T = pd.Timestamp


# ------------------------------------------------------------------ look-ahead poisoning
def test_lowvol_selection_ignores_future():
    close, prev, tv = market(n=150, seed=3)
    D = T("2021-03-31")
    D = close.index[close.index <= D][-1]
    px = Prices(close, prev, tv)
    sel1, v1 = S.lowvol_select(px, D, held=set())
    c2, p2, t2 = close.copy(), prev.copy(), tv.copy()
    rng = np.random.default_rng(9)
    fut = c2.index > D
    c2.loc[fut] = rng.uniform(1, 1e4, c2.loc[fut].shape)
    p2.loc[fut] = rng.uniform(1, 1e4, p2.loc[fut].shape)
    t2.loc[fut] = rng.uniform(1, 1e12, t2.loc[fut].shape)
    sel2, v2 = S.lowvol_select(Prices(c2, p2, t2), D, held=set())
    assert sel1 == sel2
    pd.testing.assert_series_equal(v1, v2)


def test_universe_size_and_selection():
    close, prev, tv = market(n=150, seed=4)
    px = Prices(close, prev, tv)
    D = close.index[600]
    assert len(S.universe(px, D)) == 100
    sel, v = S.lowvol_select(px, D, set())
    assert len(sel) == 30 and len(set(sel)) == 30


def test_inverse_vol_cap():
    v = pd.Series(np.r_[[0.001], np.full(29, 0.02)], index=[f"x{i}" for i in range(30)])
    w = S.inverse_vol_weights(v, cap=0.06)
    assert w.max() <= 0.06 + 1e-9 and w.sum() == pytest.approx(1.0)


def test_schedule_trades_after_decision():
    idx = pd.bdate_range("2018-01-01", "2020-12-31")
    sch = S.quarter_end_decisions(idx, T("2019-01-01"), T("2020-12-31"))
    assert all(t > d for d, t in sch)
    assert sch[0][0].month == 12 and sch[0][0].year == 2018


# ------------------------------------------------------------------ U1 membership
def test_members_asof_uses_own_month_then_latest_past():
    m = {T("2020-03-31"): ["A", "B"], T("2020-06-30"): ["B", "C"]}
    assert S.members_asof(m, T("2020-06-29")) == ["B", "C"]  # last session of June
    assert S.members_asof(m, T("2020-05-29")) == ["A", "B"]  # no May snapshot -> March
    assert S.members_asof(m, T("2019-12-31")) is None  # before coverage


def test_universe_u1_restricts_to_members_and_ignores_future_members():
    close, prev, tv = market(n=150, seed=3)
    D = close.index[close.index <= T("2021-03-31")][-1]
    names = list(close.columns[:40])
    px = Prices(close, prev, tv)
    px.members = {T("2021-03-31"): names, T("2021-06-30"): list(close.columns[100:140])}
    u = S.universe(px, D)
    assert set(u) <= set(names) and len(u) > 30
    sel, _ = S.lowvol_select(px, D, held=set())
    assert set(sel) <= set(names) and len(sel) == 30
