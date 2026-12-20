"""
Grid search over (stop_atr_mult, target_atr_mult) for each hypothesis.
Finds optimal R:R per strategy on 15m.
"""
import itertools
import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from core.hypotheses import HYPOTHESES
from core.hypotheses_smc import *  # noqa

RAW = Path("/root/autonomous_trading_lab/data/raw")
OUT = Path("/root/autonomous_trading_lab/reports/grid_search_rr_15m.csv")

STOPS = [0.5, 1.0, 1.5, 2.0, 3.0]
TARGETS = [1.0, 1.5, 2.0, 3.0, 4.0]
HYPOTHESES_TO_TEST = [
    "vol_exp",  # from hypotheses_v2? Actually registered as volatility_expansion
    "volatility_expansion",
    "breakout_donchian",
    "mean_reversion_bollinger",
    "smc_bos_with_fvg",
    "smc_choch_with_fvg",
    "smc_bos_only",
    "smc_choch_only",
]


def main():
    rows = []
    for sym_dir in sorted(RAW.glob("bybit/*")):
        if not sym_dir.is_dir():
            continue
        f = sym_dir / "15m.csv"
        if not f.exists():
            continue
        df = pd.read_csv(f)
        df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
        for name in HYPOTHESES_TO_TEST:
            if name not in HYPOTHESES:
                print(f"  skip {name}: not registered")
                continue
            fn = HYPOTHESES[name]["fn"]
            for stop_m, target_m in itertools.product(STOPS, TARGETS):
                cfg = BacktestConfig(stop_atr_mult=stop_m, target_atr_mult=target_m)
                trades = run_backtest(df, fn, cfg)
                if len(trades) < 30:
                    continue
                m = calculate_metrics(trades)
                ci = bootstrap_pf_ci(trades["pnl"])
                rows.append({
                    "symbol": sym_dir.name,
                    "hypothesis": name,
                    "stop_atr": stop_m,
                    "target_atr": target_m,
                    "rr": round(target_m / stop_m, 2),
                    "trades": m.trade_count,
                    "PF": round(m.profit_factor, 3) if m.profit_factor else None,
                    "WR": round(m.win_rate * 100, 1),
                    "net": round(m.net_profit, 1),
                    "DD": round(m.max_drawdown, 1),
                    "CI_low": round(ci["pf_ci_low"], 3) if ci["pf_ci_low"] else None,
                    "p_le_1": round(ci["p_pf_le_1"], 3) if ci["p_pf_le_1"] else None,
                })
            print(f"  {name} | {sym_dir.name}: done")
    if not rows:
        print("No rows — check hypotheses registration")
        return
    res = pd.DataFrame(rows).sort_values("PF", ascending=False)
    res.to_csv(OUT, index=False)
    print(f"\nTop 20:\n{res.head(20).to_string(index=False)}")
    print(f"\nSaved: {OUT} ({len(res)} rows)")


if __name__ == "__main__":
    main()
