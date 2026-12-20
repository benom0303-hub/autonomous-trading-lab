"""
Basic bias detection.
- entry_time >= signal_time (если есть signal_time)
- exit_time > entry_time
- stop/target sanity для LONG/SHORT
"""
import pandas as pd
from typing import List


def check_trades(trades: pd.DataFrame) -> List[str]:
    issues = []
    if "signal_time" in trades.columns and "entry_time" in trades.columns:
        st = pd.to_datetime(trades["signal_time"])
        et = pd.to_datetime(trades["entry_time"])
        bad = trades[et < st]
        if len(bad):
            issues.append(f"entry_time < signal_time in {len(bad)} trades (lookahead)")
    if "entry_time" in trades.columns and "exit_time" in trades.columns:
        et = pd.to_datetime(trades["entry_time"])
        xt = pd.to_datetime(trades["exit_time"])
        bad = trades[xt <= et]
        if "intrabar_exit" in trades.columns:
            bad = bad[~trades.loc[bad.index, "intrabar_exit"].fillna(False)]
        if len(bad):
            issues.append(f"exit_time <= entry_time in {len(bad)} trades (repainting)")
    if "entry" in trades.columns and "stop" in trades.columns and "target" in trades.columns:
        side = trades["side"].astype(str).str.upper()
        long = side == "LONG"
        if ((long) & (trades["stop"] >= trades["entry"])).any():
            issues.append("LONG with stop >= entry (invalid stop)")
        if ((~long) & (trades["stop"] <= trades["entry"])).any():
            issues.append("SHORT with stop <= entry (invalid stop)")
    return issues
