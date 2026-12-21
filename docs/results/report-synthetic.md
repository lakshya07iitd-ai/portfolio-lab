# Mini backtest results (SYNTHETIC data)

> **Synthetic data. These numbers mean nothing about real markets.** This run only checks that the machinery works end to end.

Window: 2019-01-01 → 2026-11-30 (7.9 years). Start capital is invested on the first day; no further contributions.

Controls used:

- **nifty50**: SYN Nifty 50 (code -, first NAV -, unit splits adjusted: none)
- **lowvol30**: SYN LowVol30 (code -, first NAV -, unit splits adjusted: none)
- **quality30**: SYN Quality30 (code -, first NAV -, unit splits adjusted: none)
- **liquid**: SYN Liquid (code -, first NAV -, unit splits adjusted: none)

## Capital ₹100,000

| Book | CAGR (pre-liquidation) | Volatility | Max drawdown | Final after selling & all tax | After-tax CAGR | Costs paid | Tax paid | Turnover/yr |
|---|---|---|---|---|---|---|---|---|
| nifty50 | 15.03% | 16.23% | -19.70% | ₹292,688 | 14.54% | ₹8 | ₹10,114 | 0.30× |
| lowvol30 | 17.07% | 12.02% | -9.75% | ₹331,310 | 16.35% | ₹456 | ₹15,885 | 0.30× |
| quality30 | 13.79% | 13.85% | -19.57% | ₹270,508 | 13.40% | ₹385 | ₹6,800 | 0.29× |
| 70/30 | 12.34% | 11.70% | -12.58% | ₹244,981 | 11.99% | ₹8 | ₹6,054 | 0.31× |
| DIY-E | 8.23% | 16.11% | -37.64% | ₹185,766 | 8.14% | ₹1,435 | ₹196 | 0.38× |
| DIY-V | 7.73% | 15.48% | -36.29% | ₹179,150 | 7.65% | ₹1,413 | ₹23 | 0.37× |

## Capital ₹500,000

| Book | CAGR (pre-liquidation) | Volatility | Max drawdown | Final after selling & all tax | After-tax CAGR | Costs paid | Tax paid | Turnover/yr |
|---|---|---|---|---|---|---|---|---|
| nifty50 | 15.03% | 16.23% | -19.70% | ₹1,398,441 | 13.88% | ₹40 | ₹115,572 | 0.30× |
| lowvol30 | 17.07% | 12.02% | -9.75% | ₹1,591,549 | 15.76% | ₹2,279 | ₹144,427 | 0.30× |
| quality30 | 13.79% | 13.85% | -19.57% | ₹1,287,542 | 12.70% | ₹1,925 | ₹99,001 | 0.29× |
| 70/30 | 12.34% | 11.70% | -12.58% | ₹1,159,904 | 11.22% | ₹39 | ₹95,269 | 0.31× |
| DIY-E | 8.27% | 16.10% | -37.70% | ₹899,808 | 7.71% | ₹3,745 | ₹34,066 | 0.38× |
| DIY-V | 7.89% | 15.53% | -36.44% | ₹878,223 | 7.38% | ₹3,675 | ₹30,283 | 0.38× |

## Does DIY survive? (capital ₹500,000, DIY-E vs best fund = lowvol30)

| Check | Pass? | Detail |
|---|---|---|
| Final after-tax wealth > 101% of best fund | ❌ | DIY-E ₹899,808 vs lowvol30 ₹1,591,549 |
| Max drawdown no worse than best fund | ❌ | -37.70% vs -9.75% |
| Beats median placebo | ❌ | placebo percentile 32 |
| Above 90th placebo percentile | ❌ | placebo percentile 32 |
| Still beats best fund with +1 session delay | ❌ | ₹894,243 |
| Still beats best fund with 2x costs | ❌ | ₹897,726 |

Block-bootstrap 90% interval for the annual return gap DIY-E minus lowvol30 (pre-liquidation, daily, 63-day blocks): **-7.55%** [-19.45%, 4.09%]. If the interval spans zero, the data cannot tell them apart.

## Data check: rebuilt Low Vol 30 vs official index

Skipped (no official index in synthetic mode).
