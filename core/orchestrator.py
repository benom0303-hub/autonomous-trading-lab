"""
Autonomous Research Orchestrator — Phase 1.
Runs full cycle: data -> hypothesis -> backtest -> metrics -> bootstrap -> bias -> verdict -> DB -> report.
LLM is used separately (post-cycle) for analysis of results and next hypotheses.
"""
import pandas as pd
from pathlib import Path
import datetime
import json

from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci
from validation.bias_detection import check_trades
from core.verdict import compute_verdict
from core.hypotheses import HYPOTHESES, list_all
from core import hypotheses_v2  # noqa
from core import hypotheses_smc  # noqa
from core import experiment_manager as em
from core import reporter

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def run_one(symbol_file: Path, tf: str, hypothesis_name: str, config: BacktestConfig = None) -> dict:
    df = pd.read_csv(symbol_file)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    hyp = HYPOTHESES[hypothesis_name]
    signal_fn = hyp["fn"]

    trades = run_backtest(df, signal_fn, config or BacktestConfig())
    if len(trades) == 0:
        return {
            "hypothesis": hypothesis_name,
            "symbol": symbol_file.parent.name,
            "tf": tf,
            "trade_count": 0,
            "verdict": "INSUFFICIENT_DATA",
            "reason": "no trades",
        }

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

    exp_id = em.save_experiment(
        strategy_name=f"{hypothesis_name} | {symbol_file.parent.name} | {tf}",
        source_file=str(symbol_file),
        data_source="bybit",
        params={},
        metrics=m.__dict__,
        bootstrap=ci,
        verdict=verdict,
        verdict_reason=reason,
    )

    report_path = reporter.make_report(
        experiment_id=exp_id,
        strategy_name=f"{hypothesis_name} | {symbol_file.parent.name} | {tf}",
        hypothesis=hyp["description"],
        metrics=m,
        bootstrap=ci,
        verdict=verdict,
        verdict_reason=reason,
    )

    return {
        "experiment_id": exp_id,
        "hypothesis": hypothesis_name,
        "symbol": symbol_file.parent.name,
        "tf": tf,
        "trade_count": m.trade_count,
        "profit_factor": m.profit_factor,
        "pf_ci_low": ci.get("pf_ci_low"),
        "p_pf_le_1": ci.get("p_pf_le_1"),
        "verdict": verdict,
        "reason": reason,
        "report": str(report_path),
    }


def run_all(max_hypotheses: int = None):
    em.init_db()
    results = []
    hyps = list_all()[:max_hypotheses] if max_hypotheses else list_all()
    for sym_dir in sorted(RAW_DIR.glob("bybit/*")):
        if not sym_dir.is_dir():
            continue
        for tf_file in sorted(sym_dir.glob("*.csv")):
            tf = tf_file.stem
            if tf != "15m":
                continue
            for hyp in hyps:
                print(f"\n→ {hyp} | {sym_dir.name} | {tf}")
                try:
                    res = run_one(tf_file, tf, hyp)
                    results.append(res)
                    print(f"  trades={res.get('trade_count')} verdict={res.get('verdict')}")
                except Exception as e:
                    print(f"  ✗ error: {type(e).__name__}: {e}")
    return results


if __name__ == "__main__":
    res = run_all()
    print("\n=== SUMMARY ===")
    for r in res:
        print(r)
    # Telegram summary
    from core import telegram_notify
    msg = "🧪 Cycle done. Results:\n"
    for r in res:
        msg += f"• {r.get('hypothesis')} | {r.get('symbol')} | {r.get('tf')}: trades={r.get('trade_count')} verdict={r.get('verdict')}\n"
    telegram_notify.send(msg[:4000])
