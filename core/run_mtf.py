"""
Run MTF backtest: 15m HTF signal + 5m LTF entry.
"""
import pandas as pd
import numpy as np
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict
from core.smc_detectors import detect_bos, detect_choch
from core.mtf_engine import align_htf_to_ltf
from core.mtf_hypotheses import mtf_bos_fvg, mtf_choch_sweep, mtf_bos_only, mtf_choch_only

RAW = Path("/root/autonomous_trading_lab/data/raw")


def main():
    # Use ETH 5m (Binance) + ETH 15m (Bybit)
    ltf_path = RAW / "binance" / "ETH_USDT_USDT" / "5m.csv"
    htf_path = RAW / "bybit" / "ETH_USDT_USDT" / "15m.csv"

    if not ltf_path.exists():
        print(f"missing {ltf_path}")
        return
    if not htf_path.exists():
        print(f"missing {htf_path}")
        return

    df_ltf = pd.read_csv(ltf_path)
    df_ltf["timestamp"] = pd.to_datetime(df_ltf["timestamp"], utc=True)
    df_htf = pd.read_csv(htf_path)
    df_htf["timestamp"] = pd.to_datetime(df_htf["timestamp"], utc=True)

    print(f"LTF (5m): {len(df_ltf)} bars, {df_ltf['timestamp'].min()} .. {df_ltf['timestamp'].max()}")
    print(f"HTF (15m): {len(df_htf)} bars, {df_htf['timestamp'].min()} .. {df_htf['timestamp'].max()}")

    # Detect BOS/CHoCH on HTF
    bos = detect_bos(df_htf)
    choch = detect_choch(df_htf)
    htf_bos_sig = np.where(bos["bos_up"], 1, np.where(bos["bos_down"], -1, 0))
    htf_choch_sig = np.where(choch["choch_up"], 1, np.where(choch["choch_down"], -1, 0))

    # Align to LTF
    htf_bos_aligned = align_htf_to_ltf(df_htf.assign(sig=htf_bos_sig), df_ltf, "sig")
    htf_choch_aligned = align_htf_to_ltf(df_htf.assign(sig=htf_choch_sig), df_ltf, "sig")

    # Hypotheses
    hypotheses = {
        "mtf_bos_fvg": lambda d, hs: mtf_bos_fvg(d, hs),
        "mtf_choch_sweep": lambda d, hs: mtf_choch_sweep(d, hs),
        "mtf_bos_only": lambda d, hs: mtf_bos_only(d, hs),
        "mtf_choch_only": lambda d, hs: mtf_choch_only(d, hs),
    }

    # Test with different stop/target combos
    for name, fn in hypotheses.items():
        # Use BOS or CHoCH signal
        htf_sig = htf_bos_aligned if "bos" in name else htf_choch_aligned
        for stop_m, target_m in [(1.0, 2.0), (1.5, 3.0), (1.5, 4.0)]:
            cfg = BacktestConfig(stop_atr_mult=stop_m, target_atr_mult=target_m)
            trades = run_backtest(df_ltf, lambda d, h=htf_sig, f=fn: f(d, h), cfg)
            if len(trades) < 30:
                print(f"  {name} | {stop_m}/{target_m}: only {len(trades)} trades — skip")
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
            print(f"\n{name} | stop={stop_m} target={target_m}")
            print(f"  trades={m.trade_count}, PF={m.profit_factor:.3f}, WR={m.win_rate*100:.1f}%, "
                  f"net={m.net_profit:.1f}, DD={m.max_drawdown:.2f}%, CI_low={ci['pf_ci_low']:.3f}")
            print(f"  VERDICT: {verdict} — {reason}")


if __name__ == "__main__":
    main()
