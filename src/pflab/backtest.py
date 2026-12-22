"""Backtest orchestration: build every book (funds, 70/30, DIY low-vol, placebos,
stress tests, replication) on real or synthetic data, then render the report."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import date, datetime
from pathlib import Path

import pandas as pd

from .data import sources as D
from .report.render import report
from .signals import lowvol as S
from .sim.costs import EquityCosts, FundCosts
from .sim.engine import Prices, simulate
from .sim.tax import dividend_tax

START = pd.Timestamp("2019-01-01")
END = pd.Timestamp("2026-12-18")  # pinned so reruns are comparable; official index files end here
CAPITALS = [100_000, 500_000]
MAIN_CAP = 500_000
N_PLACEBO = 100
DIV_TAX_MAIN = 0.30  # slab rate on dividends from Apr 2020; conservative (a low-income student may pay 0%)
OUT = D.ROOT / "results"
FUNDS_FILE = D.ROOT / "funds.json"  # written by `pflab fetch`

# Name searches on mfapi; the chosen scheme codes are recorded in funds.json.
FUND_CODES = {  # api.mfapi.in scheme codes (checked 21 Dec 2026)
    "nifty50": 120716,  # UTI Nifty 50 Index Fund - Direct Plan - Growth
    "lowvol30": 141596,  # ICICI Prudential Nifty 100 Low Volatility 30 ETF (from Jul 2018)
    "quality30": 145648,  # SBI Nifty 200 Quality 30 ETF (from Dec 2018)
    "liquid": 143269,  # Parag Parikh Liquid Fund - Direct Plan - Growth
}
ETFS = ("lowvol30", "quality30")  # bought on exchange in whole units; the rest are fund units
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
    tri = D.index_tri(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    D.index_price(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    print("TRI ok")
    D.nifty100_members()
    print("Nifty 100 membership ok")
    D.fetch_bhav(date(2017, 12, 1), date.today(), extra=tri.index)
    print("bhavcopy done")


def load_real():
    panel = D.build_panel()
    funds = json.loads(FUNDS_FILE.read_text())
    navs = {k: D.mf_nav(v["code"]) for k, v in funds.items()}
    tri = D.index_tri(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    price_idx = D.index_price(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    return panel["close"], panel["prev"], panel["tv"], navs, (tri, price_idx), funds, panel


def load_synthetic():
    from .data.synthetic import market, nav

    close, prev, tv = market(n=300, start="2017-12-01", end="2026-11-30", seed=7)
    navs = {
        "nifty50": nav(start="2017-12-01", mu=0.12, vol=0.16, seed=11, name="SYN Nifty 50"),
        "lowvol30": nav(start="2017-12-01", mu=0.12, vol=0.12, seed=12, name="SYN LowVol30"),
        "quality30": nav(start="2017-12-01", mu=0.11, vol=0.14, seed=13, name="SYN Quality30"),
        "liquid": nav(start="2017-12-01", mu=0.055, vol=0.003, seed=14, name="SYN Liquid"),
    }
    return close, prev, tv, navs, None, {k: {"name": v.name} for k, v in navs.items()}, None


def prefilter(close, tv, decisions, keep=100):
    """Symbols that are ever in the liquidity universe. Eligibility is applied before ranking, exactly
    as `universe` does, so dropping the rest cannot change any date's universe."""
    syms = set()
    for d in decisions:
        found = S.eligible(close, d)
        if found is not None:
            syms |= set(S.liquid_names(tv, *found, keep))
    return sorted(syms)


def fund_prices(navs: dict, sessions: pd.DatetimeIndex, max_gap: int = 5) -> Prices:
    """NAVs on NSE sessions. A session without a NAV stays NaN: the last NAV values the book but no
    order fills on it."""
    df = pd.DataFrame({k: v.reindex(sessions) for k, v in navs.items()})
    px = Prices(df, df.ffill().shift(1))
    gap = px.stale.where(px.p.notna(), 0).max()
    if (gap > max_gap).any():
        raise ValueError(f"fund NAV missing for more than {max_gap} sessions: {gap[gap > max_gap].to_dict()}")
    return px


def dividend_rate(tri: pd.Series, price: pd.Series, sessions: pd.DatetimeIndex) -> pd.Series:
    """Index dividend return per session: growth of TRI / price index. Taken from the ratio so that a
    missing index date moves its dividend to the next session instead of losing it."""
    ratio = (tri / price).dropna().reindex(sessions.union(tri.index)).ffill().reindex(sessions)
    return ratio.pct_change(fill_method=None).fillna(0.0)


def log_trial(mode: str, variants: list[str]) -> int:
    """Append this run to trials.csv; returns the number of runs so far."""
    here = Path(__file__).parent
    git = subprocess.run(["git", "describe", "--always", "--dirty"], cwd=here, capture_output=True, text=True)
    code = hashlib.sha256(b"".join(f.read_bytes() for f in sorted(here.rglob("*")) if f.suffix in (".py", ".csv")))
    f = D.ROOT / "trials.csv"
    if not f.exists():
        f.write_text("time,mode,git,code_sha256,variants\n")
    with f.open("a") as fh:
        now = datetime.now().isoformat(timespec="seconds")
        fh.write(f"{now},{mode},{git.stdout.strip()},{code.hexdigest()[:12]},{'|'.join(variants)}\n")
    return len(f.read_text().splitlines()) - 1


def run(mode: str):
    OUT.mkdir(parents=True, exist_ok=True)
    close, prev, tv, navs, tri, fundinfo, panel = load_real() if mode == "real" else load_synthetic()
    close = close[(close.index >= pd.Timestamp("2017-12-01")) & (close.index <= END)]
    sessions = close.index
    end = sessions[-1]
    sched = S.quarter_end_decisions(sessions, START, end)
    decisions = [d for d, _ in sched]
    trades = [t for _, t in sched]
    members = D.nifty100_members(panel["spells"]) if mode == "real" else None
    syms = set(prefilter(close, tv.reindex_like(close), decisions))
    if members:
        syms |= {s for d in decisions for s in (S.members_asof(members, d) or [])}
    syms = sorted(syms & set(close.columns))
    actions = []
    if panel is not None:
        raw_px = Prices(close[syms], prev.reindex_like(close)[syms])
        actions = D.load_actions(raw_px, panel["isin"].reindex_like(close)[syms])
        syms = sorted(set(syms) | {a.to for a in actions if a.kind == "merger" and a.sym in syms})

    def make_px(m):
        p = Prices(close[syms], prev.reindex_like(close)[syms], tv.reindex_like(close)[syms], actions)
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
        dy = dividend_rate(tri_s, price_s, sessions)
    divkw = dict(div_yield=dy, div_tax=dividend_tax(sessions, DIV_TAX_MAIN)) if dy is not None else {}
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
            whole_shares=k in ETFS,
            cash_buffer=0.0,
        )

    both = sessions[(sessions >= first) & fpx.close[["nifty50", "liquid"]].notna().all(axis=1)]
    yearly = [t for i, t in enumerate(both) if i == 0 or t.year != both[i - 1].year]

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
                    div_tax=dividend_tax(sessions, t),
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
            lambda s: eq.times(2),
            **divkw,
        ),
    }

    placebo = []
    for seed in range(N_PLACEBO):
        r = simulate(
            f"P{seed}", px, trades, S.make_placebo_target(px, decisions, seed), MAIN_CAP, lambda s: eq, **divkw
        )
        placebo.append(r)
        if seed % 20 == 0:
            print(f"placebo {seed}/{N_PLACEBO}")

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
        px,
        main_diy,
        trials=log_trial(mode, [k for k, c in results if c == MAIN_CAP]),
        out=OUT,
        capitals=CAPITALS,
        main_cap=MAIN_CAP,
    )
