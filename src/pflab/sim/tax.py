"""Indian capital-gains tax for listed equity and funds (simplified, dated).

Rates were verified in earlier planning rounds; re-check against official text
before relying on them for real money.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

RATE_CHANGE = pd.Timestamp("2024-07-23")  # Finance (No.2) Act 2024
DIVIDEND_TAXED_FROM = pd.Timestamp("2020-04-01")  # Finance Act 2020 abolished DDT
CESS = 0.04


def equity_rates(sale_date: pd.Timestamp) -> tuple[float, float]:
    """(STCG rate, LTCG rate) for listed equity / equity funds by sale date."""
    return (0.20, 0.125) if sale_date >= RATE_CHANGE else (0.15, 0.10)


def dividend_tax(dates: pd.DatetimeIndex, slab_rate: float) -> pd.Series:
    """Investor's tax on share dividends by date. Before 1 Apr 2020 the company paid dividend
    distribution tax and the holder paid nothing; since then it is slab income plus cess."""
    return pd.Series(slab_rate * (1 + CESS), index=dates).where(dates >= DIVIDEND_TAXED_FROM, 0.0)


def ltcg_exemption(fy: int) -> float:
    """Annual LTCG exemption for financial year starting April of `fy`."""
    return 125_000.0 if fy >= 2024 else 100_000.0


def fy_of(d: pd.Timestamp) -> int:
    return d.year if d.month >= 4 else d.year - 1


def is_long_term(buy: pd.Timestamp, sell: pd.Timestamp) -> bool:
    """Listed equity: held for more than 12 months."""
    return sell > buy + pd.DateOffset(years=1)


@dataclass
class TaxBook:
    """Collects realised gains; computes tax per financial year with set-off and carry-forward.

    Equity: STCG/LTCG at dated rates, LTCG exemption per FY, cess 4%.
    'slab' gains (liquid/debt fund) are taxed at `slab_rate`.
    Losses: ST loss offsets ST then LT gains; LT loss offsets only LT gains;
    leftovers carry forward (no 8-year expiry modelled).
    """

    slab_rate: float = 0.30
    items: list[tuple[pd.Timestamp, float, str]] = field(default_factory=list)
    cf_st: float = 0.0
    cf_lt: float = 0.0
    paid: dict[int, float] = field(default_factory=dict)

    def realise(self, buy: pd.Timestamp, sell: pd.Timestamp, gain: float, kind: str = "equity") -> None:
        if kind == "slab":
            cat = "slab"
        else:
            cat = "lt" if is_long_term(buy, sell) else "st"
        self.items.append((sell, gain, cat))

    def tax_for_fy(self, fy: int) -> float:
        """Losses and the exemption are used against the highest-rate gains first (the law lets
        the taxpayer choose the order when a year contains two rates, as FY2024-25 does)."""
        gains: dict[str, dict[float, float]] = {"st": {}, "lt": {}}  # category -> rate -> gains
        loss = {"st": 0.0, "lt": 0.0}
        slab = 0.0
        for d, g, c in self.items:
            if fy_of(d) != fy:
                continue
            if c == "slab":
                slab += g
            elif g < 0:
                loss[c] -= g
            else:
                r = equity_rates(d)[0 if c == "st" else 1]
                gains[c][r] = gains[c].get(r, 0.0) + g

        def use(amount: float, cat: str) -> float:
            """Set `amount` against gains of `cat`; returns what is left over."""
            for r in sorted(gains[cat], reverse=True):
                x = min(amount, gains[cat][r])
                gains[cat][r] -= x
                amount -= x
            return amount

        # current-year losses first, then carried-forward ones; ST offsets both, LT only LT
        st_left = use(loss["st"], "st")
        lt_left = use(loss["lt"], "lt")
        st_left = use(st_left, "lt")
        self.cf_st = use(use(self.cf_st, "st"), "lt") + st_left
        self.cf_lt = use(self.cf_lt, "lt") + lt_left

        use(ltcg_exemption(fy), "lt")
        tax = sum(r * g for cat in gains.values() for r, g in cat.items()) * (1 + CESS)
        tax += max(0.0, slab) * self.slab_rate * (1 + CESS)
        self.paid[fy] = tax
        return tax
