"""
Unified Daily Master Pipeline ("데이터·ML·채점은 AI가, 판단은 내가")
Combines all 3 engines in one run:
  1) 56+ Global Futures 5-Expert ML & Delayed Self-Scoring (SPY, QQQ, SOXX x 5D/20D/200D)
  2) 66-Year Historical Macro AI & Top 5 Historical Twins (1960-2026)
  3) 40-Year 14-Strategy Survival Battle Today's Signals (1986-2026)
Outputs:
  - state/daily_briefing.json (structured data for AI morning briefing)
  - outputs/master_briefing.html (dark-mode quant terminal dashboard)
"""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "engine"))

import numpy as np
import pandas as pd

from config import HORIZONS, OUTPUT_DIR, STATE_DIR, TARGETS
from data_collector import collect_all_data
from features_and_labels import build_macro_features, build_target_features_and_labels
from models_and_scoring import EXPERT_NAMES, FiveExpertEnsemble, FixedShareHedge
from v6_64yr_macro_ai import build_64yr_features, collect_64yr_weekly_data, run_64yr_ai_vs_macd
from v7_40yr_strategy_battle import generate_interactive_html, load_40yr_daily_data, run_14_strategy_battle


def run_engine1_56asset_ml(df: pd.DataFrame, cov: dict = None, macro_feats: pd.DataFrame = None) -> dict:
    if macro_feats is None:
        macro_feats = build_macro_features(df)
    log_path = STATE_DIR / "prediction_log.parquet"
    weights_path = STATE_DIR / "hedge_weights.json"

    saved_weights = json.loads(weights_path.read_text(encoding="utf-8")) if weights_path.exists() else {}
    pred_log = pd.read_parquet(log_path) if log_path.exists() else pd.DataFrame()

    today_date = df.index[-1]
    results = {}
    new_logs = []
    scored_today = 0

    for target in TARGETS:
        X, labels = build_target_features_and_labels(df, macro_feats, target)
        results[target] = {}
        for h in HORIZONS:
            key = f"{target}_{h}d"
            y_pos = labels[f"y_pos_{h}d"].values
            y_low = labels[f"y_low_{h}d"].values
            y_high = labels[f"y_high_{h}d"].values

            valid = ~np.isnan(y_pos)
            valid[:250] = False

            ens = FiveExpertEnsemble().fit(
                X.iloc[valid],
                y_low[valid].astype(int),
                y_high[valid].astype(int),
                y_pos[valid],
            )
            hedge = FixedShareHedge(EXPERT_NAMES)
            if key in saved_weights:
                hedge.weights = np.array([saved_weights[key].get(n, 0.2) for n in EXPERT_NAMES], dtype=float)
                hedge.weights /= hedge.weights.sum()

            # Score matured predictions
            if not pred_log.empty and "scored" in pred_log.columns:
                unscored = pred_log[(pred_log["key"] == key) & (~pred_log["scored"])]
                for idx_row, row in unscored.iterrows():
                    pdate = pd.Timestamp(row["date"])
                    if pdate in labels.index and not np.isnan(labels.loc[pdate, f"y_pos_{h}d"]):
                        exp_p = {n: (row[f"{n}_plow"], row[f"{n}_phigh"], row[f"{n}_pos"]) for n in EXPERT_NAMES}
                        hedge.update(
                            exp_p,
                            float(labels.loc[pdate, f"y_low_{h}d"]),
                            float(labels.loc[pdate, f"y_high_{h}d"]),
                            float(labels.loc[pdate, f"y_pos_{h}d"]),
                        )
                        pred_log.loc[idx_row, "scored"] = True
                        pred_log.loc[idx_row, "actual_pos"] = float(labels.loc[pdate, f"y_pos_{h}d"])
                        scored_today += 1

            saved_weights[key] = hedge.weight_dict()

            exp_arr = ens.predict_all(X.iloc[-1:])
            exp_preds = {n: (float(v[0][0]), float(v[1][0]), float(v[2][0])) for n, v in exp_arr.items()}
            p_low, p_high, pred_pos = hedge.combine(exp_preds)

            results[target][f"{h}D"] = {
                "pred_pos_0_100": round(pred_pos, 1),
                "low_zone_prob_pct": round(p_low * 100, 1),
                "high_zone_warn_pct": round(p_high * 100, 1),
            }

            entry = {
                "date": today_date,
                "key": key,
                "pred_pos": pred_pos,
                "p_low": p_low,
                "p_high": p_high,
                "scored": False,
                "actual_pos": np.nan,
            }
            for n in EXPERT_NAMES:
                entry[f"{n}_plow"] = exp_preds[n][0]
                entry[f"{n}_phigh"] = exp_preds[n][1]
                entry[f"{n}_pos"] = exp_preds[n][2]
            new_logs.append(entry)

    weights_path.write_text(json.dumps(saved_weights, indent=2), encoding="utf-8")
    new_df = pd.DataFrame(new_logs)
    combined = pd.concat([pred_log, new_df], ignore_index=True).drop_duplicates(subset=["date", "key"], keep="last") if not pred_log.empty else new_df
    combined.to_parquet(log_path, index=False)

    # Extract key macro pulse snapshot with exact source & fetch timestamp
    fetched_ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    fred_failed_set = set(cov.get("data_health", {}).get("fred_failed", [])) if isinstance(cov, dict) else set()
    pulse_specs = [
        ("VIX", "VIX 공포지수", "Yahoo Finance (^VIX)", False),
        ("FRED_HY_OAS", "하이일드 신용스프레드", "FRED (BAMLH0A0HYM2)" if "FRED_HY_OAS" not in fred_failed_set else "❌ FRED 실패 → Yahoo (IEF/HYG 대체)", "FRED_HY_OAS" in fred_failed_set),
        ("USD_DXY", "달러 인덱스", "Yahoo Finance (DX-Y.NYB)", False),
        ("FRED_DGS10", "미국 10년물 금리", "FRED (DGS10)" if "FRED_DGS10" not in fred_failed_set else "❌ FRED 실패 → Yahoo (^TNX 대체)", "FRED_DGS10" in fred_failed_set),
        ("US_2Y_NOTE", "미국채 2년물 선물", "Yahoo Finance (ZT=F)", False),
        ("SP500_FUT", "S&P500 선물", "Yahoo Finance (ES=F)", False),
        ("COPPER", "구리 선물", "Yahoo Finance (HG=F)", False),
        ("WTI_OIL", "WTI 원유", "Yahoo Finance (CL=F)", False),
        ("GOLD", "금 선물", "Yahoo Finance (GC=F)", False),
        ("SILVER", "은 선물", "Yahoo Finance (SI=F)", False),
        ("CORN", "옥수수 선물", "Yahoo Finance (ZC=F)", False),
        ("SOYBEANS", "대두 선물", "Yahoo Finance (ZS=F)", False),
    ]
    pulse = {}
    for col, label, src_txt, is_fb in pulse_specs:
        if col in df.columns and len(df[col].dropna()) > 21:
            s = df[col].dropna()
            pulse[label] = {
                "now": round(float(s.iloc[-1]), 2),
                "chg_5d_pct": round(float((s.iloc[-1] / s.iloc[-6] - 1) * 100), 2) if col not in ("FRED_HY_OAS", "FRED_DGS10") else round(float(s.iloc[-1] - s.iloc[-6]), 2),
                "chg_20d_pct": round(float((s.iloc[-1] / s.iloc[-21] - 1) * 100), 2) if col not in ("FRED_HY_OAS", "FRED_DGS10") else round(float(s.iloc[-1] - s.iloc[-21]), 2),
                "source": src_txt,
                "fetched_at": fetched_ts,
                "status": "FALLBACK" if is_fb else "OK",
            }
        else:
            pulse[label] = {
                "now": None,
                "chg_5d_pct": None,
                "chg_20d_pct": None,
                "source": f"❌ 수집 실패 ({col})",
                "fetched_at": fetched_ts,
                "status": "FAILED",
            }

    return {
        "as_of_date": str(today_date.date()),
        "predictions": results,
        "macro_pulse": pulse,
        "scored_matured_today": scored_today,
        "total_logged_predictions": int(len(combined)),
    }


def run_master_pipeline():
    print("=" * 70, flush=True)
    print(f"[MASTER PIPELINE] Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", flush=True)
    print("=" * 70, flush=True)

    # 1. Engine 1: 56+ Global Futures 5-Expert ML & Delayed Self-Scoring
    # v3.7.2: Compute build_macro_features(df_56) ONCE and share with Expert League
    df_56, cov = collect_all_data()
    macro_feats_56 = build_macro_features(df_56)
    eng1 = run_engine1_56asset_ml(df_56, cov, macro_feats_56)

    # 1B. Engine 4: Polymarket Live Macro Gambler Consensus + 9-Expert Daily Scoring League
    polymarket_res = {"status": "FAILED", "source": "❌ 수집 실패", "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M KST"), "top_markets": []}
    league_res = {"status": "FAILED"}
    try:
        from polymarket_collector import collect_polymarket_consensus
        polymarket_res = collect_polymarket_consensus()
        print(f"[POLYMARKET] status={polymarket_res.get('status')} | gambler_up={polymarket_res.get('gambler_up_prob_pct')}%", flush=True)
    except Exception as exc:
        print(f"[WARN] Polymarket collector failed: {exc}", flush=True)

    try:
        from expert_league import run_daily_expert_league
        league_res = run_daily_expert_league(df_56, macro_feats_56, build_target_features_and_labels, polymarket_res)
        print(f"[EXPERT LEAGUE] Regime={league_res.get('today_regime')} | TopAce={league_res.get('top_ace', {}).get('name_kr')} | Ace5D={league_res.get('ace_verdict', {}).get('ace_5d_up_prob_pct')}%", flush=True)
    except Exception as exc:
        print(f"[WARN] Expert league failed: {exc}", flush=True)

    # 2. Engine 2: 66-Year Historical Macro AI & Top 7 Historical Twins
    w64 = collect_64yr_weekly_data()
    f64 = build_64yr_features(w64)
    run_64yr_ai_vs_macd(w64, f64)
    eng2 = json.loads((OUTPUT_DIR / "v6_64yr_ai_vs_macd.json").read_text(encoding="utf-8"))["today_2026_12_reading"]

    # 3. Engine 3: 40-Year 14-Strategy Survival Battle Today's Signals
    df_40 = load_40yr_daily_data()
    strats = run_14_strategy_battle(df_40)
    generate_interactive_html(strats, str(df_40.index[-1].date()))

    top_strats = [
        {"rank": i + 1, "name": s["name"], "eff_score": s["eff_score"], "today_signal": s["today_signal"]}
        for i, s in enumerate(sorted(strats, key=lambda x: x["eff_score"], reverse=True)[:6])
    ]

    briefing = {
        "generated_at_kst": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "us_market_close_date": eng1["as_of_date"],
        "data_health": cov.get("data_health", {}),
        "engine1_56asset_ml": eng1,
        "engine2_66yr_historical_ai": eng2,
        "engine3_40yr_top_strategies": top_strats,
        "engine4_polymarket": polymarket_res,
        "engine5_expert_league": league_res,
    }

    out_json = STATE_DIR / "daily_briefing.json"
    out_json.write_text(json.dumps(briefing, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n[DONE] Master briefing saved -> {out_json}", flush=True)

    # 4. Run Daily/Weekly Candle + Volume Scanner & Build Unified Command Center (non-breaking)
    try:
        from ohlcv_scanner import scan_ohlcv_targets
        scan_ohlcv_targets()
    except Exception as exc:
        print(f"[WARN] OHLCV scanner skipped: {exc}", flush=True)

    try:
        from quant_tools import build_quant_tools
        build_quant_tools()
    except Exception as exc:
        print(f"[WARN] Quant tools v1.6 skipped: {exc}", flush=True)

    try:
        from macro_economist_debate import run_macro_economist_debate
        run_macro_economist_debate()
    except Exception as exc:
        print(f"[WARN] Macro economist debate v2.2 skipped: {exc}", flush=True)

    try:
        from reflection_memory import run_reflection_memory
        run_reflection_memory()
    except Exception as exc:
        print(f"[WARN] Reflection memory v2.0 skipped: {exc}", flush=True)

    try:
        from orchestrator import run_orchestrator
        run_orchestrator()
    except Exception as exc:
        print(f"[WARN] Orchestrator v1.9 skipped: {exc}", flush=True)

    try:
        from build_quant_command_center import build_command_center
        build_command_center()
    except Exception as exc:
        print(f"[WARN] Command center render skipped: {exc}", flush=True)


if __name__ == "__main__":
    run_master_pipeline()
