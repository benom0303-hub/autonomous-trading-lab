"""
Print detailed table of all experiments from DB.
"""
import sqlite3, json
from pathlib import Path
import pandas as pd

DB = Path(__file__).resolve().parent.parent / "database" / "experiments.db"
conn = sqlite3.connect(DB)
rows = conn.execute("""
    SELECT id, strategy_name, verdict, verdict_reason, metrics_json, bootstrap_json
    FROM experiments ORDER BY id
""").fetchall()
conn.close()

data = []
for r in rows:
    m = json.loads(r[4])
    b = json.loads(r[5])
    data.append({
        "id": r[0],
        "strategy": r[1],
        "verdict": r[2],
        "trades": m.get("trade_count"),
        "PF": m.get("profit_factor"),
        "WR": m.get("win_rate"),
        "net_pnl": m.get("net_profit"),
        "DD%": m.get("max_drawdown"),
        "pf_ci_low": b.get("pf_ci_low"),
        "p_le_1": b.get("p_pf_le_1"),
        "reason": r[3][:60] if r[3] else "",
    })

df = pd.DataFrame(data)
pd.set_option("display.max_rows", 100)
pd.set_option("display.width", 200)
pd.set_option("display.max_colwidth", 60)
print(df.to_string(index=False))

print("\n=== TOP 5 by PF ===")
print(df[df["trades"] >= 30].sort_values("PF", ascending=False).head(5)[["strategy","trades","PF","pf_ci_low","p_le_1","verdict"]].to_string(index=False))
