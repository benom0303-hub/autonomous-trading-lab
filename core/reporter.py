"""
Report generator. Markdown + optional Telegram.
"""
from pathlib import Path
import datetime
from backtesting.metrics import MetricsResult
from core import telegram_notify

REPORTS_DIR = Path(__file__).resolve().parent.parent / "reports"


def make_report(
    experiment_id: int,
    strategy_name: str,
    hypothesis: str,
    metrics: MetricsResult,
    bootstrap: dict,
    verdict: str,
    verdict_reason: str,
    llm_analysis: str = "",
) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    path = REPORTS_DIR / f"exp_{experiment_id}_{ts}.md"

    md = f"""# Experiment #{experiment_id} — {strategy_name}

**Гипотеза:** {hypothesis}
**Создан:** {datetime.datetime.utcnow().isoformat()} UTC

## Метрики
| Метрика | Значение |
|---|---|
| Trades | {metrics.trade_count} |
| Net Profit | {metrics.net_profit:.2f} |
| Profit Factor | {metrics.profit_factor if metrics.profit_factor is None else round(metrics.profit_factor, 3)} |
| Win Rate | {metrics.win_rate*100:.2f}% |
| Expectancy | {metrics.expectancy:.2f} |
| Avg Win / Avg Loss | {metrics.avg_win:.2f} / {metrics.avg_loss:.2f} |
| Max Drawdown | {metrics.max_drawdown:.2f}% |
| Sharpe | {metrics.sharpe_ratio} |
| Sortino | {metrics.sortino_ratio} |
| Calmar | {metrics.calmar_ratio} |
| Fees | {metrics.fees:.2f} |
| Slippage | {metrics.slippage:.2f} |
| Avg Holding (h) | {metrics.avg_holding_time_hours:.2f} |

## Bootstrap PF CI
- 95% CI: [{bootstrap.get('pf_ci_low')}, {bootstrap.get('pf_ci_high')}]
- P(PF ≤ 1): {bootstrap.get('p_pf_le_1')}

## Вердикт
**{verdict}** — {verdict_reason}

## LLM-анализ
{llm_analysis}

---
_Отчёт сгенерирован автоматически Autonomous AI Trading Laboratory_
"""
    path.write_text(md, encoding="utf-8")
    print(f"Report: {path}")
    return path


def notify_telegram(experiment_id: int, strategy_name: str, verdict: str, reason: str):
    msg = f"🔬 Эксперимент #{experiment_id}: {strategy_name}\nВердикт: {verdict}\n{reason}"
    telegram_notify.send(msg)
