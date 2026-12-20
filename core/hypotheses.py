"""
Hypothesis registry. Each hypothesis is a signal_fn(df) -> Series in {-1, 0, +1}.
No future data. All rolling windows shifted where needed.
"""
import pandas as pd
import numpy as np

HYPOTHESES = {}


def register(name, description, tags):
    def deco(fn):
        HYPOTHESES[name] = {"fn": fn, "description": description, "tags": tags}
        return fn
    return deco


# 1. Trend Following — EMA crossover
@register("trend_following_ema", "EMA20 crosses EMA50", ["trend"])
def trend_following_ema(df):
    ema20 = df["close"].ewm(span=20, adjust=False).mean()
    ema50 = df["close"].ewm(span=50, adjust=False).mean()
    sig = pd.Series(0, index=df.index)
    sig[(ema20 > ema50) & (ema20.shift(1) <= ema50.shift(1))] = 1
    sig[(ema20 < ema50) & (ema20.shift(1) >= ema50.shift(1))] = -1
    return sig


# 2. Mean Reversion — Bollinger Z-score
@register("mean_reversion_bollinger", "Close below lower band -> LONG, above upper -> SHORT", ["mean_reversion"])
def mean_reversion_bollinger(df):
    ma = df["close"].rolling(20).mean()
    sd = df["close"].rolling(20).std()
    z = (df["close"] - ma) / sd
    sig = pd.Series(0, index=df.index)
    sig[z < -2] = 1
    sig[z > 2] = -1
    return sig


# 3. Momentum — Rate of Change
@register("momentum_roc", "ROC(10) > 2% -> LONG, < -2% -> SHORT", ["momentum"])
def momentum_roc(df):
    roc = df["close"].pct_change(10)
    sig = pd.Series(0, index=df.index)
    sig[roc > 0.02] = 1
    sig[roc < -0.02] = -1
    return sig


# 4. Breakout — Donchian
@register("breakout_donchian", "Close breaks 20-bar high/low", ["breakout"])
def breakout_donchian(df):
    hh = df["high"].rolling(20).max().shift(1)
    ll = df["low"].rolling(20).min().shift(1)
    sig = pd.Series(0, index=df.index)
    sig[df["close"] > hh] = 1
    sig[df["close"] < ll] = -1
    return sig


# 5. Volatility Expansion — ATR ratio
@register("volatility_expansion", "ATR(5)/ATR(20) > 1.5 + direction by close", ["volatility"])
def volatility_expansion(df):
    tr = pd.concat([
        df["high"] - df["low"],
        (df["high"] - df["close"].shift(1)).abs(),
        (df["low"] - df["close"].shift(1)).abs(),
    ], axis=1).max(axis=1)
    atr5 = tr.rolling(5).mean()
    atr20 = tr.rolling(20).mean()
    ratio = atr5 / atr20
    sig = pd.Series(0, index=df.index)
    bull = (ratio > 1.5) & (df["close"] > df["close"].shift(1))
    bear = (ratio > 1.5) & (df["close"] < df["close"].shift(1))
    sig[bull] = 1
    sig[bear] = -1
    return sig


def get(name: str):
    return HYPOTHESES[name]


def list_all():
    return list(HYPOTHESES.keys())
