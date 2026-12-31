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

from config import HORIZONS, OUTPUT_DIR, STATE_DIR, TARGETS, TERMINAL_VERSION
from data_collector import collect_all_data
from features_and_labels import build_macro_features, build_target_features_and_labels
from models_and_scoring import EXPERT_NAMES, FiveExpertEnsemble, FixedShareHedge
from pipeline_utils import load_json_safe, run_step_guarded, write_json_atomic, write_parquet_atomic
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

    write_json_atomic(weights_path, saved_weights)
    new_df = pd.DataFrame(new_logs)
    combined = pd.concat([pred_log, new_df], ignore_index=True).drop_duplicates(subset=["date", "key"], keep="last") if not pred_log.empty else new_df
    write_parquet_atomic(log_path, combined)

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
    print(f"[MASTER PIPELINE {TERMINAL_VERSION}] Start: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", flush=True)
    print("=" * 70, flush=True)

    health_log = []
    out_json = STATE_DIR / "daily_briefing.json"
    prev_brief = load_json_safe(out_json, default={})

    # 1. Engine 1: 56+ Global Futures 5-Expert ML & Delayed Self-Scoring
    # v3.7.2: Compute build_macro_features(df_56) ONCE and share with Expert League
    df_56, cov = run_step_guarded("data_collector_56", collect_all_data, fallback=(None, {}), health_log=health_log)
    if df_56 is not None and not df_56.empty:
        macro_feats_56 = run_step_guarded("build_macro_features", lambda: build_macro_features(df_56), fallback=None, health_log=health_log)
        eng1 = run_step_guarded("engine1_56asset_ml", lambda: run_engine1_56asset_ml(df_56, cov, macro_feats_56), fallback=prev_brief.get("engine1_56asset_ml", {}), health_log=health_log)
    else:
        macro_feats_56 = None
        eng1 = prev_brief.get("engine1_56asset_ml", {})

    # 1B. Engine 4: Polymarket Live Macro Gambler Consensus + 9-Expert Daily Scoring League
    def _run_poly():
        from polymarket_collector import collect_polymarket_consensus
        res = collect_polymarket_consensus()
        print(f"[POLYMARKET] status={res.get('status')} | gambler_up={res.get('gambler_up_prob_pct')}%", flush=True)
        return res
    polymarket_res = run_step_guarded(
        "engine4_polymarket",
        _run_poly,
        fallback=prev_brief.get("engine4_polymarket", {"status": "FAILED", "source": "❌ 수집 실패", "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M KST"), "top_markets": []}),
        health_log=health_log,
    )

    if df_56 is not None and macro_feats_56 is not None:
        def _run_league():
            from expert_league import run_daily_expert_league
            res = run_daily_expert_league(df_56, macro_feats_56, build_target_features_and_labels, polymarket_res)
            print(f"[EXPERT LEAGUE] Regime={res.get('today_regime')} | TopAce={res.get('top_ace', {}).get('name_kr')} | Ace5D={res.get('ace_verdict', {}).get('ace_5d_up_prob_pct')}%", flush=True)
            return res
        league_res = run_step_guarded("engine5_expert_league", _run_league, fallback=prev_brief.get("engine5_expert_league", {"status": "FAILED"}), health_log=health_log)
    else:
        league_res = prev_brief.get("engine5_expert_league", {"status": "FAILED"})

    # 1C. Engine 6: Official WSJ NYSE/NASDAQ ZBT Market Breadth
    def _run_breadth():
        from breadth_collector import collect_market_breadth
        return collect_market_breadth()
    breadth_res = run_step_guarded("engine6_market_breadth", _run_breadth, fallback=prev_brief.get("engine6_market_breadth", {}), health_log=health_log)

    # 2. Engine 2: 66-Year Historical Macro AI & Top 7 Historical Twins (guarded)
    def _run_eng2():
        w64 = collect_64yr_weekly_data()
        f64 = build_64yr_features(w64)
        run_64yr_ai_vs_macd(w64, f64)
        return json.loads((OUTPUT_DIR / "v6_64yr_ai_vs_macd.json").read_text(encoding="utf-8"))["today_2026_12_reading"]
    eng2 = run_step_guarded("engine2_66yr_macro_ai", _run_eng2, fallback=prev_brief.get("engine2_66yr_historical_ai", {}), health_log=health_log)

    # 3. Engine 3: 40-Year 17-Strategy Survival Battle v2 Today's Signals (guarded)
    def _run_eng3():
        df_40 = load_40yr_daily_data()
        strats = run_14_strategy_battle(df_40)
        generate_interactive_html(strats, str(df_40.index[-1].date()))
        return [
            {
                "rank": i + 1,
                "name": s["name"],
                "tier": s.get("net_tier", s.get("tier", "B")),
                "martin_ratio": s.get("net_martin_ratio", s.get("martin_ratio", 0)),
                "eff_score": s.get("net_eff_score", s["eff_score"]),
                "net_final_eok": s.get("net_final_eok", s["final_eok"]),
                "friction_drag_pct": s.get("friction_drag_pct", 0.0),
                "reality_grade": s.get("reality_grade", "🟢 실전 견고"),
                "today_signal": s["today_signal"],
            }
            for i, s in enumerate(sorted(strats, key=lambda x: x.get("net_martin_ratio", x.get("martin_ratio", x["eff_score"])), reverse=True)[:6])
        ]
    top_strats = run_step_guarded("engine3_40yr_battle_v2", _run_eng3, fallback=prev_brief.get("engine3_40yr_top_strategies", []), health_log=health_log)

    briefing = {
        "generated_at_kst": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "us_market_close_date": eng1.get("as_of_date") or prev_brief.get("us_market_close_date", ""),
        "data_health": cov.get("data_health", prev_brief.get("data_health", {})),
        "engine1_56asset_ml": eng1,
        "engine2_66yr_historical_ai": eng2,
        "engine3_40yr_top_strategies": top_strats,
        "engine4_polymarket": polymarket_res,
        "engine5_expert_league": league_res,
        "engine6_market_breadth": {
            "status": breadth_res.get("status") if isinstance(breadth_res, dict) else "UNKNOWN",
            "as_of_date": breadth_res.get("as_of_date") if isinstance(breadth_res, dict) else None,
            "zbt": breadth_res.get("zbt") if isinstance(breadth_res, dict) else None,
        },
    }

    write_json_atomic(out_json, briefing)
    print(f"\n[DONE] Master briefing saved atomically -> {out_json}", flush=True)

    # 4. Run Daily/Weekly Candle + Volume Scanner & Build Unified Command Center (guarded)
    run_step_guarded("ohlcv_scanner", lambda: __import__("ohlcv_scanner").scan_ohlcv_targets(), health_log=health_log)
    run_step_guarded("quant_tools", lambda: __import__("quant_tools").build_quant_tools(), health_log=health_log)
    run_step_guarded("macro_economist_debate", lambda: __import__("macro_economist_debate").run_macro_economist_debate(), health_log=health_log)
    run_step_guarded("macro_v39d_pack", lambda: __import__("macro_v39d_pack").run_macro_v39d_pack(), health_log=health_log)
    run_step_guarded("reflection_memory", lambda: __import__("reflection_memory").run_reflection_memory(), health_log=health_log)
    run_step_guarded("orchestrator", lambda: __import__("orchestrator").run_orchestrator(), health_log=health_log)
    run_step_guarded("narrative_refiner", lambda: __import__("narrative_refiner").run_narrative_refiner(), health_log=health_log)
    run_step_guarded("source_eval", lambda: __import__("source_eval").run_source_evaluation(), health_log=health_log)
    run_step_guarded("morning_scanner", lambda: __import__("morning_scanner").run_morning_scanner(), health_log=health_log)
    run_step_guarded("decision_ledger", lambda: __import__("decision_ledger").run_decision_ledger(), health_log=health_log)
    run_step_guarded("build_command_center", lambda: __import__("build_quant_command_center").build_command_center(), health_log=health_log)

    write_json_atomic(STATE_DIR / "pipeline_health.json", {
        "schema_version": "1.0",
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S KST"),
        "ok_count": sum(1 for x in health_log if x["status"] == "OK"),
        "total_steps": len(health_log),
        "steps": health_log,
    })


if __name__ == "__main__":
    run_master_pipeline()
