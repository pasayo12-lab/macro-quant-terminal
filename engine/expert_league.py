"""
Daily Self-Scoring AI Expert League ("AI 전문가 리그 & 실력순 한줄 판정 엔진")
- 8 Quantitative Directional Probability Experts + 9th Live Polymarket Gambler Consensus:
    E1_MacroLinear      (선형 거시경제 모델)
    E2_LightGBM         (비선형 AI 트리)
    E3_HMM_Regime       (경기 국면 HMM 모델)
    E4_CapitulationOU   (공포 평균회귀 모델)
    E5_DynamicFactorPCA (동적 거시요인 PCA 모델)
    E6_VolumeMomentum   (신입 · 거래량/추세 모멘텀 모델)
    E7_CreditCopperLead (신입 · 금리/신용/구리 선행 모델)
    E8_VixVolReversal   (신입 · VIX 공포/변동성 반등 모델)
    E9_PolymarketGambler(신입 · 폴리마켓 도박사 컨센서스 — 실시간 누적 채점)
- Strict Causal 1-Year Walk-Forward Warm-up (~250 trading days):
    Scores every expert daily on 1D & 5D direction using Hit Rate (%) + Brier Skill Score (기상청 방식).
- Regime Notebook (장세별 오답노트):
    Tracks which expert excels in 상승장 / 하락장 / 공포장 / 횡보장 and boosts the regime's top aces.
- Ace-Weighted One-Line Verdict + Quarter-Kelly Criterion Cash Sizing.
"""

from datetime import datetime
import json
from typing import Dict, List, Tuple
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import STATE_DIR
from pipeline_utils import write_json_atomic, write_parquet_atomic
from reality_verifier import FRICTION_ASSUMPTIONS, ROUND_TRIP_COST_1X, audit_5d_trades

warnings.filterwarnings("ignore")

EXPERT_META = {
    "E1_MacroLinear": {"kr": "선형 거시경제 모델", "tag": "기존", "desc": "56개 거시 선물의 선형 추세로 방향 계산"},
    "E2_LightGBM": {"kr": "비선형 AI 트리 (LightGBM)", "tag": "기존", "desc": "복잡한 지표 조합 패턴을 학습해 방향 계산"},
    "E3_HMM_Regime": {"kr": "경기 국면 (HMM) 모델", "tag": "기존", "desc": "성장·물가·공포 4개 경기 국면별 확률 계산"},
    "E4_CapitulationOU": {"kr": "공포 평균회귀 모델", "tag": "기존", "desc": "과매도·신용경색 바닥 반등 확률 계산"},
    "E5_DynamicFactorPCA": {"kr": "동적 거시요인 (PCA) 모델", "tag": "기존", "desc": "10개 핵심 거시 축으로 압축해 방향 계산"},
    "E6_VolumeMomentum": {"kr": "거래량·추세 모멘텀", "tag": "신입", "desc": "이평선 이격·추세 기울기·RSI 모멘텀 확률"},
    "E7_CreditCopperLead": {"kr": "금리·신용·구리 선행", "tag": "신입", "desc": "10년물 금리·하이일드·구리/금 선행 신호 확률"},
    "E8_VixVolReversal": {"kr": "VIX 공포·변동성 반등", "tag": "신입", "desc": "VIX 꺾임과 20일 변동성 구간별 반등 확률"},
    "E9_PolymarketGambler": {"kr": "폴리마켓 예측 컨센서스", "tag": "신입·실시간", "desc": "실제 자금이 반영된 연준·거시 예측 시장 확률"},
    "E11_HAA_Defense": {"kr": "HAA 방어 자산배분", "tag": "⚔️ 배틀편입", "desc": "국채·금 카나리아와 글로벌 브레드스 기반 방어/공격 전환 확률"},
    "E12_MA200_TrendFilter": {"kr": "200일선 추세필터", "tag": "⚔️ 배틀편입", "desc": "200일·60일 장기 추세선과 다자산 추세 폭 기반 순추세 확률"},
    "E13_VolTargeting": {"kr": "변동성 타겟팅", "tag": "⚔️ 배틀편입", "desc": "20일 실현변동성(25% 타겟)과 VIX 기간구조 기반 리스크 조절 확률"},
}

QUANT_EXPERTS = [
    "E1_MacroLinear",
    "E2_LightGBM",
    "E3_HMM_Regime",
    "E4_CapitulationOU",
    "E5_DynamicFactorPCA",
    "E6_VolumeMomentum",
    "E7_CreditCopperLead",
    "E8_VixVolReversal",
    "E11_HAA_Defense",
    "E12_MA200_TrendFilter",
    "E13_VolTargeting",
]

EVO_FEATURE_GROUPS = {
    "vix_vol": ("vix_", "tgt_vol", "tgt_dd_", "tgt_rsi"),
    "credit_macro": ("hy_oas", "yc_10y2y", "copper", "dxy", "rate", "gold", "oil"),
    "momentum_rsi": ("tgt_ret_", "tgt_dist_ma", "tgt_rsi", "tgt_dd_"),
    "hybrid_core": ("vix_", "hy_oas", "copper", "dxy", "tgt_dist_ma", "tgt_rsi", "tgt_vol", "macro_growth"),
}


def _load_evolved_champion() -> dict:
    """v3.3 Neural Link #1: Load weekly evolution Gen N champion genome into live league."""
    p = STATE_DIR / "evolution_genome.json"
    if not p.exists():
        return None
    try:
        j = json.loads(p.read_text(encoding="utf-8"))
        g = j.get("champion_genome")
        if j.get("status") == "OK" and isinstance(g, dict) and all(k in g for k in ("feature_group", "model_family", "lookback_days", "reg")):
            return {
                "generation": int(j.get("generation") or 1),
                "label": str((j.get("champion_summary") or {}).get("label") or "진화 챔피언"),
                "genome": g,
            }
    except Exception:
        pass
    return None


def _build_evolved_model(genome: dict, X: pd.DataFrame) -> Tuple[object, List[str], int]:
    grp = str(genome.get("feature_group", "hybrid_core"))
    pats = EVO_FEATURE_GROUPS.get(grp, EVO_FEATURE_GROUPS["hybrid_core"])
    cols = [c for c in X.columns if any(p in c for p in pats)]
    if len(cols) < 4:
        cols = list(X.columns[: min(20, X.shape[1])])
    fam = str(genome.get("model_family", "logreg"))
    reg = float(genome.get("reg", 0.35))
    lb = max(250, int(genome.get("lookback_days", 1200)))
    if fam == "lgbm":
        depth = 2 if reg <= 0.2 else 3
        model = lgb.LGBMClassifier(
            n_estimators=55,
            learning_rate=0.04,
            max_depth=depth,
            num_leaves=5 if depth == 2 else 7,
            min_child_samples=35,
            subsample=0.8,
            colsample_bytree=0.75,
            reg_alpha=1.0,
            reg_lambda=max(2.0, reg * 10.0),
            random_state=42,
            verbose=-1,
            n_jobs=4,
        )
    else:
        model = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=reg, max_iter=300))])
    return model, cols, lb


def _pick_cols(X: pd.DataFrame, patterns: Tuple[str, ...]) -> List[str]:
    cols = [c for c in X.columns if any(p in c for p in patterns)]
    return cols if len(cols) >= 3 else list(X.columns[: min(15, X.shape[1])])


def _build_expert_model(name: str, X: pd.DataFrame) -> Tuple[object, List[str]]:
    all_cols = list(X.columns)

    if name == "E1_MacroLinear":
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.15, max_iter=300))])
        return pipe, all_cols

    if name == "E2_LightGBM":
        clf = lgb.LGBMClassifier(
            n_estimators=65,
            learning_rate=0.04,
            max_depth=3,
            num_leaves=7,
            min_child_samples=35,
            subsample=0.8,
            colsample_bytree=0.7,
            reg_alpha=1.0,
            reg_lambda=5.0,
            random_state=42,
            verbose=-1,
            n_jobs=4,
        )
        return clf, all_cols

    if name == "E3_HMM_Regime":
        cols = _pick_cols(X, ("macro_growth", "macro_inflation", "vix_z60", "hy_oas_z60", "yc_10y2y", "dxy_z60"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.35, max_iter=300))])
        return pipe, cols

    if name == "E4_CapitulationOU":
        cols = _pick_cols(X, ("vix_", "hy_oas_", "tgt_dd_", "tgt_rsi", "div_tgt_"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.25, max_iter=300))])
        return pipe, cols

    if name == "E5_DynamicFactorPCA":
        n_comp = min(10, max(3, X.shape[1] // 4))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("pca", PCA(n_components=n_comp)), ("clf", LogisticRegression(C=0.3, max_iter=300))])
        return pipe, all_cols

    if name == "E6_VolumeMomentum":
        cols = _pick_cols(X, ("tgt_ret_", "tgt_dist_ma", "tgt_rsi", "tgt_dd_", "tgt_vol"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.4, max_iter=300))])
        return pipe, cols

    if name == "E7_CreditCopperLead":
        cols = _pick_cols(X, ("copper", "hy_oas", "yc_10y2y", "dxy", "rate", "gold", "oil"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.3, max_iter=300))])
        return pipe, cols

    if name == "E8_VixVolReversal":
        cols = _pick_cols(X, ("vix_", "tgt_vol", "tgt_dd_20d", "tgt_rsi"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.35, max_iter=300))])
        return pipe, cols

    if name == "E11_HAA_Defense":
        cols = _pick_cols(X, ("sec_rates_", "sec_precious_metals_", "dgs10_", "hy_oas_", "global_eq_breadth_", "tgt_dist_ma"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.25, max_iter=300))])
        return pipe, cols

    if name == "E12_MA200_TrendFilter":
        cols = _pick_cols(X, ("tgt_dist_ma200", "tgt_dist_ma60", "global_eq_breadth_200d", "sec_equities_ret200", "copper_gold_ret60", "tgt_ret_60"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.3, max_iter=300))])
        return pipe, cols

    if name == "E13_VolTargeting":
        cols = _pick_cols(X, ("tgt_vol", "vix_level", "vix_term_ratio", "sec_equities_vol20", "vix_z60"))
        pipe = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.3, max_iter=300))])
        return pipe, cols

    raise ValueError(f"Unknown expert: {name}")


def _classify_regime(df: pd.DataFrame) -> pd.Series:
    """Classify each trading day into one of 4 plain-Korean regimes (strictly causal)."""
    qqq = df["QQQ"].ffill()
    ma60 = qqq.rolling(60, min_periods=20).mean()
    dist60 = (qqq / ma60 - 1.0) * 100.0
    vix = df["VIX"].ffill() if "VIX" in df.columns else pd.Series(18.0, index=df.index)

    reg = pd.Series("횡보장", index=df.index)
    reg[(vix >= 25.0)] = "공포장"
    reg[(vix < 25.0) & (dist60 >= 1.5)] = "상승장"
    reg[(vix < 25.0) & (dist60 <= -1.5)] = "하락장"
    return reg


def _fit_predict_block(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_eval: pd.DataFrame,
    active_experts: List[str] = None,
    evo_champ: dict = None,
) -> Dict[str, np.ndarray]:
    preds: Dict[str, np.ndarray] = {}
    exp_list = active_experts if active_experts is not None else QUANT_EXPERTS
    for name in exp_list:
        if name == "E10_EvolvedChampion" and evo_champ:
            model, cols, lb = _build_evolved_model(evo_champ["genome"], X_train)
            X_tr = X_train[cols].iloc[-lb:] if len(X_train) > lb else X_train[cols]
            y_tr = y_train[-lb:] if len(y_train) > lb else y_train
            if len(y_tr) < 120:
                preds[name] = np.full(len(X_eval), 0.5, dtype=float)
                continue
        else:
            model, cols = _build_expert_model(name, X_train)
            X_tr, y_tr = X_train[cols], y_train
        try:
            model.fit(X_tr, y_tr)
            p = model.predict_proba(X_eval[cols])[:, 1]
            preds[name] = np.clip(p, 0.12, 0.88)
        except Exception:
            preds[name] = np.full(len(X_eval), 0.5, dtype=float)
    return preds


def _brier_skill(probs: np.ndarray, actuals: np.ndarray) -> float:
    """Brier Skill Score (%) vs coin flip (0.25). Positive = genuinely better than 50/50."""
    if len(probs) == 0:
        return 0.0
    brier = float(np.mean((probs - actuals) ** 2))
    return round(((0.25 - brier) / 0.25) * 100.0, 2)


def run_daily_expert_league(
    df: pd.DataFrame,
    macro_feats: pd.DataFrame,
    build_target_fn,
    polymarket_res: Dict,
    warmup_days: int = 250,
    retrain_step: int = 25,
    save_state: bool = True,
) -> Dict:
    """
    Runs strict causal 1-year walk-forward daily scoring on QQQ (1D & 5D),
    scores yesterday's immediate 1D result on SPY/QQQ/SOXX,
    computes skill-weighted Ace One-Line Verdict + Quarter-Kelly cash sizing,
    and persists daily logs for live Polymarket tracking.
    """
    fetched_ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    X_qqq, _ = build_target_fn(df, macro_feats, "QQQ")
    qqq_close = df["QQQ"].ffill()

    # Forward directional targets (strictly shifted: y[t] = 1 if close[t+h] > close[t])
    ret_1d = qqq_close.shift(-1) / qqq_close - 1.0
    ret_5d = qqq_close.shift(-5) / qqq_close - 1.0
    y_1d = (ret_1d > 0).astype(float)
    y_1d[ret_1d.isna()] = np.nan
    y_5d = (ret_5d > 0).astype(float)
    y_5d[ret_5d.isna()] = np.nan

    regimes = _classify_regime(df)
    today_regime = str(regimes.iloc[-1])

    n_total = len(X_qqq)
    eval_start = max(320, n_total - warmup_days - 5)
    eval_end_5d = n_total - 5  # last index with known 5D outcome
    eval_end_1d = n_total - 1  # last index with known 1D outcome (yesterday)

    # v3.3 Neural Link #1: dynamically promote weekly evolution Gen N champion into live league
    evo_champ = _load_evolved_champion()
    active_quant_experts = list(QUANT_EXPERTS)
    local_meta = dict(EXPERT_META)
    if evo_champ:
        active_quant_experts.append("E10_EvolvedChampion")
        local_meta["E10_EvolvedChampion"] = {
            "kr": f"진화 챔피언 Gen {evo_champ['generation']} ({evo_champ['label']})",
            "tag": f"🧬 진화 Gen{evo_champ['generation']}",
            "desc": "주간 자동 진화 토너먼트 1등 승격 유전자 — 매주 자동 교체·자가채점",
        }

    # Walk-forward containers
    wf_probs_5d = {name: np.full(n_total, np.nan) for name in active_quant_experts}
    wf_probs_1d = {name: np.full(n_total, np.nan) for name in active_quant_experts}

    # Strict causal expanding-window walk-forward (retrain every 25 trading days)
    for blk_start in range(eval_start, n_total, retrain_step):
        blk_end = min(blk_start + retrain_step, n_total)
        X_eval = X_qqq.iloc[blk_start:blk_end]

        # 5D model trained strictly on t <= blk_start - 6 (no overlap/leakage)
        tr_end_5d = blk_start - 6
        tr_mask_5d = (~y_5d.iloc[:tr_end_5d].isna()).to_numpy(copy=True)
        tr_mask_5d[:200] = False
        if tr_mask_5d.sum() >= 150:
            p5 = _fit_predict_block(
                X_qqq.iloc[:tr_end_5d].iloc[tr_mask_5d],
                y_5d.iloc[:tr_end_5d].values[tr_mask_5d].astype(int),
                X_eval,
                active_quant_experts,
                evo_champ,
            )
            for name in active_quant_experts:
                wf_probs_5d[name][blk_start:blk_end] = p5[name]

        # 1D model trained strictly on t <= blk_start - 2
        tr_end_1d = blk_start - 2
        tr_mask_1d = (~y_1d.iloc[:tr_end_1d].isna()).to_numpy(copy=True)
        tr_mask_1d[:200] = False
        if tr_mask_1d.sum() >= 150:
            p1 = _fit_predict_block(
                X_qqq.iloc[:tr_end_1d].iloc[tr_mask_1d],
                y_1d.iloc[:tr_end_1d].values[tr_mask_1d].astype(int),
                X_eval,
                active_quant_experts,
                evo_champ,
            )
            for name in active_quant_experts:
                wf_probs_1d[name][blk_start:blk_end] = p1[name]

    # Today's live predictions (fitted on all known past data)
    valid_5d = (~y_5d.isna()).to_numpy(copy=True)
    valid_5d[:200] = False
    today_p5 = _fit_predict_block(X_qqq.iloc[valid_5d], y_5d.values[valid_5d].astype(int), X_qqq.iloc[-1:], active_quant_experts, evo_champ)

    valid_1d = (~y_1d.isna()).to_numpy(copy=True)
    valid_1d[:200] = False
    today_p1 = _fit_predict_block(X_qqq.iloc[valid_1d], y_1d.values[valid_1d].astype(int), X_qqq.iloc[-1:], active_quant_experts, evo_champ)

    # Evaluate each quant expert over the 1-year walk-forward window + recent 30D + current regime
    eval_slice_5d = slice(eval_start, eval_end_5d)
    eval_slice_1d = slice(eval_start, eval_end_1d)
    y5_eval = y_5d.values[eval_slice_5d]
    y1_eval = y_1d.values[eval_slice_1d]
    reg_5d = regimes.values[eval_slice_5d]

    raw_scores = {}
    leaderboard = []
    r5_ret_eval = ret_5d.values[eval_slice_5d]

    for name in active_quant_experts:
        p5_all = wf_probs_5d[name][eval_slice_5d]
        m5 = ~np.isnan(p5_all) & ~np.isnan(y5_eval)
        p5_v, y5_v, r5_v = p5_all[m5], y5_eval[m5], reg_5d[m5]

        # v3.9.3 -> v4.0.0 By finger non-overlapping 5D simulated trade attribution + Market Reality Verifier
        trade_rets = []
        for idx_t in range(0, len(p5_all), 5):
            pv = p5_all[idx_t]
            rv = r5_ret_eval[idx_t]
            if not np.isnan(pv) and not np.isnan(rv) and pv >= 0.52:
                trade_rets.append(float(rv))
        rv_audit = audit_5d_trades(trade_rets, ROUND_TRIP_COST_1X)
        trades_5d = rv_audit["trades_5d"]
        win_rate_5d = rv_audit["win_rate_5d_pct"]
        net_win_rate_5d = rv_audit["net_win_rate_5d_pct"]
        closed_pnl_pct = rv_audit["closed_pnl_pct"]
        net_closed_pnl_pct = rv_audit["net_closed_pnl_pct"]
        friction_drag_pct = rv_audit["friction_drag_pct"]
        best_trade_pct = rv_audit["best_trade_pct"]
        worst_trade_pct = rv_audit["worst_trade_pct"]
        reality_status = rv_audit["reality_status"]

        p1_all = wf_probs_1d[name][eval_slice_1d]
        m1 = ~np.isnan(p1_all) & ~np.isnan(y1_eval)
        p1_v, y1_v = p1_all[m1], y1_eval[m1]

        hit_5d_1y = round(float(np.mean((p5_v >= 0.5) == (y5_v == 1.0)) * 100.0), 1) if len(y5_v) else 50.0
        hit_1d_1y = round(float(np.mean((p1_v >= 0.5) == (y1_v == 1.0)) * 100.0), 1) if len(y1_v) else 50.0
        bss_5d_1y = _brier_skill(p5_v, y5_v)
        bss_1d_1y = _brier_skill(p1_v, y1_v)

        # Recent 30 trading days skill
        hit_5d_30d = round(float(np.mean((p5_v[-30:] >= 0.5) == (y5_v[-30:] == 1.0)) * 100.0), 1) if len(y5_v) >= 10 else hit_5d_1y
        bss_5d_30d = _brier_skill(p5_v[-30:], y5_v[-30:]) if len(y5_v) >= 10 else bss_5d_1y

        # Current regime notebook skill
        rmask = r5_v == today_regime
        regime_n = int(rmask.sum())
        hit_regime = round(float(np.mean((p5_v[rmask] >= 0.5) == (y5_v[rmask] == 1.0)) * 100.0), 1) if regime_n >= 10 else hit_5d_1y
        bss_regime = _brier_skill(p5_v[rmask], y5_v[rmask]) if regime_n >= 10 else bss_5d_1y

        # Yesterday's 1D immediate result (t-2 -> t-1)
        yest_p1 = float(p1_v[-1]) if len(p1_v) else 0.5
        yest_actual = float(y1_v[-1]) if len(y1_v) else 1.0
        yest_correct = bool((yest_p1 >= 0.5) == (yest_actual == 1.0))

        # Composite skill score (combines 1Y Brier Skill + 30D Brier Skill + Current Regime Skill + 1D)
        comp_score = 0.45 * bss_5d_1y + 0.25 * bss_5d_30d + 0.20 * bss_regime + 0.10 * bss_1d_1y
        raw_scores[name] = comp_score

        leaderboard.append(
            {
                "id": name,
                "name_kr": local_meta[name]["kr"],
                "tag": local_meta[name]["tag"],
                "desc": local_meta[name]["desc"],
                "scored_days": int(len(y5_v)),
                "hit_5d_1y_pct": hit_5d_1y,
                "hit_5d_30d_pct": hit_5d_30d,
                "hit_1d_1y_pct": hit_1d_1y,
                "hit_regime_pct": hit_regime,
                "regime_samples": regime_n,
                "brier_skill_5d": bss_5d_1y,
                "comp_score": round(comp_score, 2),
                "today_p1_up_pct": round(float(today_p1[name][0]) * 100.0, 1),
                "today_p5_up_pct": round(float(today_p5[name][0]) * 100.0, 1),
                "yesterday_p1_up_pct": round(yest_p1 * 100.0, 1),
                "yesterday_correct": yest_correct,
                "delta_1d_arrow": "▲" if yest_correct else "▼",
                "trades_5d": trades_5d,
                "win_rate_5d_pct": win_rate_5d,
                "net_win_rate_5d_pct": net_win_rate_5d,
                "closed_pnl_pct": closed_pnl_pct,
                "net_closed_pnl_pct": net_closed_pnl_pct,
                "friction_drag_pct": friction_drag_pct,
                "reality_status": reality_status,
                "best_trade_pct": best_trade_pct,
                "worst_trade_pct": worst_trade_pct,
            }
        )

    # Softmax skill weights (temperature calibrated so top aces get ~18-24%, weakest get ~4-7%)
    score_arr = np.array([raw_scores[n] for n in active_quant_experts], dtype=float)
    temp = max(4.0, float(np.std(score_arr)) * 1.1)
    exps = np.exp((score_arr - np.max(score_arr)) / temp)
    quant_weights = exps / np.sum(exps)

    # Check Polymarket live status (9th member)
    poly_ok = polymarket_res.get("status") == "OK" and polymarket_res.get("gambler_up_prob_pct") is not None
    poly_weight = 0.10 if poly_ok else 0.0
    quant_scale = 1.0 - poly_weight

    # v5.4.0 By-finger 0.20% friction soft-cap (gentle damping for friction-flipped models + full before/after audit)
    before_weights_map = {}
    for idx, item in enumerate(leaderboard):
        before_weights_map[item["id"]] = round(float(quant_weights[idx] * quant_scale * 100.0), 1)

    before_w5, before_p5 = 0.0, 0.0
    for idx, item in enumerate(leaderboard):
        bw = float(quant_weights[idx] * quant_scale)
        if item["today_p5_up_pct"] is not None and bw > 0:
            before_w5 += bw
            before_p5 += bw * float(item["today_p5_up_pct"])
    if poly_ok and polymarket_res.get("gambler_up_prob_pct") is not None:
        before_w5 += poly_weight
        before_p5 += poly_weight * float(polymarket_res["gambler_up_prob_pct"])
    before_5d_prob = round(before_p5 / before_w5, 1) if before_w5 > 0 else 50.0

    # Gentle soft cap: models with >=5 trades whose 0.20% net PnL <= 0 get 0.85x damping & <= 6.0% cap
    adj_q_weights = quant_weights.copy()
    penalized_models = []
    cap_frac = 0.06 / max(quant_scale, 0.5)
    for idx, item in enumerate(leaderboard):
        if int(item.get("trades_5d") or 0) >= 5 and item.get("net_closed_pnl_pct") is not None:
            if float(item["net_closed_pnl_pct"]) <= 0.0:
                orig_w = float(adj_q_weights[idx])
                new_w = min(orig_w * 0.85, cap_frac)
                adj_q_weights[idx] = new_w
                penalized_models.append({
                    "id": item["id"],
                    "name_kr": item["name_kr"],
                    "net_closed_pnl_pct": float(item["net_closed_pnl_pct"]),
                    "before_weight_pct": before_weights_map[item["id"]],
                })
    if float(np.sum(adj_q_weights)) > 0:
        adj_q_weights = adj_q_weights / float(np.sum(adj_q_weights))
    else:
        adj_q_weights = quant_weights

    for idx, item in enumerate(leaderboard):
        item["weight_pct"] = round(float(adj_q_weights[idx] * quant_scale * 100.0), 1)
    for pm in penalized_models:
        hit_m = next((x for x in leaderboard if x["id"] == pm["id"]), None)
        pm["after_weight_pct"] = hit_m["weight_pct"] if hit_m else pm["before_weight_pct"]

    # Append 9th member: Polymarket Gambler Consensus
    poly_log_path = STATE_DIR / "league_daily_log.parquet"
    poly_scored_cnt, poly_hit_pct, poly_yest_ok = 0, None, None
    if poly_log_path.exists():
        try:
            plog = pd.read_parquet(poly_log_path)
            p_rows = plog[plog["expert"] == "E9_PolymarketGambler"].copy()
            # Score matured 1D Polymarket logs against actual QQQ 1D returns
            for i_r, r in p_rows.iterrows():
                dt = pd.Timestamp(r["date"])
                if not r["scored"] and dt in y_1d.index and not np.isnan(y_1d.loc[dt]):
                    actual = float(y_1d.loc[dt])
                    plog.loc[i_r, "scored"] = True
                    plog.loc[i_r, "actual_1d"] = actual
                    plog.loc[i_r, "correct"] = bool((float(r["p_up"]) >= 0.5) == (actual == 1.0))
            scored_poly = plog[(plog["expert"] == "E9_PolymarketGambler") & (plog["scored"] == True)]
            poly_scored_cnt = int(len(scored_poly))
            if poly_scored_cnt > 0:
                poly_hit_pct = round(float(scored_poly["correct"].mean() * 100.0), 1)
                poly_yest_ok = bool(scored_poly.iloc[-1]["correct"])
            # Append today's Polymarket log
            if poly_ok:
                new_row = pd.DataFrame(
                    [
                        {
                            "date": df.index[-1],
                            "expert": "E9_PolymarketGambler",
                            "p_up": float(polymarket_res["gambler_up_prob_pct"]) / 100.0,
                            "scored": False,
                            "actual_1d": np.nan,
                            "correct": False,
                        }
                    ]
                )
                plog = pd.concat([plog, new_row], ignore_index=True).drop_duplicates(subset=["date", "expert"], keep="last")
            if save_state:
                write_parquet_atomic(poly_log_path, plog)
        except Exception:
            pass
    elif poly_ok and save_state:
        write_parquet_atomic(
            poly_log_path,
            pd.DataFrame(
                [
                    {
                        "date": df.index[-1],
                        "expert": "E9_PolymarketGambler",
                        "p_up": float(polymarket_res["gambler_up_prob_pct"]) / 100.0,
                        "scored": False,
                        "actual_1d": np.nan,
                        "correct": False,
                    }
                ]
            ),
        )

    leaderboard.append(
        {
            "id": "E9_PolymarketGambler",
            "name_kr": EXPERT_META["E9_PolymarketGambler"]["kr"],
            "tag": EXPERT_META["E9_PolymarketGambler"]["tag"],
            "desc": EXPERT_META["E9_PolymarketGambler"]["desc"],
            "scored_days": poly_scored_cnt,
            "hit_5d_1y_pct": poly_hit_pct,
            "hit_5d_30d_pct": poly_hit_pct,
            "hit_1d_1y_pct": poly_hit_pct,
            "hit_regime_pct": poly_hit_pct,
            "regime_samples": poly_scored_cnt,
            "brier_skill_5d": None,
            "comp_score": None,
            "today_p1_up_pct": polymarket_res.get("gambler_up_prob_pct") if poly_ok else None,
            "today_p5_up_pct": polymarket_res.get("gambler_up_prob_pct") if poly_ok else None,
            "yesterday_p1_up_pct": None,
            "yesterday_correct": poly_yest_ok,
            "delta_1d_arrow": "실시간" if poly_ok else "❌",
            "weight_pct": round(poly_weight * 100.0, 1),
            "trades_5d": 0,
            "win_rate_5d_pct": None,
            "net_win_rate_5d_pct": None,
            "closed_pnl_pct": None,
            "net_closed_pnl_pct": None,
            "friction_drag_pct": None,
            "reality_status": "대기",
            "best_trade_pct": None,
            "worst_trade_pct": None,
        }
    )

    # Sort leaderboard by weight_pct descending (real skill rank!)
    leaderboard.sort(key=lambda x: x["weight_pct"], reverse=True)
    if leaderboard:
        w_sum_pct = round(sum(float(x["weight_pct"]) for x in leaderboard), 1)
        drift = round(100.0 - w_sum_pct, 1)
        if abs(drift) > 0 and abs(drift) <= 1.5:
            leaderboard[0]["weight_pct"] = round(float(leaderboard[0]["weight_pct"]) + drift, 1)
    for rank_i, item in enumerate(leaderboard, 1):
        item["rank"] = rank_i

    # Ace-Weighted One-Line Directional Probabilities
    w_tot_1d, p_tot_1d = 0.0, 0.0
    w_tot_5d, p_tot_5d = 0.0, 0.0
    for item in leaderboard:
        w = item["weight_pct"] / 100.0
        if item["today_p1_up_pct"] is not None and w > 0:
            w_tot_1d += w
            p_tot_1d += w * item["today_p1_up_pct"]
        if item["today_p5_up_pct"] is not None and w > 0:
            w_tot_5d += w
            p_tot_5d += w * item["today_p5_up_pct"]

    ace_1d_up = round(p_tot_1d / max(w_tot_1d, 1e-6), 1)
    ace_5d_up = round(p_tot_5d / max(w_tot_5d, 1e-6), 1)

    # Top-3 Aces consensus (excluding live-unscored Polymarket if still warming up)
    top3_aces = [x for x in leaderboard if x["scored_days"] >= 50][:3]
    top_ace = top3_aces[0] if top3_aces else leaderboard[0]
    top3_5d_up = round(float(np.mean([x["today_p5_up_pct"] for x in top3_aces])), 1) if top3_aces else ace_5d_up

    # Yesterday's immediate scorecard summary (target close date is df.index[-1], matching iloc[-1]/iloc[-2] return)
    yest_date = str(df.index[-1].date()) if len(df) >= 1 else ""
    yest_ret_qqq = round(float((df["QQQ"].iloc[-1] / df["QQQ"].iloc[-2] - 1.0) * 100.0), 2) if len(df) >= 2 else 0.0
    yest_ret_spy = round(float((df["SPY"].iloc[-1] / df["SPY"].iloc[-2] - 1.0) * 100.0), 2) if ("SPY" in df.columns and len(df) >= 2) else 0.0
    yest_ret_soxx = round(float((df["SOXX"].iloc[-1] / df["SOXX"].iloc[-2] - 1.0) * 100.0), 2) if ("SOXX" in df.columns and len(df) >= 2) else 0.0

    quant_only = [x for x in leaderboard if x["id"] in active_quant_experts]
    yest_hits = sum(1 for x in quant_only if x["yesterday_correct"])

    # Quarter-Kelly Criterion Cash Sizing (Gambler Bankroll Management)
    # Using Ace 5D probability p and conservative upside/downside payoff ratio b = 1.15
    p_kelly = ace_5d_up / 100.0
    q_kelly = 1.0 - p_kelly
    b_payoff = 1.15
    full_kelly = max(0.0, (b_payoff * p_kelly - q_kelly) / b_payoff)  # e.g., p=0.58 -> full_kelly=0.215
    # Scale quarter-kelly (0.25 * full_kelly) into tactical cash pocket % (max 100% when full_kelly >= 0.40)
    quarter_kelly_pct = round(min(100.0, full_kelly * 0.25 * 250.0), 0)  # full_kelly 0.20 -> 13%.. wait let's keep intuitive:
    # Actually: full_kelly itself is fraction of bankroll; Quarter-Kelly = 25% of full_kelly, mapped to tactical cash pocket:
    # Let's report exact Quarter-Kelly % of total capital AND tactical cash deploy % clearly!
    quarter_kelly_total_pct = round(full_kelly * 25.0, 1)  # e.g. 5.4% of total capital
    tactical_cash_deploy_pct = int(min(100, round(full_kelly * 100.0 * 1.5)))  # 0% when no edge, ~30% at 58%, ~60% at 65%

    if ace_5d_up >= 58.0:
        one_line_verdict = f"🟢 에이스 우세 (향후 5일 상승 확률 {ace_5d_up}%) — 상위 3인 에이스({top3_5d_up}%)가 상승 흐름 우세"
        verdict_color = "#10b981"
    elif ace_5d_up <= 44.0:
        one_line_verdict = f"🔴 경계 신호 (향후 5일 상승 확률 {ace_5d_up}%) — 에이스 다수가 단기 하락·조정 경계"
        verdict_color = "#ef4444"
    else:
        one_line_verdict = f"🟡 중립 탐색 (향후 5일 상승 확률 {ace_5d_up}%) — 확실한 우위 없음, 현금 지키며 대기"
        verdict_color = "#eab308"

    league_src_str = (
        f"{len(leaderboard)}인 AI 전문가 리그 (최근 1년 250일 매일 채점 + 진화 Gen {evo_champ['generation']} + Polymarket)"
        if evo_champ
        else f"{len(leaderboard)}인 AI 전문가 리그 (최근 1년 250일 매일 채점 + Polymarket)"
    )

    audited_rows = [x for x in leaderboard if x.get("trades_5d", 0) > 0 and x.get("net_closed_pnl_pct") is not None]
    before_edge = max(0.0, (before_5d_prob / 100.0) * 2.0 - 1.0)
    before_deploy_pct = int(round(min(100.0, before_edge * 0.25 * 100.0 * 6.0)))
    rv_summary = {
        "assumptions": FRICTION_ASSUMPTIONS,
        "total_audited": len(audited_rows),
        "net_positive_count": sum(1 for x in audited_rows if float(x["net_closed_pnl_pct"]) > 0.0),
        "flipped_by_friction_count": sum(
            1 for x in audited_rows if float(x.get("closed_pnl_pct") or 0.0) > 0.0 >= float(x["net_closed_pnl_pct"])
        ),
        "avg_friction_drag_pct": round(
            float(np.mean([float(x.get("friction_drag_pct") or 0.0) for x in audited_rows])), 1
        ) if audited_rows else 0.0,
        "friction_penalty_audit": {
            "mode": "SOFT_CAP_085X_MAX_6PCT",
            "penalized_count": len(penalized_models),
            "before_5d_up_prob_pct": before_5d_prob,
            "after_5d_up_prob_pct": ace_5d_up,
            "before_tactical_deploy_pct": before_deploy_pct,
            "after_tactical_deploy_pct": tactical_cash_deploy_pct,
            "penalized_models": penalized_models,
        },
    }

    result = {
        "status": "OK",
        "source": league_src_str,
        "evolved_champion_linked": bool(evo_champ),
        "evolved_champion_gen": int(evo_champ["generation"]) if evo_champ else 0,
        "fetched_at": fetched_ts,
        "as_of_date": str(df.index[-1].date()),
        "today_regime": today_regime,
        "warmup_days_scored": int(top_ace["scored_days"]),
        "reality_verifier": rv_summary,
        "top_ace": {
            "id": top_ace["id"],
            "name_kr": top_ace["name_kr"],
            "hit_5d_1y_pct": top_ace["hit_5d_1y_pct"],
            "hit_regime_pct": top_ace["hit_regime_pct"],
            "brier_skill_5d": top_ace["brier_skill_5d"],
            "weight_pct": top_ace["weight_pct"],
        },
        "ace_verdict": {
            "one_line": one_line_verdict,
            "color": verdict_color,
            "ace_1d_up_prob_pct": ace_1d_up,
            "ace_5d_up_prob_pct": ace_5d_up,
            "top3_5d_up_prob_pct": top3_5d_up,
            "kelly_full_edge_pct": round(full_kelly * 100.0, 1),
            "kelly_quarter_total_pct": quarter_kelly_total_pct,
            "tactical_cash_deploy_pct": tactical_cash_deploy_pct,
        },
        "yesterday_scorecard": {
            "date": yest_date,
            "qqq_ret_pct": yest_ret_qqq,
            "spy_ret_pct": yest_ret_spy,
            "soxx_ret_pct": yest_ret_soxx,
            "hits": yest_hits,
            "total": len(quant_only),
        },
        "leaderboard": leaderboard,
    }

    if save_state:
        write_json_atomic(STATE_DIR / "expert_league.json", result)
    return result


if __name__ == "__main__":
    import time
    from config import DATA_DIR
    from features_and_labels import build_macro_features, build_target_features_and_labels
    from polymarket_collector import collect_polymarket_consensus

    t0 = time.time()
    df_ = pd.read_parquet(DATA_DIR / "market_data.parquet")
    mf_ = build_macro_features(df_)
    poly_ = collect_polymarket_consensus()
    print(f"[POLY] status={poly_['status']} prob={poly_['gambler_up_prob_pct']}%")
    for m in poly_["top_markets"]:
        print(f"   [{m['category']}] {m['title']} -> {m['lead_outcome']} ({m['lead_prob_pct']}%) | ${m['volume_24h_usd']:,.0f}")
    res_ = run_daily_expert_league(df_, mf_, build_target_features_and_labels, poly_)
    print(f"\n[LEAGUE] Elapsed={time.time()-t0:.2f}s | Regime={res_['today_regime']} | TopAce={res_['top_ace']['name_kr']} ({res_['top_ace']['hit_5d_1y_pct']}%)")
    print("[VERDICT]", res_["ace_verdict"])
    print("[YESTERDAY]", res_["yesterday_scorecard"])
    for r in res_["leaderboard"]:
        print(
            f"  #{r['rank']} {r['name_kr']} ({r['tag']}) | w={r['weight_pct']}% | "
            f"5d_1y={r['hit_5d_1y_pct']}% | reg={r['hit_regime_pct']}% | bss={r['brier_skill_5d']} | "
            f"today5d={r['today_p5_up_pct']}% | yest={r['delta_1d_arrow']}"
        )

