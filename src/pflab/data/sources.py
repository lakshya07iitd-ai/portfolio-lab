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
    df = df[(df["series"] == "EQ") & df["isin"].str.startswith("INE")].drop(columns=["series", "isin"])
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


def fetch_bhav(start: date, end: date, sleep: float = 0.4, log=print) -> None:
    """Download daily equity bhavcopies from NSE archives (cached, resumable).
    A date where every route returns 404 is recorded as a non-session (holiday)."""
    import zipfile

    out = RAW / "bhav"
    out.mkdir(parents=True, exist_ok=True)
    nodata = out / "_no_session.txt"
    skip = set(nodata.read_text().split()) if nodata.exists() else set()
    s = requests.Session()
    s.headers.update({"User-Agent": "Mozilla/5.0 (research script)"})
    days = pd.bdate_range(start, end)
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


def build_panel() -> dict[str, pd.DataFrame]:
    """Wide close / prev / tv frames from cached bhavcopies."""
    cache = ROOT / "panel_v2.pkl"
    files = sorted((RAW / "bhav").glob("*.csv.gz"))
    if cache.exists() and cache.stat().st_mtime > max(f.stat().st_mtime for f in files):
        return pd.read_pickle(cache)
    parts = []
    for f in files:
        df = parse_bhav(gzip.decompress(f.read_bytes()).decode())
        df["date"] = pd.Timestamp(f.name[:10])
        parts.append(df)
    long = pd.concat(parts, ignore_index=True).drop_duplicates(["date", "sym"], keep="last")
    panel = {c: long.pivot(index="date", columns="sym", values=c).sort_index() for c in ("close", "prev", "tv")}
    pd.to_pickle(panel, cache)
    return panel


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


def nifty100_members(sha: str = PIT_SHA) -> dict[pd.Timestamp, list[str]]:
    """Month-end Nifty 100 membership {month-end date: [tickers as traded then]}."""
    snap = pd.read_csv(fetch_pit(sha) / "broad/snapshots/NIFTY100.csv", parse_dates=["date"])
    need = {"date", "symbol", "is_extra"}
    if not need <= set(snap.columns):
        raise ValueError(f"PIT snapshot schema changed: missing {need - set(snap.columns)}")
    snap = snap[~snap["is_extra"].astype(str).str.lower().eq("true")]
    return {d: sorted(g["symbol"]) for d, g in snap.groupby("date")}
