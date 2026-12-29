"""
Patch v1.1 — Weekly Autonomous Evolution & Adversarial Detector ("스스로 진화하는 AI 리그")
- Standalone modular engine (zero edits to core 56-asset / 66-yr / 40-yr engines).
- Part A: Evolutionary Challenger Tournament
    Generates 12 mutated/crossed genomes (feature_group x model_family x lookback x regularization),
    tests all of them strictly causally on 250-day Walk-Forward (gap=6d, no leakage),
    scores with Brier Skill Score + Diversity Bonus (anti-Model Collapse),
    and enforces a Hall-of-Fame Guard (only promotes Gen N -> Gen N+1 if genuinely superior!).
- Part B: Adversarial Pair (공격수 AI vs 감별사 AI — GAN-style)
    - 공격수 AI (Opportunity Hunter): Estimates 5D upside probability.
    - 감별사 AI (Bull-Trap Detector): Specifically trained to catch fake bottoms / >=2% trap drops.
- Persists generation lineage & history in state/evolution_genome.json.
"""

from datetime import datetime, timedelta
from itertools import combinations
import json
import random
from typing import Dict, List, Tuple
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from config import DATA_DIR, STATE_DIR, TERMINAL_VERSION
from features_and_labels import build_macro_features, build_target_features_and_labels
from pipeline_utils import load_json_safe, write_json_atomic
from reality_verifier import ROUND_TRIP_COST_1X, audit_5d_trades

warnings.filterwarnings("ignore")

GENOME_PATH = STATE_DIR / "evolution_genome.json"
ARCHIVE_PATH = STATE_DIR / "evolution_archive.json"
FAILURE_JOURNAL_PATH = STATE_DIR / "failure_journal.json"

FEATURE_GROUPS = {
    "vix_vol": ("vix_", "tgt_vol", "tgt_dd_", "tgt_rsi"),
    "credit_macro": ("hy_oas", "yc_10y2y", "copper", "dxy", "rate", "gold", "oil"),
    "momentum_rsi": ("tgt_ret_", "tgt_dist_ma", "tgt_rsi", "tgt_dd_"),
    "hybrid_core": ("vix_", "hy_oas", "copper", "dxy", "tgt_dist_ma", "tgt_rsi", "tgt_vol", "macro_growth"),
}

GROUP_KR = {
    "vix_vol": "VIX·변동성 특화",
    "credit_macro": "금리·신용·구리 거시",
    "momentum_rsi": "추세·RSI 모멘텀",
    "hybrid_core": "거시+변동성 융합",
}

MODEL_FAMILIES = ["logreg", "lgbm"]
LOOKBACK_CHOICES = [600, 1200, 2200]
REG_CHOICES = [0.15, 0.35, 0.8]


def _pick_group_cols(X: pd.DataFrame, group_key: str) -> List[str]:
    pats = FEATURE_GROUPS.get(group_key, FEATURE_GROUPS["hybrid_core"])
    cols = [c for c in X.columns if any(p in c for p in pats)]
    return cols if len(cols) >= 4 else list(X.columns[: min(20, X.shape[1])])


def _build_from_genome(g: dict):
    fam = g.get("model_family", "logreg")
    reg = float(g.get("reg", 0.35))
    if fam == "lgbm":
        depth = 2 if reg <= 0.2 else 3
        return lgb.LGBMClassifier(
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
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("clf", LogisticRegression(C=reg, max_iter=300)),
        ]
    )


def _genome_label(g: dict) -> str:
    fam_kr = "AI트리" if g["model_family"] == "lgbm" else "로지스틱"
    grp_kr = GROUP_KR.get(g["feature_group"], g["feature_group"])
    yrs = round(g["lookback_days"] / 252.0, 1)
    return f"{grp_kr}·{fam_kr} ({yrs}년기억)"


def _mutate_genome(base: dict, rng: random.Random) -> dict:
    child = dict(base)
    field = rng.choice(["feature_group", "model_family", "lookback_days", "reg"])
    if field == "feature_group":
        child["feature_group"] = rng.choice(list(FEATURE_GROUPS.keys()))
    elif field == "model_family":
        child["model_family"] = rng.choice(MODEL_FAMILIES)
    elif field == "lookback_days":
        child["lookback_days"] = rng.choice(LOOKBACK_CHOICES)
    else:
        child["reg"] = rng.choice(REG_CHOICES)
    return child


def _crossover_genomes(g1: dict, g2: dict, rng: random.Random) -> dict:
    """DGM Archive Crossover: combine genes from two elite archive parents."""
    return {
        "feature_group": rng.choice([g1["feature_group"], g2["feature_group"]]),
        "model_family": rng.choice([g1["model_family"], g2["model_family"]]),
        "lookback_days": rng.choice([g1["lookback_days"], g2["lookback_days"]]),
        "reg": rng.choice([g1["reg"], g2["reg"]]),
    }


def _evaluate_genome_walkforward(
    g: dict,
    X: pd.DataFrame,
    y_5d: pd.Series,
    weak_mask: np.ndarray,
    eval_start: int,
    eval_end: int,
    retrain_step: int = 25,
) -> Tuple[np.ndarray, float, float, float, float]:
    """Strict causal walk-forward evaluation returning (probs, hit_rate, bss, sec_weighted_bss, today_prob)."""
    cols = _pick_group_cols(X, g["feature_group"])
    lb = int(g["lookback_days"])
    n_total = len(X)
    probs = np.full(n_total, np.nan)

    for blk_start in range(eval_start, eval_end, retrain_step):
        blk_end = min(blk_start + retrain_step, eval_end)
        tr_end = blk_start - 6
        tr_start = max(200, tr_end - lb)
        y_slice = y_5d.iloc[tr_start:tr_end]
        mask = (~y_slice.isna()).to_numpy(copy=True)
        if mask.sum() < 120:
            continue
        model = _build_from_genome(g)
        try:
            model.fit(X.iloc[tr_start:tr_end][cols].iloc[mask], y_slice.values[mask].astype(int))
            probs[blk_start:blk_end] = np.clip(model.predict_proba(X.iloc[blk_start:blk_end][cols])[:, 1], 0.12, 0.88)
        except Exception:
            probs[blk_start:blk_end] = 0.5

    p_eval = probs[eval_start:eval_end]
    y_eval = y_5d.values[eval_start:eval_end]
    w_eval = weak_mask[eval_start:eval_end]
    valid = ~np.isnan(p_eval) & ~np.isnan(y_eval)
    if valid.sum() < 30:
        return p_eval, 50.0, -50.0, -50.0, 50.0

    pv, yv, wv = p_eval[valid], y_eval[valid], w_eval[valid]
    hit_rate = round(float(np.mean((pv >= 0.5) == (yv == 1.0)) * 100.0), 1)
    sq_err = (pv - yv) ** 2
    brier = float(np.mean(sq_err))
    bss = round(((0.25 - brier) / 0.25) * 100.0, 2)

    # SEC (Self-Evolving Curriculum): 1.8x weight on weakness regime days (bear/panic)
    sec_weights = np.where(wv, 1.8, 1.0)
    sec_brier = float(np.average(sq_err, weights=sec_weights))
    sec_bss = round(((0.25 - sec_brier) / 0.25) * 100.0, 2)

    # Today's live prediction
    tr_end_now = n_total - 5
    tr_start_now = max(200, tr_end_now - lb)
    y_now = y_5d.iloc[tr_start_now:tr_end_now]
    m_now = (~y_now.isna()).to_numpy(copy=True)
    today_p = 50.0
    if m_now.sum() >= 120:
        try:
            mdl_now = _build_from_genome(g)
            mdl_now.fit(X.iloc[tr_start_now:tr_end_now][cols].iloc[m_now], y_now.values[m_now].astype(int))
            today_p = round(float(np.clip(mdl_now.predict_proba(X.iloc[-1:][cols])[:, 1][0], 0.12, 0.88)) * 100.0, 1)
        except Exception:
            pass

    return p_eval, hit_rate, bss, sec_bss, today_p


def _run_adversarial_bull_vs_trap(X: pd.DataFrame, qqq_close: pd.Series) -> Dict:
    """
    GAN-inspired Adversarial Pair:
      - 공격수 AI (Bull Opportunity Hunter): P(5D return > 0%)
      - 감별사 AI (Fake-Bottom / Trap Detector): P(5D return <= -2.0%)
    """
    ret_5d = qqq_close.shift(-5) / qqq_close - 1.0
    y_bull = (ret_5d > 0.0).astype(float)
    y_bull[ret_5d.isna()] = np.nan
    y_trap = (ret_5d <= -0.02).astype(float)
    y_trap[ret_5d.isna()] = np.nan

    bull_cols = _pick_group_cols(X, "hybrid_core")
    trap_cols = _pick_group_cols(X, "vix_vol")

    valid_b = (~y_bull.isna()).to_numpy(copy=True)
    valid_b[:220] = False
    valid_t = (~y_trap.isna()).to_numpy(copy=True)
    valid_t[:220] = False

    bull_mdl = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("clf", LogisticRegression(C=0.3, max_iter=300))])
    trap_mdl = lgb.LGBMClassifier(
        n_estimators=60, learning_rate=0.04, max_depth=3, num_leaves=7,
        min_child_samples=35, subsample=0.8, colsample_bytree=0.75,
        reg_alpha=1.0, reg_lambda=5.0, random_state=77, verbose=-1, n_jobs=4,
    )

    bull_prob, trap_prob = 50.0, 25.0
    try:
        bull_mdl.fit(X.iloc[valid_b][bull_cols], y_bull.values[valid_b].astype(int))
        bull_prob = round(float(np.clip(bull_mdl.predict_proba(X.iloc[-1:][bull_cols])[:, 1][0], 0.15, 0.85)) * 100.0, 1)
    except Exception:
        pass
    try:
        trap_mdl.fit(X.iloc[valid_t][trap_cols], y_trap.values[valid_t].astype(int))
        trap_prob = round(float(np.clip(trap_mdl.predict_proba(X.iloc[-1:][trap_cols])[:, 1][0], 0.05, 0.85)) * 100.0, 1)
    except Exception:
        pass

    net_edge = round(bull_prob - trap_prob, 1)
    if trap_prob >= 42.0:
        verdict = f"🚨 감별사 경고! 가짜 반등(급락 함정) 위험 {trap_prob}% — 공격수({bull_prob}%) 의견 기각, 추격 진입 주의"
        v_color = "#ef4444"
    elif bull_prob >= 56.0 and trap_prob <= 28.0:
        verdict = f"🟢 공격수 승리! 상승 기회 {bull_prob}% · 함정 위험 낮음({trap_prob}%) — 분할 관찰 우호"
        v_color = "#10b981"
    else:
        verdict = f"⚖️ 공방 팽팽! 공격수 상승 {bull_prob}% vs 감별사 함정경고 {trap_prob}% — 확실한 바닥 확인 후 진입"
        v_color = "#eab308"

    return {
        "bull_hunter_prob_pct": bull_prob,
        "trap_detector_prob_pct": trap_prob,
        "net_edge_pct": net_edge,
        "verdict_kr": verdict,
        "verdict_color": v_color,
    }


def _build_critical_edge_mask(qqq_close: pd.Series, df: pd.DataFrame, eval_start: int, eval_end: int) -> np.ndarray:
    """v3.9.3 Critical stress/trap window regression mask (strictly historical inside eval window)."""
    ret_5d = qqq_close.shift(-5) / qqq_close - 1.0
    vix_s = df["VIX"].ffill() if "VIX" in df.columns else pd.Series(18.0, index=df.index)
    dd60 = qqq_close / qqq_close.rolling(60, min_periods=20).max() - 1.0
    strict = ((ret_5d <= -0.03) | (vix_s >= 25.0) | (dd60 <= -0.07)).to_numpy(copy=True)
    strict[:eval_start] = False
    strict[eval_end:] = False
    if int(strict.sum()) >= 15:
        return strict
    relaxed = ((ret_5d <= -0.02) | (vix_s >= 22.0)).to_numpy(copy=True)
    relaxed[:eval_start] = False
    relaxed[eval_end:] = False
    return relaxed


def _evaluate_cpcv(
    g: dict,
    X: pd.DataFrame,
    y_5d: pd.Series,
    n_blocks: int = 6,
    k_test: int = 2,
    purge: int = 6,
    embargo: int = 6,
) -> Dict[str, object]:
    """
    v4.3.0 Combinatorial Purged Cross-Validation (CPCV, C(6,2)=15 folds).
    Strictly purges 6 trading days before and embargoes 6 trading days after each test block
    to prevent 5D-label overlap leakage, and computes Probability of Backtest Overfitting (PBO).
    """
    cols = _pick_group_cols(X, g["feature_group"])
    n_total = len(X)
    win_start = max(200, n_total - 755)
    win_end = n_total - 5
    if win_end - win_start < 360:
        return {"folds": 0, "mean_bss": 0.0, "min_bss": 0.0, "pbo_pct": 50.0, "passed": True}

    idx_arr = np.arange(win_start, win_end)
    blocks = np.array_split(idx_arr, n_blocks)
    y_vals = y_5d.values
    fold_bss: List[float] = []

    for test_ids in combinations(range(n_blocks), k_test):
        test_mask = np.zeros(n_total, dtype=bool)
        excl_mask = np.zeros(n_total, dtype=bool)
        for bi in test_ids:
            b_idx = blocks[bi]
            if len(b_idx) == 0:
                continue
            b0, b1 = int(b_idx[0]), int(b_idx[-1])
            test_mask[b0 : b1 + 1] = True
            excl_mask[max(win_start, b0 - purge) : min(win_end, b1 + embargo + 1)] = True

        train_mask = np.zeros(n_total, dtype=bool)
        train_mask[win_start:win_end] = True
        train_mask &= ~excl_mask
        train_mask &= ~np.isnan(y_vals)

        valid_test = test_mask & (~np.isnan(y_vals))
        if train_mask.sum() < 160 or valid_test.sum() < 30:
            continue

        model = _build_from_genome(g)
        try:
            model.fit(X.iloc[train_mask][cols], y_vals[train_mask].astype(int))
            p_te = np.clip(model.predict_proba(X.iloc[valid_test][cols])[:, 1], 0.12, 0.88)
            y_te = y_vals[valid_test]
            brier = float(np.mean((p_te - y_te) ** 2))
            bss = ((0.25 - brier) / 0.25) * 100.0
            fold_bss.append(round(bss, 2))
        except Exception:
            continue

    if not fold_bss:
        return {"folds": 0, "mean_bss": 0.0, "min_bss": 0.0, "pbo_pct": 50.0, "passed": True}

    mean_bss = round(float(np.mean(fold_bss)), 2)
    min_bss = round(float(np.min(fold_bss)), 2)
    # PBO proxy: % of combinatorial folds where out-of-sample BSS <= 0 (worse than coin flip)
    pbo_pct = round(float(np.mean([b <= 0.0 for b in fold_bss]) * 100.0), 1)
    return {
        "folds": len(fold_bss),
        "mean_bss": mean_bss,
        "min_bss": min_bss,
        "pbo_pct": pbo_pct,
        "passed": bool(pbo_pct <= 45.0),
    }


def _anti_reward_hacking_audit(p_arr: np.ndarray, ret_5d_eval: np.ndarray, hit_5d: float) -> Tuple[float, List[str], float]:
    """
    v4.3.0 Anti-Reward-Hacking Guard:
    1) Constant-bias / always-bullish collapse penalty
    2) Reckless overconfidence calibration penalty
    3) Friction-adjusted 5D net PnL collapse penalty (0.20% round-trip)
    """
    valid = ~np.isnan(p_arr)
    pv = p_arr[valid]
    penalty = 0.0
    flags: List[str] = []

    if len(pv) >= 20:
        p_std = float(np.std(pv))
        bull_frac = float(np.mean(pv >= 0.5))
        if p_std < 0.025 or bull_frac > 0.92 or bull_frac < 0.08:
            penalty += 1.2
            flags.append("한방향 편향")
        mean_conf = float(np.mean(np.abs(pv - 0.5)))
        if mean_conf > 0.28 and hit_5d < 56.0:
            penalty += 0.6
            flags.append("과신 보정")

    trade_rets = []
    for idx_t in range(0, len(p_arr), 5):
        if not np.isnan(p_arr[idx_t]) and not np.isnan(ret_5d_eval[idx_t]) and p_arr[idx_t] >= 0.52:
            trade_rets.append(float(ret_5d_eval[idx_t]))
    rv = audit_5d_trades(trade_rets, ROUND_TRIP_COST_1X)
    net_pnl = float(rv.get("net_closed_pnl_pct") or 0.0)
    gross_pnl = float(rv.get("closed_pnl_pct") or 0.0)
    if gross_pnl > 0.0 and net_pnl <= 0.0:
        penalty += 0.8
        flags.append("마찰 적자반전")

    return round(penalty, 2), flags, round(net_pnl, 1)


def _classify_4_regimes(qqq_close: pd.Series, vix_s: pd.Series) -> np.ndarray:
    ma60 = qqq_close.rolling(60, min_periods=20).mean()
    out = []
    for p, m, v in zip(qqq_close.values, ma60.values, vix_s.values):
        if np.isnan(m) or np.isnan(v):
            out.append("횡보·혼조")
        elif p < m or v >= 28.0:
            out.append("약세·공포")
        elif v >= 20.0:
            out.append("변동성 경계")
        elif p >= m and v < 20.0:
            out.append("상승 추세")
        else:
            out.append("횡보·혼조")
    return np.array(out, dtype=object)


def run_weekly_evolution(df: pd.DataFrame = None, save_state: bool = True) -> Dict:
    fetched_ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    if df is None:
        df = pd.read_parquet(DATA_DIR / "market_data.parquet")

    macro_feats = build_macro_features(df)
    X_qqq, _ = build_target_features_and_labels(df, macro_feats, "QQQ")
    qqq_close = df["QQQ"].ffill()
    ret_5d = qqq_close.shift(-5) / qqq_close - 1.0
    y_5d = (ret_5d > 0).astype(float)
    y_5d[ret_5d.isna()] = np.nan

    n_total = len(X_qqq)
    eval_start = max(320, n_total - 255)
    eval_end = n_total - 5

    # SEC Weakness Regime Mask (bear/panic days: QQQ < MA60 or VIX >= 22)
    ma60 = qqq_close.rolling(60, min_periods=20).mean()
    vix_s = df["VIX"].ffill() if "VIX" in df.columns else pd.Series(18.0, index=df.index)
    weak_mask = ((qqq_close < ma60) | (vix_s >= 22.0)).to_numpy(copy=True)
    crit_mask_full = _build_critical_edge_mask(qqq_close, df, eval_start, eval_end)
    crit_mask_eval = crit_mask_full[eval_start:eval_end]
    crit_edge_days = int(crit_mask_eval.sum())

    # Load previous generation + DGM archive tree + failure_journal (#75)
    prev = load_json_safe(GENOME_PATH, default={})
    prev_archive = load_json_safe(ARCHIVE_PATH, default=[])
    today_iso = datetime.now().strftime("%Y-%m-%d")
    today_regime = "약세·공포" if bool(weak_mask[-1]) else "정상·상승"
    raw_journal = load_json_safe(FAILURE_JOURNAL_PATH, default={"entries": []})
    journal_entries = [
        e for e in (raw_journal.get("entries") or [])
        if isinstance(e, dict) and str(e.get("expires_at", "9999-12-31")) >= today_iso
    ]
    def _gkey(g: dict):
        return (g["feature_group"], g["model_family"], g["lookback_days"], g["reg"])
    blacklist_keys = {
        _gkey(e["genome"])
        for e in journal_entries
        if e.get("regime") == today_regime and isinstance(e.get("genome"), dict)
    }
    skipped_known_failures = 0

    cur_gen = int(prev.get("generation", 0))
    history = list(prev.get("history", []))
    prev_champ = prev.get("champion_genome") or {
        "feature_group": "vix_vol",
        "model_family": "logreg",
        "lookback_days": 1200,
        "reg": 0.35,
    }

    # Build challengers (Champion + DGM Archive Crossover + Mutations + 4 Archetypes)
    seed_val = int(datetime.now().strftime("%Y%W")) + cur_gen
    rng = random.Random(seed_val)
    candidates = [prev_champ]
    for fg in FEATURE_GROUPS.keys():
        candidates.append({"feature_group": fg, "model_family": "logreg", "lookback_days": 1200, "reg": 0.35})
        candidates.append({"feature_group": fg, "model_family": "lgbm", "lookback_days": 1200, "reg": 0.35})
    if len(prev_archive) >= 2:
        for _ in range(3):
            p1, p2 = rng.sample(prev_archive, 2)
            cand_x = _crossover_genomes(p1["genome"], p2["genome"], rng)
            if _gkey(cand_x) in blacklist_keys:
                skipped_known_failures += 1
            else:
                candidates.append(cand_x)
    for _ in range(6):
        cand_m = _mutate_genome(prev_champ, rng)
        if _gkey(cand_m) in blacklist_keys:
            skipped_known_failures += 1
        else:
            candidates.append(cand_m)

    # Deduplicate candidate genomes
    unique_cands = []
    seen = set()
    for c in candidates:
        k = (c["feature_group"], c["model_family"], c["lookback_days"], c["reg"])
        if k not in seen:
            seen.add(k)
            unique_cands.append(c)

    # Evaluate all candidates on strict causal 1-year walk-forward with SEC 1.8x weakness weight
    eval_records = []
    prob_matrix = []
    y_eval_arr = y_5d.values[eval_start:eval_end]
    ret_5d_eval = ret_5d.values[eval_start:eval_end]
    reg4_full = _classify_4_regimes(qqq_close, vix_s)
    reg4_eval = reg4_full[eval_start:eval_end]
    today_reg4 = str(reg4_full[-1])
    for c in unique_cands:
        p_arr, hit, bss, sec_bss, today_p = _evaluate_genome_walkforward(c, X_qqq, y_5d, weak_mask, eval_start, eval_end)
        rh_pen, rh_flags, net_5d_pnl = _anti_reward_hacking_audit(p_arr, ret_5d_eval, hit)
        crit_bss = None
        crit_hit = None
        cm = crit_mask_eval & (~np.isnan(p_arr)) & (~np.isnan(y_eval_arr))
        if int(cm.sum()) >= 8:
            cp, cy = p_arr[cm], y_eval_arr[cm]
            cbrier = float(np.mean((cp - cy) ** 2))
            crit_bss = round(((0.25 - cbrier) / 0.25) * 100.0, 2)
            crit_hit = round(float(np.mean((cp >= 0.5) == (cy == 1.0)) * 100.0), 1)
        eval_records.append(
            {
                "genome": c,
                "label": _genome_label(c),
                "hit_5d_1y_pct": hit,
                "brier_skill_5d": bss,
                "sec_weakness_bss": sec_bss,
                "critical_edge_bss": crit_bss,
                "critical_edge_hit_pct": crit_hit,
                "reward_hack_penalty": rh_pen,
                "reward_hack_flags": rh_flags,
                "net_5d_pnl_pct": net_5d_pnl,
                "today_p5_up_pct": today_p,
                "p_arr": p_arr,
            }
        )
        prob_matrix.append(p_arr)

    # v2.0 + v4.3.0: GRPO over SEC-weighted Brier Skill + KL Anchor + Diversity - Anti-Reward-Hacking Penalty
    valid_mat = np.clip(np.nan_to_num(np.vstack(prob_matrix), nan=0.5), 0.05, 0.95)
    mean_vec = np.mean(valid_mat, axis=0)
    anchor_vec = valid_mat[0]

    sec_arr = np.array([r["sec_weakness_bss"] for r in eval_records], dtype=float)
    grp_mean = float(np.mean(sec_arr))
    grp_std = max(float(np.std(sec_arr)), 0.5)

    for idx, rec in enumerate(eval_records):
        vec = valid_mat[idx]
        grpo_adv = round((rec["sec_weakness_bss"] - grp_mean) / grp_std, 2)
        kl_daily = vec * np.log(vec / anchor_vec) + (1.0 - vec) * np.log((1.0 - vec) / (1.0 - anchor_vec))
        kl_pen = round(4.0 * float(np.mean(kl_daily)), 2)
        if np.std(vec) > 1e-6 and np.std(mean_vec) > 1e-6:
            corr = float(np.corrcoef(vec, mean_vec)[0, 1])
        else:
            corr = 1.0
        div_bonus = round(max(0.0, (1.0 - corr)) * 1.5, 2)
        rec["grpo_adv"] = grpo_adv
        rec["kl_penalty"] = kl_pen
        rec["diversity_bonus"] = div_bonus
        rec["fitness_score"] = round(grpo_adv * 2.0 + div_bonus - kl_pen - rec["reward_hack_penalty"], 2)

    # Update DGM Multi-Champion Archive Tree (top elite per unique feature_group archetype, max 4)
    best_by_group = {}
    for r in sorted(eval_records, key=lambda x: x["fitness_score"], reverse=True):
        fg = r["genome"]["feature_group"]
        if fg not in best_by_group:
            best_by_group[fg] = {
                "group": GROUP_KR.get(fg, fg),
                "label": r["label"],
                "genome": r["genome"],
                "hit_5d_1y_pct": r["hit_5d_1y_pct"],
                "sec_weakness_bss": r["sec_weakness_bss"],
                "grpo_adv": r["grpo_adv"],
                "fitness_score": r["fitness_score"],
                "today_p5_up_pct": r["today_p5_up_pct"],
            }
    dgm_archive = sorted(best_by_group.values(), key=lambda x: x["fitness_score"], reverse=True)[:4]
    if save_state:
        write_json_atomic(ARCHIVE_PATH, dgm_archive)

    # Hall-of-Fame Guard + v3.9.3 Critical Edge Regression + v4.3.0 CPCV 15-Fold Overfit Shield
    champ_rec = eval_records[0]
    best_rec = max(eval_records, key=lambda r: r["fitness_score"])
    worst_rec = min(eval_records, key=lambda r: r["fitness_score"])

    champ_cpcv = _evaluate_cpcv(champ_rec["genome"], X_qqq, y_5d)
    best_cpcv = champ_cpcv if best_rec["label"] == champ_rec["label"] else _evaluate_cpcv(best_rec["genome"], X_qqq, y_5d)
    cpcv_passed = bool(
        best_cpcv["passed"] and best_cpcv["mean_bss"] >= champ_cpcv["mean_bss"] - 0.5
    )

    # v4.3.0 4-Regime Router: pick best-performing model per market regime
    regime_router_map = {}
    for rname in ("상승 추세", "변동성 경계", "약세·공포", "횡보·혼조"):
        rm = reg4_eval == rname
        n_rm = int(rm.sum())
        if n_rm < 10:
            continue
        best_r = None
        for rec in eval_records:
            pa = rec["p_arr"]
            vm = rm & (~np.isnan(pa)) & (~np.isnan(y_eval_arr))
            if int(vm.sum()) < 8:
                continue
            pv_r, yv_r = pa[vm], y_eval_arr[vm]
            brier_r = float(np.mean((pv_r - yv_r) ** 2))
            bss_r = round(((0.25 - brier_r) / 0.25) * 100.0, 2)
            hit_r = round(float(np.mean((pv_r >= 0.5) == (yv_r == 1.0)) * 100.0), 1)
            if best_r is None or bss_r > best_r["bss"]:
                best_r = {"label": rec["label"], "hit_pct": hit_r, "bss": bss_r, "samples": int(vm.sum()), "today_p5_up_pct": rec["today_p5_up_pct"]}
        if best_r:
            regime_router_map[rname] = best_r
    today_routed = regime_router_map.get(today_reg4) or {"label": champ_rec["label"], "hit_pct": champ_rec["hit_5d_1y_pct"], "bss": champ_rec["brier_skill_5d"], "samples": 0}

    champ_crit = champ_rec.get("critical_edge_bss")
    best_crit = best_rec.get("critical_edge_bss")
    critical_regression_passed = (
        best_crit is None or champ_crit is None or float(best_crit) >= float(champ_crit) - 0.5
    )
    would_promote = (cur_gen == 0) or (
        best_rec["label"] != champ_rec["label"]
        and best_rec["fitness_score"] > champ_rec["fitness_score"] + 0.15
        and best_rec["brier_skill_5d"] >= champ_rec["brier_skill_5d"] - 0.5
    )
    promoted = would_promote and critical_regression_passed and cpcv_passed
    if promoted:
        new_gen = cur_gen + 1
        winner = best_rec
        outcome_kr = f"🧬 Gen {new_gen} 승격! [{winner['label']}] (GRPO {winner['grpo_adv']:+.2f}σ · CPCV PBO {best_cpcv['pbo_pct']}% · 엣지회귀 통과)"
    elif would_promote and not cpcv_passed:
        new_gen = max(1, cur_gen)
        winner = champ_rec
        outcome_kr = f"🛡️ Gen {new_gen} 과적합 차단! [{best_rec['label']}] CPCV 15폴드 탈락 (PBO {best_cpcv['pbo_pct']}% · 평균 BSS {best_cpcv['mean_bss']})"
    elif would_promote and not critical_regression_passed:
        new_gen = max(1, cur_gen)
        winner = champ_rec
        outcome_kr = f"🛡️ Gen {new_gen} 방어! [{best_rec['label']}] 치명적 오답 엣지 회귀 탈락 (BSS {best_crit} vs 챔피언 {champ_crit})"
    else:
        new_gen = max(1, cur_gen)
        winner = champ_rec
        outcome_kr = f"🛡️ Gen {new_gen} 챔피언 방어 성공! [{winner['label']}] 유지 (GRPO {winner['grpo_adv']:+.2f}σ · 도전자 {len(unique_cands)-1}명 기각)"

    # Adversarial Pair (공격수 vs 감별사)
    adversarial = _run_adversarial_bull_vs_trap(X_qqq, qqq_close)

    history.append(
        {
            "date": fetched_ts[:10],
            "generation": new_gen,
            "promoted": promoted,
            "champion_label": winner["label"],
            "fitness_score": winner["fitness_score"],
            "hit_5d_1y_pct": winner["hit_5d_1y_pct"],
            "eliminated_label": worst_rec["label"],
        }
    )
    history = history[-15:]

    top3_clean = [
        {
            "label": r["label"],
            "hit_5d_1y_pct": r["hit_5d_1y_pct"],
            "brier_skill_5d": r["brier_skill_5d"],
            "diversity_bonus": r["diversity_bonus"],
            "fitness_score": r["fitness_score"],
            "today_p5_up_pct": r["today_p5_up_pct"],
        }
        for r in sorted(eval_records, key=lambda x: x["fitness_score"], reverse=True)[:3]
    ]

    # Record rejected challengers into failure_journal.json (#75, 90-day expiry per regime)
    expires_iso = (datetime.now() + timedelta(days=90)).strftime("%Y-%m-%d")
    for rec in eval_records:
        if rec["label"] == winner["label"]:
            continue
        bad_fit = rec["fitness_score"] < champ_rec["fitness_score"] - 0.2
        bad_bss = rec["brier_skill_5d"] < champ_rec["brier_skill_5d"] - 1.0
        bad_crit = (
            rec["label"] == best_rec["label"]
            and would_promote
            and not critical_regression_passed
        )
        if bad_crit or bad_fit or bad_bss:
            if bad_crit:
                reason = f"치명적 오답 엣지 회귀 탈락 (BSS {best_crit} vs 챔피언 {champ_crit})"
            elif bad_fit:
                reason = f"챔피언 대비 적합도 열세 ({rec['fitness_score']} vs {champ_rec['fitness_score']})"
            else:
                reason = f"브라이어 점수 열세 ({rec['brier_skill_5d']} vs {champ_rec['brier_skill_5d']})"
            journal_entries.append({
                "date": today_iso,
                "expires_at": expires_iso,
                "regime": today_regime,
                "label": rec["label"],
                "genome": rec["genome"],
                "fitness_score": rec["fitness_score"],
                "brier_skill_5d": rec["brier_skill_5d"],
                "critical_edge_bss": rec.get("critical_edge_bss"),
                "reason": reason,
            })
    journal_entries = journal_entries[-120:]
    if save_state:
        write_json_atomic(FAILURE_JOURNAL_PATH, {
            "schema_version": "1.0",
            "updated_at": fetched_ts,
            "active_count": len(journal_entries),
            "entries": journal_entries,
        })

    result = {
        "patch_version": TERMINAL_VERSION,
        "status": "OK",
        "updated_at": fetched_ts,
        "generation": new_gen,
        "promoted_this_round": promoted,
        "outcome_kr": outcome_kr,
        "candidates_tested": len(unique_cands),
        "sec_weakness_days": int(weak_mask[eval_start:eval_end].sum()),
        "critical_regression_gate": {
            "edge_days": crit_edge_days,
            "champ_edge_bss": champ_crit,
            "best_edge_bss": best_crit,
            "passed": critical_regression_passed,
            "rule_kr": "과거 치명적 스트레스·함정 구간에서 챔피언 대비 BSS -0.5pt 이상 방어 시에만 승격 통과",
        },
        "overfit_shield_v43": {
            "cpcv_folds": best_cpcv["folds"],
            "champ_cpcv": champ_cpcv,
            "best_cpcv": best_cpcv,
            "cpcv_passed": cpcv_passed,
            "reward_hack_flagged_count": sum(1 for r in eval_records if r.get("reward_hack_flags")),
            "winner_reward_hack_flags": winner.get("reward_hack_flags") or [],
            "winner_net_5d_pnl_pct": winner.get("net_5d_pnl_pct", 0.0),
            "today_regime_4": today_reg4,
            "today_routed_model": today_routed,
            "regime_router": regime_router_map,
        },
        "failure_journal_active_count": len(journal_entries),
        "skipped_known_failures": skipped_known_failures,
        "champion_genome": winner["genome"],
        "champion_summary": {
            "label": winner["label"],
            "hit_5d_1y_pct": winner["hit_5d_1y_pct"],
            "brier_skill_5d": winner["brier_skill_5d"],
            "sec_weakness_bss": winner["sec_weakness_bss"],
            "grpo_adv": winner["grpo_adv"],
            "kl_penalty": winner["kl_penalty"],
            "diversity_bonus": winner["diversity_bonus"],
            "fitness_score": winner["fitness_score"],
            "today_p5_up_pct": winner["today_p5_up_pct"],
        },
        "dgm_archive": dgm_archive,
        "eliminated_summary": {
            "label": worst_rec["label"],
            "fitness_score": worst_rec["fitness_score"],
        },
        "top3_challengers": top3_clean,
        "adversarial_pair": adversarial,
        "history": history,
    }

    if save_state:
        write_json_atomic(GENOME_PATH, result)
    print(f"[EVOLUTION {TERMINAL_VERSION} SEC+DGM+GRPO+KL+FJ+REG] {outcome_kr} | Archive={len(dgm_archive)} | EdgeDays={crit_edge_days} | FJ={len(journal_entries)} (skip {skipped_known_failures})", flush=True)
    print(f"[ADVERSARIAL] {adversarial['verdict_kr']}", flush=True)
    return result


if __name__ == "__main__":
    run_weekly_evolution()
