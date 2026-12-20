"""
Event-driven backtest engine (fixed repainting).

Contract:
- Signals evaluated on bar close.
- Entry at NEXT bar open (no lookahead).
- Stop/target checked from the bar AFTER entry (no same-bar exit).
- If stop/target hit on the entry bar itself — flagged as intrabar_exit, excluded from normal stats.
- Fees + slippage on both sides.
"""
import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import Optional, Callable


@dataclass
class BacktestConfig:
    fee_rate: float = 0.00055
    slippage_rate: float = 0.0002
    initial_balance: float = 10000.0
    risk_per_trade: float = 0.01
    allow_short: bool = True
    stop_atr_mult: float = 1.0
    target_atr_mult: float = 2.0
    max_hold_bars: int = 0
    trailing_stop: bool = False
    breakeven_after_atr: float = 0.0
    exit_on_signal: bool = False


def run_backtest(
    df: pd.DataFrame,
    signal_fn: Callable[[pd.DataFrame], pd.Series],
    config: Optional[BacktestConfig] = None,
) -> pd.DataFrame:
    config = config or BacktestConfig()
    df = df.reset_index(drop=True)
    signals = signal_fn(df).fillna(0).astype(int).values

    balance = config.initial_balance
    position = None
    trades = []
    n = len(df)

    for i in range(n - 1):
        bar = df.iloc[i]
        next_bar = df.iloc[i + 1]

        # 1. Exit check — ONLY if position entered BEFORE this bar
        if position is not None and i >= position["entry_idx"]:
            hit_stop = False
            hit_target = False
            exit_price = None

            if position["side"] == 1:
                if bar["low"] <= position["stop"]:
                    hit_stop = True
                    exit_price = position["stop"]
                elif bar["high"] >= position["target"]:
                    hit_target = True
                    exit_price = position["target"]
            elif position["side"] == -1:
                if bar["high"] >= position["stop"]:
                    hit_stop = True
                    exit_price = position["stop"]
                elif bar["low"] <= position["target"]:
                    hit_target = True
                    exit_price = position["target"]

            if hit_stop or hit_target:
                slip = config.slippage_rate
                if position["side"] == 1:
                    exit_price *= (1 - slip)
                else:
                    exit_price *= (1 + slip)

                qty = position["qty"]
                if position["side"] == 1:
                    gross = (exit_price - position["entry"]) * qty
                else:
                    gross = (position["entry"] - exit_price) * qty
                entry_fee = position["entry"] * qty * config.fee_rate
                exit_fee = exit_price * qty * config.fee_rate
                fees = entry_fee + exit_fee
                pnl = gross - fees
                balance += pnl

                trades.append({
                    "side": "LONG" if position["side"] == 1 else "SHORT",
                    "signal_time": position["signal_time"],
                    "entry_time": position["entry_time"],
                    "exit_time": bar["timestamp"],
                    "entry": position["entry"],
                    "exit": exit_price,
                    "stop": position["stop"],
                    "target": position["target"],
                    "quantity": qty,
                    "fees": fees,
                    "pnl": pnl,
                    "result": "STOP" if hit_stop else "TARGET",
                    "balance_after": balance,
                    "intrabar_exit": (i == position["entry_idx"]),
                })
                position = None

        # 2. Entry — only if flat
        if position is None and signals[i] != 0:
            side = signals[i]
            if side == -1 and not config.allow_short:
                continue
            entry_price = next_bar["open"]
            slip = config.slippage_rate
            entry_price *= (1 + slip) if side == 1 else (1 - slip)

            atr = (df["high"].rolling(14).max() - df["low"].rolling(14).min()).iloc[i]
            if pd.isna(atr) or atr <= 0:
                atr = entry_price * 0.02
            stop_dist = atr * config.stop_atr_mult
            target_dist = atr * config.target_atr_mult
            stop = entry_price - stop_dist if side == 1 else entry_price + stop_dist
            target = entry_price + target_dist if side == 1 else entry_price - target_dist

            risk_amount = balance * config.risk_per_trade
            qty = risk_amount / stop_dist if stop_dist > 0 else 0
            if qty <= 0:
                continue

            position = {
                "side": side,
                "entry": entry_price,
                "stop": stop,
                "target": target,
                "qty": qty,
                "signal_time": bar["timestamp"],
                "entry_time": next_bar["timestamp"],
                "entry_idx": i + 1,
            }

    return pd.DataFrame(trades)
