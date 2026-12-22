"""Real-data fetchers (cached, resumable) and panel builder.

Sources (personal research use; terms recorded in README.md):
  api.mfapi.in        mutual-fund / ETF NAV history (mirror of AMFI data)
  NSE (via jugaad-data) daily equity bhavcopy, old format and UDiFF (from Jul 2024)
  niftyindices (via jugaad-data) Total Return Index history
Raw downloads are never edited; re-runs skip files already present.
"""

from __future__ import annotations

import gzip
import io
import json
import os
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from ..sim.engine import SPLIT_RATIOS, Action, Prices

ROOT = Path(os.environ.get("PFLAB_HOME", Path.home() / "pflab-data")).expanduser()
RAW = ROOT / "raw"
UA = {"User-Agent": "mini-backtest research script"}
SPLITS: dict = {}  # scheme code -> [(date, factor)] unit splits found


# ------------------------------------------------------------------ mutual funds
def mf_search(q: str) -> list[dict]:
    r = requests.get("https://api.mfapi.in/mf/search", params={"q": q}, headers=UA, timeout=30)
    r.raise_for_status()
    return r.json()


def mf_nav(code: int | str) -> pd.Series:
    f = RAW / "mfapi" / f"{code}.json"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(f"https://api.mfapi.in/mf/{code}", headers=UA, timeout=60)
        r.raise_for_status()
        f.write_text(r.text)
    j = json.loads(f.read_text())
    df = pd.DataFrame(j["data"])
    s = pd.Series(
        pd.to_numeric(df["nav"], errors="coerce").values, index=pd.to_datetime(df["date"], format="%d-%m-%Y")
    ).sort_index()
    s = s[s > 0].dropna()
    s = s[~s.index.duplicated(keep="last")]
    # unit splits (e.g. ETF 1:10): a one-day NAV ratio far from 1 -> back-adjust earlier NAVs
    r = s / s.shift(1)
    SPLITS.setdefault(code, [])
    for d, x in r[(r < 0.5) | (r > 2.0)].items():
        k = round(1 / x) if x < 1 else 1 / round(x)
        s.loc[s.index < d] /= k
        SPLITS[code].append((d.date(), k))
    s.name = j["meta"].get("scheme_name", str(code))
    return s


# ------------------------------------------------------------------ index TRI
def index_tri(name: str, start: date, end: date) -> pd.Series:
    f = RAW / "tri" / f"{name.replace(' ', '_')}_{start}_{end}.json"
    if not f.exists():
        from jugaad_data.nse import index_tri_raw

        f.parent.mkdir(parents=True, exist_ok=True)
        rows = index_tri_raw(name, name, start, end)
        f.write_text(json.dumps(rows))
    rows = json.loads(f.read_text())
    df = pd.DataFrame(rows)
    dcol = next(c for c in df.columns if "date" in c.lower())
    vcol = next(c for c in df.columns if "total" in c.lower() or "tri" in c.lower())
    s = (
        pd.Series(
            pd.to_numeric(df[vcol], errors="coerce").values,
            index=pd.to_datetime(df[dcol], format="mixed", dayfirst=True),
        )
        .sort_index()
        .dropna()
    )
    s.name = name
    return s[~s.index.duplicated(keep="last")]


# ------------------------------------------------------------------ bhavcopy
OLD = {"SYMBOL": "sym", "SERIES": "series", "CLOSE": "close", "PREVCLOSE": "prev", "TOTTRDVAL": "tv", "ISIN": "isin"}
UDIFF = {
    "TckrSymb": "sym",
    "SctySrs": "series",
    "ClsPric": "close",
    "PrvsClsgPric": "prev",
    "TtlTrfVal": "tv",
    "ISIN": "isin",
}


def parse_bhav(text: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip() for c in df.columns]
    m = UDIFF if "TckrSymb" in df.columns else OLD
    missing = set(m) - set(df.columns)
    if missing:
        raise ValueError(f"bhavcopy schema changed, missing {sorted(missing)}")
    df = df[list(m)].rename(columns=m)
    df["series"] = df["series"].astype(str).str.strip()
    df["isin"] = df["isin"].astype(str).str.strip()
    # EQ series also contains ETFs (INF... ISINs); keep company shares only (INE...)
    df = df[(df["series"] == "EQ") & df["isin"].str.startswith("INE")].drop(columns="series")
    df["sym"] = df["sym"].astype(str).str.strip()
    for c in ("close", "prev", "tv"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df[(df.close > 0) & (df.prev > 0)]


ARCHIVE = "https://nsearchives.nseindia.com"
UDIFF_START = date(2024, 7, 8)


def _bhav_urls(d: date) -> list[str]:
    mon = f"{d:%b}".upper()
    old = f"{ARCHIVE}/content/historical/EQUITIES/{d:%Y}/{mon}/cm{d:%d}{mon}{d:%Y}bhav.csv.zip"
    udiff = f"{ARCHIVE}/content/cm/BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip"
    return [udiff, old] if d >= UDIFF_START else [old, udiff]


def fetch_bhav(start: date, end: date, sleep: float = 0.4, log=print, extra=()) -> None:
    """Download daily equity bhavcopies from NSE archives (cached, resumable).
    A date where every route returns 404 is recorded as a non-session (holiday).
    `extra`: weekend sessions (Budget days, Diwali trading), e.g. from an official index history."""
    import zipfile

    out = RAW / "bhav"
    out.mkdir(parents=True, exist_ok=True)
    nodata = out / "_no_session.txt"
    skip = set(nodata.read_text().split()) if nodata.exists() else set()
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (research script)"})
    days = pd.bdate_range(start, end)
    days = days.union([d for d in pd.DatetimeIndex(extra) if days[0] <= d <= days[-1]])
    for i, ts in enumerate(days):
        d = ts.date()
        f = out / f"{d}.csv.gz"
        if f.exists() or str(d) in skip:
            continue
        got, statuses = None, []
        for url in _bhav_urls(d):
            for attempt in range(3):
                try:
                    r = s.get(url, timeout=30)
                except requests.RequestException as e:
                    statuses.append(type(e).__name__)
                    time.sleep(3 * (attempt + 1))
                    continue
                statuses.append(r.status_code)
                if r.status_code == 200 and r.content[:2] == b"PK":
                    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                        got = z.read(z.namelist()[0]).decode()
                break
            if got:
                break
            time.sleep(sleep)
        if got:
            parse_bhav(got)  # validate before saving; schema change raises
            f.write_bytes(gzip.compress(got.encode()))
        elif all(x == 404 for x in statuses):
            with nodata.open("a") as fh:
                fh.write(f"{d}\n")
        else:
            log(f"{d} not fetched, statuses {statuses}; will retry next run")
        time.sleep(sleep)
        if i % 100 == 0:
            log(f"{d} ({i + 1}/{len(days)})")


RENAME_GAP = pd.Timedelta(days=30)  # same symbol, new ISIN: same company only if trading was continuous


def link_entities(long: pd.DataFrame) -> pd.DataFrame:
    """One row per (sym, isin) spell with the `entity` it belongs to.

    Same ISIN under a new symbol is a rename. A new ISIN under the same symbol is the same company
    (face-value split) only when one spell follows the other within RENAME_GAP; otherwise the
    symbol was reused. The entity is named after its latest symbol."""
    sp = long.groupby(["sym", "isin"])["date"].agg(first="min", last="max").reset_index()
    sp = sp.sort_values(["first", "sym", "isin"], ignore_index=True)
    parent = list(range(len(sp)))

    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i

    for _, g in sp.groupby("isin"):
        for i in g.index[1:]:
            parent[root(i)] = root(g.index[0])
    for _, g in sp.groupby("sym"):
        for i, j in zip(g.index[:-1], g.index[1:], strict=True):
            if sp["first"][j] - sp["last"][i] <= RENAME_GAP:
                parent[root(j)] = root(i)
    sp["root"] = [root(i) for i in range(len(sp))]
    label, used = {}, set()
    newest = sp.sort_values("last", ascending=False, kind="stable").drop_duplicates("root")
    for r, sym, last in zip(newest["root"], newest["sym"], newest["last"], strict=True):
        label[r] = sym if sym not in used else f"{sym}~{last:%Y%m%d}"  # reused symbol: older company
        used.add(sym)
    sp["entity"] = sp["root"].map(label)
    return sp.drop(columns="root")


def entity_at(spells: pd.DataFrame, sym: str, d: pd.Timestamp) -> str:
    """Entity that traded as `sym` at date d (nearest spell); `sym` itself if never seen."""
    m = spells[spells["sym"] == sym]
    if m.empty:
        return sym
    gap = (m["first"] - d).clip(lower=pd.Timedelta(0)) + (d - m["last"]).clip(lower=pd.Timedelta(0))
    return m.loc[gap.idxmin(), "entity"]


def build_panel() -> dict[str, pd.DataFrame]:
    """Wide close / prev / tv / isin frames by entity, plus `spells` (symbol and ISIN history)."""
    cache = ROOT / "panel_v3.pkl"
    files = sorted((RAW / "bhav").glob("*.csv.gz"))
    if cache.exists() and cache.stat().st_mtime > max(f.stat().st_mtime for f in files):
        return pd.read_pickle(cache)
    parts = []
    for f in files:
        df = parse_bhav(gzip.decompress(f.read_bytes()).decode())
        df["date"] = pd.Timestamp(f.name[:10])
        parts.append(df)
    long = pd.concat(parts, ignore_index=True).drop_duplicates(["date", "sym"], keep="last")
    spells = link_entities(long)
    long = long.merge(spells[["sym", "isin", "entity"]], on=["sym", "isin"])
    long = long.sort_values("tv").drop_duplicates(["date", "entity"], keep="last")
    cols = ("close", "prev", "tv", "isin")
    panel = {c: long.pivot(index="date", columns="entity", values=c).sort_index() for c in cols}
    panel["spells"] = spells
    pd.to_pickle(panel, cache)
    return panel


ISIN_LAG = 5
ACTIONS_FILE = Path(__file__).with_name("actions.csv")


def _isin_changed(old, following: pd.Series) -> bool:
    return isinstance(old, str) and bool((following.dropna() != old).any())


def load_actions(px_unconfirmed: Prices, isin: pd.DataFrame) -> list[Action]:
    """Corporate actions with evidence beyond the price move: reviewed rows of actions.csv, plus
    split-sized moves where the ISIN changes within ISIN_LAG sessions (a face-value split gets a new
    ISIN, usually on the record date, one or two sessions after the price falls on the ex-date)."""
    df = pd.read_csv(ACTIONS_FILE, parse_dates=["date"], comment="#").fillna({"to": "", "ratio": 1.0})
    if bad := set(df["kind"]) - {"split", "bonus", "entitlement", "merger", "genuine"}:
        raise ValueError(f"actions.csv: unknown kind {sorted(bad)}")
    if df["evidence"].isna().any():
        raise ValueError("actions.csv: every row needs evidence")
    acts = [Action(r.date, r.sym, r.kind, float(r.ratio), r.to) for r in df.itertuples()]
    seen = {(a.date, a.sym) for a in acts}
    before = isin.ffill().shift(1)
    for d, s, r in px_unconfirmed.unresolved:
        k = min(
            SPLIT_RATIOS[1:], key=lambda k: abs(r / k - 1)
        )  # Yes Bank's 2020 fall also came with a new ISIN: the size must fit
        if (
            (d, s) not in seen
            and abs(r / k - 1) < 0.07
            and _isin_changed(before.at[d, s], isin[s].loc[d:].iloc[: ISIN_LAG + 1])
        ):
            acts.append(Action(d, s, "split", k))
    return acts


def index_price(name: str, start: date, end: date) -> pd.Series:
    """Official price index (dividends NOT included) - used to measure the dividend gap."""
    f = RAW / "index_price" / f"{name.replace(' ', '_')}_{start}_{end}.json"
    if not f.exists():
        from jugaad_data.nse import index_raw

        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(index_raw(name, start, end)))
    df = pd.DataFrame(json.loads(f.read_text()))
    s = (
        pd.Series(
            pd.to_numeric(df["CLOSE"], errors="coerce").values,
            index=pd.to_datetime(df["HistoricalDate"], format="%d %b %Y"),
        )
        .sort_index()
        .dropna()
    )
    s.name = name + " (price)"
    return s[~s.index.duplicated(keep="last")]


# --- Point-in-time Nifty 100 membership (U1) ----------------------------------------
# Source: github.com/marketcalls/india-index-pit-universe (MIT licence), an independent
# reconstruction from NSE Indices press releases, validated against archived official lists.
# Pinned to one commit so results are reproducible; the files are cached under RAW/pit/.
PIT_REPO = "marketcalls/india-index-pit-universe"
PIT_SHA = "10bd1e25f93327b8b2d5f199ffcdc23bfe4c9b97"  # build of 30 Nov 2026
PIT_FILES = ("LICENSE", "broad/snapshots/NIFTY100.csv", "broad/changes/NIFTY100.csv")


def fetch_pit(sha: str = PIT_SHA) -> Path:
    d = RAW / "pit" / sha[:12]
    for f in PIT_FILES:
        p = d / f
        if not p.exists():
            r = requests.get(f"https://raw.githubusercontent.com/{PIT_REPO}/{sha}/{f}", timeout=30)
            r.raise_for_status()
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(r.content)
    return d


def nifty100_members(spells: pd.DataFrame | None = None, sha: str = PIT_SHA) -> dict[pd.Timestamp, list[str]]:
    """Month-end Nifty 100 membership {month-end date: [names]}: tickers as traded then, or
    price-panel entities when `spells` (from build_panel) is given."""
    snap = pd.read_csv(fetch_pit(sha) / "broad/snapshots/NIFTY100.csv", parse_dates=["date"])
    need = {"date", "symbol", "is_extra"}
    if not need <= set(snap.columns):
        raise ValueError(f"PIT snapshot schema changed: missing {need - set(snap.columns)}")
    snap = snap[~snap["is_extra"].astype(str).str.lower().eq("true")]
    if spells is None:
        return {d: sorted(g["symbol"]) for d, g in snap.groupby("date")}
    snap = snap[snap["date"] >= spells["first"].min()]
    return {d: sorted({entity_at(spells, s, d) for s in g["symbol"]}) for d, g in snap.groupby("date")}
