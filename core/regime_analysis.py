"""
Analyze existing strategies by regime.
For each trade, determine regime at entry, group by regime, compute PF/WR.
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from core.regime_detector import detect_regimes


def make_vol_signal(df, a_s=5, a_l=30, thr=1.2):
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    ratio = tr.rolling(a_s).mean() / tr.rolling(a_l).mean()
    sig = pd.Series(0, index=df.index)
    sig[(ratio > thr) & (df["close"] > df["close"].shift(1))] = 1
    sig[(ratio > thr) & (df["close"] < df["close"].shift(1))] = -1
    return sig


def analyze_by_regime(symbol, tf, data_path, signal_fn, name):
    df = pd.read_csv(data_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.reset_index(drop=True)

    # Detect regime on df (only past data)
    regimes = detect_regimes(df)
    regimes.index = df["timestamp"]

    trades = run_backtest(df, signal_fn, BacktestConfig())
    if len(trades) == 0:
        print(f"  {name}: no trades")
        return

    # Determine regime at entry
    entry_times = pd.to_datetime(trades["entry_time"])
    trades = trades.copy()
    trades["regime_entry"] = regimes.reindex(entry_times).values

    print(f"\n=== {name} | {symbol} | {tf} ===")
    print(f"Total trades: {len(trades)}, PF={calculate_metrics(trades).profit_factor:.3f}")
    print("\nBy regime:")
    for reg, group in trades.groupby("regime_entry"):
        if len(group) < 5:
            continue
        m = calculate_metrics(group)
        ci = bootstrap_pf_ci(group["pnl"])
        ci_low = ci['pf_ci_low']
        ci_low_str = f"{ci_low:.3f}" if ci_low is not None else "None"
        pf_str = f"{m.profit_factor:.3f}" if m.profit_factor is not None else "None"
        print(f"  {reg:12s}: trades={len(group):4d}  PF={pf_str}  "
              f"WR={m.win_rate*100:.1f}%  net={m.net_profit:.1f}  "
              f"CI_low={ci_low_str}")


if __name__ == "__main__":
    DATA_15M = Path("/root/autonomous_trading_lab/data/raw/bybit/ETH_USDT_USDT/15m.csv")
    DATA_5M = Path("/root/autonomous_trading_lab/data/raw/binance/ETH_USDT_USDT/5m.csv")

    def vol_fn(df):
        return make_vol_signal(df, 5, 30, 1.2)

    analyze_by_regime("ETH_USDT", "15m", DATA_15M, vol_fn, "vol_exp")
    analyze_by_regime("ETH_USDT", "5m", DATA_5M, vol_fn, "vol_exp")
