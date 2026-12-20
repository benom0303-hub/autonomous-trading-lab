"""
Deep check for smc_bos_only on SOL (15m, stop=1.5, target=4.0).
- Quarterly stability
- Parameter plateau
- Timeframe robustness
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from core.hypotheses import HYPOTHESES
from core.hypotheses_smc import *  # noqa

DATA_15M = Path("/root/autonomous_trading_lab/data/raw/bybit/SOL_USDT_USDT/15m.csv")
DATA_1H = Path("/root/autonomous_trading_lab/data/raw/bybit/SOL_USDT_USDT/1h.csv")
DATA_4H = Path("/root/autonomous_trading_lab/data/raw/bybit/SOL_USDT_USDT/4h.csv")


def run_check(df, fn, stop_m, target_m, label):
    cfg = BacktestConfig(stop_atr_mult=stop_m, target_atr_mult=target_m)
    trades = run_backtest(df, fn, cfg)
    if len(trades) < 10:
        print(f"  {label:30s}: only {len(trades)} trades — skip")
        return None
    m = calculate_metrics(trades)
    ci = bootstrap_pf_ci(trades["pnl"])
    ci_low = ci['pf_ci_low']
    print(f"  {label:30s}: trades={m.trade_count:3d}, PF={m.profit_factor:.3f}, "
          f"WR={m.win_rate*100:.1f}%, net={m.net_profit:.0f}, "
          f"DD={m.max_drawdown:.2f}%, CI_low={ci_low:.3f}"
          if ci_low is not None else
          f"  {label:30s}: trades={m.trade_count}, PF={m.profit_factor:.3f}")
    return m, ci


def main():
    df = pd.read_csv(DATA_15M)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    fn = HYPOTHESES["smc_bos_only"]["fn"]

    print("=== 1. Quarterly stability (15m, stop=1.5, target=4.0) ===")
    quarters = [
        ("2025-01-01", "2025-04-01"),
        ("2025-04-01", "2025-07-01"),
        ("2025-07-01", "2025-10-01"),
        ("2025-10-01", "2026-01-01"),
        ("2026-01-01", "2026-04-01"),
        ("2026-04-01", "2026-07-01"),
        ("2026-07-01", "2026-10-01"),
        ("2026-10-01", "2026-12-01"),
    ]
    for q_start, q_end in quarters:
        seg = df[(df["timestamp"] >= q_start) & (df["timestamp"] < q_end)].reset_index(drop=True)
        if len(seg) < 1000:
            continue
        run_check(seg, fn, 1.5, 4.0, f"{q_start}..{q_end}")

    print("\n=== 2. Parameter plateau (stop in [1.0,1.5,2.0,2.5], target in [3.0,3.5,4.0,4.5]) ===")
    for stop_m in [1.0, 1.5, 2.0, 2.5]:
        for target_m in [3.0, 3.5, 4.0, 4.5]:
            run_check(df, fn, stop_m, target_m, f"stop={stop_m} target={target_m}")

    print("\n=== 3. Timeframe robustness (1h, 4h) ===")
    for tf, path in [("1h", DATA_1H), ("4h", DATA_4H)]:
        if not path.exists():
            print(f"  {tf}: missing file")
            continue
        df_tf = pd.read_csv(path)
        df_tf["timestamp"] = pd.to_datetime(df_tf["timestamp"], utc=True)
        run_check(df_tf, fn, 1.5, 4.0, f"{tf} stop=1.5 target=4.0")


if __name__ == "__main__":
    main()
