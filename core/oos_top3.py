"""
OOS check for top-3 candidates from R:R grid search.
TRAIN: 2025-01 → 2026-06
OOS:   2026-06 → 2026-12
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.hypotheses import HYPOTHESES
from core.hypotheses_smc import *  # noqa

# Top-3 candidates (symbol, hypothesis, stop_atr, target_atr)
CANDIDATES = [
    ("ETH_USDT_USDT", "breakout_donchian", 1.5, 3.0),
    ("SOL_USDT_USDT", "smc_bos_only", 1.5, 4.0),
    ("SOL_USDT_USDT", "smc_bos_only", 2.0, 4.0),
    ("BTC_USDT_USDT", "smc_choch_with_fvg", 3.0, 4.0),
]

RAW = Path("/root/autonomous_trading_lab/data/raw/bybit")


def run_segment(df, fn, cfg, label):
    trades = run_backtest(df, fn, cfg)
    if len(trades) < 10:
        print(f"    {label}: only {len(trades)} trades — skip")
        return
    m = calculate_metrics(trades)
    ci = bootstrap_pf_ci(trades["pnl"])
    ci_low = ci['pf_ci_low']
    print(f"    {label}: trades={m.trade_count}, PF={m.profit_factor:.3f}, "
          f"WR={m.win_rate*100:.1f}%, net={m.net_profit:.1f}, "
          f"DD={m.max_drawdown:.2f}%, CI_low={ci_low:.3f}, p_le_1={ci['p_pf_le_1']:.3f}"
          if ci_low is not None else f"    {label}: trades={m.trade_count}, PF={m.profit_factor:.3f}")


def main():
    for sym, hyp, stop_m, target_m in CANDIDATES:
        f = RAW / sym / "15m.csv"
        if not f.exists():
            print(f"missing {f}")
            continue
        df = pd.read_csv(f)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

        train_end = pd.Timestamp("2026-06-01", tz="UTC")
        train = df[df["timestamp"] < train_end].reset_index(drop=True)
        oos = df[df["timestamp"] >= train_end].reset_index(drop=True)

        fn = HYPOTHESES[hyp]["fn"]
        cfg = BacktestConfig(stop_atr_mult=stop_m, target_atr_mult=target_m)

        print(f"\n=== {hyp} | {sym} | stop={stop_m} target={target_m} ===")
        run_segment(train, fn, cfg, "TRAIN")
        run_segment(oos, fn, cfg, "OOS")
        run_segment(df, fn, cfg, "FULL")


if __name__ == "__main__":
    main()
