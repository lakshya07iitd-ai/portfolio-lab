"""One simulation engine for every book (DIY stocks, funds, 70/30, placebos).

Prices are wide DataFrames (index = sessions, columns = instruments):
  close  raw close, NaN when not traded
  prev   exchange previous close (NSE adjusts it for corporate actions on ex-date)
The adjustment factor F = last_close / prev scales share counts on ex-dates,
so splits/bonuses (and any dividend adjustment NSE makes to prev close) are
carried without a separate corporate-action table.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable
import math
import numpy as np
import pandas as pd

from .costs_tax import TaxBook, fy_of


SPLIT_RATIOS = [1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 20, 25, 50]


@dataclass
class Prices:
    close: pd.DataFrame
    prev: pd.DataFrame
    tv: pd.DataFrame | None = None
    p: pd.DataFrame = field(init=False)      # valuation price (ffill)
    C: pd.DataFrame = field(init=False)      # cumulative share-count factor
    ret: pd.DataFrame = field(init=False)    # daily return close/prev - 1 (NaN if not traded)
    stale: pd.DataFrame = field(init=False)  # sessions since last trade

    def __post_init__(self):
        self.close = self.close.sort_index()
        self.prev = self.prev.reindex_like(self.close)
        self.p = self.close.ffill()
        last = self.p.shift(1)
        valid = self.close.notna() & self.prev.notna() & last.notna()
        F = (last / self.prev).where(valid)
        F = F.where((F - 1).abs() > 1e-6, 1.0).fillna(1.0)
        # Unadjusted splits/bonuses: NSE sometimes leaves prev close unadjusted, giving a
        # fake -50%..-95% day. Snap close/prev to a standard ratio and treat it as a split.
        raw = (self.close / self.prev).where(valid & (F == 1.0))
        k = 1 / raw
        snapped = pd.DataFrame(np.nan, index=k.index, columns=k.columns)
        for nice in SPLIT_RATIOS:
            hit = (k / nice - 1).abs() < 0.04
            snapped = snapped.where(~hit | snapped.notna(), nice)
        detected = snapped.notna() & (raw <= 0.70)
        self.split_events = [(d, s, float(snapped.at[d, s])) for d, s in detected.stack()[lambda x: x].index]
        F = F.where(~detected, snapped)
        self.F = F
        self.C = F.cumprod()
        adj_prev = (self.prev / F.where(detected, 1.0))
        self.ret = (self.close / adj_prev - 1).where(self.close.notna())
        self.stale = _since_last(self.close.notna().astype(int))


def _since_last(traded: pd.DataFrame) -> pd.DataFrame:
    out = np.zeros(traded.shape, dtype=int)
    a = traded.to_numpy()
    run = np.full(a.shape[1], 10**6)
    for i in range(a.shape[0]):
        run = np.where(a[i] == 1, 0, run + 1)
        out[i] = run
    return pd.DataFrame(out, index=traded.index, columns=traded.columns)


@dataclass
class Result:
    name: str
    wealth: pd.Series               # pre-liquidation (taxes paid along the way)
    post_tax_final: float           # after liquidation costs and all tax
    costs: float
    taxes: float
    turnover: float                 # sum of traded value / avg wealth / years
    trades: pd.DataFrame
    notes: list[str] = field(default_factory=list)
    realised: list = field(default_factory=list)   # (sale_date, gain, 'st'|'lt'|'slab')
    dividends: float = 0.0


def simulate(
    name: str,
    px: Prices,
    trade_dates: list[pd.Timestamp],
    target_fn: Callable[[int, set[str]], pd.Series],
    capital: float,
    cost_model: Callable[[str], object],
    tax_kind: Callable[[str], str] = lambda s: "equity",
    whole_shares: bool = True,
    band: float = 0.01,
    end: pd.Timestamp | None = None,
    slab_rate: float = 0.30,
    cash_buffer: float = 0.002,
    tax_enabled: bool = True,
    div_yield: pd.Series | None = None,
    div_tax: float = 0.0,
) -> Result:
    """target_fn(k, held) -> weights for the k-th trade date (must only use data
    up to the decision session before trade_dates[k])."""
    sessions = px.close.index
    end = end or sessions[-1]
    sessions = sessions[(sessions >= trade_dates[0]) & (sessions <= end)]
    trade_dates = [d for d in trade_dates if d <= end]
    tax = TaxBook(slab_rate=slab_rate)
    lots: dict[str, list[list]] = {}   # sym -> [[buy_date, base_units, basis]]
    cash = float(capital)
    costs_total = taxes_total = traded_value = dividends = 0.0
    trades = []
    notes: list[str] = []

    tax_dates = []
    for y in range(sessions[0].year, sessions[-1].year + 1):
        after = sessions[sessions >= pd.Timestamp(f"{y}-04-01")]
        if len(after) and after[0] > sessions[0]:
            tax_dates.append(after[0])
    events = sorted(set(trade_dates) | set(tax_dates))
    paid_fys: set[int] = set()

    def held_shares(sym, d):
        return sum(l[1] for l in lots.get(sym, [])) * px.C.at[d, sym]

    def sell(sym, d, shares):
        nonlocal cash, costs_total, traded_value
        if shares <= 0:
            return
        price = px.p.at[d, sym]
        c = float(px.C.at[d, sym])
        remaining_base = shares / c
        value = shares * price
        cost = cost_model(sym).sell(value)
        q = lots[sym]
        while remaining_base > 1e-12 and q:
            lot = q[0]
            take = min(lot[1], remaining_base)
            frac = take / lot[1]
            basis = lot[2] * frac
            proceeds = value * (take / (shares / c))
            alloc_cost = cost * (take / (shares / c))
            tax.realise(lot[0], d, proceeds - alloc_cost - basis, tax_kind(sym))
            lot[1] -= take
            lot[2] -= basis
            remaining_base -= take
            if lot[1] <= 1e-12:
                q.pop(0)
        if not q:
            lots.pop(sym, None)
        cash += value - cost
        costs_total += cost
        traded_value += value
        trades.append((d, sym, -shares, price, cost))

    def buy(sym, d, shares):
        nonlocal cash, costs_total, traded_value
        if shares <= 0:
            return
        price = px.p.at[d, sym]
        value = shares * price
        cost = cost_model(sym).buy(value)
        lots.setdefault(sym, []).append([d, shares / float(px.C.at[d, sym]), value + cost])
        cash -= value + cost
        costs_total += cost
        traded_value += value
        trades.append((d, sym, shares, price, cost))

    def rnd(x):
        return math.floor(x + 1e-9) if whole_shares else x

    wealth = pd.Series(index=sessions, dtype=float)
    k = 0
    seg_start = sessions[0]
    for ev in events + [None]:
        seg_end = ev if ev is not None else sessions[-1] + pd.Timedelta(days=1)
        seg = sessions[(sessions >= seg_start) & (sessions < seg_end)]
        if len(seg):
            syms = list(lots)
            if syms:
                base = pd.Series({s: sum(l[1] for l in lots[s]) for s in syms})
                vals = (px.C.loc[seg, syms] * px.p.loc[seg, syms]).mul(base, axis=1).sum(axis=1)
            else:
                vals = pd.Series(0.0, index=seg)
            if div_yield is not None:
                # dividend proxy: holdings earn the index's daily dividend rate, taxed at div_tax, held as cash
                dv = (vals * div_yield.reindex(seg).fillna(0.0)).cumsum() * (1 - div_tax)
                wealth.loc[seg] = vals + cash + dv
                cash += float(dv.iloc[-1])
                dividends += float(dv.iloc[-1]) / (1 - div_tax) if div_tax < 1 else 0.0
                taxes_total += float(dv.iloc[-1]) / (1 - div_tax) * div_tax if div_tax < 1 else 0.0
            else:
                wealth.loc[seg] = vals + cash
        if ev is None:
            break
        d = ev
        if d in tax_dates:
            fy = fy_of(d) - 1
            if fy not in paid_fys and tax_enabled:
                t = tax.tax_for_fy(fy)
                paid_fys.add(fy)
                cash -= t
                taxes_total += t
        if d in trade_dates:
            held = set(lots)
            w = target_fn(k, held).fillna(0.0)
            w = w[w > 0]
            k += 1
            # forced exits: names not trading for > 20 sessions
            for s in list(lots):
                if px.stale.at[d, s] > 20:
                    notes.append(f"{d.date()} forced exit {s} (stale {px.stale.at[d, s]} sessions)")
                    sell(s, d, held_shares(s, d))
            equity = cash + sum(held_shares(s, d) * px.p.at[d, s] for s in lots)
            investable = equity * (1 - cash_buffer)
            cur_w = {s: held_shares(s, d) * px.p.at[d, s] / equity for s in lots}
            # sells first
            for s in list(lots):
                tw = float(w.get(s, 0.0))
                if tw == 0.0:
                    sell(s, d, held_shares(s, d))
                elif cur_w[s] - tw > band:
                    excess = (cur_w[s] - tw) * equity / px.p.at[d, s]
                    sell(s, d, rnd(excess))
            # buys, tradeable names only
            want = {}
            for s, tw in w.items():
                if pd.isna(px.close.at[d, s]):
                    continue
                cw = cur_w.get(s, 0.0) if s in lots else 0.0
                if tw - cw > band or s not in lots:
                    want[s] = (tw * investable - (held_shares(s, d) * px.p.at[d, s] if s in lots else 0.0))
            need = sum(v for v in want.values() if v > 0)
            scale = min(1.0, max(cash, 0.0) / (need * 1.002)) if need > 0 else 0.0
            for s, v in want.items():
                if v > 0:
                    buy(s, d, rnd(v * scale / px.p.at[d, s]))
        seg_start = d

    # liquidation at end
    d = sessions[-1]
    pre_final = float(wealth.iloc[-1])
    for s in list(lots):
        sell(s, d, held_shares(s, d))
    for fy in sorted({fy_of(x[0]) for x in tax.items} | {fy_of(d)}):
        if fy not in paid_fys and tax_enabled:
            t = tax.tax_for_fy(fy)
            paid_fys.add(fy)
            cash -= t
            taxes_total += t
    years = (sessions[-1] - sessions[0]).days / 365.25
    tdf = pd.DataFrame(trades, columns=["date", "sym", "shares", "price", "cost"])
    turnover = traded_value / max(wealth.mean(), 1) / max(years, 1e-9)
    assert abs(wealth.iloc[-1] - pre_final) < 1e-6
    return Result(name, wealth, cash, costs_total, taxes_total, turnover, tdf, notes, list(tax.items), dividends)
