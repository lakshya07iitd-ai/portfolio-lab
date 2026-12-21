"""Synthetic NSE-like market for offline tests and dry runs. Not real data."""

from __future__ import annotations

import numpy as np
import pandas as pd


def sessions(start="2018-01-01", end="2026-11-30") -> pd.DatetimeIndex:
    return pd.bdate_range(start, end)


def market(n=150, start="2018-01-01", end="2026-11-30", seed=0):
    rng = np.random.default_rng(seed)
    idx = sessions(start, end)
    T = len(idx)
    mkt = rng.normal(0.0004, 0.010, T)
    beta = rng.uniform(0.5, 1.5, n)
    idio = rng.uniform(0.008, 0.03, n)
    r = mkt[:, None] * beta + rng.normal(0, 1, (T, n)) * idio
    price = 100 * np.exp(np.cumsum(r, axis=0))
    cols = [f"S{i:03d}" for i in range(n)]
    close = pd.DataFrame(price, index=idx, columns=cols)
    prev = close.shift(1)
    # 2:1 split for S000 in mid-2021, 1:1 bonus for S001 in 2023
    for sym, day, ratio in [("S000", "2021-06-15", 2.0), ("S001", "2023-03-15", 2.0)]:
        d = close.index[close.index.get_indexer([pd.Timestamp(day)], method="bfill")[0]]
        close.loc[d:, sym] /= ratio
        prev.loc[d, sym] = close.shift(1).loc[d, sym] / ratio
        prev.loc[close.index > d, sym] = close.shift(1).loc[close.index > d, sym]
    # S002 delists in 2022
    close.loc["2022-05-01":, "S002"] = np.nan
    # random missing days
    mask = rng.random(close.shape) < 0.002
    close = close.mask(mask)
    prev = prev.where(close.notna())
    level = rng.normal(18, 1.5, n)  # persistent liquidity per stock, like real markets
    tv = pd.DataFrame(np.exp(level + rng.normal(0, 0.5, (T, n))), index=idx, columns=cols).where(close.notna())
    return close, prev, tv


def nav(start="2018-01-01", end="2026-11-30", mu=0.10, vol=0.15, seed=1, name="FUND"):
    rng = np.random.default_rng(seed)
    idx = sessions(start, end)
    r = rng.normal(mu / 252, vol / np.sqrt(252), len(idx))
    return pd.Series(10 * np.exp(np.cumsum(r)), index=idx, name=name)
