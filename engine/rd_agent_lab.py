"""
v4.7.0 — RD-Agent Independent Quant Hypothesis Lab (독립 가설 실험실)
- Completely isolated from production trading/briefing engines (read-only research sandbox).
- Tests 6 structured macro/technical factor hypotheses on QQQ 5D forward direction using:
    1) CPCV 15-Fold Purged Cross-Validation (C(6,2), purge=6d, embargo=6d, PBO <= 45% gate)
    2) Market Reality Verifier (0.20% round-trip friction -> net 5D PnL > 0% gate)
- Persists transparent PASS / REJECT audit ledger to state/rd_agent_lab.json.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from itertools import combinations
from pathlib import Path
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import DATA_DIR, STATE_DIR, TERMINAL_VERSION  # noqa: E402
from features_and_labels import build_macro_features, build_target_features_and_labels  # noqa: E402
from pipeline_utils import write_json_atomic  # noqa: E402
from reality_verifier import ROUND_TRIP_COST_1X, audit_5d_trades  # noqa: E402

warnings.filterwarnings("ignore")

KST = timezone(timedelta(hours=9))
OUT_PATH = STATE_DIR / "rd_agent_lab.json"

HYPOTHESIS_SPECS = [
    {
        "id": "H1_TS_MOM_VOL",
        "name": "시계열 모멘텀 · 변동성 정규화 (#76)",
        "patterns": ("tgt_ret_", "tgt_vol", "tgt_dist_ma"),
        "C": 0.25,
    },
    {
        "id": "H2_VIX_CREDIT",
        "name": "VIX 공포 + 신용스프레드 역발상",
        "patterns": ("vix_", "hy_oas", "tgt_dd_"),
        "C": 0.20,
    },
    {
        "id": "H3_COPPER_RATE",
        "name": "구리/금 경기선행 + 금리차 필터",
        "patterns": ("copper", "gold", "yc_10y2y", "rate", "dxy"),
        "C": 0.25,
    },
    {
        "id": "H4_RSI_MEAN_REV",
        "name": "RSI 과매도 + 이격도 평균회귀",
        "patterns": ("tgt_rsi", "tgt_dist_ma", "tgt_dd_"),
        "C": 0.30,
    },
    {
        "id": "H5_MACRO_GROWTH",
        "name": "글로벌 거시 성장·원자재 융합",
        "patterns": ("macro_growth", "oil", "copper", "dxy", "vix_"),
        "C": 0.20,
    },
    {
        "id": "H6_DEFENSIVE_TREND",
        "name": "200일 추세 + 저변동성 방어 결합",
        "patterns": ("tgt_dist_ma", "tgt_vol", "vix_", "hy_oas"),
        "C": 0.15,
    },
]


def _evaluate_hypothesis_cpcv_and_friction(
    X: pd.DataFrame,
    y_5d: pd.Series,
    ret_5d: pd.Series,
    cols: list[str],
    reg_c: float,
) -> dict:
    n_total = len(X)
    win_start = max(200, n_total - 755)
    win_end = n_total - 5
    idx_arr = np.arange(win_start, win_end)
    blocks = np.array_split(idx_arr, 6)
    y_vals = y_5d.values
    r_vals = ret_5d.values

    fold_bss = []
    oos_probs = np.full(n_total, np.nan)

    for test_ids in combinations(range(6), 2):
        test_mask = np.zeros(n_total, dtype=bool)
        excl_mask = np.zeros(n_total, dtype=bool)
        for bi in test_ids:
            b_idx = blocks[bi]
            if len(b_idx) == 0:
                continue
            b0, b1 = int(b_idx[0]), int(b_idx[-1])
            test_mask[b0 : b1 + 1] = True
            excl_mask[max(win_start, b0 - 6) : min(win_end, b1 + 7)] = True

        train_mask = np.zeros(n_total, dtype=bool)
        train_mask[win_start:win_end] = True
        train_mask &= ~excl_mask
        train_mask &= ~np.isnan(y_vals)
        valid_test = test_mask & (~np.isnan(y_vals))
        if train_mask.sum() < 160 or valid_test.sum() < 30:
            continue

        model = Pipeline([
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("clf", LogisticRegression(C=reg_c, max_iter=250)),
        ])
        try:
            model.fit(X.iloc[train_mask][cols], y_vals[train_mask].astype(int))
            p_te = np.clip(model.predict_proba(X.iloc[valid_test][cols])[:, 1], 0.12, 0.88)
            y_te = y_vals[valid_test]
            brier = float(np.mean((p_te - y_te) ** 2))
            bss = ((0.25 - brier) / 0.25) * 100.0
            fold_bss.append(round(bss, 2))
            # Store latest fold OOS probability estimates for friction audit
            if test_ids == (4, 5):
                oos_probs[valid_test] = p_te
        except Exception:
            continue

    if not fold_bss:
        return {"folds": 0, "mean_bss": -99.0, "pbo_pct": 100.0, "net_pnl_pct": 0.0, "passed": False, "reason": "표본 부족"}

    mean_bss = round(float(np.mean(fold_bss)), 2)
    pbo_pct = round(float(np.mean([b <= 0.0 for b in fold_bss]) * 100.0), 1)

    # Audit non-overlapping 5D trades on the last 2 blocks (pure OOS) with 0.20% round-trip friction
    trade_rets = []
    for i in range(win_start, win_end, 5):
        if not np.isnan(oos_probs[i]) and not np.isnan(r_vals[i]) and oos_probs[i] >= 0.52:
            trade_rets.append(float(r_vals[i]))
    rv = audit_5d_trades(trade_rets, ROUND_TRIP_COST_1X)
    net_pnl = float(rv.get("net_closed_pnl_pct") or 0.0)
    trades_n = int(rv.get("trades_5d") or 0)

    passed = bool(pbo_pct <= 45.0 and mean_bss > 0.0 and net_pnl > 0.0 and trades_n >= 5)
    if passed:
        reason = "CPCV·마찰 검증 통과 (후보 승격 가능)"
    elif pbo_pct > 45.0 or mean_bss <= 0.0:
        reason = f"CPCV 과적합 탈락 (PBO {pbo_pct}% · BSS {mean_bss})"
    elif trades_n < 5:
        reason = f"신호 표본 부족 ({trades_n}회)"
    else:
        reason = f"실전 마찰 차감 후 적자 ({net_pnl:+.1f}%)"

    return {
        "folds": len(fold_bss),
        "mean_bss": mean_bss,
        "pbo_pct": pbo_pct,
        "trades_5d": trades_n,
        "net_pnl_pct": net_pnl,
        "passed": passed,
        "reason": reason,
    }


def run_rd_agent_lab(df: pd.DataFrame = None, save_state: bool = True) -> dict:
    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    if df is None:
        df = pd.read_parquet(DATA_DIR / "market_data.parquet")

    macro_feats = build_macro_features(df)
    X_qqq, _ = build_target_features_and_labels(df, macro_feats, "QQQ")
    qqq_close = df["QQQ"].ffill()
    ret_5d = qqq_close.shift(-5) / qqq_close - 1.0
    y_5d = (ret_5d > 0).astype(float)
    y_5d[ret_5d.isna()] = np.nan

    results = []
    for spec in HYPOTHESIS_SPECS:
        cols = [c for c in X_qqq.columns if any(p in c for p in spec["patterns"])]
        if len(cols) < 3:
            cols = list(X_qqq.columns[: min(12, X_qqq.shape[1])])
        ev = _evaluate_hypothesis_cpcv_and_friction(X_qqq, y_5d, ret_5d, cols, spec["C"])
        results.append({
            "id": spec["id"],
            "name": spec["name"],
            "feature_count": len(cols),
            **ev,
        })

    results.sort(key=lambda x: (x["passed"], x["mean_bss"], x["net_pnl_pct"]), reverse=True)
    passed_cnt = sum(1 for r in results if r["passed"])

    payload = {
        "schema_version": "1.0",
        "patch_version": TERMINAL_VERSION,
        "updated_at": now_kst,
        "tested_count": len(results),
        "passed_count": passed_cnt,
        "rejected_count": len(results) - passed_cnt,
        "gate_rule": "CPCV 15폴드 PBO ≤ 45% · 평균 BSS > 0 · 0.20% 왕복 마찰 차감 Net PnL > 0%",
        "hypotheses": results,
    }
    if save_state:
        write_json_atomic(OUT_PATH, payload)
    print(f"[RD-AGENT LAB {TERMINAL_VERSION}] Tested {len(results)} hypotheses -> Passed {passed_cnt} / Rejected {len(results) - passed_cnt}", flush=True)
    return payload


if __name__ == "__main__":
    run_rd_agent_lab()
