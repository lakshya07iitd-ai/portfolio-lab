"""Command-line entry point.

pflab fetch               download real data into $PFLAB_HOME (default ~/pflab-data)
pflab backtest --synthetic  offline dry run on invented data
pflab backtest --real       full backtest on cached real data
pflab import-filings FOLDER  read company results (XBRL files you downloaded) into the facts table
pflab facts SYMBOL          show what the filings say about one company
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
    a = ap.parse_args(argv)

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
