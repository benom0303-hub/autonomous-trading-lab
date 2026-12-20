import numpy as np
import pandas as pd
from dataclasses import dataclass
from typing import Optional


@dataclass
class MetricsResult:
    trade_count: int
    net_profit: float
    profit_factor: Optional[float]
    win_rate: float
    expectancy: float
    avg_win: float
    avg_loss: float
    avg_trade: float
    max_drawdown: float
    sharpe_ratio: Optional[float]
    sortino_ratio: Optional[float]
    calmar_ratio: Optional[float]
    avg_holding_time_hours: float
    fees: float
    slippage: float


def _safe_div(a: float, b: float) -> Optional[float]:
    if b == 0 or np.isnan(b):
        return None
    return a / b


def _build_equity_from_trades(trades: pd.DataFrame, initial: float = 10000.0) -> np.ndarray:
    if "balance_after" in trades.columns:
        return trades["balance_after"].astype(float).values
    pnl = trades["pnl"].astype(float).values if "pnl" in trades.columns else trades["profit"].astype(float).values
    return initial + np.cumsum(pnl)


def calculate_metrics(trades: pd.DataFrame, equity: Optional[pd.DataFrame] = None) -> MetricsResult:
    if trades is None or len(trades) == 0:
        return MetricsResult(0, 0.0, None, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, None, None, None, 0.0, 0.0, 0.0)

    pnl_col = "pnl" if "pnl" in trades.columns else "profit"
    trades = trades.copy()
    pnl = trades[pnl_col].astype(float)
    net_profit = float(pnl.sum())

    wins = pnl[pnl > 0]
    losses = pnl[pnl < 0]
    win_rate = float(len(wins) / len(pnl)) if len(pnl) else 0.0
    avg_win = float(wins.mean()) if len(wins) else 0.0
    avg_loss = float(losses.mean()) if len(losses) else 0.0
    expectancy = float(pnl.mean())

    gross_win = float(wins.sum()) if len(wins) else 0.0
    gross_loss = float(-losses.sum()) if len(losses) else 0.0
    profit_factor = _safe_div(gross_win, gross_loss)

    fees = float(trades["fees"].sum()) if "fees" in trades.columns else 0.0
    slippage = 0.0

    avg_holding_time_hours = 0.0
    if "entry_time" in trades.columns and "exit_time" in trades.columns:
        et = pd.to_datetime(trades["entry_time"])
        xt = pd.to_datetime(trades["exit_time"])
        avg_holding_time_hours = float((xt - et).dt.total_seconds().mean() / 3600.0)

    if equity is not None and "equity" in equity.columns and len(equity):
        eq = equity["equity"].astype(float).values
    else:
        eq = _build_equity_from_trades(trades)

    max_drawdown = 0.0
    sharpe = sortino = calmar = None
    if len(eq) >= 2:
        peak = np.maximum.accumulate(eq)
        dd = (eq - peak) / np.where(peak == 0, 1, peak)
        max_drawdown = float(dd.min() * 100)
        rets = np.diff(eq) / np.where(eq[:-1] == 0, 1, eq[:-1])
        if len(rets) > 1 and rets.std() > 0:
            sharpe = float(rets.mean() / rets.std() * np.sqrt(len(rets)))
            downside = rets[rets < 0]
            if len(downside) > 1 and downside.std() > 0:
                sortino = float(rets.mean() / downside.std() * np.sqrt(len(rets)))
        total_ret = (eq[-1] - eq[0]) / eq[0] if eq[0] else 0.0
        if max_drawdown < 0:
            calmar = float(total_ret / abs(max_drawdown / 100))

    return MetricsResult(
        trade_count=int(len(pnl)),
        net_profit=net_profit,
        profit_factor=profit_factor,
        win_rate=win_rate,
        expectancy=expectancy,
        avg_win=avg_win,
        avg_loss=avg_loss,
        avg_trade=expectancy,
        max_drawdown=max_drawdown,
        sharpe_ratio=sharpe,
        sortino_ratio=sortino,
        calmar_ratio=calmar,
        avg_holding_time_hours=avg_holding_time_hours,
        fees=fees,
        slippage=slippage,
    )


def bootstrap_pf_ci(pnl: pd.Series, n_boot: int = 2000, seed: int = 42) -> dict:
    rng = np.random.default_rng(seed)
    arr = pnl.astype(float).values
    if len(arr) < 10:
        return {"pf_ci_low": None, "pf_ci_high": None, "p_pf_le_1": None}
    pfs = []
    for _ in range(n_boot):
        s = rng.choice(arr, size=len(arr), replace=True)
        gw = s[s > 0].sum()
        gl = -s[s < 0].sum()
        if gl > 0:
            pfs.append(gw / gl)
        elif gw > 0:
            # все прибыльные — PF = inf, записываем большое число
            pfs.append(999.0)
        else:
            # все убыточные — PF = 0
            pfs.append(0.0)
    pfs = np.array(pfs)
    if len(pfs) == 0:
        return {"pf_ci_low": None, "pf_ci_high": None, "p_pf_le_1": None}
    return {
        "pf_ci_low": float(np.percentile(pfs, 2.5)),
        "pf_ci_high": float(np.percentile(pfs, 97.5)),
        "p_pf_le_1": float((pfs <= 1.0).mean()),
    }
