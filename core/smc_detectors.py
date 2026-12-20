"""
SMC (Smart Money Concepts) Detectors.

Deterministic algorithms, no lookahead.
All detectors return Series of events (timestamp -> signal).

Concepts:
- BOS (Break of Structure) — close breaks previous swing high/low
- CHoCH (Change of Character) — BOS in opposite direction after trend
- FVG (Fair Value Gap) — gap between candles (imbalance)
- Order Block — last opposite candle before BOS
- Liquidity Sweep — wick beyond swing high/low then close back
"""
import pandas as pd
import numpy as np


def find_swings(df: pd.DataFrame, lookback: int = 5) -> tuple:
    """
    Find swing highs and lows using rolling window.
    Returns (swing_high_series, swing_low_series) — boolean masks.
    A swing high at bar i = high[i] > high[i-lookback:i] and > high[i+1:i+1+lookback]
    BUT to avoid lookahead, we confirm swing only after lookback bars.
    """
    # Confirmed swing high: bar i is swing high if high[i] is max in [i-lookback, i+lookback]
    # Confirmation happens at i+lookback (no lookahead if we use shifted confirmation)
    roll_max = df["high"].rolling(2 * lookback + 1, center=True).max()
    roll_min = df["low"].rolling(2 * lookback + 1, center=True).min()

    swing_high = (df["high"] == roll_max)
    swing_low = (df["low"] == roll_min)

    # Shift by lookback to confirm only after lookback bars (no lookahead)
    swing_high_confirmed = swing_high.shift(lookback).fillna(False)
    swing_low_confirmed = swing_low.shift(lookback).fillna(False)

    return swing_high_confirmed, swing_low_confirmed


def detect_bos(df: pd.DataFrame, lookback: int = 5) -> pd.DataFrame:
    """
    Break of Structure.
    Returns DataFrame with columns:
    - bos_up: bool — close breaks previous swing high
    - bos_down: bool — close breaks previous swing low
    - bos_level: float — level that was broken
    """
    sh, sl = find_swings(df, lookback)
    df = df.copy()

    # Last confirmed swing high/low (rolling ffill)
    last_sh = df["high"].where(sh).ffill()
    last_sl = df["low"].where(sl).ffill()

    bos_up = (df["close"] > last_sh) & (last_sh.notna()) & (df["close"].shift(1) <= last_sh)
    bos_down = (df["close"] < last_sl) & (last_sl.notna()) & (df["close"].shift(1) >= last_sl)

    out = pd.DataFrame(index=df.index)
    out["bos_up"] = bos_up.fillna(False)
    out["bos_down"] = bos_down.fillna(False)
    out["bos_level"] = np.where(bos_up, last_sh, np.where(bos_down, last_sl, np.nan))
    return out


def detect_choch(df: pd.DataFrame, lookback: int = 5) -> pd.DataFrame:
    """
    Change of Character.
    CHoCH up = bos_up after a sequence of bos_down (bearish structure).
    CHoCH down = bos_down after a sequence of bos_up (bullish structure).
    """
    bos = detect_bos(df, lookback)
    df = df.copy()

    # Track last BOS direction
    last_bos_up = bos["bos_up"]
    last_bos_down = bos["bos_down"]

    # Simple state machine: direction changes on BOS
    direction = pd.Series(0, index=df.index, dtype=int)
    cur = 0
    for i in range(len(df)):
        if last_bos_up.iloc[i]:
            cur = 1
        elif last_bos_down.iloc[i]:
            cur = -1
        direction.iloc[i] = cur

    # CHoCH = BOS in opposite direction to previous
    prev_dir = direction.shift(1).fillna(0)
    choch_up = bos["bos_up"] & (prev_dir == -1)
    choch_down = bos["bos_down"] & (prev_dir == 1)

    out = pd.DataFrame(index=df.index)
    out["choch_up"] = choch_up
    out["choch_down"] = choch_down
    return out


def detect_fvg(df: pd.DataFrame) -> pd.DataFrame:
    """
    Fair Value Gap.
    Bullish FVG: low[i] > high[i-2] (gap between candle i-2 and i, with i-1 in between).
    Bearish FVG: high[i] < low[i-2].
    Returns: fvg_bull (bool), fvg_bear (bool), fvg_top, fvg_bottom.
    """
    df = df.copy()
    fvg_bull = df["low"] > df["high"].shift(2)
    fvg_bear = df["high"] < df["low"].shift(2)

    out = pd.DataFrame(index=df.index)
    out["fvg_bull"] = fvg_bull.fillna(False)
    out["fvg_bear"] = fvg_bear.fillna(False)
    out["fvg_top"] = np.where(fvg_bull, df["low"], np.where(fvg_bear, df["low"].shift(2), np.nan))
    out["fvg_bottom"] = np.where(fvg_bull, df["high"].shift(2), np.where(fvg_bear, df["high"], np.nan))
    return out


def detect_liquidity_sweep(df: pd.DataFrame, lookback: int = 5) -> pd.DataFrame:
    """
    Liquidity Sweep.
    Bullish sweep = wick goes below recent swing low, close back above.
    Bearish sweep = wick goes above recent swing high, close back below.
    """
    sh, sl = find_swings(df, lookback)
    df = df.copy()

    last_sl = df["low"].where(sl).ffill().shift(1)
    last_sh = df["high"].where(sh).ffill().shift(1)

    sweep_bull = (df["low"] < last_sl) & (df["close"] > last_sl)
    sweep_bear = (df["high"] > last_sh) & (df["close"] < last_sh)

    out = pd.DataFrame(index=df.index)
    out["sweep_bull"] = sweep_bull.fillna(False)
    out["sweep_bear"] = sweep_bear.fillna(False)
    return out


if __name__ == "__main__":
    from pathlib import Path
    df = pd.read_csv("/root/autonomous_trading_lab/data/raw/bybit/ETH_USDT_USDT/15m.csv")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)

    print("BOS up:", detect_bos(df)["bos_up"].sum())
    print("BOS down:", detect_bos(df)["bos_down"].sum())
    choch = detect_choch(df)
    print("CHoCH up:", choch["choch_up"].sum(), "CHoCH down:", choch["choch_down"].sum())
    fvg = detect_fvg(df)
    print("FVG bull:", fvg["fvg_bull"].sum(), "FVG bear:", fvg["fvg_bear"].sum())
    sw = detect_liquidity_sweep(df)
    print("Sweep bull:", sw["sweep_bull"].sum(), "Sweep bear:", sw["sweep_bear"].sum())
