import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings, strategies as st

from mb.costs_tax import TaxBook, EquityCosts, FundCosts
from mb.sim import Prices, simulate
from mb import strategy as S
from mb.synthetic import market

T = pd.Timestamp


# ------------------------------------------------------------------ tax goldens
def test_ltcg_after_rate_change_with_exemption():
    tb = TaxBook()
    tb.realise(T("2023-01-02"), T("2025-01-10"), 200_000)
    # FY2024: (200000 - 125000) * 12.5% * 1.04
    assert tb.tax_for_fy(2024) == pytest.approx(75_000 * 0.125 * 1.04)


def test_stcg_before_rate_change():
    tb = TaxBook()
    tb.realise(T("2023-01-02"), T("2023-06-01"), 50_000)
    assert tb.tax_for_fy(2023) == pytest.approx(50_000 * 0.15 * 1.04)


def test_st_loss_offsets_lt_gain():
    tb = TaxBook()
    tb.realise(T("2021-01-01"), T("2022-06-01"), 300_000)   # LT
    tb.realise(T("2022-03-01"), T("2022-07-01"), -150_000)  # ST loss
    # LT net 150000, exemption 100000 -> 50000 * 10% * 1.04
    assert tb.tax_for_fy(2022) == pytest.approx(50_000 * 0.10 * 1.04)


def test_loss_carry_forward():
    tb = TaxBook()
    tb.realise(T("2021-01-01"), T("2021-06-01"), -80_000)   # ST loss FY2021
    assert tb.tax_for_fy(2021) == 0
    tb.realise(T("2022-01-01"), T("2022-06-01"), 100_000)   # ST gain FY2022
    assert tb.tax_for_fy(2022) == pytest.approx(20_000 * 0.15 * 1.04)


def test_rate_split_inside_fy2024():
    tb = TaxBook()
    tb.realise(T("2024-05-01"), T("2024-06-01"), 10_000)    # ST at 15%
    tb.realise(T("2024-06-01"), T("2024-08-01"), 10_000)    # ST at 20%
    assert tb.tax_for_fy(2024) == pytest.approx((1_500 + 2_000) * 1.04)


def test_holding_exactly_one_year_is_short_term():
    tb = TaxBook()
    tb.realise(T("2022-06-01"), T("2023-06-01"), 10_000)
    assert tb.items[-1][2] == "st"


# ------------------------------------------------------------------ prices/splits
def _flat(n_days=30, split_day=10, ratio=2.0):
    idx = pd.bdate_range("2020-01-01", periods=n_days)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    close.iloc[split_day:] = 100.0 / ratio
    prev = close.shift(1)
    prev.iloc[split_day] = 100.0 / ratio      # NSE-style adjusted previous close
    return close, prev


def test_split_conserves_wealth():
    close, prev = _flat()
    px = Prices(close, prev)
    d0 = close.index[0]
    res = simulate("t", px, [d0], lambda k, h: pd.Series({"A": 1.0}), 100_000,
                   lambda s: EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0,
                                         dp_per_scrip_sell_day=0),
                   whole_shares=False, cash_buffer=0.0)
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
    res = simulate("t", px, [d1, d2, d3], lambda k, h: pd.Series({"A": w[k]}), 100_000,
                   lambda s: EquityCosts(), whole_shares=True, cash_buffer=0.0, band=0.0)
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


# ------------------------------------------------------------------ bhavcopy parsing
from mb.data import parse_bhav

OLD_TXT = """SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,
ABC,EQ,10,11,9,10.5,10.5,10,100,1050,01-JAN-2020,5,INE000A01010,
ABC,BE,10,11,9,10.5,10.5,10,100,1050,01-JAN-2020,5,INE000A01010,
"""
UDIFF_TXT = """TradDt,BizDt,Sgmt,Src,FinInstrmTp,FinInstrmId,ISIN,TckrSymb,SctySrs,XpryDt,FininstrmActlXpryDt,StrkPric,OptnTp,FinInstrmNm,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,UndrlygPric,SttlmPric,OpnIntrst,ChngInOpnIntrst,TtlTradgVol,TtlTrfVal,TtlNbOfTxsExctd,SsnId,NewBrdLotQty,Rmks,Rsvd1,Rsvd2,Rsvd3,Rsvd4
2024-07-08,2024-07-08,CM,NSE,STK,1,INE000A01010,ABC,EQ,,,,,ABC LTD,10,11,9,10.5,10.5,10,,10.5,,,100,1050,5,F1,1,,,,,
"""


def test_parse_both_formats():
    a, b = parse_bhav(OLD_TXT), parse_bhav(UDIFF_TXT)
    assert list(a.sym) == ["ABC"] and list(b.sym) == ["ABC"]
    assert a.close.iloc[0] == b.close.iloc[0] == 10.5


def test_schema_change_fails_loudly():
    with pytest.raises(ValueError, match="schema changed"):
        parse_bhav("SYMBOL,SERIES,PRICE\nABC,EQ,1\n")


def test_etf_rows_dropped():
    txt = OLD_TXT + "LIQUIDBEES,EQ,1000,1000,1000,1000,1000,1000,10,10000,01-JAN-2020,5,INF732E01037,\n"
    assert list(parse_bhav(txt).sym) == ["ABC"]


def test_unadjusted_split_detected_and_conserves_wealth():
    idx = pd.bdate_range("2020-01-01", periods=30)
    close = pd.DataFrame({"A": 1000.0}, index=idx)
    close.iloc[10:] = 100.0            # 1:10 split
    prev = close.shift(1)               # NOT adjusted: prev on split day = 1000
    px = Prices(close, prev)
    assert px.split_events == [(idx[10], "A", 10.0)]
    assert abs(px.ret.iloc[10, 0]) < 1e-9
    res = simulate("t", px, [idx[0]], lambda k, h: pd.Series({"A": 1.0}), 100_000,
                   lambda s: EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0,
                                         dp_per_scrip_sell_day=0),
                   whole_shares=False, cash_buffer=0.0)
    assert res.wealth.max() - res.wealth.min() < 1e-6


def test_real_crash_not_treated_as_split():
    idx = pd.bdate_range("2020-01-01", periods=30)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    close.iloc[10:] = 63.0              # -37%: not near any standard ratio, above 0.70 cutoff anyway
    px = Prices(close, close.shift(1))
    assert px.split_events == []


def test_dividend_proxy_accrues_and_is_taxed():
    idx = pd.bdate_range("2020-01-01", periods=21)
    close = pd.DataFrame({"A": 100.0}, index=idx)
    px = Prices(close, close.shift(1))
    y = pd.Series(0.001, index=idx)
    nc = lambda s: EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0, dp_per_scrip_sell_day=0)
    r0 = simulate("t", px, [idx[0]], lambda k, h: pd.Series({"A": 1.0}), 100_000, nc,
                  whole_shares=False, cash_buffer=0.0, div_yield=y, div_tax=0.0, tax_enabled=False)
    r3 = simulate("t", px, [idx[0]], lambda k, h: pd.Series({"A": 1.0}), 100_000, nc,
                  whole_shares=False, cash_buffer=0.0, div_yield=y, div_tax=0.3, tax_enabled=False)
    invested = 100_000 / 1.002          # engine keeps a 0.2% buffer when buying
    assert r0.post_tax_final == pytest.approx(100_000 + invested * 0.001 * 21)
    assert r3.post_tax_final - 100_000 == pytest.approx(0.7 * invested * 0.001 * 21)
