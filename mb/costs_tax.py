"""Indian equity delivery costs and capital-gains tax (simplified, dated).

Rates come from earlier verified rounds of the planning docs; re-check against
official text before relying on them for real money. Simplifications are listed
in README.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import pandas as pd

RATE_CHANGE = pd.Timestamp("2024-07-23")  # Finance (No.2) Act 2024
CESS = 0.04


# ---------------------------------------------------------------- costs
@dataclass(frozen=True)
class EquityCosts:
    stt: float = 0.001            # 0.1% each side, delivery
    stamp_buy: float = 0.00015    # 0.015% buyer
    exchange: float = 0.0000297   # NSE transaction charge (assumption, varies by period)
    sebi: float = 0.000001        # Rs 10 per crore
    gst: float = 0.18             # on brokerage + exchange + SEBI fees
    brokerage: float = 0.0        # discount broker delivery
    dp_per_scrip_sell_day: float = 15.34
    slippage: float = 0.0005      # 0.05% each side (assumption)

    def buy(self, value: float) -> float:
        if value <= 0:
            return 0.0
        fees = (self.exchange + self.sebi + self.brokerage) * value
        return value * (self.stt + self.stamp_buy + self.slippage) + fees * (1 + self.gst)

    def sell(self, value: float) -> float:
        if value <= 0:
            return 0.0
        fees = (self.exchange + self.sebi + self.brokerage) * value
        return value * (self.stt + self.slippage) + fees * (1 + self.gst) + self.dp_per_scrip_sell_day


@dataclass(frozen=True)
class FundCosts:
    stamp_buy: float = 0.00005    # 0.005% on fund purchases
    stt_sell: float = 0.00001     # 0.001% equity-fund redemption
    spread: float = 0.0           # set > 0 for ETFs bought on exchange

    def buy(self, value: float) -> float:
        return value * (self.stamp_buy + self.spread)

    def sell(self, value: float) -> float:
        return value * (self.stt_sell + self.spread)


# ---------------------------------------------------------------- tax
def equity_rates(sale_date: pd.Timestamp) -> tuple[float, float]:
    """(STCG rate, LTCG rate) for listed equity / equity funds by sale date."""
    return (0.20, 0.125) if sale_date >= RATE_CHANGE else (0.15, 0.10)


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
        its = [(d, g, c) for d, g, c in self.items if fy_of(d) == fy]
        st_items = [(d, g) for d, g, c in its if c == "st"]
        lt_items = [(d, g) for d, g, c in its if c == "lt"]
        slab = sum(g for d, g, c in its if c == "slab")

        def wavg_rate(items, idx):
            pos = [(d, g) for d, g in items if g > 0]
            tot = sum(g for _, g in pos)
            if tot <= 0:
                return equity_rates(pd.Timestamp(f"{fy + 1}-03-31"))[idx]
            return sum(equity_rates(d)[idx] * g for d, g in pos) / tot

        r_st, r_lt = wavg_rate(st_items, 0), wavg_rate(lt_items, 1)
        st = sum(g for _, g in st_items)
        lt = sum(g for _, g in lt_items)

        # current-year set-off
        if st < 0:
            use = min(-st, max(lt, 0.0))
            lt -= use
            st += use
        # carried-forward losses
        if self.cf_st > 0:
            use = min(self.cf_st, max(st, 0.0)); st -= use; self.cf_st -= use
            use = min(self.cf_st, max(lt, 0.0)); lt -= use; self.cf_st -= use
        if self.cf_lt > 0:
            use = min(self.cf_lt, max(lt, 0.0)); lt -= use; self.cf_lt -= use
        # leftover losses carry forward
        if st < 0:
            self.cf_st += -st; st = 0.0
        if lt < 0:
            self.cf_lt += -lt; lt = 0.0

        taxable_lt = max(0.0, lt - ltcg_exemption(fy))
        tax = (st * r_st + taxable_lt * r_lt) * (1 + CESS)
        tax += max(0.0, slab) * self.slab_rate * (1 + CESS)
        self.paid[fy] = tax
        return tax
