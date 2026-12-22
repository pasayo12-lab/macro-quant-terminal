"""5-Expert Probabilistic Ensemble & Fixed-Share Hedge Online Self-Scoring Engine."""

import warnings
from typing import Dict, List, Tuple

import lightgbm as lgb
import numpy as np
import pandas as pd
from hmmlearn.hmm import GaussianHMM
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")

EXPERT_NAMES = [
    "E1_MacroLinear",
    "E2_LightGBM",
    "E3_HMM_Regime",
    "E4_CapitulationOU",
    "E5_DynamicFactorPCA",
]

CAPITULATION_COLS = [
    "vix_level",
    "vix_z60",
    "vix_vel5",
    "vix_accel5",
    "vix_term_ratio",
    "vix_term_z60",
    "hy_oas_level",
    "hy_oas_z60",
    "hy_oas_vel10",
    "hy_oas_accel10",
    "dxy_z60",
    "dxy_accel10",
    "copper_gold_z60",
    "copper_gold_accel10",
    "tgt_dd_20d",
    "tgt_dd_60d",
    "tgt_dd_200d",
    "tgt_rsi14",
    "tgt_dist_ma20",
    "tgt_dist_ma200",
    "div_tgt_vs_growth20",
    "div_tgt_vs_copper_gold20",
    "div_tgt_dd_vs_credit",
]

HMM_AXES = [
    "macro_growth_60d",
    "macro_inflation_60d",
    "vix_z60",
    "hy_oas_z60",
    "yc_10y2y_level",
]


def _make_linear_clf(c: float = 0.2) -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("clf", LogisticRegression(C=c, max_iter=500)),
        ]
    )


def _make_linear_reg(alpha: float = 50.0) -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("reg", Ridge(alpha=alpha)),
        ]
    )


def _make_pca_clf(n_components: int = 10, c: float = 0.3) -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("pca", PCA(n_components=n_components)),
            ("clf", LogisticRegression(C=c, max_iter=500)),
        ]
    )


def _make_pca_reg(n_components: int = 10, alpha: float = 30.0) -> Pipeline:
    return Pipeline(
        [
            ("imp", SimpleImputer(strategy="median")),
            ("sc", StandardScaler()),
            ("pca", PCA(n_components=n_components)),
            ("reg", Ridge(alpha=alpha)),
        ]
    )


def _make_lgbm_clf() -> lgb.LGBMClassifier:
    return lgb.LGBMClassifier(
        n_estimators=100,
        learning_rate=0.03,
        max_depth=3,
        num_leaves=7,
        min_child_samples=40,
        subsample=0.8,
        colsample_bytree=0.7,
        reg_alpha=1.0,
        reg_lambda=5.0,
        random_state=42,
        verbose=-1,
        n_jobs=4,
    )


def _make_lgbm_reg() -> lgb.LGBMRegressor:
    return lgb.LGBMRegressor(
        n_estimators=100,
        learning_rate=0.03,
        max_depth=3,
        num_leaves=7,
        min_child_samples=40,
        subsample=0.8,
        colsample_bytree=0.7,
        reg_alpha=1.0,
        reg_lambda=5.0,
        random_state=42,
        verbose=-1,
        n_jobs=4,
    )


class HMMRegimeExpert:
    """4-State Macro Regime HMM + Regime-Conditioned Probability Estimator."""

    def __init__(self, n_states: int = 4):
        self.n_states = n_states
        self.imp = SimpleImputer(strategy="median")
        self.sc = StandardScaler()
        self.hmm = None
        self.clf_low = LogisticRegression(C=0.5, max_iter=300)
        self.clf_high = LogisticRegression(C=0.5, max_iter=300)
        self.reg_pos = Ridge(alpha=10.0)
        self.cols: List[str] = []
        self.extra_cols: List[str] = []

    def _build_regime_features(self, X: pd.DataFrame, fit: bool = False) -> np.ndarray:
        sub = X[self.cols].values
        if fit:
            sub_s = self.sc.fit_transform(self.imp.fit_transform(sub))
            self.hmm = GaussianHMM(
                n_components=self.n_states,
                covariance_type="diag",
                n_iter=60,
                random_state=42,
            )
            self.hmm.fit(sub_s)
        else:
            sub_s = self.sc.transform(self.imp.transform(sub))

        try:
            probs = self.hmm.predict_proba(sub_s)
        except Exception:
            probs = np.full((len(sub_s), self.n_states), 1.0 / self.n_states)

        extras = X[self.extra_cols].fillna(0.0).values
        return np.hstack([probs, extras])

    def fit(self, X: pd.DataFrame, y_low: np.ndarray, y_high: np.ndarray, y_pos: np.ndarray):
        self.cols = [c for c in HMM_AXES if c in X.columns]
        self.extra_cols = [c for c in ("tgt_dd_20d", "tgt_dd_200d", "tgt_dist_ma200") if c in X.columns]
        Z = self._build_regime_features(X, fit=True)
        self.clf_low.fit(Z, y_low)
        self.clf_high.fit(Z, y_high)
        self.reg_pos.fit(Z, y_pos)
        return self

    def predict(self, X: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        Z = self._build_regime_features(X, fit=False)
        p_low = self.clf_low.predict_proba(Z)[:, 1]
        p_high = self.clf_high.predict_proba(Z)[:, 1]
        pred_pos = np.clip(self.reg_pos.predict(Z), 0.0, 100.0)
        return p_low, p_high, pred_pos


class FiveExpertEnsemble:
    """Manages 5 diverse macro forecasting experts for a single (target, horizon) pair."""

    def __init__(self):
        self.experts = {}
        self.valid_cols: List[str] = []
        self.cap_cols: List[str] = []

    def fit(self, X: pd.DataFrame, y_low: np.ndarray, y_high: np.ndarray, y_pos: np.ndarray):
        # Drop columns that are >40% NaN in this training slice
        nan_frac = X.isna().mean()
        self.valid_cols = nan_frac[nan_frac < 0.40].index.tolist()
        Xv = X[self.valid_cols]
        self.cap_cols = [c for c in CAPITULATION_COLS if c in self.valid_cols]
        if len(self.cap_cols) < 5:
            self.cap_cols = self.valid_cols[:15]

        n_comp = min(10, max(3, len(self.valid_cols) // 4))

        # Expert 1: Linear Macro Plumbing
        e1_low = _make_linear_clf(0.15).fit(Xv, y_low)
        e1_high = _make_linear_clf(0.15).fit(Xv, y_high)
        e1_pos = _make_linear_reg(100.0).fit(Xv, y_pos)

        # Expert 2: LightGBM Nonlinear Cross-Asset
        e2_low = _make_lgbm_clf().fit(Xv, y_low)
        e2_high = _make_lgbm_clf().fit(Xv, y_high)
        e2_pos = _make_lgbm_reg().fit(Xv, y_pos)

        # Expert 3: HMM Macro Regime
        e3 = HMMRegimeExpert(n_states=4).fit(Xv, y_low, y_high, y_pos)

        # Expert 4: Capitulation & Mean-Reversion (OU / Fear Peak-and-Roll)
        Xcap = Xv[self.cap_cols]
        e4_low = _make_linear_clf(0.3).fit(Xcap, y_low)
        e4_high = _make_linear_clf(0.3).fit(Xcap, y_high)
        e4_pos = _make_linear_reg(30.0).fit(Xcap, y_pos)

        # Expert 5: Dynamic Factor PCA
        e5_low = _make_pca_clf(n_comp, 0.25).fit(Xv, y_low)
        e5_high = _make_pca_clf(n_comp, 0.25).fit(Xv, y_high)
        e5_pos = _make_pca_reg(n_comp, 40.0).fit(Xv, y_pos)

        self.experts = {
            "E1_MacroLinear": (e1_low, e1_high, e1_pos),
            "E2_LightGBM": (e2_low, e2_high, e2_pos),
            "E3_HMM_Regime": e3,
            "E4_CapitulationOU": (e4_low, e4_high, e4_pos),
            "E5_DynamicFactorPCA": (e5_low, e5_high, e5_pos),
        }
        return self

    def predict_all(self, X: pd.DataFrame) -> Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]]:
        Xv = X[self.valid_cols]
        Xcap = Xv[self.cap_cols]
        out: Dict[str, Tuple[np.ndarray, np.ndarray, np.ndarray]] = {}

        for name in EXPERT_NAMES:
            if name == "E3_HMM_Regime":
                p_low, p_high, pos = self.experts[name].predict(Xv)
            elif name == "E4_CapitulationOU":
                c_low, c_high, r_pos = self.experts[name]
                p_low = c_low.predict_proba(Xcap)[:, 1]
                p_high = c_high.predict_proba(Xcap)[:, 1]
                pos = np.clip(r_pos.predict(Xcap), 0.0, 100.0)
            else:
                c_low, c_high, r_pos = self.experts[name]
                p_low = c_low.predict_proba(Xv)[:, 1]
                p_high = c_high.predict_proba(Xv)[:, 1]
                pos = np.clip(r_pos.predict(Xv), 0.0, 100.0)

            out[name] = (
                np.clip(p_low, 0.01, 0.99),
                np.clip(p_high, 0.01, 0.99),
                np.clip(pos, 0.0, 100.0),
            )
        return out


class FixedShareHedge:
    """
    Online Multiplicative Weights (Fixed-Share Hedge) for non-stationary markets.
    Scores experts using Asymmetric Proper Scoring (2.5x penalty for calling a High-Zone/crash a Low-Zone!).
    """

    def __init__(self, expert_names: List[str], eta: float = 0.25, alpha: float = 0.03):
        self.expert_names = list(expert_names)
        self.k = len(expert_names)
        self.eta = eta
        self.alpha = alpha
        self.weights = np.full(self.k, 1.0 / self.k, dtype=float)

    def combine(self, expert_preds: Dict[str, Tuple[float, float, float]]) -> Tuple[float, float, float]:
        p_low = sum(self.weights[i] * expert_preds[n][0] for i, n in enumerate(self.expert_names))
        p_high = sum(self.weights[i] * expert_preds[n][1] for i, n in enumerate(self.expert_names))
        pos = sum(self.weights[i] * expert_preds[n][2] for i, n in enumerate(self.expert_names))
        return float(p_low), float(p_high), float(pos)

    @staticmethod
    def asymmetric_loss(
        p_low: float,
        p_high: float,
        pred_pos: float,
        actual_low: float,
        actual_high: float,
        actual_pos: float,
    ) -> float:
        """
        Combined Proper Scoring Loss:
        - Brier Score on Low-Zone (with 2.5x falling-knife penalty when actual_high == 1!)
        - Brier Score on High-Zone
        - Scaled squared error on 0..100 position
        """
        knife_mult = 2.5 if (actual_high == 1.0 and p_low > 0.35) else 1.0
        brier_low = knife_mult * ((p_low - actual_low) ** 2)
        brier_high = (p_high - actual_high) ** 2
        pos_mse = ((pred_pos - actual_pos) / 100.0) ** 2
        return 0.50 * brier_low + 0.25 * brier_high + 0.25 * pos_mse

    def update(
        self,
        expert_preds: Dict[str, Tuple[float, float, float]],
        actual_low: float,
        actual_high: float,
        actual_pos: float,
    ) -> np.ndarray:
        losses = np.array(
            [
                self.asymmetric_loss(
                    expert_preds[n][0],
                    expert_preds[n][1],
                    expert_preds[n][2],
                    actual_low,
                    actual_high,
                    actual_pos,
                )
                for n in self.expert_names
            ],
            dtype=float,
        )
        # Multiplicative weight update
        raw = self.weights * np.exp(-self.eta * losses)
        raw_sum = raw.sum()
        if raw_sum <= 0 or not np.isfinite(raw_sum):
            norm = np.full(self.k, 1.0 / self.k)
        else:
            norm = raw / raw_sum
        # Fixed-share mixing (allows fast recovery on regime shifts)
        self.weights = (1.0 - self.alpha) * norm + (self.alpha / self.k)
        return self.weights.copy()

    def weight_dict(self) -> Dict[str, float]:
        return {n: float(self.weights[i]) for i, n in enumerate(self.expert_names)}
