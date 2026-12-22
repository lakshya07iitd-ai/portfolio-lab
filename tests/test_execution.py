"""Regression tests for the Dec 2026 code audit: each one failed (or had no equivalent) at 814843e."""

import numpy as np
import pandas as pd
import pytest

from pflab.sim.costs import EquityCosts
from pflab.sim.engine import Action, Prices, simulate
from pflab.sim.tax import TaxBook, dividend_tax

T = pd.Timestamp
FREE = EquityCosts().times(0)
IDX = pd.bdate_range("2020-01-01", periods=60)


def flat(*names, idx=IDX, price=100.0):
    return pd.DataFrame({n: price for n in names}, index=idx)


def book(close, dates, *targets, prev=None, actions=(), costs=FREE, **kw):
    px = Prices(close, close.shift(1) if prev is None else prev, actions=list(actions))
    kw = {"cash_buffer": 0.0, **kw}
    return simulate("t", px, dates, lambda k, h: pd.Series(targets[k]), 10_000, lambda s: costs, **kw)


# ------------------------------------------------------------------ crashes, splits, bonuses
@pytest.mark.parametrize("after", [66.67, 50.0, 20.0, 54.0])
def test_unconfirmed_crash_is_a_real_loss(after):
    c = flat("A")
    c.iloc[10:] = after
    r = book(c, [IDX[0]], {"A": 1.0}, whole_shares=False)
    invested = 10_000 / 1.002
    assert r.wealth.iloc[-1] == pytest.approx(10_000 - invested * (1 - after / 100))
    assert Prices(c, c.shift(1)).ret["A"].iloc[10] == pytest.approx(after / 100 - 1)


def test_unresolved_fall_while_held_is_noted():
    c = flat("A")
    c.iloc[10:] = 50.0
    assert any("unresolved" in n for n in book(c, [IDX[0]], {"A": 1.0}).notes)
    reviewed = [Action(IDX[10], "A", "genuine")]
    assert not book(c, [IDX[0]], {"A": 1.0}, actions=reviewed).notes


def test_fall_during_trading_gap_is_not_a_share_adjustment():
    """Name leaves the EQ series, falls 60%, returns; NSE's previous close is then the other series' price."""
    c = flat("A")
    c.iloc[10:25] = np.nan
    c.iloc[25:] = 40.0
    prev = c.shift(1)
    prev.iloc[25] = 41.0
    r = book(c, [IDX[0]], {"A": 1.0}, prev=prev, whole_shares=False)
    assert r.wealth.iloc[-1] == pytest.approx(10_000 - 10_000 / 1.002 * 0.6)


def test_bonus_shares_are_a_zero_cost_lot_dated_at_allotment():
    idx = pd.bdate_range("2021-01-01", "2022-06-30")
    c = flat("A", idx=idx)
    bonus = T("2021-12-01")
    c.loc[bonus:] = 50.0
    sale = T("2022-03-01")
    r = book(c, [idx[0], sale], {"A": 1.0}, {"A": 0.0}, actions=[Action(bonus, "A", "bonus", 2.0)])
    assert r.wealth[:sale].iloc[:-1].max() - r.wealth[:sale].iloc[:-1].min() < 1e-6
    # 99 old shares: cost 9900, sold for 4950, long term. 99 bonus shares: cost 0, sold for 4950, short term.
    assert [(g, c) for _, g, c in r.realised] == [(pytest.approx(-4950), "lt"), (pytest.approx(4950), "st")]


def test_split_keeps_basis_and_purchase_date():
    idx = pd.bdate_range("2021-01-01", "2022-06-30")
    c = flat("A", idx=idx)
    c.loc["2021-12-01":] = 50.0
    acts = [Action(T("2021-12-01"), "A", "split", 2.0)]
    r = book(c, [idx[0], T("2022-03-01")], {"A": 1.0}, {"A": 0.0}, actions=acts)
    assert [(g, c) for _, g, c in r.realised] == [(pytest.approx(0), "lt")]


def test_merger_swaps_shares_without_tax():
    c = flat("OLD", "NEW")
    c.loc[IDX[20] :, "OLD"] = np.nan
    c["NEW"] = 50.0
    r = book(c, [IDX[0]], {"OLD": 1.0}, actions=[Action(IDX[20], "OLD", "merger", 2.0, "NEW")])
    assert r.wealth.max() - r.wealth.min() < 1e-6
    assert r.unsold == {} and r.realised == [(IDX[-1], pytest.approx(0), "st")]
    assert list(r.trades.sym) == ["OLD", "NEW"]


def test_split_and_bonus_on_the_same_day_multiply():
    c = flat("A")
    c.iloc[10:] = 10.0
    acts = [Action(IDX[10], "A", "split", 5.0), Action(IDX[10], "A", "bonus", 2.0)]
    r = book(c, [IDX[0]], {"A": 1.0}, actions=acts, whole_shares=False)
    assert r.wealth.max() - r.wealth.min() < 1e-6


def test_entitlement_is_not_a_loss():
    c = flat("A")
    c.iloc[10:] = 65.0  # demerger: 35% of the value now sits in the child
    acts = [Action(IDX[10], "A", "entitlement")]
    assert Prices(c, c.shift(1), actions=acts).ret["A"].iloc[10] == pytest.approx(0)
    r = book(c, [IDX[0]], {"A": 1.0}, actions=acts, whole_shares=False)
    assert r.wealth.max() - r.wealth.min() < 1e-6


# ------------------------------------------------------------------ no market, no trade
def test_sale_waits_for_a_market():
    c = flat("A", "B")
    c.loc[IDX[20:23], "A"] = np.nan
    c.loc[IDX[23] :, "A"] = 70.0
    r = book(c, [IDX[0], IDX[20]], {"A": 1.0}, {"B": 1.0})
    sold = r.trades[(r.trades.sym == "A") & (r.trades.shares < 0)]
    assert list(sold.date) == [IDX[23]] and list(sold.price) == [70.0]


def test_name_that_never_trades_again_is_disclosed_not_sold():
    c = flat("A", "B")
    c.loc[IDX[20] :, "A"] = np.nan
    r = book(c, [IDX[0], IDX[45]], {"A": 1.0}, {"B": 1.0})
    assert not (r.trades.sym == "B").any()  # no proceeds to reinvest
    assert r.unsold == {"A": pytest.approx(9900)}


# ------------------------------------------------------------------ dividends, tax, cash
def test_dividend_goes_to_the_holder_before_the_ex_date():
    y = pd.Series(0.0, index=IDX)
    y.iloc[0] = y.iloc[30] = 0.01
    c = flat("A", "B")
    r = book(c, [IDX[0], IDX[30]], {"A": 1.0}, {"B": 0.0, "A": 0.0}, div_yield=y)
    assert r.dividends == pytest.approx(99.0)  # none on the purchase day, all of it on the sale day


def test_dividend_tax_starts_april_2020():
    t = dividend_tax(pd.DatetimeIndex(["2020-03-31", "2020-04-01"]), 0.30)
    assert list(t) == [0.0, pytest.approx(0.312)]


@pytest.mark.parametrize("stt", [0.0, 0.001, 0.01])
def test_stt_never_changes_the_taxable_gain(stt):
    c = pd.DataFrame({"A": np.linspace(50, 55, 60)}, index=IDX)
    costs = EquityCosts(**{**FREE.__dict__, "stt": stt})
    r = book(c, [IDX[0]], {"A": 1.0}, costs=costs, whole_shares=False)
    bought = r.trades.shares.iloc[0]
    assert sum(g for _, g, _ in r.realised) == pytest.approx(bought * 5)


def test_tax_bill_is_funded_by_selling_not_borrowing():
    idx = pd.bdate_range("2021-01-01", "2022-12-30")
    c = flat("A", "B", idx=idx)
    c.loc["2021-06-01":, "A"] = 300.0
    r = book(c, [idx[0], T("2021-07-01")], {"A": 1.0}, {"B": 1.0})
    assert r.taxes > 100  # more than the idle cash
    before_end = r.trades[r.trades.date < idx[-1]]
    cash = 10_000 - (before_end.shares * before_end.price).sum() - r.taxes
    assert cash >= 0 and (before_end.date == T("2022-04-01")).any()


def test_dp_charge_once_per_security_per_day():
    c = EquityCosts()
    assert c.sell(1000) - c.sell(1000, dp=False) == pytest.approx(c.dp_per_scrip_sell_day)


def test_double_costs_doubles_everything():
    c = EquityCosts(brokerage=0.001)
    assert c.times(2).buy(1e5) == pytest.approx(2 * c.buy(1e5))
    assert c.times(2).sell(1e5) == pytest.approx(2 * c.sell(1e5))


def test_fy2024_losses_and_exemption_hit_the_highest_rate_first():
    tb = TaxBook()
    tb.realise(T("2024-05-01"), T("2024-06-03"), 100_000)  # ST at 15%
    tb.realise(T("2024-05-01"), T("2024-08-01"), 100_000)  # ST at 20%
    tb.realise(T("2024-05-01"), T("2024-09-02"), -60_000)
    tb.realise(T("2022-01-03"), T("2024-06-03"), 100_000)  # LT at 10%
    tb.realise(T("2022-01-03"), T("2024-08-01"), 100_000)  # LT at 12.5%
    # ST: 15% x 100000 + 20% x 40000 = 23000. LT: the 125000 exemption leaves 75000 at 10% = 7500.
    assert tb.tax_for_fy(2024) == pytest.approx((23_000 + 7_500) * 1.04)


def test_cash_and_issuer_weights_are_recorded():
    c = flat("A", "B")
    r = book(c, [IDX[0]], {"A": 0.5, "B": 0.2})
    assert r.cash_weight.iloc[0] == pytest.approx(0.30, abs=0.01)
    assert r.max_weight.iloc[0] == pytest.approx(0.50, abs=0.01)
