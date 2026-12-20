"""
SQLite experiment database.
"""
import sqlite3, json, datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "database" / "experiments.db"


def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()
    c.executescript("""
    CREATE TABLE IF NOT EXISTS experiments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT,
        strategy_name TEXT,
        source_file TEXT,
        data_source TEXT,
        params_json TEXT,
        metrics_json TEXT,
        bootstrap_json TEXT,
        verdict TEXT,
        verdict_reason TEXT,
        report_path TEXT,
        llm_hypotheses TEXT
    );
    CREATE TABLE IF NOT EXISTS hypotheses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT,
        title TEXT,
        description TEXT,
        source_experiment_id INTEGER,
        status TEXT DEFAULT 'NEW'
    );
    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        experiment_id INTEGER,
        created_at TEXT,
        path TEXT,
        content TEXT
    );
    """)
    conn.commit()
    conn.close()


def save_experiment(
    strategy_name: str,
    source_file: str,
    data_source: str,
    params: dict,
    metrics: dict,
    bootstrap: dict,
    verdict: str,
    verdict_reason: str,
    report_path: str = "",
    llm_hypotheses: str = "",
) -> int:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO experiments
        (created_at, strategy_name, source_file, data_source, params_json,
         metrics_json, bootstrap_json, verdict, verdict_reason, report_path, llm_hypotheses)
        VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            datetime.datetime.utcnow().isoformat(),
            strategy_name, source_file, data_source,
            json.dumps(params, ensure_ascii=False),
            json.dumps(metrics, ensure_ascii=False),
            json.dumps(bootstrap, ensure_ascii=False),
            verdict, verdict_reason, report_path, llm_hypotheses,
        ),
    )
    conn.commit()
    exp_id = cur.lastrowid
    conn.close()
    return exp_id


if __name__ == "__main__":
    init_db()
    print("DB initialized at", DB_PATH)
