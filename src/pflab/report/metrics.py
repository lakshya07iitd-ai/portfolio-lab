from __future__ import annotations

import numpy as np
import pandas as pd


def years(w: pd.Series) -> float:
    return (w.index[-1] - w.index[0]).days / 365.25


def cagr(w: pd.Series) -> float:
    return (w.iloc[-1] / w.iloc[0]) ** (1 / years(w)) - 1


def ann_vol(w: pd.Series) -> float:
    return float(np.log(w).diff().dropna().std() * np.sqrt(252))


def max_dd(w: pd.Series) -> float:
    return float((w / w.cummax() - 1).min())


def post_tax_cagr(final: float, capital: float, yrs: float) -> float:
    return (final / capital) ** (1 / yrs) - 1


def tracking(w: pd.Series, bench: pd.Series, max_missing: float = 0.01) -> dict:
    """Daily tracking of w vs bench. Sessions absent from the benchmark are reported in `missing`;
    more than `max_missing` of them (or a benchmark that stops early) is an error."""
    j = w.index.intersection(bench.index)
    missing = w.index.difference(bench.index)
    if len(missing) > max_missing * len(w):
        raise ValueError(f"benchmark lacks {len(missing)} of {len(w)} sessions, first {missing[0].date()}")
    a, b = np.log(w[j]).diff().dropna(), np.log(bench[j]).diff().dropna()
    d = (a - b).dropna()
    return {
        "te": float(d.std() * np.sqrt(252)),
        "td": cagr(w[j]) - cagr(bench[j]),
        "corr": float(a.corr(b)),
        "missing": list(missing),
        "worst_days": d.abs().sort_values(ascending=False).head(10),
    }


def block_bootstrap_diff(w1: pd.Series, w2: pd.Series, block: int = 63, reps: int = 2000, seed: int = 0):
    """Stationary block bootstrap of the annualised mean log-return difference w1 - w2.
    Returns (point, lo5, hi95)."""
    j = w1.index.intersection(w2.index)
    d = (np.log(w1[j]).diff() - np.log(w2[j]).diff()).dropna().to_numpy()
    n = len(d)
    rng = np.random.default_rng(seed)
    p = 1 / block
    out = np.empty(reps)
    t = np.arange(n)
    for r in range(reps):
        new = rng.random(n) < p
        new[0] = True
        bid = np.cumsum(new) - 1
        pos0 = t[new]
        starts = rng.integers(n, size=len(pos0))
        idx = (starts[bid] + (t - pos0[bid])) % n
        out[r] = d[idx].mean() * 252
    return d.mean() * 252, float(np.quantile(out, 0.05)), float(np.quantile(out, 0.95))
