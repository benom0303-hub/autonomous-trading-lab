"""
Grid search on 15m for top candidates:
- breakout_donchian: window in [10, 15, 20, 30, 40, 55, 100]
- volatility_expansion: atr_short x atr_long x threshold
"""
import itertools
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci

RAW = Path("/root/autonomous_trading_lab/data/raw")
OUT = Path("/root/autonomous_trading_lab/reports/grid_search_15m.csv")


def make_donchian_signal(window):
    def fn(df):
        hh = df["high"].rolling(window).max().shift(1)
        ll = df["low"].rolling(window).min().shift(1)
        sig = pd.Series(0, index=df.index)
        sig[df["close"] > hh] = 1
        sig[df["close"] < ll] = -1
        return sig
    return fn


def make_vol_signal(a_s, a_l, thr):
    def fn(df):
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
    return fn


def main():
    rows = []
    for sym_dir in sorted(RAW.glob("bybit/*")):
        if not sym_dir.is_dir():
            continue
        for tf in ["15m"]:
            f = sym_dir / f"{tf}.csv"
            if not f.exists():
                continue
            df = pd.read_csv(f)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

            # Donchian
            for w in [10, 15, 20, 30, 40, 55, 100]:
                fn = make_donchian_signal(w)
                trades = run_backtest(df, fn, BacktestConfig())
                if len(trades) < 30:
                    continue
                m = calculate_metrics(trades)
                ci = bootstrap_pf_ci(trades["pnl"])
                rows.append({
                    "symbol": sym_dir.name, "tf": tf, "strategy": "donchian",
                    "params": f"w={w}", "trades": m.trade_count,
                    "PF": round(m.profit_factor, 3) if m.profit_factor else None,
                    "pf_ci_low": round(ci["pf_ci_low"], 3) if ci["pf_ci_low"] else None,
                    "p_le_1": round(ci["p_pf_le_1"], 3) if ci["p_pf_le_1"] else None,
                    "DD": round(m.max_drawdown, 1),
                })

            # Volatility expansion
            for a_s, a_l, thr in itertools.product([3, 5, 8], [15, 20, 30], [1.2, 1.5, 2.0]):
                fn = make_vol_signal(a_s, a_l, thr)
                trades = run_backtest(df, fn, BacktestConfig())
                if len(trades) < 30:
                    continue
                m = calculate_metrics(trades)
                ci = bootstrap_pf_ci(trades["pnl"])
                rows.append({
                    "symbol": sym_dir.name, "tf": tf, "strategy": "vol_exp",
                    "params": f"as={a_s},al={a_l},thr={thr}", "trades": m.trade_count,
                    "PF": round(m.profit_factor, 3) if m.profit_factor else None,
                    "pf_ci_low": round(ci["pf_ci_low"], 3) if ci["pf_ci_low"] else None,
                    "p_le_1": round(ci["p_pf_le_1"], 3) if ci["p_pf_le_1"] else None,
                    "DD": round(m.max_drawdown, 1),
                })

    if not rows:
        print("No rows produced — check engine/config")
        return
    res = pd.DataFrame(rows).sort_values("PF", ascending=False)
    res.to_csv(OUT, index=False)
    print(res.head(20).to_string(index=False))
    print(f"\nSaved: {OUT} ({len(res)} rows)")


if __name__ == "__main__":
    main()
