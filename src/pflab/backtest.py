"""Backtest orchestration: build every book (funds, 70/30, DIY low-vol, placebos,
stress tests, replication) on real or synthetic data, then render the report."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd

from .data import sources as D
from .report.render import report
from .signals import lowvol as S
from .sim.costs import EquityCosts, FundCosts
from .sim.engine import Prices, simulate

START = pd.Timestamp("2019-01-01")
CAPITALS = [100_000, 500_000]
MAIN_CAP = 500_000
N_PLACEBO = 100
DIV_TAX_MAIN = 0.30  # dividends taxed at slab; 30% is the conservative case (a low-income student may pay 0%)
OUT = D.ROOT / "results"
FUNDS_FILE = D.ROOT / "funds.json"  # written by `pflab fetch`

# Name searches on mfapi; the chosen scheme codes are recorded in funds.json.
FUND_CODES = {  # api.mfapi.in scheme codes (checked 21 Dec 2026)
    "nifty50": 120716,  # UTI Nifty 50 Index Fund - Direct Plan - Growth
    "lowvol30": 141596,  # ICICI Prudential Nifty 100 Low Volatility 30 ETF (from Jul 2018)
    "quality30": 145648,  # SBI Nifty 200 Quality 30 ETF (from Dec 2018)
    "liquid": 143269,  # Parag Parikh Liquid Fund - Direct Plan - Growth
}
TRI_NAME = "NIFTY100 LOW VOLATILITY 30"


def fetch():
    chosen = {}
    for key, code in FUND_CODES.items():
        nav = D.mf_nav(code)
        chosen[key] = {
            "code": code,
            "name": nav.name,
            "first_nav": str(nav.index[0].date()),
            "unit_splits": [str(x) for x in D.SPLITS.get(code, [])],
        }
        print(key, chosen[key])
    FUNDS_FILE.write_text(json.dumps(chosen, indent=1))
    D.index_tri(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    D.index_price(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    print("TRI ok")
    D.nifty100_members()
    print("Nifty 100 membership ok")
    D.fetch_bhav(date(2017, 12, 1), date.today())
    print("bhavcopy done")


def load_real():
    panel = D.build_panel()
    funds = json.loads(FUNDS_FILE.read_text())
    navs = {k: D.mf_nav(v["code"]) for k, v in funds.items()}
    tri = D.index_tri(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    price_idx = D.index_price(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    return panel["close"], panel["prev"], panel["tv"], navs, (tri, price_idx), funds


def load_synthetic():
    from .data.synthetic import market, nav

    close, prev, tv = market(n=300, start="2017-12-01", end="2026-11-30", seed=7)
    navs = {
        "nifty50": nav(start="2017-12-01", mu=0.12, vol=0.16, seed=11, name="SYN Nifty 50"),
        "lowvol30": nav(start="2017-12-01", mu=0.12, vol=0.12, seed=12, name="SYN LowVol30"),
        "quality30": nav(start="2017-12-01", mu=0.11, vol=0.14, seed=13, name="SYN Quality30"),
        "liquid": nav(start="2017-12-01", mu=0.055, vol=0.003, seed=14, name="SYN Liquid"),
    }
    return close, prev, tv, navs, None, {k: {"name": v.name} for k, v in navs.items()}


def prefilter(close, tv, decisions, keep=200):
    """Keep only symbols that are ever top-`keep` by median traded value at a decision date."""
    syms = set()
    for d in decisions:
        i = close.index.get_loc(d)
        w = tv.iloc[max(0, i - 251) : i + 1]
        syms |= set(w.median().sort_values(ascending=False).index[:keep])
    return sorted(syms)


def fund_prices(navs: dict, sessions: pd.DatetimeIndex) -> Prices:
    df = pd.DataFrame({k: v.reindex(sessions.union(v.index)).ffill(limit=5).reindex(sessions) for k, v in navs.items()})
    return Prices(df, df.shift(1))


def run(mode: str):
    OUT.mkdir(parents=True, exist_ok=True)
    close, prev, tv, navs, tri, fundinfo = load_real() if mode == "real" else load_synthetic()
    close = close[close.index >= pd.Timestamp("2017-12-01")]
    sessions = close.index
    end = sessions[-1]
    sched = S.quarter_end_decisions(sessions, START, end)
    decisions = [d for d, _ in sched]
    trades = [t for _, t in sched]
    members = D.nifty100_members() if mode == "real" else None
    syms = set(prefilter(close, tv.reindex_like(close), decisions))
    if members:
        syms |= {s for d in decisions for s in (S.members_asof(members, d) or [])}
    syms = sorted(syms & set(close.columns))

    def make_px(m):
        p = Prices(close[syms], prev.reindex_like(close)[syms], tv.reindex_like(close)[syms])
        p.members = m
        return p

    px = make_px(members)  # U1 (true Nifty 100) on real data, U2 (liquidity) otherwise
    fpx = fund_prices(navs, sessions)
    first = trades[0]
    for k in navs:
        if pd.isna(fpx.close.at[first, k]):
            raise SystemExit(f"fund {k} has no NAV on {first.date()} (first NAV {navs[k].index[0].date()})")

    eq = EquityCosts()
    dy = None
    if tri is not None:
        tri_s, price_s = tri
        dy = (tri_s.pct_change() - price_s.pct_change()).reindex(sessions).fillna(0.0).clip(lower=0.0)
    divkw = dict(div_yield=dy, div_tax=DIV_TAX_MAIN) if dy is not None else {}
    main_diy = f"DIY-E +div ({DIV_TAX_MAIN:.0%} tax)" if dy is not None else "DIY-E"
    fund_cost = {
        "nifty50": FundCosts(),
        "lowvol30": FundCosts(spread=0.001),
        "quality30": FundCosts(spread=0.001),
        "liquid": FundCosts(stt_sell=0.0),
    }
    results = {}

    def single(k, cap):
        return simulate(
            f"{k}",
            fpx,
            [first],
            lambda i, h: pd.Series({k: 1.0}),
            cap,
            lambda s: fund_cost[s],
            whole_shares=False,
            cash_buffer=0.0,
        )

    yearly = [
        t
        for t in sessions[sessions >= first]
        if t == first or (t.month == 1 and t == sessions[(sessions.year == t.year) & (sessions.month == 1)][0])
    ]

    def mix7030(cap):
        return simulate(
            "70/30",
            fpx,
            yearly,
            lambda i, h: pd.Series({"nifty50": 0.7, "liquid": 0.3}),
            cap,
            lambda s: fund_cost[s],
            tax_kind=lambda s: "slab" if s == "liquid" else "equity",
            whole_shares=False,
            cash_buffer=0.0,
            band=0.02,
        )

    for cap in CAPITALS:
        for k in ("nifty50", "lowvol30", "quality30"):
            results[(k, cap)] = single(k, cap)
        results[("70/30", cap)] = mix7030(cap)
        for v in ("E", "V"):
            results[(f"DIY-{v}" + (" (no dividends)" if dy is not None else ""), cap)] = simulate(
                f"DIY-{v}", px, trades, S.make_lowvol_target(px, decisions, v), cap, lambda s: eq
            )
        if dy is not None:
            for t in (0.0, DIV_TAX_MAIN):
                results[(f"DIY-E +div ({t:.0%} tax)", cap)] = simulate(
                    "DIY-E+div",
                    px,
                    trades,
                    S.make_lowvol_target(px, decisions, "E"),
                    cap,
                    lambda s: eq,
                    div_yield=dy,
                    div_tax=t,
                )

    # replication (no costs, no tax, fractional shares) vs official TRI
    zero = EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0, dp_per_scrip_sell_day=0)

    def rep(p, v, **kw):
        return simulate(
            f"REPL-{v}",
            p,
            trades,
            S.make_lowvol_target(p, decisions, v),
            1e7,
            lambda s: zero,
            whole_shares=False,
            cash_buffer=0.0,
            tax_enabled=False,
            **kw,
        )

    uni = [("U1 Nifty 100", px), ("U2 liquidity", make_px(None))] if members else [("U2 liquidity", px)]
    repl = {}
    for ul, p in uni:
        for v in ("E", "V"):
            repl[f"{ul}, {v}"] = rep(p, v)
            if dy is not None:
                repl[f"{ul}, {v} + dividend proxy"] = rep(p, v, div_yield=dy)

    # stress tests on DIY-E at MAIN_CAP
    delayed = [sessions[min(sessions.get_loc(t) + 1, len(sessions) - 1)] for t in trades]
    stress = {
        "+1 session delay": simulate(
            "delay", px, delayed, S.make_lowvol_target(px, decisions, "E"), MAIN_CAP, lambda s: eq, **divkw
        ),
        "2x costs": simulate(
            "2x",
            px,
            trades,
            S.make_lowvol_target(px, decisions, "E"),
            MAIN_CAP,
            lambda s: replace(
                eq,
                stt=2 * eq.stt,
                stamp_buy=2 * eq.stamp_buy,
                slippage=2 * eq.slippage,
                dp_per_scrip_sell_day=2 * eq.dp_per_scrip_sell_day,
            ),
            **divkw,
        ),
    }

    placebo = []
    for seed in range(N_PLACEBO):
        r = simulate(
            f"P{seed}", px, trades, S.make_placebo_target(px, decisions, seed), MAIN_CAP, lambda s: eq, **divkw
        )
        placebo.append(r.post_tax_final)
        if seed % 20 == 0:
            print(f"placebo {seed}/{N_PLACEBO}")
    placebo = np.array(placebo)

    report(
        mode,
        results,
        repl,
        tri,
        stress,
        placebo,
        fundinfo,
        first,
        end,
        px.split_events,
        main_diy,
        out=OUT,
        capitals=CAPITALS,
        main_cap=MAIN_CAP,
    )
