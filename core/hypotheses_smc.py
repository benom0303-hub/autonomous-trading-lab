"""
SMC-based hypotheses.
Each hypothesis combines BOS/CHoCH/FVG/Sweep + filters to reduce trade count.
"""
import pandas as pd
from core.hypotheses import HYPOTHESES, register
from core.smc_detectors import detect_bos, detect_choch, detect_fvg, detect_liquidity_sweep


@register("smc_bos_only", "BOS up -> LONG, BOS down -> SHORT", ["smc", "bos"])
def smc_bos_only(df):
    bos = detect_bos(df)
    sig = pd.Series(0, index=df.index)
    sig[bos["bos_up"]] = 1
    sig[bos["bos_down"]] = -1
    return sig


@register("smc_choch_only", "CHoCH up -> LONG, CHoCH down -> SHORT", ["smc", "choch"])
def smc_choch_only(df):
    choch = detect_choch(df)
    sig = pd.Series(0, index=df.index)
    sig[choch["choch_up"]] = 1
    sig[choch["choch_down"]] = -1
    return sig


@register("smc_bos_with_fvg", "BOS up + FVG bull -> LONG, BOS down + FVG bear -> SHORT", ["smc", "bos", "fvg"])
def smc_bos_with_fvg(df):
    bos = detect_bos(df)
    fvg = detect_fvg(df)
    sig = pd.Series(0, index=df.index)
    sig[bos["bos_up"] & fvg["fvg_bull"]] = 1
    sig[bos["bos_down"] & fvg["fvg_bear"]] = -1
    return sig


@register("smc_sweep_reversal", "Sweep bull -> LONG, Sweep bear -> SHORT", ["smc", "sweep"])
def smc_sweep_reversal(df):
    sw = detect_liquidity_sweep(df)
    sig = pd.Series(0, index=df.index)
    sig[sw["sweep_bull"]] = 1
    sig[sw["sweep_bear"]] = -1
    return sig


@register("smc_choch_with_fvg", "CHoCH up + FVG bull -> LONG, CHoCH down + FVG bear -> SHORT", ["smc", "choch", "fvg"])
def smc_choch_with_fvg(df):
    choch = detect_choch(df)
    fvg = detect_fvg(df)
    sig = pd.Series(0, index=df.index)
    sig[choch["choch_up"] & fvg["fvg_bull"]] = 1
    sig[choch["choch_down"] & fvg["fvg_bear"]] = -1
    return sig
