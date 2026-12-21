"""Capital-gains tax: hand-computed cases."""

import pandas as pd
import pytest

from pflab.sim.tax import TaxBook

T = pd.Timestamp


# ------------------------------------------------------------------ tax goldens
def test_ltcg_after_rate_change_with_exemption():
    tb = TaxBook()
    tb.realise(T("2023-01-02"), T("2025-01-10"), 200_000)
    # FY2024: (200000 - 125000) * 12.5% * 1.04
    assert tb.tax_for_fy(2024) == pytest.approx(75_000 * 0.125 * 1.04)


def test_stcg_before_rate_change():
    tb = TaxBook()
    tb.realise(T("2023-01-02"), T("2023-06-01"), 50_000)
    assert tb.tax_for_fy(2023) == pytest.approx(50_000 * 0.15 * 1.04)


def test_st_loss_offsets_lt_gain():
    tb = TaxBook()
    tb.realise(T("2021-01-01"), T("2022-06-01"), 300_000)  # LT
    tb.realise(T("2022-03-01"), T("2022-07-01"), -150_000)  # ST loss
    # LT net 150000, exemption 100000 -> 50000 * 10% * 1.04
    assert tb.tax_for_fy(2022) == pytest.approx(50_000 * 0.10 * 1.04)


def test_loss_carry_forward():
    tb = TaxBook()
    tb.realise(T("2021-01-01"), T("2021-06-01"), -80_000)  # ST loss FY2021
    assert tb.tax_for_fy(2021) == 0
    tb.realise(T("2022-01-01"), T("2022-06-01"), 100_000)  # ST gain FY2022
    assert tb.tax_for_fy(2022) == pytest.approx(20_000 * 0.15 * 1.04)


def test_rate_split_inside_fy2024():
    tb = TaxBook()
    tb.realise(T("2024-05-01"), T("2024-06-01"), 10_000)  # ST at 15%
    tb.realise(T("2024-06-01"), T("2024-08-01"), 10_000)  # ST at 20%
    assert tb.tax_for_fy(2024) == pytest.approx((1_500 + 2_000) * 1.04)


def test_holding_exactly_one_year_is_short_term():
    tb = TaxBook()
    tb.realise(T("2022-06-01"), T("2023-06-01"), 10_000)
    assert tb.items[-1][2] == "st"
