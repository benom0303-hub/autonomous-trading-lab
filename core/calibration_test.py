"""
Calibration test: synthetic data with KNOWN STRONG positive edge.
Strategy: always long, exit by timeout (10 bars).
On strong uptrend (drift +0.2%/bar), every trade is profitable.
If verdict logic still says REJECTED — it's broken.
"""
import numpy as np
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict


def make_strong_uptrend(n=20000, seed=42):
    rng = np.random.default_rng(seed)
    drift = 0.002  # +0.2% per bar — strong trend
    noise = rng.normal(0, 0.005, n)  # some noise — occasional losses
    rets = drift + noise
    price = 100 * np.exp(np.cumsum(rets))
    df = pd.DataFrame({
        "timestamp": pd.date_range("2024-01-01", periods=n, freq="h", tz="UTC"),
        "open": np.roll(price, 1),
        "high": price * 1.001,
        "low": price * 0.999,
        "close": price,
        "volume": rng.uniform(100, 1000, n),
    })
    df.loc[0, "open"] = price[0]
    return df


def strong_edge_signal(df):
    """Buy every 20 bars — many entries, each held ~10 bars by stop/target in engine."""
    sig = pd.Series(0, index=df.index)
    sig.iloc[::20] = 1  # long every 20 bars
    return sig


def main():
    df = make_strong_uptrend()
    trades = run_backtest(df, strong_edge_signal, BacktestConfig())
    print(f"Strong uptrend: {len(trades)} trades")
    if len(trades) == 0:
        print("no trades")
        return
    m = calculate_metrics(trades)
    ci = bootstrap_pf_ci(trades["pnl"])
    bias = check_trades(trades)
    verdict, reason = compute_verdict(
        trade_count=m.trade_count,
        profit_factor=m.profit_factor,
        pf_ci_low=ci.get("pf_ci_low"),
        p_pf_le_1=ci.get("p_pf_le_1"),
        max_drawdown_pct=m.max_drawdown,
        bias_issues=bias,
    )
    print(f"PF={m.profit_factor:.3f}, trades={m.trade_count}, CI_low={ci['pf_ci_low']:.3f}, p={ci['p_pf_le_1']:.3f}")
    print(f"VERDICT: {verdict} — {reason}")


if __name__ == "__main__":
    main()
