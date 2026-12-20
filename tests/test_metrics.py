import pandas as pd
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci

CSV = "/root/bybit_v3_trades.csv"
EQ = "/root/bybit_v3_equity.csv"

def test_metrics():
    t = pd.read_csv(CSV)
    e = pd.read_csv(EQ)
    m = calculate_metrics(t, e)
    print(m)
    assert m.trade_count == len(t)
    assert m.profit_factor is not None
    ci = bootstrap_pf_ci(t["pnl"])
    print("Bootstrap PF CI:", ci)
    assert ci["pf_ci_low"] is not None
