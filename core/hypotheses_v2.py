"""
Additional hypotheses from LLM analysis (reports/llm_analysis.json).
"""
import pandas as pd
from core.hypotheses import HYPOTHESES, register


@register("volatility_regime_mean_reversion", "Mean reversion after volatility compression with ADX filter", ["llm", "mean_reversion", "volatility"])
def volatility_regime_mean_reversion(df):
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    atr14 = tr.rolling(14).mean()
    atr_pct = atr14.rolling(100).apply(lambda x: (x < x.iloc[-1]).mean() if len(x) else 0, raw=False)
    # ADX proxy: use simple directional movement
    up = df["high"].diff()
    dn = -df["low"].diff()
    plus_dm = up.where((up > dn) & (up > 0), 0.0)
    minus_dm = dn.where((dn > up) & (dn > 0), 0.0)
    atr_safe = atr14.replace(0, 1e-9)
    plus_di = 100 * plus_dm.rolling(14).mean() / atr_safe
    minus_di = 100 * minus_dm.rolling(14).mean() / atr_safe
    dx = (plus_di - minus_di).abs() / (plus_di + minus_di + 1e-9) * 100
    adx = dx.rolling(14).mean()

    don_hi = df["high"].rolling(20).max().shift(1)
    don_lo = df["low"].rolling(20).min().shift(1)

    sig = pd.Series(0, index=df.index)
    # condition: low vol + ADX < 25 + breakout against previous impulse
    low_vol = atr_pct < 0.2
    sig[low_vol & (adx < 25) & (df["close"] > don_hi)] = 1
    sig[low_vol & (adx < 25) & (df["close"] < don_lo)] = -1
    return sig


@register("donchian_trend_filter_breakout", "Donchian(55) breakout with EMA(200) trend filter", ["llm", "breakout", "trend"])
def donchian_trend_filter_breakout(df):
    don_hi = df["high"].rolling(55).max().shift(1)
    don_lo = df["low"].rolling(55).min().shift(1)
    ema200 = df["close"].ewm(span=200, adjust=False).mean()
    sig = pd.Series(0, index=df.index)
    sig[(df["close"] > don_hi) & (df["close"] > ema200)] = 1
    sig[(df["close"] < don_lo) & (df["close"] < ema200)] = -1
    return sig
