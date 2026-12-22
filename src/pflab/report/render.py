"""Markdown report and wealth chart."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from . import metrics as M  # noqa: E402


def fmt(x, pct=True):
    return f"{x * 100:.2f}%" if pct else f"₹{x:,.0f}"


GATE_VARIANT = "U1 Nifty 100, V + dividend proxy"  # frozen: Final-Pipeline-v2.0 S10 names Variant V
MAX_TE, MAX_TD = 0.03, 0.015


def replication_gate(repl: dict, tri) -> dict | None:
    """RQ1 acceptance on the prescribed variant only; no other variant can stand in for it."""
    if tri is None or GATE_VARIANT not in repl:
        return None
    t = M.tracking(repl[GATE_VARIANT].wealth, tri[0])
    ok = t["te"] <= MAX_TE and abs(t["td"]) <= MAX_TD
    return {"pass": bool(ok), "text": f"tracking error {t['te']:.3%} (≤ 3%), gap {t['td']:.2%}/yr (within ±1.5%)"}


def report(
    mode,
    results,
    repl,
    tri,
    stress,
    placebo,
    fundinfo,
    first,
    end,
    px=None,
    main_diy="DIY-E",
    *,
    trials=0,
    out: Path,
    capitals,
    main_cap,
):
    """`placebo` is a list of simulation Results; `px` the stock Prices the DIY books used."""
    out.mkdir(parents=True, exist_ok=True)
    yrs = (end - first).days / 365.25
    L = [f"# Mini backtest results ({mode.upper()} data)", ""]
    if mode != "real":
        L += [
            "> **Synthetic data. These numbers mean nothing about real markets.** "
            "This run only checks that the machinery works end to end.",
            "",
        ]
    L += [
        f"Window: {first.date()} → {end.date()} ({yrs:.1f} years). Start capital is invested on the first day; no further contributions. "
        f"Backtest runs logged so far, this one included: {trials}.",
        "",
    ]
    L += (
        ["Controls used:", ""]
        + [
            f"- **{k}**: {v.get('name')} (code {v.get('code', '-')}, first NAV {v.get('first_nav', '-')}, unit splits adjusted: {v.get('unit_splits') or 'none'})"
            for k, v in fundinfo.items()
        ]
        + [""]
    )
    for cap in capitals:
        L += [
            f"## Capital {fmt(cap, False)}",
            "",
            "| Book | CAGR (pre-liquidation) | Volatility | Max drawdown | Final after selling & all tax | After-tax CAGR | Costs paid | Tax paid | Turnover/yr |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        for (name, c), r in results.items():
            if c != cap:
                continue
            L.append(
                f"| {name} | {fmt(M.cagr(r.wealth))} | {fmt(M.ann_vol(r.wealth))} | {fmt(M.max_dd(r.wealth))} | "
                f"{fmt(r.post_tax_final, False)} | {fmt(M.post_tax_cagr(r.post_tax_final, cap, yrs))} | "
                f"{fmt(r.costs, False)} | {fmt(r.taxes, False)} | {r.turnover:.2f}× |"
            )
        L.append("")

    # falsification at main_cap
    cap = main_cap
    funds = {k: results[(k, cap)] for k in ("nifty50", "lowvol30", "quality30", "70/30")}
    best_k = max(funds, key=lambda k: funds[k].post_tax_final)
    best = funds[best_k]
    diy = results[(main_diy, cap)]
    pfinal = np.array([p.post_tax_final for p in placebo])
    pct = (pfinal < diy.post_tax_final).mean() * 100
    gap = M.post_tax_cagr(diy.post_tax_final, cap, yrs) - M.post_tax_cagr(best.post_tax_final, cap, yrs)
    gate = replication_gate(repl, tri)
    checks = [
        (
            f"Replication passed ({GATE_VARIANT}, vs TRI)",
            bool(gate and gate["pass"]),
            gate["text"] if gate else "not run",
        ),
        ("After-tax return beats best fund by > 1% per year", gap > 0.01, f"{fmt(gap)}/yr"),
        (
            "Final after-tax wealth > 101% of best fund",
            diy.post_tax_final > 1.01 * best.post_tax_final,
            f"{main_diy} {fmt(diy.post_tax_final, False)} vs {best_k} {fmt(best.post_tax_final, False)}",
        ),
        (
            "Max drawdown no worse than best fund",
            M.max_dd(diy.wealth) >= M.max_dd(best.wealth),
            f"{fmt(M.max_dd(diy.wealth))} vs {fmt(M.max_dd(best.wealth))}",
        ),
        ("Beats median placebo", pct > 50, f"placebo percentile {pct:.0f}"),
        ("Above 90th placebo percentile", pct > 90, f"placebo percentile {pct:.0f}"),
    ]
    for k, r in stress.items():
        checks.append(
            (f"Still beats best fund with {k}", r.post_tax_final > best.post_tax_final, fmt(r.post_tax_final, False))
        )
    traps = [n for n in diy.notes if "unresolved" in n]
    checks += [
        ("Average cash after rebalance ≤ 10%", diy.cash_weight.mean() <= 0.10, fmt(diy.cash_weight.mean())),
        ("No issuer above 6% after a rebalance", diy.max_weight.max() <= 0.06 + 1e-9, fmt(diy.max_weight.max())),
        ("No unresolved corporate action while held", not traps, f"{len(traps)} events"),
    ]
    L += [
        f"## Does DIY survive? (capital {fmt(cap, False)}, {main_diy} vs best fund = {best_k})",
        "",
        "| Check | Pass? | Detail |",
        "|---|---|---|",
    ]
    L += [f"| {a} | {'✅' if b else '❌'} | {c} |" for a, b, c in checks]
    L += [
        "",
        f"Block-bootstrap 90% interval for the annual return gap {main_diy} minus {best_k} "
        "(daily log returns, **before** the final sale and its tax, so it can differ in sign from the after-tax gap above):",
        "",
        "| Mean block (sessions) | Gap/yr | 5% | 95% |",
        "|---|---|---|---|",
    ]
    for block in (21, 63, 126):
        pt, lo, hi = M.block_bootstrap_diff(diy.wealth, best.wealth, block=block)
        L.append(f"| {block} | {fmt(pt)} | {fmt(lo)} | {fmt(hi)} |")
    L += [
        "",
        "If the interval spans zero, the data cannot tell them apart.",
        "",
        "### Are the placebos a fair comparison?",
        "",
        "| | DIY | Placebo 5% | Placebo median | Placebo 95% |",
        "|---|---|---|---|---|",
    ]
    for lab, get, f in (
        ("Final after tax", lambda r: r.post_tax_final, lambda x: fmt(x, False)),
        ("Turnover/yr", lambda r: r.turnover, lambda x: f"{x:.2f}×"),
        ("Costs paid", lambda r: r.costs, lambda x: fmt(x, False)),
        ("Tax paid", lambda r: r.taxes, lambda x: fmt(x, False)),
    ):
        q = np.quantile([get(p) for p in placebo], [0.05, 0.5, 0.95])
        L.append(f"| {lab} | {f(get(diy))} | {f(q[0])} | {f(q[1])} | {f(q[2])} |")
    L.append("")

    # replication
    L += ["## Data check: rebuilt Low Vol 30 vs official index", ""]
    if tri is not None:
        tri_s, price_s = tri
        L += [
            "| Variant (no costs, no tax) | vs | Tracking error/yr | Return gap/yr | Correlation |",
            "|---|---|---|---|---|",
        ]
        missing = set()
        for v, r in repl.items():
            for lab, b in (("official TRI (with dividends)", tri_s), ("official price index (no dividends)", price_s)):
                t = M.tracking(r.wealth, b)
                missing |= set(t["missing"])
                L.append(f"| {v} | {lab} | {fmt(t['te'])} | {fmt(t['td'])} | {t['corr']:.3f} |")
        L += [
            "",
            f"**Gate ({GATE_VARIANT}, as the frozen plan prescribes): {'PASS' if gate['pass'] else 'FAIL'}**, {gate['text']}. "
            "Other rows are for information and cannot pass the gate.",
            "",
            f"Sessions missing from the official index: {len(missing)}"
            + (f" ({', '.join(str(d.date()) for d in sorted(missing)[:10])})." if missing else "."),
        ]
        j = tri_s.index.intersection(price_s.index)
        j = j[j >= first]
        div = M.cagr(tri_s[j]) - M.cagr(price_s[j])
        L += [
            "",
            f"Official dividend contribution (TRI CAGR minus price-index CAGR): **{fmt(div)}/yr**. "
            "If the rebuild's gap is close to zero against the price index and negative against the TRI, "
            "the mini version is missing dividends, and that biases DIY downward by about this much. "
            "The dividend proxy comes from this same index, so rows using it do not test dividends independently; "
            "the price-only rows against the price index are the clean check of prices and selection.",
            "",
            "Target from the frozen plan: tracking error ≤ 3%/yr and |gap| ≤ 1.5%/yr vs TRI. "
            "U1 = point-in-time Nifty 100 membership (marketcalls/india-index-pit-universe, pinned commit); "
            "U2 = top 100 by traded value (the fallback). DIY books, placebos and stress tests use U1 when it is available.",
            "",
        ]
    else:
        L += ["Skipped (no official index in synthetic mode).", ""]

    # notes
    if px is not None and px.split_events:
        L += [
            f"## Splits, bonuses and demergers applied on evidence ({len(px.split_events)} events, candidate names only)",
            "",
            ", ".join(f"{s} {d.date()} ×{k:g}" for d, s, k in sorted(px.split_events)),
            "",
        ]
    if px is not None and px.unresolved:
        L += [
            f"## Falls of 20% or more without a corporate action on file ({len(px.unresolved)}): treated as real losses",
            "",
            ", ".join(f"{s} {d.date()} 1/{k:.2f}" for d, s, k in sorted(px.unresolved)),
            "",
        ]
    notes = sorted({f"{k}: {n}" for (k, c), r in results.items() if c == main_cap for n in r.notes})
    if notes:
        L += [f"## Execution notes ({fmt(main_cap, False)} books)", ""] + [f"- {n}" for n in notes[:60]] + [""]
    (out / f"report_{mode}.md").write_text("\n".join(L))

    fig, ax = plt.subplots(figsize=(10, 5.5))
    for (name, c), r in results.items():
        if c == main_cap:
            ax.plot(r.wealth.index, r.wealth / c, label=name, lw=1.6 if name.startswith("DIY") else 1.1)
    ax.axhline(1, color="grey", lw=0.6)
    ax.set_title(f"Growth of ₹1 (pre-liquidation, after costs and taxes paid along the way) — {mode} data")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out / f"wealth_{mode}.png", dpi=130)
    print("\n".join(L))
