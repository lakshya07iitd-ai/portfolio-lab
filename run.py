"""Mini backtest: fund controls vs DIY low-volatility, after Indian costs and taxes.

  uv run python run.py --synthetic        # offline dry run on invented data
  uv run python run.py --fetch            # download real data (cached, resumable)
  uv run python run.py --real             # run on cached real data
"""
from __future__ import annotations

import argparse
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from mb import metrics as M
from mb import strategy as S
from mb.costs_tax import EquityCosts, FundCosts
from mb.sim import Prices, simulate

START = pd.Timestamp("2019-01-01")
CAPITALS = [100_000, 500_000]
MAIN_CAP = 500_000
N_PLACEBO = 100
DIV_TAX_MAIN = 0.30   # dividends taxed at slab; 30% is the conservative case (a low-income student may pay 0%)
OUT = Path(__file__).parent / "results"
FUNDS_FILE = Path(__file__).parent / "funds.json"   # written by --fetch

# Name searches on mfapi; the chosen scheme codes are recorded in funds.json.
FUND_CODES = {  # api.mfapi.in scheme codes (checked 21 Dec 2026)
    "nifty50": 120716,    # UTI Nifty 50 Index Fund - Direct Plan - Growth
    "lowvol30": 141596,   # ICICI Prudential Nifty 100 Low Volatility 30 ETF (from Jul 2018)
    "quality30": 145648,  # SBI Nifty 200 Quality 30 ETF (from Dec 2018)
    "liquid": 143269,     # Parag Parikh Liquid Fund - Direct Plan - Growth
}
TRI_NAME = "NIFTY100 LOW VOLATILITY 30"


# ------------------------------------------------------------------ data
def fetch():
    from mb import data as D
    chosen = {}
    for key, code in FUND_CODES.items():
        nav = D.mf_nav(code)
        chosen[key] = {"code": code, "name": nav.name, "first_nav": str(nav.index[0].date()),
                       "unit_splits": [str(x) for x in D.SPLITS.get(code, [])]}
        print(key, chosen[key])
    FUNDS_FILE.write_text(json.dumps(chosen, indent=1))
    D.index_tri(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    D.index_price(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    print("TRI ok")
    D.fetch_bhav(date(2017, 12, 1), date.today())
    print("bhavcopy done")


def load_real():
    from mb import data as D
    panel = D.build_panel()
    funds = json.loads(FUNDS_FILE.read_text())
    navs = {k: D.mf_nav(v["code"]) for k, v in funds.items()}
    tri = D.index_tri(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    price_idx = D.index_price(TRI_NAME, date(2018, 1, 1), date(2026, 12, 20))
    return panel["close"], panel["prev"], panel["tv"], navs, (tri, price_idx), funds


def load_synthetic():
    from mb.synthetic import market, nav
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
        w = tv.iloc[max(0, i - 251): i + 1]
        syms |= set(w.median().sort_values(ascending=False).index[:keep])
    return sorted(syms)


# ------------------------------------------------------------------ books
def fund_prices(navs: dict, sessions: pd.DatetimeIndex) -> Prices:
    df = pd.DataFrame({k: v.reindex(sessions.union(v.index)).ffill(limit=5).reindex(sessions)
                       for k, v in navs.items()})
    return Prices(df, df.shift(1))


def run(mode: str):
    OUT.mkdir(exist_ok=True)
    close, prev, tv, navs, tri, fundinfo = load_real() if mode == "real" else load_synthetic()
    close = close[close.index >= pd.Timestamp("2017-12-01")]
    sessions = close.index
    end = sessions[-1]
    sched = S.quarter_end_decisions(sessions, START, end)
    decisions = [d for d, _ in sched]
    trades = [t for _, t in sched]
    syms = prefilter(close, tv.reindex_like(close), decisions)
    px = Prices(close[syms], prev.reindex_like(close)[syms], tv.reindex_like(close)[syms])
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
    fund_cost = {"nifty50": FundCosts(), "lowvol30": FundCosts(spread=0.001),
                 "quality30": FundCosts(spread=0.001), "liquid": FundCosts(stt_sell=0.0)}
    results = {}

    def single(k, cap):
        return simulate(f"{k}", fpx, [first], lambda i, h: pd.Series({k: 1.0}), cap,
                        lambda s: fund_cost[s], whole_shares=False, cash_buffer=0.0)

    yearly = [t for t in sessions[sessions >= first] if t == first or
              (t.month == 1 and t == sessions[(sessions.year == t.year) & (sessions.month == 1)][0])]

    def mix7030(cap):
        return simulate("70/30", fpx, yearly, lambda i, h: pd.Series({"nifty50": 0.7, "liquid": 0.3}), cap,
                        lambda s: fund_cost[s], tax_kind=lambda s: "slab" if s == "liquid" else "equity",
                        whole_shares=False, cash_buffer=0.0, band=0.02)

    for cap in CAPITALS:
        for k in ("nifty50", "lowvol30", "quality30"):
            results[(k, cap)] = single(k, cap)
        results[("70/30", cap)] = mix7030(cap)
        for v in ("E", "V"):
            results[(f"DIY-{v}" + (" (no dividends)" if dy is not None else ""), cap)] = simulate(
                f"DIY-{v}", px, trades, S.make_lowvol_target(px, decisions, v), cap, lambda s: eq)
        if dy is not None:
            for t in (0.0, DIV_TAX_MAIN):
                results[(f"DIY-E +div ({t:.0%} tax)", cap)] = simulate(
                    "DIY-E+div", px, trades, S.make_lowvol_target(px, decisions, "E"), cap, lambda s: eq,
                    div_yield=dy, div_tax=t)

    # replication (no costs, no tax, fractional shares) vs official TRI
    zero = EquityCosts(stt=0, stamp_buy=0, exchange=0, sebi=0, slippage=0, dp_per_scrip_sell_day=0)
    repl = {v: simulate(f"REPL-{v}", px, trades, S.make_lowvol_target(px, decisions, v), 1e7,
                        lambda s: zero, whole_shares=False, cash_buffer=0.0, tax_enabled=False)
            for v in ("E", "V")}
    if dy is not None:
        repl["E + dividend proxy"] = simulate("REPL-E+div", px, trades, S.make_lowvol_target(px, decisions, "E"), 1e7,
                                              lambda s: zero, whole_shares=False, cash_buffer=0.0,
                                              tax_enabled=False, div_yield=dy)

    # stress tests on DIY-E at MAIN_CAP
    delayed = [sessions[min(sessions.get_loc(t) + 1, len(sessions) - 1)] for t in trades]
    stress = {
        "+1 session delay": simulate("delay", px, delayed, S.make_lowvol_target(px, decisions, "E"), MAIN_CAP,
                                     lambda s: eq, **divkw),
        "2x costs": simulate("2x", px, trades, S.make_lowvol_target(px, decisions, "E"), MAIN_CAP,
                             lambda s: replace(eq, stt=2 * eq.stt, stamp_buy=2 * eq.stamp_buy,
                                               slippage=2 * eq.slippage,
                                               dp_per_scrip_sell_day=2 * eq.dp_per_scrip_sell_day), **divkw),
    }

    placebo = []
    for seed in range(N_PLACEBO):
        r = simulate(f"P{seed}", px, trades, S.make_placebo_target(px, decisions, seed), MAIN_CAP, lambda s: eq,
                     **divkw)
        placebo.append(r.post_tax_final)
        if seed % 20 == 0:
            print(f"placebo {seed}/{N_PLACEBO}")
    placebo = np.array(placebo)

    report(mode, results, repl, tri, stress, placebo, fundinfo, first, end, px.split_events, main_diy)


# ------------------------------------------------------------------ report
def fmt(x, pct=True):
    return f"{x * 100:.2f}%" if pct else f"₹{x:,.0f}"


def report(mode, results, repl, tri, stress, placebo, fundinfo, first, end, splits=(), main_diy="DIY-E"):
    yrs = (end - first).days / 365.25
    L = [f"# Mini backtest results ({mode.upper()} data)", ""]
    if mode != "real":
        L += ["> **Synthetic data. These numbers mean nothing about real markets.** "
              "This run only checks that the machinery works end to end.", ""]
    L += [f"Window: {first.date()} → {end.date()} ({yrs:.1f} years). Start capital is invested on the first day; no further contributions.", ""]
    L += ["Controls used:", ""] + [f"- **{k}**: {v.get('name')} (code {v.get('code', '-')}, first NAV {v.get('first_nav', '-')}, unit splits adjusted: {v.get('unit_splits') or 'none'})"
                                  for k, v in fundinfo.items()] + [""]
    for cap in CAPITALS:
        L += [f"## Capital {fmt(cap, False)}", "",
              "| Book | CAGR (pre-liquidation) | Volatility | Max drawdown | Final after selling & all tax | After-tax CAGR | Costs paid | Tax paid | Turnover/yr |",
              "|---|---|---|---|---|---|---|---|---|"]
        for (name, c), r in results.items():
            if c != cap:
                continue
            L.append(f"| {name} | {fmt(M.cagr(r.wealth))} | {fmt(M.ann_vol(r.wealth))} | {fmt(M.max_dd(r.wealth))} | "
                     f"{fmt(r.post_tax_final, False)} | {fmt(M.post_tax_cagr(r.post_tax_final, cap, yrs))} | "
                     f"{fmt(r.costs, False)} | {fmt(r.taxes, False)} | {r.turnover:.2f}× |")
        L.append("")

    # falsification at MAIN_CAP
    cap = MAIN_CAP
    funds = {k: results[(k, cap)] for k in ("nifty50", "lowvol30", "quality30", "70/30")}
    best_k = max(funds, key=lambda k: funds[k].post_tax_final)
    best = funds[best_k]
    diy = results[(main_diy, cap)]
    pct = (placebo < diy.post_tax_final).mean() * 100
    pt, lo, hi = M.block_bootstrap_diff(diy.wealth, best.wealth)
    checks = [
        ("Final after-tax wealth > 101% of best fund", diy.post_tax_final > 1.01 * best.post_tax_final,
         f"{main_diy} {fmt(diy.post_tax_final, False)} vs {best_k} {fmt(best.post_tax_final, False)}"),
        ("Max drawdown no worse than best fund", M.max_dd(diy.wealth) >= M.max_dd(best.wealth),
         f"{fmt(M.max_dd(diy.wealth))} vs {fmt(M.max_dd(best.wealth))}"),
        ("Beats median placebo", pct > 50, f"placebo percentile {pct:.0f}"),
        ("Above 90th placebo percentile", pct >= 90, f"placebo percentile {pct:.0f}"),
    ]
    for k, r in stress.items():
        checks.append((f"Still beats best fund with {k}", r.post_tax_final > best.post_tax_final,
                       fmt(r.post_tax_final, False)))
    L += [f"## Does DIY survive? (capital {fmt(cap, False)}, {main_diy} vs best fund = {best_k})", "",
          "| Check | Pass? | Detail |", "|---|---|---|"]
    L += [f"| {a} | {'✅' if b else '❌'} | {c} |" for a, b, c in checks]
    L += ["", f"Block-bootstrap 90% interval for the annual return gap {main_diy} minus {best_k} "
              f"(pre-liquidation, daily, 63-day blocks): **{fmt(pt)}** [{fmt(lo)}, {fmt(hi)}]. "
              "If the interval spans zero, the data cannot tell them apart.", ""]

    # replication
    L += ["## Data check: rebuilt Low Vol 30 vs official index", ""]
    if tri is not None:
        tri_s, price_s = tri
        L += ["| Variant (no costs, no tax) | vs | Tracking error/yr | Return gap/yr | Correlation |", "|---|---|---|---|---|"]
        for v, r in repl.items():
            for lab, b in (("official TRI (with dividends)", tri_s), ("official price index (no dividends)", price_s)):
                t = M.tracking(r.wealth, b)
                L.append(f"| {v} | {lab} | {fmt(t['te'])} | {fmt(t['td'])} | {t['corr']:.3f} |")
        j = tri_s.index.intersection(price_s.index)
        j = j[j >= first]
        div = M.cagr(tri_s[j]) - M.cagr(price_s[j])
        L += ["", f"Official dividend contribution (TRI CAGR minus price-index CAGR): **{fmt(div)}/yr**. "
              "If the rebuild's gap is close to zero against the price index and negative against the TRI, "
              "the mini version is missing dividends, and that biases DIY downward by about this much.", "",
              "Target from the frozen plan: tracking error ≤ 3%/yr and |gap| ≤ 1.5%/yr vs TRI. "
              "This mini version uses the liquidity universe (top 100 by traded value), not true Nifty 100 membership, "
              "so some gap is expected.", ""]
    else:
        L += ["Skipped (no official index in synthetic mode).", ""]

    # notes
    if splits:
        L += [f"## Splits/bonuses inferred from unadjusted previous close ({len(splits)} events, candidate names only)", "",
              ", ".join(f"{s} {d.date()} ×{k:g}" for d, s, k in sorted(splits)), ""]
    notes = sorted({n for r in results.values() for n in r.notes})
    if notes:
        L += ["## Forced exits (name stopped trading)", ""] + [f"- {n}" for n in notes[:40]] + [""]
    (OUT / f"report_{mode}.md").write_text("\n".join(L))

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for (name, c), r in results.items():
        if c == MAIN_CAP:
            ax.plot(r.wealth.index, r.wealth / c, label=name, lw=1.6 if name.startswith("DIY") else 1.1)
    ax.axhline(1, color="grey", lw=0.6)
    ax.set_title(f"Growth of ₹1 (pre-liquidation, after costs and taxes paid along the way) — {mode} data")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / f"wealth_{mode}.png", dpi=130)
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic", action="store_true")
    g.add_argument("--fetch", action="store_true")
    g.add_argument("--real", action="store_true")
    a = ap.parse_args()
    if a.fetch:
        fetch()
    else:
        run("real" if a.real else "synthetic")
