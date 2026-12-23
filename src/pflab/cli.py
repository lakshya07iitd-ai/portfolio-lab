"""Command-line entry point.

pflab fetch               download real data into $PFLAB_HOME (default ~/pflab-data)
pflab backtest --synthetic  offline dry run on invented data
pflab backtest --real       full backtest on cached real data
pflab import-filings FOLDER  read company results (XBRL files you downloaded) into the facts table
pflab facts SYMBOL          show what the filings say about one company
pflab ratios SYMBOL...      ratios for one or more companies (uses 1 indianapi.in credit per new company)
pflab flags SYMBOL...       red flags for one or more companies (same data)
pflab rivals SYMBOL         its 2-3 closest competitors, found automatically
pflab analyse SYMBOL...     one page per company, and the company.json behind it, in $PFLAB_HOME/site;
                            ALL = every company saved so far (with --refresh: two credits each);
                            also rebuilds the website there (index.html) from every saved company
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from functools import cache
from pathlib import Path

AT_ONCE = 4  # downloads at a time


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


@cache
def _facts(path: Path, saved: float):
    """The filings we hold, read once per run (`saved` is the file's time, so a new import is noticed)."""
    import pandas as pd

    from .data import xbrl

    return xbrl.asof(xbrl.load_facts(path), pd.Timestamp.now().normalize())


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
    held = xbrl.STORE / "facts.parquet"
    if not held.exists():
        return opinion, ["Yearly figures: not compared with a filing."]
    facts = _facts(xbrl.STORE, held.stat().st_mtime)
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

    def get(s: str):
        try:
            return indianapi.load(s, refresh)
        except indianapi.Unusable as e:
            return e

    done = 0
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for c in pool.map(get, symbols):
            if isinstance(c, indianapi.Unusable):
                print(f"\n{c}")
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

    from .analyser import rivals
    from .data import indianapi
    from .data.sources import ROOT
    from .report import company, website

    out = ROOT / "site"
    out.mkdir(parents=True, exist_ok=True)

    def with_prices(c):
        try:
            return c, indianapi.prices(c.symbol, refresh)
        except indianapi.Unusable as e:
            print(e)
            return c, None

    with ThreadPoolExecutor(AT_ONCE) as pool:
        ready = list(pool.map(with_prices, each(symbols, refresh)))
    for c, prices in ready:
        data = company.document(c, *own_filing(c), prices)
        (out / f"{c.symbol}.json").write_text(json.dumps(data, indent=1, allow_nan=False), encoding="utf-8")
        print(f"{c.name}: {out / c.symbol}.html")
    n = website.build(out)
    print(f"\nWebsite with {n} companies: {out / 'index.html'}")
    for what, missing in rivals.unwritten(sorted(p.stem for p in out.glob("*.json"))).items():
        if missing:
            print(f"Still to write by hand, {what}: {', '.join(missing)}")


def find_rivals(symbol: str, wider: bool) -> None:
    """The 2-3 closest competitors of one company among those saved; --wider also fetches the source's own peers."""
    import json

    from .analyser import finder
    from .data import indianapi
    from .data.sources import ROOT
    from .report import company

    def ready(c) -> dict:
        return company.document(c, None, [], indianapi.prices(c.symbol))

    try:
        me = ready(indianapi.load(symbol))
    except indianapi.Unusable as e:
        raise SystemExit(str(e)) from e
    saved = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "site").glob("*.json"))]
    docs = [me, *(d for d in saved if d.get("schema") == company.SCHEMA and d["symbol"] != me["symbol"])]
    known = {finder.plain(d["name"]) for d in docs}
    unsaved = [p for p in me["clues"]["peers"] if finder.plain(p) not in known]
    if wider:
        for name in unsaved[: finder.MOST]:
            try:
                docs.append(ready(indianapi.load_by_name(name)))
            except indianapi.Unusable as e:
                print(f"  left out: {e}")
        unsaved = unsaved[finder.MOST :]
    names = {d["symbol"]: d["name"] for d in docs}
    picks = finder.find(docs)[me["symbol"]]
    print(f"\n{me['name']}: closest competitors among {len(docs) - 1} companies")
    for p in picks:
        how = "likely" if p["sure"] else "possible"
        print(f"  {names[p['symbol']]} ({p['symbol']}), {how}, score {p['score']:.2f}")
        print(f"      {'; '.join(p['why'])}")
    if not picks:
        print("  none is close enough")
    if unsaved:
        print(f"Not saved, but named as peers by the source: {', '.join(unsaved)}.")
        if not wider:
            print(f"To fetch up to {finder.MOST} of them (2 credits each): pflab rivals {me['symbol']} --wider")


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
    ri = sub.add_parser("rivals", help="find the 2-3 closest competitors of a company")
    ri.add_argument("symbol", metavar="SYMBOL")
    ri.add_argument("--wider", action="store_true", help="also fetch up to 3 peers named by the source, 2 credits each")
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

    if a.cmd == "rivals":
        find_rivals(a.symbol, a.wider)
        return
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
