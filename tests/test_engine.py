import pandas as pd
from pathlib import Path
from backtesting.engine import run_backtest, BacktestConfig
from backtesting.metrics import calculate_metrics, bootstrap_pf_ci

DATA = Path("/root/autonomous_trading_lab/data/raw/bybit/BTC_USDT_USDT/4h.csv")

def donchian_signal(df):
    hh = df["high"].rolling(20).max()
    ll = df["low"].rolling(20).min()
    sig = pd.Series(0, index=df.index)
    sig[df["close"] > hh.shift(1)] = 1
    sig[df["close"] < ll.shift(1)] = -1
    return sig

def test_engine_runs():
    df = pd.read_csv(DATA)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    sig = donchian_signal(df)
    trades = run_backtest(df, donchian_signal, BacktestConfig())
    print(f"Trades: {len(trades)}")
    assert len(trades) > 0, "no trades generated"
    m = calculate_metrics(trades)
    print(m)
    ci = bootstrap_pf_ci(trades["pnl"])
    print("Bootstrap:", ci)
