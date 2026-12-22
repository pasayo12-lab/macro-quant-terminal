"""Macro State Feature Engine (causal) & 5/20/200D Forward Cycle Position Labeler."""

from typing import Dict, Tuple

import numpy as np
import pandas as pd

from config import ASSET_UNIVERSE, HIGH_ZONE_MIN, HORIZONS, LOW_ZONE_MAX, SECTOR_NAMES


def _rolling_zscore(s: pd.Series, window: int) -> pd.Series:
    mean = s.rolling(window, min_periods=max(10, window // 3)).mean()
    std = s.rolling(window, min_periods=max(10, window // 3)).std()
    return (s - mean) / std.replace(0, np.nan)


def _rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(period, min_periods=period).mean()
    loss = (-delta.clip(upper=0)).rolling(period, min_periods=period).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def _past_position(close: pd.Series, window: int) -> pd.Series:
    """Strictly causal (past-only) 0..100 position within [t-window, t]."""
    lo = close.rolling(window, min_periods=max(3, window // 2)).min()
    hi = close.rolling(window, min_periods=max(3, window // 2)).max()
    rng = (hi - lo).replace(0, np.nan)
    return ((close - lo) / rng) * 100.0


def build_macro_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Build strictly causal macro features from the 56+ Global Futures & FRED dataset.
    Every feature at index t uses ONLY data available at <= t.
    """
    feats = pd.DataFrame(index=df.index)

    # 1. Sector Composite Indices (equal-weighted daily log returns -> cumulative index)
    sector_map: Dict[str, list] = {sec: [] for sec in SECTOR_NAMES}
    for name, (sector, _) in ASSET_UNIVERSE.items():
        if sector in sector_map and name in df.columns:
            # Exclude yield series from bond price composite
            if name == "US_10Y_YIELD":
                continue
            sector_map[sector].append(name)

    sector_indices = pd.DataFrame(index=df.index)
    for sec, cols in sector_map.items():
        if not cols:
            continue
        log_rets = np.log(df[cols] / df[cols].shift(1)).replace([np.inf, -np.inf], np.nan)
        # Clip extreme single-day futures roll glitches (> +/-15%)
        log_rets = log_rets.clip(-0.15, 0.15)
        sec_ret = log_rets.mean(axis=1).fillna(0.0)
        sec_idx = np.exp(sec_ret.cumsum())
        sector_indices[sec] = sec_idx

        feats[f"sec_{sec}_ret5"] = sec_idx.pct_change(5)
        feats[f"sec_{sec}_ret20"] = sec_idx.pct_change(20)
        feats[f"sec_{sec}_ret60"] = sec_idx.pct_change(60)
        feats[f"sec_{sec}_ret200"] = sec_idx.pct_change(200)
        feats[f"sec_{sec}_z60"] = _rolling_zscore(sec_idx, 60)
        feats[f"sec_{sec}_vol20"] = sec_ret.rolling(20, min_periods=10).std() * np.sqrt(252)

    # 2. Cross-Asset Macro Plumbing Ratios & Spreads
    def _add_ratio(name: str, num: str, den: str):
        if num in df.columns and den in df.columns:
            ratio = df[num] / df[den].replace(0, np.nan)
            feats[f"{name}_ret5"] = ratio.pct_change(5)
            feats[f"{name}_ret20"] = ratio.pct_change(20)
            feats[f"{name}_ret60"] = ratio.pct_change(60)
            feats[f"{name}_z60"] = _rolling_zscore(ratio, 60)
            feats[f"{name}_z200"] = _rolling_zscore(ratio, 200)
            # Acceleration: 2nd derivative of 10-day momentum
            vel10 = ratio.pct_change(10)
            feats[f"{name}_accel10"] = vel10 - vel10.shift(10)

    _add_ratio("copper_gold", "COPPER", "GOLD")
    _add_ratio("lumber_gold", "LUMBER", "GOLD")
    _add_ratio("silver_gold", "SILVER", "GOLD")
    _add_ratio("aud_jpy", "AUD_FX", "JPY_FX")
    _add_ratio("russell_sp", "RUSSELL_FUT", "SP500_FUT")
    _add_ratio("soxx_spy", "SOXX", "SPY")
    _add_ratio("qqq_spy", "QQQ", "SPY")

    # Crack spread proxy (Refined products vs WTI)
    if all(c in df.columns for c in ("GASOLINE_RBOB", "HEATING_OIL", "WTI_OIL")):
        refined_ret20 = 0.5 * (df["GASOLINE_RBOB"].pct_change(20) + df["HEATING_OIL"].pct_change(20))
        feats["crack_spread_20d"] = refined_ret20 - df["WTI_OIL"].pct_change(20)

    # 3. Volatility & Fear Peak-and-Roll (Velocity & Acceleration)
    if "VIX" in df.columns:
        vix = df["VIX"]
        feats["vix_level"] = vix
        feats["vix_z60"] = _rolling_zscore(vix, 60)
        feats["vix_z200"] = _rolling_zscore(vix, 200)
        vix_vel5 = vix.diff(5)
        feats["vix_vel5"] = vix_vel5
        feats["vix_accel5"] = vix_vel5 - vix_vel5.shift(5)  # Negative = fear decelerating!
        feats["vix_dist_hi20"] = vix / vix.rolling(20, min_periods=5).max() - 1.0
        if "VIX3M" in df.columns:
            vix_term = vix / df["VIX3M"].replace(0, np.nan)
            feats["vix_term_ratio"] = vix_term
            feats["vix_term_z60"] = _rolling_zscore(vix_term, 60)
            feats["vix_term_vel5"] = vix_term.diff(5)

    # 4. Yield Curve & Credit Spreads (FRED Macro Plumbing)
    if "FRED_DGS10" in df.columns and "FRED_DGS2" in df.columns:
        yc_10_2 = df["FRED_DGS10"] - df["FRED_DGS2"]
        feats["yc_10y2y_level"] = yc_10_2
        feats["yc_10y2y_chg20"] = yc_10_2.diff(20)
        feats["yc_10y2y_chg60"] = yc_10_2.diff(60)
        feats["yc_10y2y_z200"] = _rolling_zscore(yc_10_2, 200)

    if "FRED_DGS10" in df.columns and "FRED_DGS3MO" in df.columns:
        yc_10_3m = df["FRED_DGS10"] - df["FRED_DGS3MO"]
        feats["yc_10y3m_level"] = yc_10_3m
        feats["yc_10y3m_chg60"] = yc_10_3m.diff(60)

    if "FRED_DGS10" in df.columns:
        dgs10 = df["FRED_DGS10"]
        feats["dgs10_level"] = dgs10
        feats["dgs10_chg20"] = dgs10.diff(20)
        feats["dgs10_chg60"] = dgs10.diff(60)
        feats["dgs10_accel10"] = dgs10.diff(10) - dgs10.diff(10).shift(10)

    if "FRED_HY_OAS" in df.columns:
        hy = df["FRED_HY_OAS"]
        feats["hy_oas_level"] = hy
        feats["hy_oas_z60"] = _rolling_zscore(hy, 60)
        feats["hy_oas_z200"] = _rolling_zscore(hy, 200)
        hy_vel10 = hy.diff(10)
        feats["hy_oas_vel10"] = hy_vel10
        feats["hy_oas_accel10"] = hy_vel10 - hy_vel10.shift(10)
        feats["hy_oas_dist_hi60"] = hy / hy.rolling(60, min_periods=20).max() - 1.0
        if "FRED_IG_OAS" in df.columns:
            feats["hy_ig_spread"] = hy - df["FRED_IG_OAS"]

    if "FRED_T10YIE" in df.columns:
        feats["breakeven_10y"] = df["FRED_T10YIE"]
        feats["breakeven_10y_chg20"] = df["FRED_T10YIE"].diff(20)

    # 5. Dollar Liquidity & Crypto Risk Appetite
    if "USD_DXY" in df.columns:
        dxy = df["USD_DXY"]
        feats["dxy_ret20"] = dxy.pct_change(20)
        feats["dxy_ret60"] = dxy.pct_change(60)
        feats["dxy_z60"] = _rolling_zscore(dxy, 60)
        dxy_vel10 = dxy.pct_change(10)
        feats["dxy_accel10"] = dxy_vel10 - dxy_vel10.shift(10)

    if "BITCOIN" in df.columns:
        feats["btc_ret20"] = df["BITCOIN"].pct_change(20).clip(-1.0, 1.0)
        feats["btc_z60"] = _rolling_zscore(df["BITCOIN"], 60)

    # 6. Global Equity Breadth (% of 7 global equity indices above 20D & 200D MA)
    eq_cols = sector_map.get("equities", [])
    if eq_cols:
        above20 = (df[eq_cols] > df[eq_cols].rolling(20, min_periods=10).mean()).mean(axis=1)
        above200 = (df[eq_cols] > df[eq_cols].rolling(200, min_periods=60).mean()).mean(axis=1)
        feats["global_eq_breadth_20d"] = above20
        feats["global_eq_breadth_200d"] = above200

    # 7. Composite Macro Factors (Growth vs Inflation — Ray Dalio 4-Regime Axes)
    infl_cols = [c for c in ("sec_energy_ret20", "sec_grains_ret20", "sec_softs_ret20") if c in feats.columns]
    if infl_cols:
        feats["macro_inflation_20d"] = feats[infl_cols].mean(axis=1)
    infl_cols60 = [c for c in ("sec_energy_ret60", "sec_grains_ret60", "sec_softs_ret60") if c in feats.columns]
    if infl_cols60:
        feats["macro_inflation_60d"] = feats[infl_cols60].mean(axis=1)

    growth_cols = [c for c in ("sec_industrial_metals_ret20", "copper_gold_ret20", "aud_jpy_ret20", "sec_equities_ret20") if c in feats.columns]
    if growth_cols:
        feats["macro_growth_20d"] = feats[growth_cols].mean(axis=1)
    growth_cols60 = [c for c in ("sec_industrial_metals_ret60", "copper_gold_ret60", "aud_jpy_ret60", "sec_equities_ret60") if c in feats.columns]
    if growth_cols60:
        feats["macro_growth_60d"] = feats[growth_cols60].mean(axis=1)

    return feats.replace([np.inf, -np.inf], np.nan)


def build_target_features_and_labels(
    df: pd.DataFrame,
    macro_feats: pd.DataFrame,
    target: str,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Combine global macro features with target-specific past-only features & divergences,
    and compute Forward Cycle Position labels (0..100) for 5D, 20D, 200D horizons.
    """
    close = df[target].dropna()
    X = macro_feats.reindex(close.index).copy()

    # Target-specific causal (past-only) technical context
    X["tgt_ret1"] = close.pct_change(1)
    X["tgt_ret5"] = close.pct_change(5)
    X["tgt_ret20"] = close.pct_change(20)
    X["tgt_ret60"] = close.pct_change(60)
    X["tgt_ret200"] = close.pct_change(200)

    X["tgt_past_pos_5d"] = _past_position(close, 5)
    X["tgt_past_pos_20d"] = _past_position(close, 20)
    X["tgt_past_pos_60d"] = _past_position(close, 60)
    X["tgt_past_pos_200d"] = _past_position(close, 200)

    X["tgt_dist_ma20"] = close / close.rolling(20, min_periods=10).mean() - 1.0
    X["tgt_dist_ma50"] = close / close.rolling(50, min_periods=20).mean() - 1.0
    X["tgt_dist_ma200"] = close / close.rolling(200, min_periods=60).mean() - 1.0

    X["tgt_dd_20d"] = close / close.rolling(20, min_periods=5).max() - 1.0
    X["tgt_dd_60d"] = close / close.rolling(60, min_periods=20).max() - 1.0
    X["tgt_dd_200d"] = close / close.rolling(200, min_periods=60).max() - 1.0

    X["tgt_rsi14"] = _rsi(close, 14)
    X["tgt_vol20"] = close.pct_change().rolling(20, min_periods=10).std() * np.sqrt(252)
    X["tgt_vol_ratio"] = (
        close.pct_change().rolling(5, min_periods=3).std()
        / close.pct_change().rolling(60, min_periods=20).std().replace(0, np.nan)
    )

    # Cross-Asset Macro Divergence (Target panic vs Macro Plumbing stability)
    if "macro_growth_20d" in X.columns:
        X["div_tgt_vs_growth20"] = X["tgt_ret20"] - X["macro_growth_20d"]
    if "copper_gold_ret20" in X.columns:
        X["div_tgt_vs_copper_gold20"] = X["tgt_ret20"] - X["copper_gold_ret20"]
    if "hy_oas_z60" in X.columns:
        # High positive value = target deeply oversold while credit spreads are NOT blowing out
        X["div_tgt_dd_vs_credit"] = -X["tgt_dd_20d"] * 10.0 - X["hy_oas_z60"]

    X = X.replace([np.inf, -np.inf], np.nan)

    # Forward Cycle Position Labels (0..100) — strictly forward-looking targets for training/scoring
    labels = pd.DataFrame(index=close.index)
    prices = close.values
    n = len(prices)

    for h in HORIZONS:
        pos_arr = np.full(n, np.nan)
        ret_arr = np.full(n, np.nan)
        mfe_arr = np.full(n, np.nan)
        mae_arr = np.full(n, np.nan)

        for i in range(n - h):
            window = prices[i : i + h + 1]
            p0 = window[0]
            lo = np.min(window)
            hi = np.max(window)
            if hi > lo:
                pos_arr[i] = ((p0 - lo) / (hi - lo)) * 100.0
            else:
                pos_arr[i] = 50.0
            ret_arr[i] = (window[-1] / p0) - 1.0
            mfe_arr[i] = (hi / p0) - 1.0
            mae_arr[i] = (lo / p0) - 1.0

        labels[f"y_pos_{h}d"] = pos_arr
        labels[f"y_low_{h}d"] = np.where(np.isnan(pos_arr), np.nan, (pos_arr <= LOW_ZONE_MAX).astype(float))
        labels[f"y_high_{h}d"] = np.where(np.isnan(pos_arr), np.nan, (pos_arr >= HIGH_ZONE_MIN).astype(float))
        labels[f"fwd_ret_{h}d"] = ret_arr
        labels[f"fwd_mfe_{h}d"] = mfe_arr
        labels[f"fwd_mae_{h}d"] = mae_arr

    return X, labels
