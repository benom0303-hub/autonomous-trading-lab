"""
Multi-timeframe engine.
Aligns higher-timeframe (15m) signals to lower-timeframe (5m) bars.
No lookahead — signal becomes available only after HTF bar closes.
"""
import pandas as pd
import numpy as np


def align_htf_to_ltf(df_htf: pd.DataFrame, df_ltf: pd.DataFrame, htf_col: str) -> pd.Series:
    """
    Align HTF signal to LTF bars.
    df_htf: DataFrame with 'timestamp' and htf_col (signal).
    df_ltf: DataFrame with 'timestamp'.
    Returns Series aligned with df_ltf index.
    
    Key: HTF bar closes at timestamp + HTF_duration.
    LTF bar at time t can use HTF signal only if HTF bar closed <= t.
    """
    # Shift HTF timestamp by +15m (bar closes at end of period)
    htf = df_htf[["timestamp", htf_col]].copy()
    htf["close_time"] = htf["timestamp"] + pd.Timedelta("15min")
    htf = htf.sort_values("close_time")

    # Merge_asof: for each LTF bar, find latest HTF bar that closed <= LTF timestamp
    ltf = df_ltf[["timestamp"]].copy()
    merged = pd.merge_asof(
        ltf.sort_values("timestamp"),
        htf[["close_time", htf_col]].rename(columns={"close_time": "timestamp"}),
        on="timestamp",
        direction="backward",
    )
    return merged[htf_col].fillna(0).values


def run_mtf_backtest(df_ltf: pd.DataFrame, htf_signal: pd.Series, ltf_signal_fn, config=None):
    """
    Run backtest on LTF with HTF signal as filter.
    ltf_signal_fn(df, htf_sig) -> signal Series
    """
    from backtesting.engine import run_backtest
    def combined_signal(df):
        return ltf_signal_fn(df, htf_signal)
    return run_backtest(df_ltf, combined_signal, config)
