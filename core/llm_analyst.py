"""
LLM Analyst — analyzes experiment results and generates new hypotheses.
"""
import sqlite3, json
from pathlib import Path
from core.llm_client import LLMClient

DB = Path(__file__).resolve().parent.parent / "database" / "experiments.db"

SYSTEM_PROMPT = (
    "Ты — Quantitative Researcher в автономной торговой лаборатории.\n"
    "Анализируй результаты бэктестов и предлагай новые гипотезы.\n"
    "ПРАВИЛА:\n"
    "1. Не объявляй стратегию прибыльной без статистических доказательств.\n"
    "2. Если PF CI пересекает 1.0 — edge не подтверждён.\n"
    "3. Учитывай комиссии ~0.15% на круг.\n"
    "4. Гипотезы должны быть программируемы на OHLCV.\n"
    "5. Каждая гипотеза имеет критерий опровержения.\n"
    "6. Отвечай СТРОГО JSON без markdown."
)

USER_TEMPLATE = (
    "Вот результаты 30 экспериментов (5 гипотез x 3 пары x 2 ТФ).\n\n"
    "{pairs_block}\n\n"
    "Вердикты: REJECTED = PF CI lower < 1.0 или P(PF<=1) > 0.5; "
    "INSUFFICIENT_DATA = < 30 сделок.\n\n"
    "Верни JSON с полями: summary, top_candidates[], "
    "new_hypotheses[] (name, description, entry_logic, exit_logic, "
    "market_conditions, expected_edge, falsification_criteria), "
    "optimization_directions[]. Дай 3 гипотезы и 2 направления. Только JSON."
)


def load_experiments():
    conn = sqlite3.connect(DB)
    sql = "SELECT strategy_name, verdict, verdict_reason, metrics_json, bootstrap_json FROM experiments ORDER BY id"
    rows = conn.execute(sql).fetchall()
    conn.close()
    out = []
    for r in rows:
        m = json.loads(r[3])
        b = json.loads(r[4])
        out.append({
            "strategy": r[0],
            "verdict": r[1],
            "reason": r[2],
            "trades": m.get("trade_count"),
            "PF": m.get("profit_factor"),
            "WR": m.get("win_rate"),
            "net_pnl": m.get("net_profit"),
            "DD": m.get("max_drawdown"),
            "pf_ci_low": b.get("pf_ci_low"),
            "p_le_1": b.get("p_pf_le_1"),
        })
    return out


def main():
    exps = load_experiments()
    # Топ-10 по PF среди тех, где есть сделки>=30, плюс сводка по всем
    top = sorted([e for e in exps if (e.get('trades') or 0) >= 30 and e.get('PF')], key=lambda x: x['PF'], reverse=True)[:10]
    summary = {
        'total_experiments': len(exps),
        'rejected': sum(1 for e in exps if e['verdict']=='REJECTED'),
        'insufficient': sum(1 for e in exps if e['verdict']=='INSUFFICIENT_DATA'),
        'top_10_by_pf': top,
    }
    pairs_block = json.dumps(summary, ensure_ascii=False, indent=2)
    client = LLMClient()
    prompt = USER_TEMPLATE.format(pairs_block=pairs_block)
    print("-> sending to LLM ...")
    raw = client.ask(prompt, system=SYSTEM_PROMPT, temperature=0.3, max_tokens=8000)
    if not raw:
        print("LLM returned empty response")
        return
    print("got response")
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    parsed = None
    try:
        parsed = json.loads(text)
    except Exception as e:
        print("JSON parse failed:", e)
        # Попытка восстановить обрезанный JSON: найти последнюю закрывающую скобку
        fixed = text
        for _ in range(5):
            try:
                parsed = json.loads(fixed)
                print("JSON recovered after trimming")
                break
            except Exception:
                idx = fixed.rfind(",")
                if idx == -1:
                    break
                fixed = fixed[:idx] + "}"
        if parsed is None:
            print("RAW tail:", raw[-500:])
            return
    out_path = Path(__file__).resolve().parent.parent / "reports" / "llm_analysis.json"
    out_path.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"saved: {out_path}")
    print(json.dumps(parsed, ensure_ascii=False, indent=2)[:3000])


if __name__ == "__main__":
    main()
