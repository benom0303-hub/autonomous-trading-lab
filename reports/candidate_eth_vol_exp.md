# Candidate: ETH 15m vol_exp (as=5, al=30, thr=1.2)

## Status: VALIDATION_PENDING (not VALIDATED)

## Train vs OOS
| Period | Trades | PF | WR | Net PnL | DD | CI_low | p_le_1 |
|---|---|---|---|---|---|---|---|
| TRAIN (2025-01..2026-06) | 93 | 1.427 | 44.1% | +2749 | -9.61% | 0.947 | 0.044 |
| OOS (2026-06..2026-12) | 44 | 1.266 | 40.9% | +777 | -7.99% | 0.669 | 0.222 |
| FULL | 136 | 1.388 | 43.4% | +3900 | -9.61% | 1.004 | 0.025 |

## Multiple testing
- Tests conducted: 102
- Bonferroni-adjusted p: 2.55 (not significant)
- Reason: 102 combinations checked, one p=0.025 expected by chance

## Verdict
- Not statistically significant after multiple testing correction
- OOS sample too small (44 trades) to confirm edge
- Next: 5m data for ETH -> more trades -> tighter CI

## Files
- reports/grid_search_15m.csv — full grid results
- reports/exp_*.md — individual experiment reports
