"""One simulation engine for every book (DIY stocks, funds, 70/30, placebos).

Prices are wide DataFrames (index = sessions, columns = instruments):
  close  raw close, NaN when not traded
  prev   exchange previous close (in practice unadjusted for splits and bonuses, so evidence is needed)
Share counts change only on evidence:
  - the exchange itself adjusted prev close, on a session that directly follows a traded one; or
  - the event is in `actions` (ISIN change, or a reviewed row of data/actions.csv).
A fall of 20% or more with neither is kept as a real loss and listed in `unresolved`.
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import NamedTuple

import numpy as np
import pandas as pd

from .tax import TaxBook, fy_of

BIG_FALL = 0.80  # a close below this share of the last one needs a reviewed cause (1:3 bonus = 0.75)
SPLIT_RATIOS = [1.5, 2, 2.5, 3, 4, 5, 6, 8, 10, 20, 25, 50]


class Action(NamedTuple):
    """`ratio` = new shares per old share held (1:1 bonus -> 2). Kinds:
    split, bonus  share count changes by `ratio` (a split and a bonus may share a date)
    entitlement   demerger or rights issue: its value left the price; the day's return is set to zero,
                  as if the entitlement were sold at once and put back into the parent
    merger        shares swap into `to` at `ratio`
    genuine       reviewed: a real price move"""

    date: pd.Timestamp
    sym: str
    kind: str
    ratio: float = 1.0
    to: str = ""


@dataclass
class Prices:
    close: pd.DataFrame
    prev: pd.DataFrame
    tv: pd.DataFrame | None = None
    actions: list[Action] = field(default_factory=list)
    p: pd.DataFrame = field(init=False)  # valuation price (ffill); never proof that a trade was possible
    C: pd.DataFrame = field(init=False)  # cumulative share-count factor
    ret: pd.DataFrame = field(init=False)  # return since the last traded close (NaN if not traded)
    stale: pd.DataFrame = field(init=False)  # sessions since last trade

    def __post_init__(self):
        self.close = self.close.sort_index()
        self.prev = self.prev.reindex_like(self.close)
        self.p = self.close.ffill()
        self.stale = _since_last(self.close.notna().astype(int))
        last = self.p.shift(1)
        traded = self.close.notna() & self.prev.notna() & last.notna()
        # prev != last close is an exchange adjustment only if the name traded in the session just
        # before. After a gap (suspension, another series) prev is simply a later price.
        no_gap = self.close.shift(1).notna()
        F = (last / self.prev).where(traded & no_gap)
        F = F.where((F - 1).abs() > 1e-6, 1.0).fillna(1.0)
        fall = last / F / self.close
        suspect = traded & (fall >= 1 / BIG_FALL)
        known = {}
        for a in self.actions:
            if a.sym not in F.columns or a.date not in F.index:
                continue
            if not a.ratio > 0:
                raise ValueError(f"corporate action without a valid ratio: {a}")
            ratio = a.ratio if a.kind in ("split", "bonus") else 1.0
            if a.kind == "entitlement":
                ratio = float((last * F / self.close).at[a.date, a.sym])
                if not np.isfinite(ratio):
                    raise ValueError(f"no price on the date of {a}")
            known[(a.date, a.sym)] = known.get((a.date, a.sym), 1.0) * ratio
        for (d, s), ratio in known.items():
            F.loc[d, s] *= ratio
        self.split_events = [(d, s, r) for (d, s), r in known.items() if r != 1.0]
        self.unresolved = [
            (d, s, float(fall.at[d, s])) for d, s in suspect.stack()[lambda x: x].index if (d, s) not in known
        ]
        self.F = F
        self.C = F.cumprod()
        self.ret = (self.close * F / last - 1).where(traded)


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
    wealth: pd.Series  # pre-liquidation (taxes paid along the way)
    post_tax_final: float  # after liquidation costs and all tax
    costs: float
    taxes: float
    turnover: float  # sum of traded value / avg wealth / years
    trades: pd.DataFrame
    notes: list[str] = field(default_factory=list)
    realised: list = field(default_factory=list)  # (sale_date, gain, 'st'|'lt'|'slab')
    dividends: float = 0.0
    unsold: dict[str, float] = field(default_factory=dict)  # no market at the end; carried at last price
    cash_weight: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))  # after each rebalance
    max_weight: pd.Series = field(default_factory=lambda: pd.Series(dtype=float))  # largest issuer, same dates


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
    div_tax: float | pd.Series = 0.0,
) -> Result:
    """target_fn(k, held) -> weights for the k-th trade date (must only use data
    up to the decision session before trade_dates[k]).

    Orders fill only in sessions where the name has a close. An exit that cannot fill waits
    for the next traded session; a name that never trades again is reported in `unsold`."""
    sessions = px.close.index
    end = end or sessions[-1]
    sessions = sessions[(sessions >= trade_dates[0]) & (sessions <= end)]
    trade_dates = [d for d in trade_dates if d <= end]
    tax = TaxBook(slab_rate=slab_rate)
    lots: dict[str, list[list]] = {}  # sym -> [[buy_date, base_units, basis]]
    cash = float(capital)
    costs_total = cg_tax = div_taxes = traded_value = dividends = 0.0
    trades = []
    notes: list[str] = []
    pending: set[str] = set()  # full exits waiting for a market
    dp_charged: set[tuple] = set()
    cash_w, max_w = {}, {}

    tax_dates = set()
    for y in range(sessions[0].year, sessions[-1].year + 1):
        after = sessions[sessions >= pd.Timestamp(f"{y}-04-01")]
        if len(after) and after[0] > sessions[0]:
            tax_dates.add(after[0])
    lot_actions: dict[pd.Timestamp, list[Action]] = {}
    for a in px.actions:
        if a.kind in ("bonus", "merger") and a.sym in px.close.columns and sessions[0] < a.date <= sessions[-1]:
            lot_actions.setdefault(a.date, []).append(a)
    trade_set = set(trade_dates)
    events = sorted(trade_set | tax_dates | set(lot_actions))
    queued = set(events)
    paid_fys: set[int] = set()

    def held_shares(sym, d):
        return sum(l[1] for l in lots.get(sym, [])) * px.C.at[d, sym]

    def value_of(sym, d):
        return held_shares(sym, d) * px.p.at[d, sym]

    def tradeable(sym, d):
        return pd.notna(px.close.at[d, sym])

    def sell(sym, d, shares):
        nonlocal cash, costs_total, traded_value
        if shares <= 0:
            return
        price = px.p.at[d, sym]
        total_base = shares / float(px.C.at[d, sym])
        remaining_base = total_base
        value = shares * price
        cm = cost_model(sym)
        cost = cm.sell(value, dp=(d, sym) not in dp_charged)
        dp_charged.add((d, sym))
        net = value - (cost - cm.stt_on_sell(value))  # STT is not deductible from capital gains
        q = lots[sym]
        while remaining_base > 1e-12 and q:
            lot = q[0]
            take = min(lot[1], remaining_base)
            basis = lot[2] * (take / lot[1])
            tax.realise(lot[0], d, net * (take / total_base) - basis, tax_kind(sym))
            lot[1] -= take
            lot[2] -= basis
            remaining_base -= take
            if lot[1] <= 1e-12:
                q.pop(0)
        if not q:
            lots.pop(sym, None)
            pending.discard(sym)
        cash += value - cost
        costs_total += cost
        traded_value += value
        trades.append((d, sym, -shares, price, cost))

    def exit_or_queue(sym, d):
        if tradeable(sym, d):
            sell(sym, d, held_shares(sym, d))
            return
        if sym not in pending:
            pending.add(sym)
            notes.append(f"{d.date()} {sym}: no market, exit waits for the next traded session")
        later = px.close[sym].loc[d : sessions[-1]].iloc[1:].first_valid_index()
        if later is not None and later not in queued:
            queued.add(later)
            heapq.heappush(events, later)

    def buy(sym, d, shares):
        nonlocal cash, costs_total, traded_value
        if shares <= 0:
            return
        price = px.p.at[d, sym]
        value = shares * price
        cm = cost_model(sym)
        cost = cm.buy(value)
        lots.setdefault(sym, []).append([d, shares / float(px.C.at[d, sym]), value + cost - cm.stt_on_buy(value)])
        cash -= value + cost
        costs_total += cost
        traded_value += value
        trades.append((d, sym, shares, price, cost))

    def rnd(x):
        return math.floor(x + 1e-9) if whole_shares else x

    def cover_shortfall(d):
        """Sell pro rata when a tax bill exceeds cash; the book never borrows."""
        for _ in range(20):
            live = {s: value_of(s, d) for s in lots if tradeable(s, d)}
            if cash >= -1e-6 or not live:
                break
            frac = min(1.0, -cash * 1.005 / sum(live.values()))
            for s in sorted(live, key=live.get, reverse=True):
                if cash >= 0:
                    break
                h = held_shares(s, d)
                sell(s, d, min(h, math.ceil(h * frac) if whole_shares else h * frac))
        if cash < -1e-6:
            notes.append(f"{d.date()} cash shortfall of Rs {-cash:,.0f}: nothing tradeable to sell")

    def apply_action(a, d):
        q = lots.get(a.sym)
        if not q:
            return
        if a.kind == "bonus":  # new lot: zero cost, holding period starts at allotment (ex-date used)
            extra = sum(l[1] for l in q) * (1 - 1 / a.ratio)
            for l in q:
                l[1] /= a.ratio
            q.append([d, extra, 0.0])
        else:  # merger: tax-neutral share swap; cost and purchase dates carry over
            c_old, c_new = float(px.C.at[d, a.sym]), float(px.C.at[d, a.to])
            moved = [[l[0], l[1] * c_old * a.ratio / c_new, l[2]] for l in lots.pop(a.sym)]
            lots[a.to] = sorted(lots.get(a.to, []) + moved, key=lambda l: l[0])
            if a.sym in pending:  # we wanted out of the old name, so leave the successor too
                pending.discard(a.sym)
                pending.add(a.to)
            notes.append(f"{d.date()} {a.sym} merged into {a.to} (x{a.ratio:g})")

    wealth = pd.Series(index=sessions, dtype=float)
    k = 0
    seg_start = sessions[0]
    entitled = 0.0  # value held at the close before the segment: this is what earns that day's dividend
    while True:
        ev = heapq.heappop(events) if events else None
        seg_end = ev if ev is not None else sessions[-1] + pd.Timedelta(days=1)
        seg = sessions[(sessions >= seg_start) & (sessions < seg_end)]
        if len(seg):
            syms = list(lots)
            if syms:
                base = pd.Series({s: sum(l[1] for l in lots[s]) for s in syms})
                each = (px.C.loc[seg, syms] * px.p.loc[seg, syms]).mul(base, axis=1)
                vals = each.sum(axis=1)
            else:
                vals = pd.Series(0.0, index=seg)
            wealth.loc[seg] = vals + cash
            if div_yield is not None:
                # proxy: holdings earn the index's daily dividend rate, taxed at div_tax, held as cash
                earning = each.where(px.stale.loc[seg, syms] <= 20, 0.0).sum(axis=1) if syms else vals
                gross = earning.shift(1, fill_value=entitled) * div_yield.reindex(seg).fillna(0.0)
                rate = div_tax.reindex(seg) if isinstance(div_tax, pd.Series) else div_tax
                paid = gross * rate
                wealth.loc[seg] += (gross - paid).cumsum()
                cash += float((gross - paid).sum())
                dividends += float(gross.sum())
                div_taxes += float(paid.sum())
                entitled = float(earning.iloc[-1])
        if ev is None:
            break
        d = ev
        for a in lot_actions.get(d, []):
            apply_action(a, d)
        for s in sorted(pending):
            exit_or_queue(s, d)
        if d in tax_dates:
            fy = fy_of(d) - 1
            if fy not in paid_fys and tax_enabled:
                t = tax.tax_for_fy(fy)
                paid_fys.add(fy)
                cash -= t
                cg_tax += t
        if d in trade_set:
            w = target_fn(k, set(lots)).fillna(0.0)
            w = w[w > 0]
            k += 1
            equity = cash + sum(value_of(s, d) for s in lots)
            investable = equity * (1 - cash_buffer)
            cur_w = {s: value_of(s, d) / equity for s in lots}
            # sells first
            for s in list(lots):
                tw = float(w.get(s, 0.0))
                if tw == 0.0:
                    exit_or_queue(s, d)
                    continue
                pending.discard(s)  # wanted again
                if cur_w[s] - tw > band and tradeable(s, d):
                    sell(s, d, rnd((cur_w[s] - tw) * equity / px.p.at[d, s]))
            # buys, tradeable names only
            want = {}
            for s, tw in w.items():
                if not tradeable(s, d):
                    continue
                if tw - cur_w.get(s, 0.0) > band or s not in lots:
                    want[s] = tw * investable - (value_of(s, d) if s in lots else 0.0)
            want = {s: v for s, v in want.items() if v > 0}
            need = sum(want.values())
            if need > 0:
                fee = max(0.002, max(cost_model(s).buy(v) / v for s, v in want.items()))
                scale = min(1.0, max(cash, 0.0) / (need * (1 + fee)))
                for s, v in want.items():
                    buy(s, d, rnd(v * scale / px.p.at[d, s]))
        cover_shortfall(d)
        if d in trade_set:
            held = {s: value_of(s, d) for s in lots}
            total = cash + sum(held.values())
            cash_w[d], max_w[d] = cash / total, max(held.values(), default=0.0) / total
        seg_start = d

    # liquidation at end; names without a market are carried at the last price and disclosed
    d = sessions[-1]
    unsold = {s: value_of(s, d) for s in lots if not tradeable(s, d)}
    for s, v in unsold.items():
        notes.append(
            f"{d.date()} {s}: Rs {v:,.0f} valued at the last price, no market for {px.stale.at[d, s]} sessions"
        )
    for s in list(lots):
        sell(s, d, held_shares(s, d))
    for fy in sorted({fy_of(x[0]) for x in tax.items} | {fy_of(d)}):
        if fy not in paid_fys and tax_enabled:
            t = tax.tax_for_fy(fy)
            paid_fys.add(fy)
            cash -= t
            cg_tax += t
    years = (sessions[-1] - sessions[0]).days / 365.25
    tdf = pd.DataFrame(trades, columns=["date", "sym", "shares", "price", "cost"])
    turnover = traded_value / max(wealth.mean(), 1) / max(years, 1e-9)
    # reconcile cash from the trade ledger, independently of the running balance
    rebuilt = capital - float((tdf.shares * tdf.price + tdf.cost).sum()) + dividends - div_taxes - cg_tax
    if abs(rebuilt - cash) > 1.0:
        raise AssertionError(f"{name}: ledger does not reconcile, {rebuilt:.2f} vs {cash:.2f}")
    for a_d, a_s, r in px.unresolved:
        t = tdf[(tdf.sym == a_s) & (tdf.date < a_d)]
        open_units = sum(n / px.C.at[x, a_s] for x, n in zip(t.date, t.shares, strict=True))
        if open_units > 1e-9:
            notes.append(f"{a_d.date()} {a_s}: unresolved 1/{r:.2f} price fall while held, counted as a real loss")
    return Result(
        name,
        wealth,
        cash,
        costs_total,
        cg_tax + div_taxes,
        turnover,
        tdf,
        notes,
        list(tax.items),
        dividends,
        unsold,
        pd.Series(cash_w, dtype=float),
        pd.Series(max_w, dtype=float),
    )
