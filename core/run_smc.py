"""
Run all SMC hypotheses on 15m for all pairs.
"""
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict
from core.hypotheses import HYPOTHESES
from core.hypotheses_smc import *  # noqa - registers smc hypotheses

RAW = Path("/root/autonomous_trading_lab/data/raw")
SMC_NAMES = [n for n in HYPOTHESES if n.startswith("smc_")]


def main():
    results = []
    for sym_dir in sorted(RAW.glob("bybit/*")):
        if not sym_dir.is_dir():
            continue
        f = sym_dir / "15m.csv"
        if not f.exists():
            continue
        df = pd.read_csv(f)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        for name in SMC_NAMES:
            hyp = HYPOTHESES[name]
            try:
                trades = run_backtest(df, hyp["fn"], BacktestConfig())
                if len(trades) < 30:
                    print(f"  {name} | {sym_dir.name}: only {len(trades)} trades")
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
                results.append({
                    "hypothesis": name, "symbol": sym_dir.name, "tf": "15m",
                    "trades": m.trade_count, "PF": round(m.profit_factor, 3) if m.profit_factor else None,
                    "WR": round(m.win_rate*100, 1), "net": round(m.net_profit, 1),
                    "DD": round(m.max_drawdown, 1),
                    "CI_low": round(ci["pf_ci_low"], 3) if ci["pf_ci_low"] else None,
                    "p_le_1": round(ci["p_pf_le_1"], 3) if ci["p_pf_le_1"] else None,
                    "verdict": verdict,
                })
                print(f"  {name} | {sym_dir.name}: trades={m.trade_count}, PF={m.profit_factor:.3f}, verdict={verdict}")
            except Exception as e:
                print(f"  {name} | {sym_dir.name}: ERROR {e}")

    res = pd.DataFrame(results).sort_values("PF", ascending=False) if results else pd.DataFrame()
    if len(res):
        print("\n=== SMC RESULTS ===")
        print(res.to_string(index=False))
        res.to_csv("/root/autonomous_trading_lab/reports/smc_results_15m.csv", index=False)
        print(f"\nSaved: reports/smc_results_15m.csv ({len(res)} rows)")


if __name__ == "__main__":
    main()
