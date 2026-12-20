"""
Multi-timeframe hypotheses.
HTF (15m) structure + LTF (5m) entry.
"""
import pandas as pd
import numpy as np
from core.smc_detectors import detect_bos, detect_choch, detect_fvg, detect_liquidity_sweep


def mtf_bos_fvg(df_ltf: pd.DataFrame, htf_signal: np.ndarray) -> pd.Series:
    """
    15m BOS up + 5m FVG bull -> LONG
    15m BOS down + 5m FVG bear -> SHORT
    """
    fvg = detect_fvg(df_ltf)
    sig = pd.Series(0, index=df_ltf.index)
    sig[(htf_signal == 1) & fvg["fvg_bull"]] = 1
    sig[(htf_signal == -1) & fvg["fvg_bear"]] = -1
    return sig


def mtf_choch_sweep(df_ltf: pd.DataFrame, htf_signal: np.ndarray) -> pd.Series:
    """
    15m CHoCH up + 5m sweep bull -> LONG
    """
    sw = detect_liquidity_sweep(df_ltf)
    sig = pd.Series(0, index=df_ltf.index)
    sig[(htf_signal == 1) & sw["sweep_bull"]] = 1
    sig[(htf_signal == -1) & sw["sweep_bear"]] = -1
    return sig


def mtf_bos_only(df_ltf: pd.DataFrame, htf_signal: np.ndarray) -> pd.Series:
    """
    Pure HTF BOS signal on LTF bars (no LTF confirmation).
    """
    sig = pd.Series(0, index=df_ltf.index)
    sig[htf_signal == 1] = 1
    sig[htf_signal == -1] = -1
    return sig


def mtf_choch_only(df_ltf: pd.DataFrame, htf_signal: np.ndarray) -> pd.Series:
    """Pure HTF CHoCH signal on LTF bars."""
    sig = pd.Series(0, index=df_ltf.index)
    sig[htf_signal == 1] = 1
    sig[htf_signal == -1] = -1
    return sig
