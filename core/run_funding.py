"""
Backtest funding hypotheses on SOL 15m.
"""
import pandas as pd
import numpy as np
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict
from core.funding_hypotheses import (
    load_funding, align_funding_to_bars,
    signal_funding_extreme, signal_funding_reversal, signal_funding_persistence,
)

RAW = Path("/root/autonomous_trading_lab/data/raw")


def main():
    ohlcv_path = RAW / "bybit" / "SOL_USDT_USDT" / "15m.csv"
    funding_path = RAW / "bybit" / "SOL_USDT_USDT" / "funding.csv"

    df = pd.read_csv(ohlcv_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    funding = load_funding(str(funding_path))

    print(f"OHLCV: {len(df)} bars, Funding: {len(funding)} rows")
    print(f"OHLCV range: {df['timestamp'].min()} .. {df['timestamp'].max()}")
    print(f"Funding range: {funding['timestamp'].min()} .. {funding['timestamp'].max()}")

    # Align funding to bars
    fr = align_funding_to_bars(df, funding)

    # Test each hypothesis
    hypotheses = {
        "funding_extreme_0.05": lambda d: signal_funding_extreme(d, fr, threshold=0.0005),
        "funding_extreme_0.03": lambda d: signal_funding_extreme(d, fr, threshold=0.0003),
        "funding_reversal": lambda d: signal_funding_reversal(d, fr),
        "funding_persistence_3": lambda d: signal_funding_persistence(d, fr, n=3),
        "funding_persistence_5": lambda d: signal_funding_persistence(d, fr, n=5),
    }

    for name, fn in hypotheses.items():
        trades = run_backtest(df, fn, BacktestConfig())
        if len(trades) < 10:
            print(f"\n{name}: only {len(trades)} trades — skip")
            continue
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
        print(f"\n{name}:")
        print(f"  trades={m.trade_count}, PF={m.profit_factor:.3f}, WR={m.win_rate*100:.1f}%, "
              f"net={m.net_profit:.1f}, DD={m.max_drawdown:.2f}%, "
              f"CI_low={ci['pf_ci_low']:.3f}, p_le_1={ci['p_pf_le_1']:.3f}")
        print(f"  VERDICT: {verdict} — {reason}")


if __name__ == "__main__":
    main()
