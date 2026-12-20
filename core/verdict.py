"""
Formal verdict rules (ТЗ раздел 5 + 12).
"""
from typing import Tuple, Optional


def compute_verdict(
    trade_count: int,
    profit_factor: Optional[float],
    pf_ci_low: Optional[float],
    p_pf_le_1: Optional[float],
    max_drawdown_pct: float,
    bias_issues: list,
    oos_pf: Optional[float] = None,
) -> Tuple[str, str]:
    """
    Returns (verdict, reason).
    Verdicts:
      INSUFFICIENT_DATA — мало сделок
      REJECTED          — edge не подтверждён / есть bias
      VALIDATION_PENDING — нужно проверить OOS и bias
      VALIDATED         — прошло всё
    """
    reasons = []

    if bias_issues:
        reasons.append(f"bias issues: {', '.join(bias_issues[:3])}")

    if trade_count < 30:
        reasons.append(f"too few trades ({trade_count} < 30)")
        return "INSUFFICIENT_DATA", "; ".join(reasons)

    if profit_factor is None:
        reasons.append("profit_factor is None")
        return "REJECTED", "; ".join(reasons)

    if pf_ci_low is None or p_pf_le_1 is None:
        reasons.append("bootstrap CI unavailable")
        return "REJECTED", "; ".join(reasons)

    if pf_ci_low < 1.0:
        reasons.append(f"PF CI lower bound = {pf_ci_low:.3f} < 1.0")
        return "REJECTED", "; ".join(reasons)

    if p_pf_le_1 > 0.5:
        reasons.append(f"P(PF ≤ 1) = {p_pf_le_1:.3f} > 0.5")
        return "REJECTED", "; ".join(reasons)

    if max_drawdown_pct < -30:
        reasons.append(f"max drawdown {max_drawdown_pct:.1f}% < -30%")
        return "REJECTED", "; ".join(reasons)

    if oos_pf is not None and oos_pf < 1.0:
        reasons.append(f"OOS PF {oos_pf:.3f} < 1.0")
        return "REJECTED", "; ".join(reasons)

    if oos_pf is None:
        reasons.append("OOS check pending")
        return "VALIDATION_PENDING", "; ".join(reasons)

    return "VALIDATED", "all formal criteria passed"
