"""
Patch v1.9 — Multi-Horizon Orchestrator, RMATS Circuit Breaker & Convergence Check
- Standalone zero-network module (<0.1s) reading existing state/*.json outputs.
- Addresses 3 key gaps identified from 2025-2026 quant orchestration research (M3FT, RMATS, TradingAgents):
    1) Mixed-Frequency 4-Horizon Alignment Board:
         초단기 (5분 실시간) / 단기 (1~5일) / 중기 (20~60일) / 장기 (6개월~1년+)
    2) RMATS 4-Trigger Risk Circuit Breaker:
         Vol20 >= 28% | HY Spread >= 5.5% | ES Basis < 0 | VIX/VIX3M >= 1.0
         (2+ triggers -> HARD BLOCK on new leverage buys to protect MDD!)
    3) TradingAgents / RMATS Convergence Check:
         Measures agreement across the 9-Expert League + Bull/Trap pair and dynamically
         scales down Kelly cash deployment when experts disagree (anti-confirmation-bias).
- Saves to state/orchestrator.json.
"""

from datetime import datetime
import json
from typing import Dict

import numpy as np
import pandas as pd

from config import DATA_DIR, STATE_DIR, TERMINAL_VERSION
from pipeline_utils import load_json_safe, write_json_atomic

ORCH_PATH = STATE_DIR / "orchestrator.json"


def _load_json(name: str) -> dict:
    return load_json_safe(STATE_DIR / name, default={})


def _label_from_score(sc: float):
    if sc >= 58.0:
        return "🟢 상승 우세", "#22c55e"
    if sc <= 43.0:
        return "🔴 경계·약세", "#ef4444"
    return "🟡 중립·혼조", "#f59e0b"


def run_orchestrator() -> Dict:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    brief = _load_json("daily_briefing.json")
    league = _load_json("expert_league.json")
    poly = _load_json("polymarket_pulse.json")
    tools = _load_json("quant_tools.json")
    evo = _load_json("evolution_genome.json")

    eng1 = brief.get("engine1_56asset_ml", {})
    eng2 = brief.get("engine2_66yr_historical_ai", {})
    macro_pulse = eng1.get("macro_pulse", {})
    tls = tools.get("tools", {})

    # Apples-to-apples VRP: S&P500 VIX vs S&P500 20D RV (never mix VIX with NDX RV!)
    vol20_pct = None
    sp_rv20_pct = None
    vix_now = (macro_pulse.get("VIX 공포지수") or {}).get("now")
    qt_vix = ((tls.get("vix_term") or {}).get("vix"))
    if vix_now is None and qt_vix is not None:
        vix_now = qt_vix
    battle_path = DATA_DIR / "battle_40yr_daily.parquet"
    rv_as_of = None
    if battle_path.exists():
        try:
            df40 = pd.read_parquet(battle_path)
            vol20_pct = round(float(df40["NDX"].pct_change().rolling(20).std().iloc[-1] * np.sqrt(252) * 100), 1)
            if "SP500" in df40.columns:
                sp_rv20_pct = round(float(df40["SP500"].pct_change().rolling(20).std().iloc[-1] * np.sqrt(252) * 100), 1)
            rv_as_of = str(df40.index[-1].date())
            if vix_now is None and "VIX" in df40.columns:
                vix_now = round(float(df40["VIX"].iloc[-1]), 2)
        except Exception:
            pass
    if vol20_pct is None:
        vol20_pct = round(float(vix_now) * 0.9, 1) if vix_now is not None else 20.0
    vix_val = float(vix_now) if vix_now is not None else 18.0
    vrp_rv_ref = sp_rv20_pct if sp_rv20_pct is not None else vol20_pct
    vrp_spread = round(vix_val - float(vrp_rv_ref), 1)
    if vrp_spread >= 5.0:
        vrp_label = f"🟢 공포 과대반영 (VRP {vrp_spread:+.1f}%p · 역발상 우호)"
        vrp_tone = "up"
    elif vrp_spread <= -3.0:
        vrp_label = f"🔴 실제 변동성 폭발 (VRP {vrp_spread:+.1f}%p · 위험)"
        vrp_tone = "dn"
    else:
        vrp_label = f"🟡 변동성 균형 (VRP {vrp_spread:+.1f}%p)"
        vrp_tone = "neu"

    # --- 1. 4-HORIZON ALIGNMENT BOARD (Mixed-Frequency Integration) ---
    # H1: 초단기 (실시간 5분~당일): Polymarket + ES Basis + VIX Term
    poly_p = float(poly.get("gambler_up_prob_pct") or 50.0)
    es_pt = float((tls.get("es_basis") or {}).get("basis_pt") or 0.0)
    vix_ratio = float((tls.get("vix_term") or {}).get("ratio") or 0.85)
    h1_score = poly_p + (5.0 if es_pt > 0 else -8.0) + (-10.0 if vix_ratio >= 1.0 else (3.0 if vix_ratio < 0.90 else 0.0))
    h1_score = round(float(np.clip(h1_score, 15.0, 85.0)), 1)
    h1_lbl, h1_clr = _label_from_score(h1_score)

    # H2: 단기 (1~5일): 9-Expert Ace 5D prob + Bull/Trap Adversarial
    ace_5d = float((league.get("ace_verdict") or {}).get("ace_5d_up_prob_pct") or 50.0)
    adv = evo.get("adversarial_pair", {})
    trap_p = float(adv.get("trap_detector_prob_pct") or 25.0)
    h2_score = round(float(np.clip(ace_5d - max(0.0, trap_p - 30.0) * 0.4, 15.0, 85.0)), 1)
    h2_lbl, h2_clr = _label_from_score(h2_score)

    # H3: 중기 (20~60일): 56-Asset ML QQQ 20D + Fear & Greed
    qqq_20_pos = float((((eng1.get("predictions") or {}).get("QQQ") or {}).get("20D") or {}).get("pred_pos_0_100") or 50.0)
    qqq_20_up = float(np.clip(50.0 + (50.0 - qqq_20_pos) * 0.5, 20.0, 80.0))
    fgi_sc = float((tls.get("fear_greed") or {}).get("score") or 50.0)
    # Contrarian tilt: extreme fear boosts medium-term score, extreme greed dampens slightly
    fgi_adj = 8.0 if fgi_sc <= 25 else (-5.0 if fgi_sc >= 78 else 0.0)
    h3_score = round(float(np.clip(qqq_20_up + fgi_adj, 15.0, 85.0)), 1)
    h3_lbl, h3_clr = _label_from_score(h3_score)

    # H4: 장기 (6개월~1년+): 66-Yr AI 6M + Coppock Curve
    ai_6m = float(eng2.get("ai_good_buy_prob_pct") or 55.0)
    cop = tls.get("coppock_spx", {})
    cop_v = float(cop.get("value") or 0.0)
    cop_d = float(cop.get("delta") or 0.0)
    cop_adj = 8.0 if (cop_v < 0 and cop_d > 0) else (4.0 if (cop_v >= 0 and cop_d >= 0) else (-4.0 if cop_v < 0 else -1.0))
    h4_score = round(float(np.clip(ai_6m + cop_adj, 15.0, 85.0)), 1)
    h4_lbl, h4_clr = _label_from_score(h4_score)

    n_exp = max(len(league.get("leaderboard", [])), 9)
    horizons = [
        {"key": "ultra_short", "name": "초단기 (실시간)", "score": h1_score, "label": h1_lbl, "color": h1_clr, "basis": f"폴리마켓 {poly_p}% · 베이시스 {es_pt:+.1f}"},
        {"key": "short", "name": "단기 (1~5일)", "score": h2_score, "label": h2_lbl, "color": h2_clr, "basis": f"{n_exp}인 에이스 {ace_5d}% · 함정경고 {trap_p}%"},
        {"key": "medium", "name": "중기 (20~60일)", "score": h3_score, "label": h3_lbl, "color": h3_clr, "basis": f"56선물 {qqq_20_up:.1f}% · 공포탐욕 {fgi_sc}점"},
        {"key": "long", "name": "장기 (6개월~1년)", "score": h4_score, "label": h4_lbl, "color": h4_clr, "basis": f"66년 AI {ai_6m}% · 코폭 {cop_v:+.1f}"},
    ]

    bull_cnt = sum(1 for h in horizons if h["score"] >= 58.0)
    bear_cnt = sum(1 for h in horizons if h["score"] <= 43.0)
    if bull_cnt >= 3 and bear_cnt == 0:
        align_kr = f"🟢 4중 시간축 상승 정렬 ({bull_cnt}/4 상승 우세) — 단·중·장기 한 방향 일치"
    elif bear_cnt >= 3:
        align_kr = f"🔴 4중 시간축 하락 정렬 ({bear_cnt}/4 경계) — 전 구간 방어·현금 유지"
    elif h4_score >= 58.0 and (h1_score < 52.0 or h2_score < 52.0):
        align_kr = "⚖️ 장기 상승 vs 단기 흔들림 충돌 — 기본 바벨 유지, 신규 레버리지는 분할 대기"
    else:
        align_kr = "🟡 시간축 혼조 구간 — 뚜렷한 만장일치 없음, 추격 매수 자제"

    # --- 2. RMATS 5-TRIGGER RISK CIRCUIT BREAKER (incl. v2.2 Downside Correlation Breakdown) ---
    hy_now = (macro_pulse.get("하이일드 신용스프레드") or {}).get("now")
    hy_val = float(hy_now) if hy_now is not None else 3.5
    debate_j = _load_json("macro_debate.json")
    dc = debate_j.get("downside_correlation", {})
    dc_trig = bool(dc.get("triggered", False))
    dc_corr = float(dc.get("avg_corr_10d") or 0.0)
    atr_info = debate_j.get("atr_vol_targeting", {})
    atr_ratio = float(atr_info.get("atr_ratio_14_vs_126") or 1.0)
    atr_factor = float(atr_info.get("sizing_factor") or 1.0)

    cb_checks = [
        {"name": "나스닥 연변동성 ≥ 28%", "triggered": vol20_pct >= 28.0, "val": f"{vol20_pct}%"},
        {"name": "하이일드 신용경색 ≥ 5.5%", "triggered": hy_val >= 5.5, "val": f"{hy_val:.2f}%"},
        {"name": "S&P 선물 백워데이션 (< 0)", "triggered": es_pt < 0.0, "val": f"{es_pt:+.1f}pt"},
        {"name": "VIX 기간구조 역전 (≥ 1.0)", "triggered": vix_ratio >= 1.0, "val": f"{vix_ratio:.3f}"},
        {"name": "주식·국채·금 하락 동반 붕괴", "triggered": dc_trig, "val": f"상관 {dc_corr:+.2f}"},
    ]
    trig_cnt = sum(1 for c in cb_checks if c["triggered"])

    if trig_cnt >= 2 or dc_trig:
        cb_level = "TRIPPED"
        cb_factor = 0.0
        cb_badge = f"🚨 서킷브레이커 강제 발동 ({trig_cnt}/5 위기)"
        cb_color = "#ef4444"
        cb_msg = "복합 위기(또는 주식·국채·금 동반 붕괴) 점등! 다른 AI가 매수를 외쳐도 신규 레버리지 진입을 강제 차단합니다."
    elif trig_cnt == 1:
        cb_level = "CAUTION"
        cb_factor = 0.65
        cb_badge = "🟡 1단계 리스크 주의 (1/5 경계)"
        cb_color = "#f59e0b"
        cb_msg = "위기 경보 1개 점등 — 신규 대기현금 투입 비중을 평소보다 35% 보수적으로 줄입니다."
    else:
        cb_level = "NORMAL"
        cb_factor = 1.0
        cb_badge = "🟢 서킷브레이커 정상 (0/5 위기)"
        cb_color = "#22c55e"
        cb_msg = "5대 시스템 위기 경보 모두 정상 — 전략 신호대로 자유롭게 운용 가능한 환경입니다."

    # --- 3. CONVERGENCE CHECK (TradingAgents / RMATS Agreement Score) ---
    lb = league.get("leaderboard", [])
    p5_list = [float(x["today_p5_up_pct"]) for x in lb if x.get("today_p5_up_pct") is not None]
    if len(p5_list) >= 3:
        p5_std = float(np.std(p5_list))
        # Also check directional agreement ratio
        up_votes = sum(1 for p in p5_list if p >= 50.0)
        maj_ratio = max(up_votes, len(p5_list) - up_votes) / len(p5_list)
        # Blend low dispersion + directional consensus into 0~100 convergence score
        conv_score = round(float(np.clip((maj_ratio * 65.0) + max(0.0, (12.0 - p5_std) / 12.0) * 35.0, 20.0, 98.0)), 1)
    else:
        p5_std = 5.0
        conv_score = 60.0

    if conv_score >= 75.0:
        conv_factor = 1.0
        conv_badge = f"🟢 높은 합의 ({conv_score}%)"
        conv_msg = f"{n_exp}인 AI 전문가들의 의견이 한 방향으로 수렴했습니다 (켈리 비중 100% 신뢰)."
    elif conv_score >= 55.0:
        conv_factor = 0.70
        conv_badge = f"🟡 보통 합의 ({conv_score}%)"
        conv_msg = "전문가 간 일부 이견이 있어 확증 편향 방지를 위해 투입 비중을 70%로 보수 조정합니다."
    else:
        conv_factor = 0.40
        conv_badge = f"🟠 의견 충돌 ({conv_score}%)"
        conv_msg = "강세·약세 의견이 크게 갈리는 불확실 구간! 투입 비중을 40%로 강제 축소합니다."

    raw_kelly = int((league.get("ace_verdict") or {}).get("tactical_cash_deploy_pct") or 0)
    reflect = _load_json("reflection_memory.json")
    ref_factor = float(reflect.get("confidence_factor") or 1.0)

    # v2.3 Anti-Over-Damping: apply the single strongest bottleneck brake (min) instead of multiplying 4x!
    brakes = [
        ("서킷브레이커", cb_factor),
        ("AI합의도", conv_factor),
        ("오답반성", ref_factor),
        ("ATR변동성", atr_factor),
    ]
    active_brake_name, bottleneck_factor = min(brakes, key=lambda x: x[1])
    final_deploy = int(round(raw_kelly * bottleneck_factor))

    # Build Skip / Hold-back Audit Log (#34, #72)
    skip_audit_log = []
    for c in cb_checks:
        if c["triggered"]:
            skip_audit_log.append(f"서킷브레이커 경보: {c['name']} ({c['val']})")
    if conv_factor < 1.0:
        skip_audit_log.append(f"AI 의견 합의도 부족 ({conv_score:.0f}%) → 비중 {int(conv_factor*100)}%로 축소")
    if ref_factor < 1.0:
        skip_audit_log.append(f"직전 오답 반성 제동 → 확신도 {int(ref_factor*100)}%로 감쇠")
    if atr_factor < 1.0:
        skip_audit_log.append(f"ATR 변동성 확대 ({atr_ratio:.2f}x) → 포지션 {int(atr_factor*100)}%로 축소")
    if trap_p >= 35.0:
        skip_audit_log.append(f"감별사 AI 가짜반등(함정) 위험 {trap_p:.1f}% 감지")
    if vrp_spread <= -3.0:
        skip_audit_log.append(f"VRP 역전({vrp_spread:+.1f}%p): 실제 변동성이 공포지수(VIX)를 초과")
    if not skip_audit_log:
        skip_audit_log.append("✅ 보류 사유 없음 — 서킷브레이커·합의도·변동성 정상")

    # Attach compact ZBT summary from official WSJ market_breadth.json
    breadth_j = _load_json("market_breadth.json")
    bz = breadth_j.get("zbt") or {}
    bl = breadth_j.get("latest") or {}
    zbt_summary = {
        "status": breadth_j.get("status", "UNKNOWN"),
        "as_of_date": breadth_j.get("as_of_date"),
        "state": bz.get("state", "NO_DATA"),
        "ema10": bz.get("ema10"),
        "days_collected": bz.get("days_collected", 0),
        "label_kr": bz.get("label_kr", "공식 NYSE 데이터 대기 중"),
        "nyse_adv": bl.get("nyse_adv"),
        "nyse_dec": bl.get("nyse_dec"),
    }

    result = {
        "patch_version": TERMINAL_VERSION,
        "mode_badge": "SIMULATION · 실측 모의채점",
        "status": "OK",
        "computed_at": ts,
        "horizons": horizons,
        "alignment_kr": align_kr,
        "vrp": {
            "vix": round(vix_val, 2),
            "rv20_pct": round(float(vrp_rv_ref), 1),
            "rv_basis": "S&P500 20일 실현변동성" if sp_rv20_pct is not None else "NDX 20일 실현변동성",
            "rv_as_of": rv_as_of,
            "spread_pct": vrp_spread,
            "tone": vrp_tone,
            "label_kr": vrp_label,
        },
        "zbt_summary": zbt_summary,
        "skip_audit_log": skip_audit_log,
        "circuit_breaker": {
            "level": cb_level,
            "triggered_count": trig_cnt,
            "badge": cb_badge,
            "color": cb_color,
            "message_kr": cb_msg,
            "checks": cb_checks,
            "factor": cb_factor,
        },
        "convergence": {
            "score_pct": conv_score,
            "std_dev": round(p5_std, 2),
            "badge": conv_badge,
            "message_kr": conv_msg,
            "factor": conv_factor,
        },
        "final_allocation": {
            "raw_kelly_pct": raw_kelly,
            "reflection_factor": ref_factor,
            "atr_factor": atr_factor,
            "atr_ratio": atr_ratio,
            "bottleneck_name": active_brake_name,
            "bottleneck_factor": bottleneck_factor,
            "adjusted_deploy_pct": final_deploy,
            "formula_kr": f"켈리 {raw_kelly}% × 최강 브레이크 [{active_brake_name} {int(bottleneck_factor*100)}%] = 최종 참고 비중 {final_deploy}% (중복 감속 제거)",
        },
    }
    write_json_atomic(ORCH_PATH, result)
    print(f"[ORCHESTRATOR {TERMINAL_VERSION}] CB={cb_level}({trig_cnt}/5) | VRP={vrp_spread:+.1f} | Conv={conv_score}% | FinalDeploy={final_deploy}% (raw {raw_kelly}%) | Skips={len(skip_audit_log)}", flush=True)
    return result


if __name__ == "__main__":
    run_orchestrator()
