"""
Funding rate hypotheses.
Uses funding data to generate signals.
"""
import pandas as pd
import numpy as np


def load_funding(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    df = df.sort_values("timestamp").reset_index(drop=True)
    return df


def align_funding_to_bars(df_ohlcv: pd.DataFrame, df_funding: pd.DataFrame) -> pd.Series:
    """
    Align funding rate to OHLCV bars (merge_asof, backward).
    Returns Series with funding rate at each bar.
    """
    df_ohlcv = df_ohlcv.sort_values("timestamp").reset_index(drop=True)
    df_funding = df_funding.sort_values("timestamp").reset_index(drop=True)
    merged = pd.merge_asof(
        df_ohlcv[["timestamp"]],
        df_funding[["timestamp", "funding_rate"]],
        on="timestamp",
        direction="backward",
    )
    return merged["funding_rate"].fillna(0.0).values


def signal_funding_extreme(df: pd.DataFrame, funding_rate: np.ndarray, threshold: float = 0.0005) -> pd.Series:
    """
    Extreme funding = contrarian signal.
    funding > +threshold -> SHORT
    funding < -threshold -> LONG
    """
    sig = pd.Series(0, index=df.index)
    sig[funding_rate > threshold] = -1
    sig[funding_rate < -threshold] = 1
    return sig


def signal_funding_reversal(df: pd.DataFrame, funding_rate: np.ndarray) -> pd.Series:
    """
    Funding sign change -> momentum.
    from negative to positive -> LONG
    from positive to negative -> SHORT
    """
    sig = pd.Series(0, index=df.index)
    fr = pd.Series(funding_rate)
    prev = fr.shift(1)
    sig[(prev < 0) & (fr > 0)] = 1
    sig[(prev > 0) & (fr < 0)] = -1
    return sig


def signal_funding_persistence(df: pd.DataFrame, funding_rate: np.ndarray, n: int = 3) -> pd.Series:
    """
    N consecutive same-sign funding -> trend continuation.
    """
    fr = pd.Series(funding_rate)
    sig = pd.Series(0, index=df.index)
    # sum of signs over last n
    signs = np.sign(fr)
    rolling_sum = signs.rolling(n).sum()
    sig[rolling_sum == n] = 1
    sig[rolling_sum == -n] = -1
    return sig


if __name__ == "__main__":
    print("Hypotheses loaded:")
    print("- funding_extreme")
    print("- funding_reversal")
    print("- funding_persistence")
