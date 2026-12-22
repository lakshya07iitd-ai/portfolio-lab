"""Universe, low-volatility selection, weights, placebos, schedules.

Every function takes a decision session D and only looks at rows <= D.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from ..sim.engine import Prices

WINDOW = 252


def quarter_end_decisions(sessions: pd.DatetimeIndex, start: pd.Timestamp, end: pd.Timestamp):
    """Decision = last session of Mar/Jun/Sep/Dec; trade = next session.
    Includes the quarter end just before `start` so the book is invested on day 1."""
    s = pd.Series(sessions, index=sessions)
    last = s.groupby([sessions.year, sessions.month]).max()
    dec = [d for d in last if d.month in (3, 6, 9, 12)]
    out = []
    for d in dec:
        i = sessions.get_loc(d)
        if i + 1 < len(sessions):
            t = sessions[i + 1]
            if t >= start and t <= end:
                out.append((d, t))
    return out


def members_asof(members: dict, D: pd.Timestamp) -> list[str] | None:
    """Index membership in force at decision session D.

    Snapshots are month-end; D is the last session of its month, so use the snapshot for
    D's own month (index changes are announced weeks ahead and take effect at a session
    start, so nothing after D's close is used). A mid-month D cannot see that month's snapshot
    and, like a month without one, falls back to the latest snapshot <= D. None if D is outside coverage."""
    same = [d for d in members if d.year == D.year and d.month == D.month]
    if same and (same[0] <= D or np.busday_count(D.date(), same[0].date()) <= 2):
        return members[same[0]]
    past = [d for d in members if d <= D]
    return members[max(past)] if past else None


def universe(px: Prices, D: pd.Timestamp, n: int = 100, min_cover: float = 0.95) -> pd.Index:
    """U1 if px.members is set (point-in-time Nifty 100), else U2: top-n by median traded
    value over the last 252 sessions to D (inclusive). Both drop names with thin history."""
    cache = px.__dict__.setdefault("_ucache", {})
    key = (D, n, min_cover)
    if key in cache:
        return cache[key]
    cache[key] = out = _universe(px, D, n, min_cover)
    return out


def liquid_names(tv: pd.DataFrame, ok: pd.Series, win: slice, n: int) -> pd.Index:
    """Top-n eligible names by median traded value (ties broken by name, not column order)."""
    med = tv.iloc[win].loc[:, ok].median().sort_index()
    return med.sort_values(ascending=False, kind="stable").index[:n]


def eligible(close: pd.DataFrame, D: pd.Timestamp, min_cover: float = 0.95) -> tuple[pd.Series, slice] | None:
    """Names with enough history in the window ending at D, and that window. None if D is too early."""
    i = close.index.get_loc(D)
    if i + 1 < WINDOW:
        return None
    win = slice(i + 1 - WINDOW, i + 1)
    c = close.iloc[win]
    return (c.notna().mean() >= min_cover) & c.iloc[-1].notna(), win


def _universe(px: Prices, D: pd.Timestamp, n: int, min_cover: float) -> pd.Index:
    found = eligible(px.close, D, min_cover)
    if found is None:
        return pd.Index([])
    ok, win = found
    members = getattr(px, "members", None)
    if members is not None:
        m = members_asof(members, D)
        if m is not None:
            return pd.Index([s for s in m if s in ok.index and ok[s]])
    return liquid_names(px.tv, ok, win, n)


def vols(px: Prices, D: pd.Timestamp, names) -> pd.Series:
    i = px.close.index.get_loc(D)
    r = px.ret.iloc[i + 1 - WINDOW : i + 1][list(names)]
    return np.log1p(r).std(ddof=1)


def lowvol_select(px: Prices, D: pd.Timestamp, held: set[str], n_hold: int = 30, keep_rank: int = 60):
    u = universe(px, D)
    v = vols(px, D, u).dropna().sort_values()
    ranks = pd.Series(np.arange(1, len(v) + 1), index=v.index)
    keep = [s for s in held if s in ranks.index and ranks[s] <= keep_rank]
    keep = sorted(keep, key=lambda s: ranks[s])[:n_hold]
    fill = [s for s in v.index if s not in keep][: n_hold - len(keep)]
    sel = keep + fill
    return sel, v[sel]


def equal_weights(names) -> pd.Series:
    names = list(names)
    return pd.Series(1.0 / len(names), index=names)


def inverse_vol_weights(v: pd.Series, cap: float = 0.06) -> pd.Series:
    w = (1 / v) / (1 / v).sum()
    for _ in range(100):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = ~over & (w < cap)
        w[free] += excess * w[free] / w[free].sum()
    return w


def make_lowvol_target(px: Prices, decisions, variant: str = "E"):
    def fn(k: int, held: set[str]) -> pd.Series:
        D = decisions[k]
        sel, v = lowvol_select(px, D, held)
        return equal_weights(sel) if variant == "E" else inverse_vol_weights(v)

    return fn


def make_placebo_target(px: Prices, decisions, seed: int, n_hold: int = 30):
    """Random n_hold names from the same as-of universe; keep held names that are
    still in the universe (same retention spirit) to match turnover roughly."""
    rng = np.random.default_rng(seed)

    def fn(k: int, held: set[str]) -> pd.Series:
        u = list(universe(px, decisions[k]))
        keep = [s for s in sorted(held) if s in u]
        keep = list(rng.permutation(keep))[:n_hold] if keep else []
        pool = [s for s in u if s not in keep]
        fill = list(rng.choice(pool, size=n_hold - len(keep), replace=False)) if pool else []
        return equal_weights(keep + fill)

    return fn
