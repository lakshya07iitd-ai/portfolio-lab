"""Indian equity delivery costs (dated defaults; re-check before relying on them)."""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class EquityCosts:
    stt: float = 0.001  # 0.1% each side, delivery
    stamp_buy: float = 0.00015  # 0.015% buyer
    exchange: float = 0.0000297  # NSE transaction charge (assumption, varies by period)
    sebi: float = 0.000001  # Rs 10 per crore
    gst: float = 0.18  # on brokerage + exchange + SEBI fees
    brokerage: float = 0.0  # discount broker delivery
    dp_per_scrip_sell_day: float = 15.34
    slippage: float = 0.0005  # 0.05% each side (assumption)

    def buy(self, value: float) -> float:
        if value <= 0:
            return 0.0
        fees = (self.exchange + self.sebi + self.brokerage) * value
        return value * (self.stt + self.stamp_buy + self.slippage) + fees * (1 + self.gst)

    def sell(self, value: float, dp: bool = True) -> float:
        """dp=False for a second sale of the same security on the same day."""
        if value <= 0:
            return 0.0
        fees = (self.exchange + self.sebi + self.brokerage) * value
        return value * (self.stt + self.slippage) + fees * (1 + self.gst) + dp * self.dp_per_scrip_sell_day

    def stt_on_buy(self, value: float) -> float:
        return value * self.stt

    def stt_on_sell(self, value: float) -> float:
        return value * self.stt

    def times(self, k: float) -> EquityCosts:
        """Every charge and slippage scaled by k (GST scales with its base)."""
        names = ("stt", "stamp_buy", "exchange", "sebi", "brokerage", "dp_per_scrip_sell_day", "slippage")
        return replace(self, **{n: k * getattr(self, n) for n in names})


@dataclass(frozen=True)
class FundCosts:
    stamp_buy: float = 0.00005  # 0.005% on fund purchases
    stt_sell: float = 0.00001  # 0.001% equity-fund redemption
    spread: float = 0.0  # set > 0 for ETFs bought on exchange

    def buy(self, value: float) -> float:
        return value * (self.stamp_buy + self.spread)

    def sell(self, value: float, dp: bool = True) -> float:
        return value * (self.stt_sell + self.spread)

    def stt_on_buy(self, value: float) -> float:
        return 0.0

    def stt_on_sell(self, value: float) -> float:
        return value * self.stt_sell
