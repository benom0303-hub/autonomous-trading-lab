"""
OOS check for vol_exp + HIGH_VOL regime filter (15m ETH).
TRAIN: 2025-01 → 2026-06
OOS:   2026-06 → 2026-12

Compare:
- vol_exp without filter
- vol_exp + HIGH_VOL filter
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.regime_detector import detect_regimes

DATA = Path("/root/autonomous_trading_lab/data/raw/bybit/ETH_USDT_USDT/15m.csv")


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


def make_vol_signal_high_vol(df):
    sig = make_vol_signal(df)
    regime = detect_regimes(df)
    sig[regime != "HIGH_VOL"] = 0
    return sig


def run_segment(df, signal_fn, label):
    trades = run_backtest(df, signal_fn, BacktestConfig())
    if len(trades) < 10:
        print(f"  {label}: only {len(trades)} trades — insufficient")
        return None
    m = calculate_metrics(trades)
    ci = bootstrap_pf_ci(trades["pnl"])
    ci_low = ci['pf_ci_low']
    print(f"  {label}: trades={m.trade_count}, PF={m.profit_factor:.3f}, "
          f"WR={m.win_rate*100:.1f}%, net={m.net_profit:.1f}, "
          f"DD={m.max_drawdown:.2f}%, CI_low={ci_low:.3f}" if ci_low is not None else f"  {label}: trades={m.trade_count}, PF={m.profit_factor:.3f}")
    return {"m": m, "ci": ci}


def main():
    df = pd.read_csv(DATA)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

    train_end = pd.Timestamp("2026-06-01", tz="UTC")
    train = df[df["timestamp"] < train_end].reset_index(drop=True)
    oos = df[df["timestamp"] >= train_end].reset_index(drop=True)

    print(f"Train: {len(train)} bars, OOS: {len(oos)} bars\n")

    print("=== vol_exp WITHOUT filter ===")
    run_segment(train, make_vol_signal, "TRAIN")
    run_segment(oos, make_vol_signal, "OOS")

    print("\n=== vol_exp + HIGH_VOL filter ===")
    run_segment(train, make_vol_signal_high_vol, "TRAIN")
    run_segment(oos, make_vol_signal_high_vol, "OOS")

    # Also check FULL with HIGH_VOL filter
    print("\n=== vol_exp + HIGH_VOL filter | FULL ===")
    run_segment(df, make_vol_signal_high_vol, "FULL")


if __name__ == "__main__":
    main()
