"""Command-line entry point.

pflab fetch               download real data into $PFLAB_HOME (default ~/pflab-data)
pflab backtest --synthetic  offline dry run on invented data
pflab backtest --real       full backtest on cached real data
pflab import-filings FOLDER  read company results (XBRL files you downloaded) into the facts table
pflab facts SYMBOL          show what the filings say about one company
pflab ratios SYMBOL...      ratios for one or more companies (uses 1 indianapi.in credit per new company)
pflab flags SYMBOL...       red flags for one or more companies (same data)
pflab analyse SYMBOL...     one page per company, and the company.json behind it, in $PFLAB_HOME/site;
                            ALL = every company saved so far (with --refresh: two credits each);
                            also rebuilds the website there (index.html) from every saved company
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


def own_filing(c) -> tuple[str | None, list[str]]:
    """What the company's own yearly filing adds, if we hold it: audit opinion, and how the figures compare."""
    import pandas as pd

    from .data import indianapi, xbrl

    opinion, path = None, xbrl.STORE / "log.csv"
    if path.exists():
        log = pd.read_csv(path)
        h = log[(log.status == "ok") & (log.symbol == c.symbol) & (log.basis == "consolidated")]
        h = h[h.period_end == f"{c.years.index[-1]:%Y-%m-%d}"].opinion.dropna()
        opinion = h.iloc[-1] if len(h) else None
    try:
        facts = xbrl.asof(xbrl.load_facts(), pd.Timestamp.now().normalize())
    except FileNotFoundError:
        return opinion, ["Yearly figures: not compared with a filing."]
    f = facts[(facts.symbol == c.symbol) & facts.period_end.isin(c.years.index)]
    if f.empty:
        return opinion, ["Yearly figures: not compared with a filing."]
    diffs = [f"Differs from the filing: {d}" for d in indianapi.against_filings(c, facts)]
    return opinion, diffs or ["Yearly figures: match the filings we hold."]


def each(symbols: list[str], refresh: bool):
    """Load each company; one that cannot be used is reported and skipped. Exits if none is left."""
    from .data import indianapi

    if symbols == ["ALL"]:
        symbols = sorted({p.name.split("__")[0] for p in indianapi.STORE.glob("*__*.json")})
    done = 0
    for s in symbols:
        try:
            c = indianapi.load(s, refresh)
        except indianapi.Unusable as e:
            print(f"\n{e}")
            continue
        done += 1
        yield c
    if not done:
        raise SystemExit(1)


def ratios(symbols: list[str], refresh: bool) -> None:
    import pandas as pd

    from .analyser import metrics

    latest = {}
    for c in each(symbols, refresh):
        print(f"\n{c.name} ({c.symbol}), {c.industry}. Price Rs {c.price:,.2f} on {c.price_date}")
        for headline in (True, False):
            print(metrics.table(c, headline).to_string())
        for n in [*c.warnings, *metrics.context(c), *metrics.notes(c), *own_filing(c)[1]]:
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


def flags(symbols: list[str], refresh: bool) -> None:
    from .analyser import flags as rules

    for c in each(symbols, refresh):
        print(f"\n{c.name} ({c.symbol}), {c.industry}. Accounts to {c.years.index[-1]:%b %Y}")
        for r in rules.check(c, own_filing(c)[0]).itertuples():
            print(f"  {r.status:12}{r.flag:42}{r.evidence}")
    print(
        "\nLOOK / HIGH = look into it, not proof of trouble and not advice. The limits for cash conversion, accruals,"
    )
    print("days, cover and debt are untested. unknown = could not be checked, which is not the same as clear.")


def analyse(symbols: list[str], refresh: bool) -> None:
    import json

    from .data import indianapi
    from .data.sources import ROOT
    from .report import company, website

    out = ROOT / "site"
    out.mkdir(parents=True, exist_ok=True)
    for c in each(symbols, refresh):
        try:
            prices = indianapi.prices(c.symbol, refresh)
        except indianapi.Unusable as e:
            print(e)
            prices = None
        data = company.document(c, *own_filing(c), prices)
        (out / f"{c.symbol}.json").write_text(json.dumps(data, indent=1, allow_nan=False), encoding="utf-8")
        print(f"{c.name}: {out / c.symbol}.html")
    n = website.build(out)
    print(f"\nWebsite with {n} companies: {out / 'index.html'}")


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
    for name, text in (
        ("ratios", "profit, debt, cash and price ratios"),
        ("flags", "red flags"),
        ("analyse", "a page"),
    ):
        ra = sub.add_parser(name, help=f"{text} for named companies")
        ra.add_argument("symbols", nargs="+", metavar="SYMBOL")
        ra.add_argument("--refresh", action="store_true", help="fetch again instead of using the saved copy")
    a = ap.parse_args(argv)

    if a.cmd in ("ratios", "flags", "analyse"):
        {"ratios": ratios, "flags": flags, "analyse": analyse}[a.cmd](a.symbols, a.refresh)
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
