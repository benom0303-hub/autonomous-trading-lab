# Methodology

## Statistical tests
- Bootstrap PF CI (n=2000, seed=42)
- Bonferroni correction (n_tests)
- OOS split (TRAIN: 2025-01 → 2026-06, OOS: 2026-06 → 2026-12)
- Cross-pair validation (all pairs)

## Verdict rules
- REJECTED: pf_ci_low < 1.0 OR p_le_1 > 0.5 OR bias issues
- INSUFFICIENT_DATA: < 30 trades
- VALIDATION_PENDING: OOS pending
- VALIDATED: all passed

## Known limitations
- **No order flow data** (bid/ask, volume delta)
- **No on-chain data**
- **No options data**
- **No funding arbitrage** (only funding signal)
- **No multi-broker** carry
- **No ML on order flow** (only OHLCV)
