"""
V6 64-Year Historical Macro AI Engine (1962-2026)
Covers ALL major crashes:
  - 1973-1974 Oil Shock (Stagflation)
  - 1980-1982 Volcker Rate Shock
  - 1987 Black Monday
  - 2000-2002 Dot-Com Bubble
  - 2007-2009 Global Financial Crisis
  - 2020 COVID Shock
  - 2022 Inflation Bear
  - 2025.04 Tariff Shock
  - 2026.10-12 AI/Rate Correction

Combines:
  1) Meteorological Analog Forecasting (k-NN Historical Twin Matcher across 64 years of macro states)
  2) Expanding Walk-Forward ML Probability Model (predicting 13W/26W/52W Bottom-Zone & Forward Return)
  3) Direct Head-to-Head Verification against Weekly MACD Golden Cross (1972-2026, 54 years!)
"""

import io
import json
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests
import yfinance as yf
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from pipeline_utils import write_json_atomic, write_parquet_atomic

warnings.filterwarnings("ignore")

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "outputs"
DATA_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

START_64Y = "1960-01-01"

# 64-Year Free FRED Macro Series (all go back to 1950s-1962!)
FRED_64Y = {
    "GS10": "GS10",          # 10Y Treasury Yield (1953+)
    "GS1": "GS1",            # 1Y Treasury Yield (1953+) -> 10Y-1Y Yield Curve since 1953!
    "FEDFUNDS": "FEDFUNDS",  # Fed Funds Rate (1954+)
    "BAA": "BAA",            # Moody's Baa Corporate Bond Yield (1919+) -> Credit Spread = BAA - GS10 since 1953!
    "CPI": "CPIAUCSL",       # US CPI Inflation (1947+)
    "UNRATE": "UNRATE",      # Unemployment Rate (1948+)
    "INDPRO": "INDPRO",      # Industrial Production (1919+)
    "OIL": "WTISPLC",        # Spot Crude Oil WTI (1946+!)
    "M2": "M2SL",            # Money Supply M2 (1959+)
}


def _fetch_fred(series_id: str, start: str = START_64Y) -> pd.Series:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start}"
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "text/csv,*/*",
    }
    r = requests.get(url, headers=hdrs, timeout=4)
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    c0, c1 = df.columns[0], df.columns[1]
    dates = pd.to_datetime(df[c0], errors="coerce")
    vals = pd.to_numeric(df[c1], errors="coerce")
    s = pd.Series(vals.values, index=dates, name=series_id).dropna()
    return s[s.index.notna()]


def collect_64yr_weekly_data(force_full: bool = False) -> pd.DataFrame:
    cache = DATA_DIR / "macro_64yr_weekly.parquet"
    if cache.exists() and not force_full:
        w_old = pd.read_parquet(cache)
        if len(w_old) > 3000:
            fetch_from = str((w_old.index.max() - pd.Timedelta(days=60)).date())
            print(f"[FAST] Updating 66-year weekly cache incrementally from {fetch_from}...", flush=True)
            try:
                sp = yf.download("^GSPC", start=fetch_from, auto_adjust=True, progress=False, threads=False)
                if sp is None or sp.empty or "Close" not in sp.columns:
                    print("[WARN] ^GSPC incremental download empty — reusing cached 66-year dataset.", flush=True)
                    return w_old
                close = sp["Close"].iloc[:, 0] if isinstance(sp["Close"], pd.DataFrame) else sp["Close"]
                close = close.dropna()
                if close.empty:
                    print("[WARN] ^GSPC close series empty — reusing cached 66-year dataset.", flush=True)
                    return w_old
                close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
                sp_w = close.resample("W-FRI").last().dropna()
                sp_o = close.resample("W-FRI").first().reindex(sp_w.index)
            except Exception as exc:
                print(f"[WARN] 66-year incremental Yahoo failed ({exc}) — reusing cached dataset.", flush=True)
                return w_old

            new_w = pd.DataFrame(index=sp_w.index)
            new_w["sp500"] = sp_w
            new_w["sp500_open"] = sp_o
            fred_inc_start = str((w_old.index.max() - pd.Timedelta(days=120)).date())

            def _fetch_one_64(item):
                f_name, f_id = item
                try:
                    s_raw = _fetch_fred(f_id, fred_inc_start)
                    if f_name in ("CPI", "UNRATE", "INDPRO", "M2"):
                        s_raw.index = s_raw.index + pd.Timedelta(days=30)
                    return f_name, s_raw
                except Exception:
                    return f_name, None

            with ThreadPoolExecutor(max_workers=5) as ex:
                for name, s in ex.map(_fetch_one_64, FRED_64Y.items()):
                    if s is not None:
                        new_w[name] = s.reindex(new_w.index, method="ffill")
            # Merge onto saved 66-year history
            w = pd.concat([w_old.loc[w_old.index < new_w.index.min()], new_w])
            w = w[~w.index.duplicated(keep="last")].sort_index().ffill()
            write_parquet_atomic(cache, w)
            print(f"[DONE] 66-year cache updated -> {w.index[-1].date()} ({len(w)} weeks)", flush=True)
            return w

    print("[INFO] Collecting 66-year dataset (1960 -> 2026) from Yahoo & FRED...", flush=True)
    sp = yf.download("^GSPC", start=START_64Y, auto_adjust=True, progress=False, threads=False)
    close = sp["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()

    w = pd.DataFrame()
    w["sp500"] = close.resample("W-FRI").last().dropna()
    w["sp500_open"] = close.resample("W-FRI").first().reindex(w.index)

    for name, fid in FRED_64Y.items():
        try:
            s = _fetch_fred(fid, START_64Y)
            # Monthly macro series have publication lag (~1 month): shift by 28 days strictly so ZERO look-ahead bias!
            if name in ("CPI", "UNRATE", "INDPRO", "M2"):
                s.index = s.index + pd.Timedelta(days=30)
            s_w = s.reindex(w.index, method="ffill")
            w[name] = s_w
            print(f"  [OK] {name:10s} ({fid}): {s.index.min().date()} -> {s.index.max().date()}", flush=True)
        except Exception as e:
            print(f"  [WARN] {name} failed: {e}", flush=True)

    # Also patch latest Oil & 10Y from daily Yahoo/FRED if monthly lags slightly
    try:
        recent = yf.download(["^TNX", "CL=F"], start="2025-01-01", auto_adjust=True, progress=False, group_by="ticker", threads=False)
        tnx_w = recent["^TNX"]["Close"].dropna()
        tnx_w.index = pd.to_datetime(tnx_w.index).tz_localize(None).normalize()
        tnx_w = tnx_w.resample("W-FRI").last()
        w.loc[w.index >= "2026-01-01", "GS10"] = tnx_w.reindex(w.index).loc[w.index >= "2026-01-01"].combine_first(w.loc[w.index >= "2026-01-01", "GS10"])

        oil_w = recent["CL=F"]["Close"].dropna()
        oil_w.index = pd.to_datetime(oil_w.index).tz_localize(None).normalize()
        oil_w = oil_w.resample("W-FRI").last()
        w.loc[w.index >= "2026-01-01", "OIL"] = oil_w.reindex(w.index).loc[w.index >= "2026-01-01"].combine_first(w.loc[w.index >= "2026-01-01", "OIL"])
    except Exception:
        pass

    w = w.ffill()
    write_parquet_atomic(DATA_DIR / "macro_64yr_weekly.parquet", w)
    print(f"[DONE] 64-year weekly dataset: {len(w)} weeks ({w.index.min().date()} -> {w.index.max().date()})", flush=True)
    return w


def build_64yr_features(w: pd.DataFrame) -> pd.DataFrame:
    """Stationary, era-invariant weekly macro + price cycle features (works identically in 1973, 1987, 2000, 2008, 2022, 2026!)."""
    f = pd.DataFrame(index=w.index)
    p = w["sp500"]

    # Price cycle features
    f["dd_26w"] = p / p.rolling(26).max() - 1.0
    f["dd_52w"] = p / p.rolling(52).max() - 1.0
    f["dd_104w"] = p / p.rolling(104).max() - 1.0
    f["dist_20w"] = p / p.rolling(20).mean() - 1.0
    f["dist_40w"] = p / p.rolling(40).mean() - 1.0
    f["ret_4w"] = p.pct_change(4)
    f["ret_13w"] = p.pct_change(13)
    f["ret_52w"] = p.pct_change(52)
    f["vol_13w"] = p.pct_change().rolling(13).std() * np.sqrt(52)

    # Weekly RSI-14
    d = p.diff()
    rsi = 100.0 - 100.0 / (1.0 + d.clip(lower=0).rolling(14).mean() / (-d.clip(upper=0)).rolling(14).mean().replace(0, np.nan))
    f["rsi_14w"] = rsi

    # Macro Regime Axes (Stationary YoY / changes / spreads!)
    f["yield_curve_10_1"] = w["GS10"] - w["GS1"]
    f["yc_chg_26w"] = f["yield_curve_10_1"].diff(26)
    f["gs10_chg_26w"] = w["GS10"].diff(26)
    f["fed_chg_26w"] = w["FEDFUNDS"].diff(26)

    # Credit spread (BAA - GS10): available since 1953!
    credit = w["BAA"] - w["GS10"]
    f["credit_spread"] = credit
    f["credit_z156w"] = (credit - credit.rolling(156, min_periods=52).mean()) / credit.rolling(156, min_periods=52).std().replace(0, np.nan)
    f["credit_chg_13w"] = credit.diff(13)
    f["credit_off_peak26w"] = credit / credit.rolling(26).max() - 1.0

    # Inflation (CPI YoY & acceleration — catches 1973 & 2022!)
    cpi_yoy = w["CPI"].pct_change(52) * 100.0
    f["cpi_yoy"] = cpi_yoy
    f["cpi_accel_26w"] = cpi_yoy.diff(26)

    # Real Economy (Unemployment Sahm-like surge & Industrial Production YoY)
    f["unrate_chg_26w"] = w["UNRATE"].diff(26)
    f["unrate_above_min52w"] = w["UNRATE"] - w["UNRATE"].rolling(52).min()  # Sahm Rule proxy!
    f["indpro_yoy"] = w["INDPRO"].pct_change(52) * 100.0

    # Oil shock & Liquidity (M2 YoY)
    f["oil_yoy"] = w["OIL"].pct_change(52).clip(-0.7, 3.0)
    f["m2_yoy"] = w["M2"].pct_change(52) * 100.0

    return f.replace([np.inf, -np.inf], np.nan)


def run_64yr_ai_vs_macd(w: pd.DataFrame, f: pd.DataFrame):
    """
    Strictly causal Walk-Forward (1972-2026, 54 years!):
    Compare:
      - Weekly MACD Golden Cross (12, 26, 9)
      - Our 64-Year Macro AI (Historical Analog k-NN + Regularized Macro Probability Model)
    Evaluate on BOTH:
      1) "Is this a Good Buy Zone?" (Future 26-week / 6-month return & crash-avoidance)
      2) Full 54-year 2x Leveraged S&P 500 timing (1972-2026, covering 1973 Oil Shock, 1987, 2000, 2008, 2020, 2022, 2025, 2026!)
    """
    p = w["sp500"]
    n = len(p)

    # Target: Future 26-week (~6 months) return & whether it's a favorable entry (fwd_26w > +4% AND max drawdown in 26w > -12%)
    fwd_13w = np.full(n, np.nan)
    fwd_26w = np.full(n, np.nan)
    fwd_52w = np.full(n, np.nan)
    mae_26w = np.full(n, np.nan)
    good_buy_26w = np.full(n, np.nan)

    arr = p.values
    for i in range(n - 26):
        win26 = arr[i : i + 27]
        fwd_26w[i] = win26[-1] / win26[0] - 1.0
        mae_26w[i] = np.min(win26) / win26[0] - 1.0
        good_buy_26w[i] = 1.0 if (fwd_26w[i] >= 0.04 and mae_26w[i] >= -0.12) else 0.0
    for i in range(n - 13):
        fwd_13w[i] = arr[i + 13] / arr[i] - 1.0
    for i in range(n - 52):
        fwd_52w[i] = arr[i + 52] / arr[i] - 1.0

    # Weekly MACD (12, 26, 9) — strictly causal
    ema12 = p.ewm(span=12, adjust=False).mean()
    ema26 = p.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    macd_sig = macd.ewm(span=9, adjust=False).mean()
    macd_bull = (macd > macd_sig).astype(int)

    # Strictly causal expanding Walk-Forward starting 1972-01-01 (54 years!)
    start_idx = int(w.index.searchsorted(pd.Timestamp("1972-01-01")))
    ai_prob = np.full(n, np.nan)
    ai_exp_ret26 = np.full(n, np.nan)
    analog_prob = np.full(n, np.nan)

    retrain_step = 13  # retrain every quarter
    cols = f.columns.tolist()

    for b0 in range(start_idx, n, retrain_step):
        b1 = min(n, b0 + retrain_step)
        tr_end = b0 - 26  # Strictly purged: 26 weeks embargo!
        mask = np.zeros(n, dtype=bool)
        mask[104:tr_end] = ~np.isnan(good_buy_26w[104:tr_end])
        if mask.sum() < 200:
            continue

        Xtr = f.iloc[mask][cols]
        Xblk = f.iloc[b0:b1][cols]
        y_cls = good_buy_26w[mask].astype(int)
        y_reg = fwd_26w[mask]

        imp = SimpleImputer(strategy="median")
        sc = StandardScaler()
        Xtr_s = sc.fit_transform(imp.fit_transform(Xtr))
        Xblk_s = sc.transform(imp.transform(Xblk))

        # Model A: Regularized Macro Logistic + Ridge
        clf = LogisticRegression(C=0.05, max_iter=300).fit(Xtr_s, y_cls)
        reg = Ridge(alpha=200.0).fit(Xtr_s, y_reg)
        p_lin = clf.predict_proba(Xblk_s)[:, 1]
        r_lin = reg.predict(Xblk_s)

        # Model B: Meteorological Historical Analog Matcher (k=25 closest historical macro twins!)
        nn = NearestNeighbors(n_neighbors=min(25, len(Xtr_s)), metric="euclidean").fit(Xtr_s)
        dists, idxs = nn.kneighbors(Xblk_s)
        w_knn = 1.0 / (dists + 1e-3)
        w_knn /= w_knn.sum(axis=1, keepdims=True)
        p_knn = (w_knn * y_cls[idxs]).sum(axis=1)
        r_knn = (w_knn * y_reg[idxs]).sum(axis=1)

        # Blend 50% Macro ML + 50% Historical Analog Twins
        ai_prob[b0:b1] = 0.5 * p_lin + 0.5 * p_knn
        ai_exp_ret26[b0:b1] = 0.5 * r_lin + 0.5 * r_knn
        analog_prob[b0:b1] = p_knn

    # Head-to-Head Verification over 54 years (1972-2026)
    eval_df = pd.DataFrame({
        "price": p,
        "macd_bull": macd_bull,
        "ai_prob": ai_prob,
        "ai_exp_ret26": ai_exp_ret26,
        "fwd_26w": fwd_26w,
        "mae_26w": mae_26w,
        "good_buy_26w": good_buy_26w,
    }, index=w.index).iloc[start_idx:]

    matured = eval_df.dropna(subset=["fwd_26w", "ai_prob"])

    # 1) Compare Signal Quality: AI High-Confidence Buy (>= 55%) vs MACD Golden Cross vs AI Caution (< 45%)
    ai_buy = matured[matured["ai_prob"] >= 0.55]
    ai_warn = matured[matured["ai_prob"] < 0.45]
    macd_on = matured[matured["macd_bull"] == 1]
    macd_off = matured[matured["macd_bull"] == 0]

    # 2) 54-Year 2x Leveraged S&P 500 Simulation (1972-2026: includes 1973 Oil Shock, 1987, 2000, 2008, 2020, 2022!)
    r_1x = eval_df["price"].pct_change().fillna(0.0)
    r_2x = (2.0 * r_1x - (0.0095 + 0.035) / 52.0).clip(lower=-0.85)
    r_cash = 0.04 / 52.0  # 1972-2026 average T-bill yield ~4%

    sig_macd = eval_df["macd_bull"].shift(1).fillna(0).values
    sig_ai = (eval_df["ai_prob"].shift(1).fillna(0.5) >= 0.50).astype(float).values

    eq_1x = (1 + r_1x).cumprod()
    eq_2x = (1 + r_2x).cumprod()
    eq_macd = pd.Series(1 + np.where(sig_macd == 1, r_2x, r_cash), index=eval_df.index).cumprod()
    eq_ai = pd.Series(1 + np.where(sig_ai == 1, r_2x, r_cash), index=eval_df.index).cumprod()

    def _s(eq):
        yrs = (eq.index[-1] - eq.index[0]).days / 365.25
        cagr = (eq.iloc[-1] ** (1 / yrs) - 1) * 100
        mdd = ((eq / eq.cummax()) - 1).min() * 100
        return {"final_x": round(float(eq.iloc[-1]), 1), "cagr_pct": round(float(cagr), 2), "mdd_pct": round(float(mdd), 1)}

    # 3) FIND TODAY'S TOP 5 HISTORICAL TWINS (from 1962-2025, separated by at least 26 weeks so each is a distinct historical event!)
    tr_mask = ~np.isnan(fwd_26w)
    tr_mask[:104] = False
    tr_indices = np.where(tr_mask)[0]

    imp_all = SimpleImputer(strategy="median")
    sc_all = StandardScaler()
    X_hist_s = sc_all.fit_transform(imp_all.fit_transform(f.iloc[tr_indices][cols]))
    X_now_s = sc_all.transform(imp_all.transform(f.iloc[-1:][cols]))

    dists_all = np.linalg.norm(X_hist_s - X_now_s, axis=1)
    order = np.argsort(dists_all)

    twins = []
    chosen_pos = []
    for idx_ord in order:
        real_i = tr_indices[idx_ord]
        # Require >= 26 weeks separation between distinct historical events
        if any(abs(real_i - prev) < 26 for prev in chosen_pos):
            continue
        chosen_pos.append(real_i)
        sim_score = max(0.0, round(100.0 / (1.0 + dists_all[idx_ord] / 5.0), 1))
        twins.append({
            "date": str(w.index[real_i].date()),
            "similarity_score": sim_score,
            "dd_52w_then_pct": round(float(f["dd_52w"].iloc[real_i] * 100), 1),
            "cpi_yoy_then_pct": round(float(f["cpi_yoy"].iloc[real_i]), 1),
            "credit_spread_then": round(float(f["credit_spread"].iloc[real_i]), 2),
            "after_3m_ret_pct": round(float(fwd_13w[real_i] * 100), 1) if not np.isnan(fwd_13w[real_i]) else None,
            "after_6m_ret_pct": round(float(fwd_26w[real_i] * 100), 1) if not np.isnan(fwd_26w[real_i]) else None,
            "after_6m_worst_dd_pct": round(float(mae_26w[real_i] * 100), 1) if not np.isnan(mae_26w[real_i]) else None,
            "after_1y_ret_pct": round(float(fwd_52w[real_i] * 100), 1) if not np.isnan(fwd_52w[real_i]) else None,
        })
        if len(twins) >= 7:
            break

    report = {
        "eval_period": [str(matured.index[0].date()), str(matured.index[-1].date())],
        "total_weeks": int(len(matured)),
        "signal_quality_6m_forward": {
            "AI_Buy_Signal": {
                "weeks": int(len(ai_buy)),
                "avg_6m_ret_pct": round(float(ai_buy["fwd_26w"].mean() * 100), 2),
                "win_rate_6m_pct": round(float((ai_buy["fwd_26w"] > 0).mean() * 100), 1),
                "avg_worst_dd_6m_pct": round(float(ai_buy["mae_26w"].mean() * 100), 2),
                "good_buy_hit_pct": round(float(ai_buy["good_buy_26w"].mean() * 100), 1),
            },
            "AI_Caution_Signal": {
                "weeks": int(len(ai_warn)),
                "avg_6m_ret_pct": round(float(ai_warn["fwd_26w"].mean() * 100), 2),
                "win_rate_6m_pct": round(float((ai_warn["fwd_26w"] > 0).mean() * 100), 1),
                "avg_worst_dd_6m_pct": round(float(ai_warn["mae_26w"].mean() * 100), 2),
                "good_buy_hit_pct": round(float(ai_warn["good_buy_26w"].mean() * 100), 1),
            },
            "Weekly_MACD_GoldenCross": {
                "weeks": int(len(macd_on)),
                "avg_6m_ret_pct": round(float(macd_on["fwd_26w"].mean() * 100), 2),
                "win_rate_6m_pct": round(float((macd_on["fwd_26w"] > 0).mean() * 100), 1),
                "avg_worst_dd_6m_pct": round(float(macd_on["mae_26w"].mean() * 100), 2),
                "good_buy_hit_pct": round(float(macd_on["good_buy_26w"].mean() * 100), 1),
            },
            "Weekly_MACD_DeadCross": {
                "weeks": int(len(macd_off)),
                "avg_6m_ret_pct": round(float(macd_off["fwd_26w"].mean() * 100), 2),
                "win_rate_6m_pct": round(float((macd_off["fwd_26w"] > 0).mean() * 100), 1),
                "avg_worst_dd_6m_pct": round(float(macd_off["mae_26w"].mean() * 100), 2),
                "good_buy_hit_pct": round(float(macd_off["good_buy_26w"].mean() * 100), 1),
            },
        },
        "54yr_2x_leverage_battle": {
            "SP500_1x_BH": _s(eq_1x),
            "SP500_2x_BH": _s(eq_2x),
            "Weekly_MACD_2x": _s(eq_macd),
            "64yr_Macro_AI_2x": _s(eq_ai),
        },
        "today_2026_12_reading": {
            "date": str(w.index[-1].date()),
            "ai_good_buy_prob_pct": round(float(ai_prob[-1] * 100), 1),
            "analog_twin_buy_prob_pct": round(float(analog_prob[-1] * 100), 1),
            "ai_expected_6m_ret_pct": round(float(ai_exp_ret26[-1] * 100), 1),
            "weekly_macd_status": "골든크로스 (상승)" if macd_bull.iloc[-1] == 1 else "데드크로스 (하락)",
            "top_historical_twins": twins,
        },
    }

    write_json_atomic(OUTPUT_DIR / "v6_64yr_ai_vs_macd.json", report)
    print("\n=== 54-YEAR HEAD-TO-HEAD: 64-YR MACRO AI vs WEEKLY MACD ===")
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    w = collect_64yr_weekly_data()
    f = build_64yr_features(w)
    run_64yr_ai_vs_macd(w, f)
