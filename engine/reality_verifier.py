"""
v4.0 Phase 1 — Market Reality Verifier (현실 마찰 비용 검증기)

Single source of truth for retail US ETF trading friction assumptions and
Gross vs. Net performance audits across:
  1) 40-Year Strategy Survival Battle (`engine/v7_40yr_strategy_battle.py`)
  2) 13-Expert AI League & By-finger Attribution (`engine/expert_league.py`, `engine/render_sections_v39d.py`)

Strictly Read-Only Simulation Audit (Principle 2: Facts vs Assumptions, Principle 4: Zero auto-execution).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple
import numpy as np

# Transparent retail US ETF friction assumptions (Korean retail brokerage realistic baseline)
# - Commission: 0.07% one-way (7 bps)
# - 1x ETF (QQQ, SCHD) bid-ask spread + slippage: 0.03% one-way (3 bps) -> 0.10% one-way / 0.20% round-trip
# - 2x/3x ETF (QLD, TQQQ) spread + volatility impact: 0.08% one-way (8 bps) -> 0.15% one-way / 0.30% round-trip
# - Cash / MMF leg: 0.00% trading cost (only risky ETF legs incur brokerage + spread friction)
ONE_WAY_COST_1X = 0.0010   # 10 bps = 0.10%
ONE_WAY_COST_LEV = 0.0015  # 15 bps = 0.15%
ROUND_TRIP_COST_1X = ONE_WAY_COST_1X * 2.0    # 0.20%
ROUND_TRIP_COST_LEV = ONE_WAY_COST_LEV * 2.0  # 0.30%

FRICTION_ASSUMPTIONS: Dict[str, object] = {
    "model_name": "Market Reality Verifier v1 (US ETF Retail)",
    "commission_one_way_pct": 0.07,
    "slippage_1x_one_way_pct": 0.03,
    "slippage_lev_one_way_pct": 0.08,
    "round_trip_1x_pct": 0.20,
    "round_trip_lev_pct": 0.30,
    "tax_note": "미국 ETF 거래세 0% · 연간 실현 양도차익 250만원 초과분 22% 양도소득세는 별도(매매 마찰비용과 분리)",
    "badge": "SIMULATION · 실전 마찰 차감 가정",
}


def compute_weight_friction_series(
    weights: np.ndarray,
) -> Tuple[np.ndarray, np.ndarray, int]:
    """
    Compute daily one-way trading friction & portfolio turnover from a (N, 5) weight matrix.
    Columns: [w_qqq, w_qld, w_tqqq, w_schd, w_cash], each row summing to ~1.0.

    Returns:
      - daily_cost: (N,) fractional return deduction on day i when target weights shift from i-1 to i
      - daily_turnover: (N,) one-way portfolio turnover = 0.5 * sum(|w[i] - w[i-1]|)
      - rebalance_events: count of trading days with >= 1.0% one-way portfolio shift
    """
    n = len(weights)
    daily_cost = np.zeros(n, dtype=float)
    daily_turnover = np.zeros(n, dtype=float)
    if n <= 1:
        return daily_cost, daily_turnover, 0

    dw = np.abs(np.diff(weights, axis=0))  # shape (n-1, 5)
    # Columns 0 (QQQ) and 3 (SCHD) are 1x ETFs; columns 1 (QLD) and 2 (TQQQ) are 2x/3x ETFs; col 4 is cash
    cost_step = (dw[:, 0] + dw[:, 3]) * ONE_WAY_COST_1X + (dw[:, 1] + dw[:, 2]) * ONE_WAY_COST_LEV
    turn_step = 0.5 * np.sum(dw, axis=1)

    daily_cost[1:] = cost_step
    daily_turnover[1:] = turn_step
    rebalance_events = int(np.sum(turn_step >= 0.01))
    return daily_cost, daily_turnover, rebalance_events


def deposit_entry_cost(w_row: np.ndarray) -> float:
    """One-way entry friction fraction for a fresh monthly DCA deposit allocated by w_row."""
    return float((w_row[0] + w_row[3]) * ONE_WAY_COST_1X + (w_row[1] + w_row[2]) * ONE_WAY_COST_LEV)


def classify_battle_reality(friction_drag_pct: float, annual_turnover_pct: float) -> Tuple[str, str]:
    """Classify a 40-year strategy's resilience to real-world trading friction."""
    if friction_drag_pct >= 25.0 or annual_turnover_pct >= 500.0:
        return "🔴 과매매 잠식", "high_drag"
    if friction_drag_pct >= 10.0 or annual_turnover_pct >= 200.0:
        return "🟡 마찰 주의", "mid_drag"
    return "🟢 실전 견고", "robust"


def audit_5d_trades(
    trade_rets: List[float],
    round_trip_cost: float = ROUND_TRIP_COST_1X,
) -> Dict[str, Optional[float]]:
    """
    Audit non-overlapping 5D QQQ simulated trades with round-trip brokerage + slippage friction.
    """
    trades_5d = int(len(trade_rets))
    if trades_5d <= 0:
        return {
            "trades_5d": 0,
            "win_rate_5d_pct": None,
            "net_win_rate_5d_pct": None,
            "closed_pnl_pct": 0.0,
            "net_closed_pnl_pct": 0.0,
            "friction_drag_pct": 0.0,
            "best_trade_pct": None,
            "worst_trade_pct": None,
            "reality_status": "대기",
        }

    gross_arr = np.asarray(trade_rets, dtype=float)
    net_arr = gross_arr - float(round_trip_cost)

    gross_win = round(float(np.mean(gross_arr > 0.0) * 100.0), 1)
    net_win = round(float(np.mean(net_arr > 0.0) * 100.0), 1)
    gross_pnl = round(float((np.prod(1.0 + gross_arr) - 1.0) * 100.0), 1)
    net_pnl = round(float((np.prod(1.0 + net_arr) - 1.0) * 100.0), 1)
    drag_pp = round(float(gross_pnl - net_pnl), 1)

    if net_pnl > 0.0:
        r_status = "🟢 실전 흑자"
    elif gross_pnl > 0.0 >= net_pnl:
        r_status = "🟡 마찰 반전"
    else:
        r_status = "🔴 손실"

    return {
        "trades_5d": trades_5d,
        "win_rate_5d_pct": gross_win,
        "net_win_rate_5d_pct": net_win,
        "closed_pnl_pct": gross_pnl,
        "net_closed_pnl_pct": net_pnl,
        "friction_drag_pct": drag_pp,
        "best_trade_pct": round(float(np.max(gross_arr) * 100.0), 1),
        "worst_trade_pct": round(float(np.min(gross_arr) * 100.0), 1),
        "reality_status": r_status,
    }


def estimate_net_pnl_from_summary(
    closed_pnl_pct: Optional[float],
    trades_5d: Optional[int],
    round_trip_cost: float = ROUND_TRIP_COST_1X,
) -> Tuple[Optional[float], Optional[float], str]:
    """
    Fallback estimator for UI rendering when state/expert_league.json predates v4.0.0:
    approximates net compound PnL from gross compound PnL and trade count using (1 - c)^N.
    """
    if closed_pnl_pct is None or trades_5d is None:
        return None, None, "대기"
    n_tr = max(0, int(trades_5d))
    gross_mult = 1.0 + float(closed_pnl_pct) / 100.0
    net_mult = gross_mult * ((1.0 - float(round_trip_cost)) ** n_tr)
    net_pnl = round((net_mult - 1.0) * 100.0, 1)
    drag_pp = round(float(closed_pnl_pct) - net_pnl, 1)
    if net_pnl > 0.0:
        st = "🟢 실전 흑자"
    elif float(closed_pnl_pct) > 0.0 >= net_pnl:
        st = "🟡 마찰 반전"
    else:
        st = "🔴 손실"
    return net_pnl, drag_pp, st
