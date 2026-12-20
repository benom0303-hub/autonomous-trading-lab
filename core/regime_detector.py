"""
Market Regime Detector.

Classifies each bar into one of 4 regimes:
- TREND_UP     : ADX > 25, close > EMA(200), ATR percentile > 30
- TREND_DOWN   : ADX > 25, close < EMA(200), ATR percentile > 30
- RANGE        : ADX < 20, ATR percentile < 50
- HIGH_VOL     : ATR percentile > 70 (regardless of trend)
- LOW_VOL      : ATR percentile < 20 (regardless of trend)
- UNKNOWN      : otherwise

Priority:
1. HIGH_VOL (ATR pct > 70) — overriding
2. TREND_UP / TREND_DOWN (ADX > 25)
3. RANGE (ADX < 20)
4. LOW_VOL (ATR pct < 20)
5. UNKNOWN

All deterministic, no lookahead — indicators use only past data.
"""
import pandas as pd
import numpy as np
from typing import Dict


def compute_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
    up = df["high"].diff()
    dn = -df["low"].diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)

    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    atr = tr.rolling(period).mean().replace(0, 1e-9)

    plus_di = 100 * plus_dm.rolling(period).mean() / atr
    minus_di = 100 * minus_dm.rolling(period).mean() / atr
    dx = (plus_di - minus_di).abs() / (plus_di + minus_di + 1e-9) * 100
    adx = dx.rolling(period).mean()
    return adx


def compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    return tr.rolling(period).mean()


def detect_regimes(df: pd.DataFrame, window: int = 100) -> pd.Series:
    """
    Returns Series with regime labels.
    Uses only past data (rolling windows), no lookahead.
    """
    df = df.copy()
    adx = compute_adx(df, 14)
    atr = compute_atr(df, 14)
    atr_pct = atr.rolling(window).rank(pct=True)
    ema200 = df["close"].ewm(span=200, adjust=False).mean()

    regime = pd.Series("UNKNOWN", index=df.index)

    # Priority: HIGH_VOL overrides everything
    high_vol = atr_pct > 0.7
    regime[high_vol] = "HIGH_VOL"

    # Trend (only if not high_vol)
    trend_mask = (adx > 25) & (atr_pct > 0.3) & (atr_pct <= 0.7)
    regime[trend_mask & (df["close"] > ema200)] = "TREND_UP"
    regime[trend_mask & (df["close"] < ema200)] = "TREND_DOWN"

    # Range
    range_mask = (adx < 20) & (atr_pct < 0.5)
    regime[range_mask] = "RANGE"

    # Low vol
    low_vol_mask = (atr_pct < 0.2) & (regime == "UNKNOWN")
    regime[low_vol_mask] = "LOW_VOL"

    return regime


def regime_stats(df: pd.DataFrame) -> Dict:
    """Return dict of regime distribution (% of bars)."""
    r = detect_regimes(df)
    counts = r.value_counts(normalize=True).to_dict()
    return {k: round(v * 100, 1) for k, v in counts.items()}


if __name__ == "__main__":
    from pathlib import Path
    for f in [
        "/root/autonomous_trading_lab/data/raw/binance/ETH_USDT_USDT/5m.csv",
        "/root/autonomous_trading_lab/data/raw/bybit/ETH_USDT_USDT/15m.csv",
    ]:
        if Path(f).exists():
            df = pd.read_csv(f)
            df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
            print(f"\n{f}")
            print("Regimes:", regime_stats(df))
