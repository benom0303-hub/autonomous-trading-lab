"""
Cross-pair validation for top candidates.
Test the SAME (stop, target) on ALL pairs to check if it's robust.
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from core.hypotheses import HYPOTHESES
from core.hypotheses_smc import *  # noqa

CANDIDATES = [
    ("smc_bos_only", 1.5, 4.0),
    ("smc_bos_only", 2.0, 4.0),
    ("smc_choch_with_fvg", 3.0, 4.0),
]
RAW = Path("/root/autonomous_trading_lab/data/raw")


def main():
    for hyp, stop_m, target_m in CANDIDATES:
        print(f"\n=== {hyp} | stop={stop_m} target={target_m} ===")
        fn = HYPOTHESES[hyp]["fn"]
        cfg = BacktestConfig(stop_atr_mult=stop_m, target_atr_mult=target_m)
        for sym_dir in sorted(RAW.glob("bybit/*")):
            f = sym_dir / "15m.csv"
            if not f.exists():
                continue
            df = pd.read_csv(f)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            trades = run_backtest(df, fn, cfg)
            if len(trades) < 20:
                print(f"  {sym_dir.name:20s}: only {len(trades)} trades — skip")
                continue
            m = calculate_metrics(trades)
            ci = bootstrap_pf_ci(trades["pnl"])
            ci_low = ci['pf_ci_low']
            print(f"  {sym_dir.name:20s}: trades={m.trade_count:3d}, PF={m.profit_factor:.3f}, "
                  f"WR={m.win_rate*100:.1f}%, net={m.net_profit:.0f}, "
                  f"CI_low={ci_low:.3f}" if ci_low is not None else f"  {sym_dir.name}: trades={m.trade_count}")


if __name__ == "__main__":
    main()
