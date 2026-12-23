"""Command-line entry point.

pflab fetch               download real data into $PFLAB_HOME (default ~/pflab-data)
pflab backtest --synthetic  offline dry run on invented data
pflab backtest --real       full backtest on cached real data
pflab import-filings FOLDER  read company results (XBRL files you downloaded) into the facts table
pflab facts SYMBOL          show what the filings say about one company
pflab ratios SYMBOL...      ratios for one or more companies (uses 1 indianapi.in credit per new company)
"""

from __future__ import annotations

import argparse


def filings(a: argparse.Namespace) -> None:
    import pandas as pd

    from .data import xbrl

    try:
        if a.cmd == "import-filings":
            new, facts, log = xbrl.import_filings(a.folder)
            ok = log[log.status == "ok"]
            print(f"{new} new files; {len(ok)} of {len(log)} stored files read, {facts.symbol.nunique()} companies")
            for r in log[log.notes != ""].itertuples():
                print(f"  {r.status.upper():8}{r.filing}: {r.notes}")
        else:
            facts = xbrl.asof(xbrl.load_facts(), a.asof or pd.Timestamp.now().normalize())
            t = xbrl.table(facts, a.symbol, "standalone" if a.standalone else "consolidated")
            print("Rs crore; per-share items in Rs; - = not in the filings")
            print(t.to_string(float_format=lambda x: f"{x:,.2f}", na_rep="-"))
    except (FileNotFoundError, KeyError, ValueError) as e:
        raise SystemExit(str(e.args[0])) from None


def ratios(symbols: list[str], refresh: bool) -> None:
    import pandas as pd

    from .analyser import metrics
    from .data import indianapi, xbrl

    try:
        facts = xbrl.asof(xbrl.load_facts(), pd.Timestamp.now().normalize())
    except FileNotFoundError:
        facts = pd.DataFrame(columns=xbrl.FACT_COLUMNS)
    latest, failed = {}, []
    for s in symbols:
        try:
            c = indianapi.load(s, refresh)
        except indianapi.Unusable as e:
            failed.append(str(e))
            print(f"\n{e}")
            continue
        print(f"\n{c.name} ({c.symbol}), {c.industry}. Price Rs {c.price:,.2f} on {c.price_date}")
        for headline in (True, False):
            print(metrics.table(c, headline).to_string())
        held = facts[(facts.symbol == c.symbol) & facts.period_end.isin(c.years.index)]
        diffs = indianapi.against_filings(c, facts) if len(held) else []
        checked = "matches the filings we hold" if len(held) and not diffs else "not compared with a filing"
        for n in [
            *c.warnings,
            *metrics.notes(c),
            *([f"differs: {d}" for d in diffs] or [f"Yearly figures: {checked}."]),
        ]:
            print(f"  - {n}")
        t = metrics.table(c, True, years=1)
        latest[c.symbol] = t.iloc[:, 0].where(t.iloc[:, 0] != "", t.iloc[:, 1])
    if len(latest) > 1:
        print("\nSide by side: last full year; price ratios are the latest")
        print(pd.DataFrame(latest).T.to_string())
    print(
        "\nMoney in Rs crore. n.m. = not meaningful. Debt includes leases. Interest cover uses interest paid in cash."
    )
    print("Cash left is before lease payments. A snapshot from indianapi.in, not advice, and not for backtests.")
    if failed and not latest:
        raise SystemExit(1)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="pflab", description="Indian portfolio research lab")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch", help="download fund NAVs, index history and NSE bhavcopies (cached, resumable)")
    bt = sub.add_parser("backtest", help="run the fund vs DIY low-volatility backtest")
    g = bt.add_mutually_exclusive_group(required=True)
    g.add_argument("--synthetic", action="store_true", help="invented data, no network")
    g.add_argument("--real", action="store_true", help="cached real data")
    im = sub.add_parser("import-filings", help="read downloaded XBRL results (.xml or .zip) from a folder")
    im.add_argument("folder")
    fa = sub.add_parser("facts", help="show one company's filed numbers, in Rs crore")
    fa.add_argument("symbol")
    fa.add_argument("--standalone", action="store_true", help="standalone instead of consolidated")
    fa.add_argument("--asof", metavar="YYYY-MM-DD", help="only what was public on this day")
    ra = sub.add_parser("ratios", help="profit, debt, cash and price ratios for named companies")
    ra.add_argument("symbols", nargs="+", metavar="SYMBOL")
    ra.add_argument("--refresh", action="store_true", help="fetch again instead of using the saved copy")
    a = ap.parse_args(argv)

    if a.cmd == "ratios":
        ratios(a.symbols, a.refresh)
        return

    if a.cmd in ("import-filings", "facts"):
        filings(a)
        return

    from . import backtest

    if a.cmd == "fetch":
        backtest.fetch()
    else:
        backtest.run("real" if a.real else "synthetic")


if __name__ == "__main__":
    main()
