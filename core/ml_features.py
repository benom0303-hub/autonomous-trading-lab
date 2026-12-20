"""
Feature engineering for ML.
Creates 20 features from OHLCV + regime + SMC detectors.
No lookahead — all features use only past data (rolling windows, shifts).
"""
import pandas as pd
import numpy as np
from core.regime_detector import compute_adx, compute_atr, detect_regimes
from core.smc_detectors import detect_bos, detect_choch, detect_fvg, detect_liquidity_sweep


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.where(delta > 0, 0.0).rolling(period).mean()
    loss = (-delta.where(delta < 0, 0.0)).rolling(period).mean()
    rs = gain / loss.replace(0, 1e-9)
    return 100 - (100 / (1 + rs))


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Returns DataFrame with 20 features, aligned with df index.
    All features use only past data (no lookahead).
    """
    df = df.reset_index(drop=True)
    f = pd.DataFrame(index=df.index)

    # Price-based
    f["ret_1"] = df["close"].pct_change(1)
    f["ret_4"] = df["close"].pct_change(4)
    f["ret_16"] = df["close"].pct_change(16)
    f["ret_64"] = df["close"].pct_change(64)

    # Volatility
    atr = compute_atr(df, 14)
    atr_pct = atr.rolling(100).rank(pct=True)
    f["atr_pct"] = atr_pct
    f["atr_ratio"] = atr / atr.rolling(50).mean()

    # Momentum
    f["rsi_14"] = rsi(df["close"], 14)
    f["rsi_7"] = rsi(df["close"], 7)

    # Volume
    vol_ma = df["volume"].rolling(20).mean()
    f["vol_ratio"] = df["volume"] / vol_ma.replace(0, 1e-9)

    # Trend
    ema20 = df["close"].ewm(span=20, adjust=False).mean()
    ema50 = df["close"].ewm(span=50, adjust=False).mean()
    ema200 = df["close"].ewm(span=200, adjust=False).mean()
    f["ema20_dist"] = (df["close"] - ema20) / ema20
    f["ema50_dist"] = (df["close"] - ema50) / ema50
    f["ema200_dist"] = (df["close"] - ema200) / ema200
    f["ema20_50"] = (ema20 - ema50) / ema50

    # ADX
    f["adx"] = compute_adx(df, 14)

    # Regime (one-hot)
    regime = detect_regimes(df)
    for r in ["HIGH_VOL", "LOW_VOL", "TREND_UP", "TREND_DOWN", "RANGE"]:
        f[f"regime_{r}"] = (regime == r).astype(int)

    # SMC
    bos = detect_bos(df)
    choch = detect_choch(df)
    fvg = detect_fvg(df)
    sweep = detect_liquidity_sweep(df)
    f["bos_up"] = bos["bos_up"].astype(int)
    f["bos_down"] = bos["bos_down"].astype(int)
    f["choch_up"] = choch["choch_up"].astype(int)
    f["choch_down"] = choch["choch_down"].astype(int)
    f["fvg_bull"] = fvg["fvg_bull"].astype(int)
    f["fvg_bear"] = fvg["fvg_bear"].astype(int)
    f["sweep_bull"] = sweep["sweep_bull"].astype(int)
    f["sweep_bear"] = sweep["sweep_bear"].astype(int)

    return f


def build_target(df: pd.DataFrame, horizon: int = 16) -> pd.Series:
    """
    Binary target: 1 if close[horizon] > close[now] else 0.
    """
    df = df.reset_index(drop=True)
    future_ret = df["close"].shift(-horizon) / df["close"] - 1
    return (future_ret > 0).astype(int)


if __name__ == "__main__":
    df = pd.read_csv("/root/autonomous_trading_lab/data/raw/bybit/SOL_USDT_USDT/15m.csv")
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    feats = build_features(df)
    print("Features shape:", feats.shape)
    print("Feature columns:", list(feats.columns))
    print("\nNaN count per column:")
    print(feats.isna().sum().sort_values(ascending=False).head(10))
