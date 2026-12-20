"""
Out-of-sample check for the top candidate:
ETH 15m vol_exp as=5, al=30, thr=1.2
Train: 2025-01-01 -> 2026-06-01
OOS:   2026-06-01 -> 2026-12-01
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict

DATA = Path("/root/autonomous_trading_lab/data/raw/binance/ETH_USDT_USDT/5m.csv")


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


def run_segment(df, label):
    trades = run_backtest(df, make_vol_signal, BacktestConfig())
    if len(trades) < 10:
        print(f"{label}: only {len(trades)} trades — insufficient")
        return None
    m = calculate_metrics(trades)
    ci = bootstrap_pf_ci(trades["pnl"])
    bias = check_trades(trades)
    print(f"\n=== {label} ===")
    print(f"trades={m.trade_count}, PF={m.profit_factor:.3f}, "
          f"WR={m.win_rate*100:.1f}%, net_pnl={m.net_profit:.2f}, "
          f"DD={m.max_drawdown:.2f}%")
    print(f"Bootstrap: pf_ci_low={ci['pf_ci_low']:.3f}, p_le_1={ci['p_pf_le_1']:.3f}")
    if bias:
        print(f"bias: {bias}")
    return {"metrics": m, "bootstrap": ci, "bias": bias}


def main():
    df = pd.read_csv(DATA)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

    train_end = pd.Timestamp("2026-06-01", tz="UTC")
    train = df[df["timestamp"] < train_end].reset_index(drop=True)
    oos = df[df["timestamp"] >= train_end].reset_index(drop=True)

    print(f"Train: {train['timestamp'].min()} .. {train['timestamp'].max()} ({len(train)} bars)")
    print(f"OOS:   {oos['timestamp'].min()} .. {oos['timestamp'].max()} ({len(oos)} bars)")

    run_segment(train, "TRAIN")
    run_segment(oos, "OOS")

    # Full data for reference
    run_segment(df, "FULL")


if __name__ == "__main__":
    main()
