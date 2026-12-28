"""
Hybrid Card + Terminal Quant Command Center ("나만의 거시경제 퀀트 상황실")
- Combines Bloomberg-terminal aesthetics (top ticker tape, dark high-contrast palette, interactive TradingView Candlestick Chart)
  with airy, easy-to-read cards and a plain-Korean 1-line explanation under EVERY SINGLE section!
- 100% additive UI renderer — never alters core ML/Macro/Battle engine logic.
"""

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from config import DATA_DIR, OUTPUT_DIR, STATE_DIR


def build_command_center() -> Path:
    briefing_path = STATE_DIR / "daily_briefing.json"
    weights_path = STATE_DIR / "hedge_weights.json"
    log_path = STATE_DIR / "prediction_log.parquet"
    battle_data_path = DATA_DIR / "battle_40yr_daily.parquet"

    if not briefing_path.exists():
        raise FileNotFoundError("state/daily_briefing.json not found. Run daily_master_pipeline.py first.")

    brief = json.loads(briefing_path.read_text(encoding="utf-8"))
    weights = json.loads(weights_path.read_text(encoding="utf-8")) if weights_path.exists() else {}
    pred_log = pd.read_parquet(log_path) if log_path.exists() else pd.DataFrame()

    # Dual Engine Volatility 2-Line & VIX 40 state
    vol20_pct, vix_now, ndx_dd_pct = 25.0, 21.0, -10.0
    if battle_data_path.exists():
        df40 = pd.read_parquet(battle_data_path)
        vol20_pct = round(float(df40["NDX"].pct_change().rolling(20).std().iloc[-1] * np.sqrt(252) * 100), 1)
        vix_now = round(float(df40["VIX"].iloc[-1]), 1)
        ndx_dd_pct = round(float((df40["NDX"].iloc[-1] / df40["NDX"].cummax().iloc[-1] - 1) * 100), 1)

    if vix_now >= 40.0:
        dual_color = "#ec4899"
        dual_title = f"🚨 특급 찬스! 공포지수(VIX) {vix_now} 돌파 — 바닥 사냥 모드"
        dual_action = "몇 년에 한 번 오는 극단적 공포 세일입니다. 대기현금을 레버리지(QLD/TQQQ/SOXL)에 적극 분할 투입하세요."
        deploy_pct = 100
    elif vol20_pct < 18.0:
        dual_color = "#10b981"
        dual_title = f"🟢 초록불 (잔잔한 상승장 · 연변동성 {vol20_pct}%) — 레버리지 풀가동"
        dual_action = "시장이 안정적으로 오르는 구간입니다. 대기현금 100%를 레버리지(TQQQ/QLD)에 투입·유지하세요."
        deploy_pct = 100
    elif vol20_pct < 28.0:
        dual_color = "#eab308"
        dual_title = f"🟡 노란불 (보통 흔들림 · 연변동성 {vol20_pct}%) — 2배(QLD) 안정 운용"
        dual_action = "적당한 흔들림 구간입니다. 대기현금은 2배 레버리지(QLD) 중심으로 70% 수준 운용하세요."
        deploy_pct = 70
    else:
        dual_color = "#f97316"
        dual_title = f"🟠 방어 모드 (출렁임 심함 · 연변동성 {vol20_pct}%) — 대기현금은 현금 유지"
        dual_action = f"지금은 변동성이 {vol20_pct}%로 높아 레버리지가 크게 흔들릴 수 있습니다. 28% 아래로 진정될 때까지 대기현금은 안전하게 지켜두고, 기존 보유 종목만 유지하세요."
        deploy_pct = 0

    eng1 = brief["engine1_56asset_ml"]
    eng2 = brief["engine2_66yr_historical_ai"]
    eng3 = brief["engine3_40yr_top_strategies"]
    health = brief.get("data_health", {})

    poly_path = STATE_DIR / "polymarket_pulse.json"
    league_path = STATE_DIR / "expert_league.json"
    evo_path = STATE_DIR / "evolution_genome.json"
    tools_path = STATE_DIR / "quant_tools.json"
    orch_path = STATE_DIR / "orchestrator.json"
    ref_path = STATE_DIR / "reflection_memory.json"
    deb_path = STATE_DIR / "macro_debate.json"
    eng4_poly = brief.get("engine4_polymarket") or (json.loads(poly_path.read_text(encoding="utf-8")) if poly_path.exists() else {})
    eng5_league = brief.get("engine5_expert_league") or (json.loads(league_path.read_text(encoding="utf-8")) if league_path.exists() else {})
    eng6_evo = json.loads(evo_path.read_text(encoding="utf-8")) if evo_path.exists() else {}
    eng7_tools = json.loads(tools_path.read_text(encoding="utf-8")) if tools_path.exists() else {}
    eng8_orch = json.loads(orch_path.read_text(encoding="utf-8")) if orch_path.exists() else {}
    eng9_ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else {}
    eng10_deb = json.loads(deb_path.read_text(encoding="utf-8")) if deb_path.exists() else {}
    spark_map = eng7_tools.get("sparklines", {})

    # v2.4 Semantic Up/Down Color Helpers (supports both US Green/Red & KR Red/Blue toggle!)
    def _cls_sign(val) -> str:
        try:
            v = float(val)
            return "up" if v > 0 else ("dn" if v < 0 else "neu")
        except Exception:
            return "neu"

    def _cls_prob(pct) -> str:
        try:
            v = float(pct)
            return "up" if v >= 53.0 else ("dn" if v <= 47.0 else "neu")
        except Exception:
            return "neu"

    def _fmt_signed(val, suffix="%", decimals=2, arrow=True) -> str:
        try:
            v = float(val)
            cls = "up" if v > 0 else ("dn" if v < 0 else "neu")
            arr = ("▲ " if v > 0 else ("▼ " if v < 0 else "")) if arrow else ""
            return f"<span class='{cls}'>{arr}{v:+.{decimals}f}{suffix}</span>"
        except Exception:
            return str(val)

    _RE_SIGNED = re.compile(r'(?<![A-Za-z0-9/])([+-]\d+(?:,\d+)*(?:\.\d+)?(?:\s*(?:%|pt|p|σ|배|주|만\s*원))?)')
    _RE_UP_KW = re.compile(r'(상승\s*우세|매수\s*타이밍|매수\s*유리|강세|상승|반등|급등|호재|회복|돌파|우호적|확장)')
    _RE_DN_KW = re.compile(r'(하락\s*우세|약세|하락|급락|투매|악재|조정|붕괴|이탈|경계|둔화|압박|위축|침체|손실)')

    def _colorize_kr(text: str) -> str:
        if not text:
            return ""
        # Split on HTML tags so we never corrupt attributes or tag names
        parts = re.split(r'(<[^>]+>)', str(text))
        out = []
        for p in parts:
            if not p or p.startswith("<"):
                out.append(p)
                continue
            p = _RE_SIGNED.sub(
                lambda m: f"<span class='{'up' if m.group(1).startswith('+') else 'dn'}'>{m.group(1)}</span>",
                p,
            )
            p = _RE_UP_KW.sub(r"<span class='up'>\1</span>", p)
            p = _RE_DN_KW.sub(r"<span class='dn'>\1</span>", p)
            out.append(p)
        return "".join(out)

    def _svg_sparkline(vals, color="#a1a1aa"):
        if not vals or len(vals) < 3:
            return ""
        mn, mx = min(vals), max(vals)
        span = (mx - mn) if (mx - mn) > 1e-9 else 1.0
        w, h = 120, 26
        pts = []
        for idx_v, v_num in enumerate(vals):
            x = round((idx_v / (len(vals) - 1)) * w, 1)
            y = round(h - 3 - ((v_num - mn) / span) * (h - 6), 1)
            pts.append(f"{x},{y}")
        last_x, last_y = pts[-1].split(",")
        return (
            f"<svg viewBox='0 0 {w} {h}' style='width:100%;height:26px;display:block;margin:6px 0 4px 0;overflow:visible;'>"
            f"<polyline fill='none' stroke='{color}' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round' points='{' '.join(pts)}' />"
            f"<circle cx='{last_x}' cy='{last_y}' r='2.4' fill='{color}' />"
            f"</svg>"
        )

    # Top Terminal Ticker Tape (strict None-guard so FAILED indicators never crash render!)
    tape_items = []
    for k, v in eng1.get("macro_pulse", {}).items():
        now_v = v.get("now")
        c5 = v.get("chg_5d_pct")
        if now_v is None or c5 is None:
            tape_items.append(f"<span class='tape-item'><b>{k}</b> <span class='dn'>❌ 수집실패</span></span>")
        else:
            tape_items.append(f"<span class='tape-item'><b>{k}</b> {now_v} ({_fmt_signed(c5, suffix='', decimals=2)})</span>")
    tape_html = "".join(tape_items)

    # Data Health Banner (100% honest, never hides failures — compact 1-line collapsible by default!)
    h_status = health.get("status", "UNKNOWN")
    h_fred_fail = health.get("fred_failed", [])
    h_yahoo_fail = health.get("yahoo_failed", [])
    h_proxies = health.get("proxy_patches_applied", [])
    poly_failed = eng4_poly.get("status") != "OK"
    hard_fail_cnt = len(h_yahoo_fail) + (1 if poly_failed else 0)

    if h_status == "OK" and hard_fail_cnt == 0:
        health_html = (
            f"<details class='health ok'><summary style='cursor:pointer;list-style:none;'>"
            f"📡 <b>데이터 100% 정상 최신</b> · 미국 마감 <b>{brief['us_market_close_date']}</b> · 상세 내역 보기 ▾</summary>"
            f"<div style='margin-top:8px;font-size:12px;opacity:0.9;'>Yahoo {health.get('yahoo_ok_count','-')}개 정상 · FRED {health.get('fred_ok_count','-')}개 정상 · Polymarket 정상 수신</div></details>"
        )
    else:
        detail_lines = []
        if h_yahoo_fail:
            detail_lines.append(f"❌ <b>Yahoo 수집 실패 ({len(h_yahoo_fail)}개):</b> {', '.join(h_yahoo_fail[:10])}")
        if poly_failed:
            detail_lines.append("❌ <b>Polymarket 도박사 API 수집 실패</b> (이번 회차 제외)")
        if h_fred_fail:
            detail_lines.append(f"⚠️ <b>FRED 응답 지연 ({len(h_fred_fail)}개):</b> {', '.join(h_fred_fail)}")
        if h_proxies:
            detail_lines.extend([f"↳ {p}" for p in h_proxies])
        if not detail_lines:
            detail_lines.append("직전 정상 캐시 유지")
        sum_prefix = f"❌ <b>수집 실패 {hard_fail_cnt}건</b> · " if hard_fail_cnt > 0 else "⚠️ "
        health_html = (
            f"<details class='health warn'><summary style='cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;'>"
            f"<span>{sum_prefix}데이터 상태 알림: Yahoo {health.get('yahoo_ok_count','-')}개 최신 · FRED {len(h_fred_fail)}개 대체 적용</span>"
            f"<span style='font-size:11.5px;opacity:0.85;'>상세 내역 보기 ▾</span></summary>"
            f"<div style='margin-top:9px;padding-top:8px;border-top:1px dashed rgba(248,113,113,0.3);font-size:12px;line-height:1.6;'>"
            + "<br>".join(detail_lines)
            + "</div></details>"
        )

    # Directional Probabilities
    def _dir_prob(pos_score: float) -> float:
        return round(float(np.clip(50.0 + (50.0 - pos_score) * 0.5, 20.0, 80.0)), 1)

    qqq_5_up = _dir_prob(eng1["predictions"]["QQQ"]["5D"]["pred_pos_0_100"])
    qqq_20_up = _dir_prob(eng1["predictions"]["QQQ"]["20D"]["pred_pos_0_100"])
    qqq_200_up = _dir_prob(eng1["predictions"]["QQQ"]["200D"]["pred_pos_0_100"])
    soxx_20_up = _dir_prob(eng1["predictions"]["SOXX"]["20D"]["pred_pos_0_100"])
    ai_6m_up = round(float(eng2["ai_good_buy_prob_pct"]), 1)
    twins_1y = [t["after_1y_ret_pct"] for t in eng2.get("top_historical_twins", [])[:5] if t.get("after_1y_ret_pct") is not None]
    twins_up_cnt = sum(1 for r in twins_1y if r > 0)
    twins_1y_prob = int(round((twins_up_cnt / len(twins_1y)) * 100)) if twins_1y else 60

    # OHLCV Scan Cards
    ohlcv_cards = []
    ohlcv_path = STATE_DIR / "ohlcv_scan.json"
    if ohlcv_path.exists():
        try:
            scan = json.loads(ohlcv_path.read_text(encoding="utf-8"))
            for tk, lbl in [("SPY", "S&P 500 (SPY)"), ("QQQ", "나스닥 (QQQ · QLD용)"), ("SOXX", "반도체 (SOXX · SOXL용)")]:
                tinfo = scan.get("targets", {}).get(tk)
                if not tinfo:
                    continue
                d, w = tinfo["daily"], tinfo["weekly"]
                ohlcv_cards.append(f"""
                <div class="subcard clickable" onclick="loadChart('{tk}')" style="border-top:3px solid {tinfo['verdict_color']};">
                  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                    <b style="font-size:15px;">{lbl}</b>
                    <b style="font-size:15px;">${tinfo['close']}</b>
                  </div>
                  <div class="badge-sm" style="background:{tinfo['verdict_color']};">{tinfo['verdict']}</div>
                  <div class="kv"><b>일봉:</b> {_fmt_signed(d['ret_pct'], '%', 2)} · 거래량 <b>{d['vol_ratio_20d']}배</b> · RSI <b>{d['rsi14']}</b></div>
                  <div class="muted" style="margin-bottom:6px;">{_colorize_kr(d['pattern'])}</div>
                  <div class="kv"><b>주봉:</b> {_fmt_signed(w['ret_pct'], '%', 2)} · 거래량 <b>{w['vol_ratio_10w']}배</b> · RSI <b>{w['rsi14']}</b></div>
                  <div class="muted">20일선 {_fmt_signed(d['vs_ma20_pct'], '%', 1, False)} · 200일선 {_fmt_signed(d['vs_ma200_pct'], '%', 1, False)} (클릭 시 위 차트 열기)</div>
                </div>
                """)
        except Exception:
            pass

    # 56-Asset ML Rows (v2.6 Visual Linear Position Gauge: 바닥 ←──●──→ 꼭대기)
    def _pos_gauge_cell(pos_val: float) -> str:
        pos = max(0.0, min(100.0, float(pos_val)))
        uprob = _dir_prob(pos)
        ucls = _cls_prob(uprob)
        if pos <= 25.0:
            z_lbl, z_cls = "바닥권(쌈)", "up"
        elif pos <= 45.0:
            z_lbl, z_cls = "약간 쌈", "up"
        elif pos <= 55.0:
            z_lbl, z_cls = "중간", "neu"
        elif pos <= 75.0:
            z_lbl, z_cls = "약간 비쌈", "dn"
        else:
            z_lbl, z_cls = "꼭대기(과열)", "dn"
        return (
            f"<div style='min-width:138px;'>"
            f"<div style='display:flex;justify-content:space-between;align-items:baseline;gap:6px;margin-bottom:5px;'>"
            f"<span class='{z_cls}' style='font-size:12px;'>{z_lbl}</span>"
            f"<span class='{ucls}' style='font-size:12px;'>상승확률 {uprob:.0f}%</span>"
            f"</div>"
            f"<div style='position:relative;height:7px;border-radius:999px;background:linear-gradient(90deg, var(--up) 0%, var(--warn) 50%, var(--down) 100%);opacity:0.88;'>"
            f"<div style='position:absolute;left:50%;top:-1px;bottom:-1px;width:1px;background:rgba(255,255,255,0.45);'></div>"
            f"<div style='position:absolute;left:{pos:.1f}%;top:50%;transform:translate(-50%,-50%);width:12px;height:12px;border-radius:50%;background:#ffffff;border:2.5px solid #09090b;box-shadow:0 0 0 1.5px rgba(255,255,255,0.75);'></div>"
            f"</div>"
            f"<div style='display:flex;justify-content:space-between;font-size:10px;color:var(--text-3);margin-top:3px;'>"
            f"<span>바닥(쌈)</span><span>꼭대기(비쌈)</span>"
            f"</div>"
            f"</div>"
        )

    ml_rows = []
    for tgt, tag in [("SPY", "S&P500"), ("QQQ", "나스닥"), ("SOXX", "반도체")]:
        if tgt in eng1["predictions"]:
            p5, p20, p200 = eng1["predictions"][tgt]["5D"], eng1["predictions"][tgt]["20D"], eng1["predictions"][tgt]["200D"]
            ml_rows.append(
                f"<tr><td><b>{tgt}</b><br><span class='muted' style='font-size:11.5px;'>{tag}</span></td>"
                f"<td>{_pos_gauge_cell(p5['pred_pos_0_100'])}</td>"
                f"<td>{_pos_gauge_cell(p20['pred_pos_0_100'])}</td>"
                f"<td>{_pos_gauge_cell(p200['pred_pos_0_100'])}</td></tr>"
            )

    # AI Self-Scoring Expert League Leaderboard + Fallback
    total_logged = int(len(pred_log)) if not pred_log.empty else 0
    total_scored = int(pred_log["scored"].sum()) if (not pred_log.empty and "scored" in pred_log.columns) else 0
    daily_log_path = STATE_DIR / "league_daily_log.parquet"
    try:
        league_daily_df = pd.read_parquet(daily_log_path) if daily_log_path.exists() else pd.DataFrame()
    except Exception:
        league_daily_df = pd.DataFrame()
    live_days_cnt = int(league_daily_df["date"].astype(str).nunique()) if (not league_daily_df.empty and "date" in league_daily_df.columns) else 0
    live_scored_cnt = int(league_daily_df["scored"].sum()) if (not league_daily_df.empty and "scored" in league_daily_df.columns) else 0
    live_hit_cnt = int(league_daily_df.loc[league_daily_df["scored"] == True, "correct"].sum()) if (not league_daily_df.empty and "scored" in league_daily_df.columns and "correct" in league_daily_df.columns) else 0

    league_ok = eng5_league.get("status") == "OK" and bool(eng5_league.get("leaderboard"))
    league_cnt = len(eng5_league.get("leaderboard", [])) if league_ok else 9
    if league_ok:
        l_ace = eng5_league["top_ace"]
        l_verd = eng5_league["ace_verdict"]
        l_yest = eng5_league["yesterday_scorecard"]
        l_reg = eng5_league.get("today_regime", "횡보장")
        l_rows = []
        for ex in eng5_league["leaderboard"]:
            tag_bg = "#059669" if "진화" in ex["tag"] else ("#0284c7" if "실시간" in ex["tag"] else ("#7c3aed" if ex["tag"] == "신입" else "#334155"))
            hit1y = f"{ex['hit_5d_1y_pct']}%" if ex.get("hit_5d_1y_pct") is not None else "신규누적"
            hitreg = f"{ex['hit_regime_pct']}%" if ex.get("hit_regime_pct") is not None else "-"
            p5_val = ex.get("today_p5_up_pct")
            p5_html = f"<span class='{_cls_prob(p5_val)}'>{'▲ ' if p5_val >= 53 else ('▼ ' if p5_val <= 47 else '')}{p5_val}%</span>" if p5_val is not None else "<span class='dn'>❌</span>"
            arr = ex.get("delta_1d_arrow", "-")
            arr_cls = "up" if arr == "▲" else ("dn" if arr == "▼" else "neu")
            bar_w = min(100, round(ex["weight_pct"] * 3.8, 1))
            prune_flag = (
                ex.get("scored_days", 0) >= 50
                and (
                    (ex.get("hit_5d_1y_pct") is not None and ex["hit_5d_1y_pct"] < 47.0)
                    or (ex.get("brier_skill_5d") is not None and ex["brier_skill_5d"] < -15.0)
                )
            )
            prune_badge = " <span class='tag-dn' style='font-size:10px;margin-left:3px;'>✂️ 가지치기 후보</span>" if prune_flag else ""
            l_rows.append(
                f"<tr>"
                f"<td><b>#{ex['rank']}</b></td>"
                f"<td><b>{ex['name_kr']}</b> <span style='background:{tag_bg};color:#fff;font-size:10px;padding:1px 5px;border-radius:4px;margin-left:3px;'>{ex['tag']}</span>{prune_badge}"
                f"<div class='muted' style='font-size:11px;'>{ex['desc']}</div></td>"
                f"<td><b>{hit1y}</b> <span class='muted'>({l_reg} {hitreg})</span></td>"
                f"<td>{p5_html}</td>"
                f"<td class='{arr_cls}'>{arr}</td>"
                f"<td style='min-width:110px;'><div class='wtrack'><div class='wfill' style='width:{bar_w}%;'></div></div>"
                f"<div style='font-size:11px;font-weight:bold;margin-top:2px;'>{ex['weight_pct']}%</div></td>"
                f"</tr>"
            )
        league_table_html = f"""
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;font-size:12.5px;">
          <span class="pill">🏆 현재 1등 에이스: <span class="up">{l_ace['name_kr']}</span> (1년 적중 {l_ace['hit_5d_1y_pct']}%)</span>
          <span class="pill">🌦️ 오늘 장세: <b>{l_reg}</b></span>
          <span class="pill">📝 어제({l_yest['date']}) 즉시 채점: <b>{l_yest['hits']}/{l_yest['total']}명 적중</b> (QQQ {_fmt_signed(l_yest['qqq_ret_pct'], '%', 2)})</span>
          <span class="pill">📚 1년 워밍업: <b>{eng5_league.get('warmup_days_scored', 250)}거래일</b> + 만기로그 {total_logged}건</span>
        </div>
        <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
        <div class="tbl-wrap">
          <table>
            <tr><th>순위</th><th>전문가 모델</th><th>1년 적중률 (현 장세)</th><th>오늘 5일 상승</th><th>어제</th><th>발언권</th></tr>
            {''.join(l_rows)}
          </table>
        </div>
        """
        ace_box_html = f"""
        <div class="subcard" style="margin-bottom:10px;border-left:4px solid {l_verd['color']};">
          <div style="font-size:12px;color:#94a3b8;">🏆 AI 전문가 대표 한줄 판정 (최근 성적 1등 모델 중심 · 현재 장세: <b>{l_reg}</b>)</div>
          <div style="font-size:15px;font-weight:bold;color:#fff;margin:4px 0;">{_colorize_kr(l_verd['one_line'])}</div>
          <div style="font-size:12.5px;color:#cbd5e1;">
            내일(1일) 상승 <span class="{_cls_prob(l_verd['ace_1d_up_prob_pct'])}">{l_verd['ace_1d_up_prob_pct']}%</span> · 5일 상승 <span class="{_cls_prob(l_verd['ace_5d_up_prob_pct'])}">{l_verd['ace_5d_up_prob_pct']}%</span> ·
            💰 <b>기본 추천 투입 비중: {l_verd['tactical_cash_deploy_pct']}%</b>
            <span class="muted">(상승 우위 {_fmt_signed(l_verd['kelly_full_edge_pct'], '%', 1, False)})</span>
          </div>
        </div>
        """
        league_src_html = f"📡 출처: {eng5_league.get('source', f'{league_cnt}인 AI 전문가 리그')} &nbsp;|&nbsp; 🕒 {eng5_league.get('fetched_at', brief.get('generated_at_kst','')[:16]+' KST')}"
    else:
        w_show = weights.get("QQQ_20d", {})
        expert_kr = {
            "E1_MacroLinear": "선형 거시경제 모델",
            "E2_LightGBM": "비선형 AI 트리(LightGBM)",
            "E3_HMM_Regime": "경기 국면(HMM) 모델",
            "E4_CapitulationOU": "공포 정점·평균회귀 모델",
            "E5_DynamicFactorPCA": "동적 거시요인(PCA) 모델",
        }
        weight_bars = "".join(
            f"<div class='wrow'><div>{expert_kr.get(ek, ek)}</div><div class='wtrack'><div class='wfill' style='width:{min(100, round(ev*100,1)*2.2)}%;'></div></div><div class='wpct'>{round(ev*100,1)}%</div></div>"
            for ek, ev in w_show.items()
        )
        league_table_html = f"<div style='font-size:13px;margin-bottom:10px;color:#cbd5e1;'>누적 예측: <b>{total_logged}건</b> · 만기 채점 완료: <b>{total_scored}건</b></div>{weight_bars}"
        ace_box_html = ""
        league_src_html = f"📡 출처: 로컬 자가채점 DB (state/prediction_log.parquet) &nbsp;|&nbsp; 🕒 갱신시각: {brief.get('generated_at_kst','')[:16]} KST"

    # Polymarket Live Gambler Consensus Card
    poly_status = eng4_poly.get("status", "FAILED")
    poly_src = eng4_poly.get("source", "❌ 수집 실패 (Polymarket API)")
    poly_ts = eng4_poly.get("fetched_at", brief.get("generated_at_kst", "")[:16] + " KST")
    poly_cat_guide = {
        "연준/금리": "연준(미국 중앙은행)이 금리를 내릴지 올릴지에 실제 돈을 건 베팅입니다. <b>금리 인하 확률이 높을수록 주식(특히 나스닥·반도체) 호재</b>, <b>인상·동결 확률이 높으면 주가에 부담</b>입니다. 24h 금액이 클수록 신뢰도가 높습니다.",
        "거시/지정학": "전쟁·해상 물류·경기침체 같은 대형 거시 이슈 베팅입니다. <b>갈등 해소·침체 회피 쪽 확률이 높으면 주식 호재</b>, <b>긴장 지속·침체 쪽이 높으면 유가·증시 부담</b> 신호입니다.",
        "금융/AI": "AI 기업들의 부도 위험이나 신용 강등 가능성에 돈을 건 베팅입니다. <b>부도 확률이 낮으면 AI·반도체(SOXX) 투자 심리가 건강함</b>을 뜻하고, <b>40% 이상 치솟으면 AI 거품 경계 신호</b>입니다.",
        "크립토 위험선호": "비트코인은 글로벌 자금의 '위험자산 선호도'를 가장 먼저 보여주는 온도계입니다. <b>상승 목표가 베팅이 몰릴수록 나스닥·레버리지 투자 심리도 함께 강해지는 경향</b>이 있습니다.",
    }
    if poly_status == "OK" and eng4_poly.get("top_markets"):
        poly_prob = eng4_poly.get("gambler_up_prob_pct", 50.0)
        poly_rscore = eng4_poly.get("risk_on_score_0_100", 50.0)
        poly_cls = "up" if poly_prob >= 54.0 else ("dn" if poly_prob <= 46.0 else "neu")
        poly_cards = []
        for pm in eng4_poly["top_markets"]:
            t_cls = "up" if pm["sentiment_tilt"] > 0.05 else ("dn" if pm["sentiment_tilt"] < -0.05 else "neu")
            impact_badge = "<span class='tag-up'>▲ 주식 호재</span>" if pm["sentiment_tilt"] > 0.05 else ("<span class='tag-dn'>▼ 주식 경계</span>" if pm["sentiment_tilt"] < -0.05 else "<span class='tag-neu'>● 중립 참고</span>")
            vol_k = f"${pm['volume_24h_usd']/1000:,.0f}K"
            guide_txt = poly_cat_guide.get(pm["category"], "글로벌 참가자들이 실제 현금을 걸고 예측한 실시간 확률입니다. 24h 거래대금이 클수록 신뢰도가 높습니다.")
            poly_cards.append(f"""
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;gap:4px;flex-wrap:wrap;">
                <span class="pill" style="font-size:11px;">{pm['category']} {impact_badge}</span>
                <span class="muted">24h 베팅액 {vol_k}</span>
              </div>
              <div style="font-size:13.2px;font-weight:bold;color:#fff;margin-bottom:6px;line-height:1.35;">{pm['title']}</div>
              <div class="{t_cls}" style="font-size:14.5px;margin-bottom:4px;">▶ 유력: {pm['lead_outcome']} ({pm['lead_prob_pct']}%)</div>
              <div class="muted" style="font-size:12px;margin-bottom:6px;">{_colorize_kr(pm['interp_kr'])}</div>
              <details class="mini-help">
                <summary>ℹ️ 이게 주식에 무슨 뜻? ▾</summary>
                <div class="mini-help-body">{guide_txt}</div>
              </details>
            </div>
            """)
        polymarket_section_html = f"""
        <div class="card">
          <div class="card-hdr">
            <h2><span class="sec-num">04</span>폴리마켓 도박사 실시간 거시 베팅 컨센서스</h2>
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <span class="pill">도박사 상승 우세 확률: <b id="polyProbVal" class="{poly_cls}">{poly_prob}%</b></span>
              <span class="pill">위험선호 지수: <b id="polyRiskVal" class="{_cls_prob(poly_rscore)}">{poly_rscore} / 100</b></span>
            </div>
          </div>
          <div class="explain">👉 <b>이 카드 읽는 법:</b> 말로만 예측하는 애널리스트가 아니라, <b>실제 현금을 걸고 베팅하는 글로벌 예측 시장(Polymarket)</b>의 연준 금리·지정학·신용·크립토 실시간 확률입니다. <b id="polySummaryTxt">{_colorize_kr(eng4_poly.get('summary_kr',''))}</b></div>
          <div class="grid3" id="polyCardsGrid">{''.join(poly_cards)}</div>
          <div class="sec-src" id="polySrcLine">📡 출처: {poly_src} &nbsp;|&nbsp; 🕒 수집시각: {poly_ts}</div>
        </div>
        """
    else:
        polymarket_section_html = f"""
        <div class="card" style="border-left: 4px solid #b91c1c;">
          <h2>🎲 ④ 폴리마켓 도박사 실시간 거시 베팅 컨센서스</h2>
          <div style="color:#fca5a5;font-size:14px;font-weight:bold;margin:8px 0;">❌ 폴리마켓 API 수집 실패 — 이번 회차 도박사 지표는 제외되었습니다.</div>
          <div class="sec-src" style="color:#fca5a5;">📡 출처: {poly_src} &nbsp;|&nbsp; 🕒 시도 시각: {poly_ts}</div>
        </div>
        """

    # Macro Pulse Cards (with auto status badge, detailed beginner threshold guide, exact source & fetch time!)
    pulse_help = {
        "VIX 공포지수": "월가 공포 온도계 (낮을수록 평온)",
        "하이일드 신용스프레드": "부실기업 대출 가산금리 (낮을수록 안전)",
        "달러 인덱스": "미국 달러의 힘 (낮을수록 증시 우호)",
        "미국 10년물 금리": "전 세계 금리의 기준 (낮을수록 기술주 호재)",
        "미국채 2년물 선물": "연준 기준금리 선행 지표 (가격↑ = 금리인하 기대)",
        "S&P500 선물": "24시간 거래되는 미국 증시 대표 선물",
        "구리 선물": "실물 경기 온도계 (오를수록 경기 호황)",
        "WTI 원유": "국제 유가·물가 압력 (안정적일수록 좋음)",
        "금 선물": "위기·인플레 피난처 (안전자산 선호도)",
        "은 선물": "귀금속 + 태양광·산업재 동반 온도계",
        "옥수수 선물": "식량·사료 물가 선행 (급등 시 인플레 압력)",
        "대두 선물": "글로벌 곡물·무역(미중 관세) 민감 지표",
    }
    pulse_guide = {
        "VIX 공포지수": "• <b>20 미만:</b> 🟢 평온 (상승장 유리)<br>• <b>20~30:</b> 🟡 긴장 (출렁임 주의)<br>• <b>30~40:</b> 🟠 공포 (급락·방어 구간)<br>• <b>40 이상:</b> 🚨 극단적 공포 (몇 년에 한 번 오는 바닥 세일 찬스!)",
        "하이일드 신용스프레드": "• <b>4.0 미만:</b> 🟢 기업 부도위험 낮음 (주식 호재)<br>• <b>4.0~6.0:</b> 🟡 경기 둔화 경계<br>• <b>6.0 이상:</b> 🔴 기업 줄도산 공포 (금융위기급 방어 필수)",
        "달러 인덱스": "• <b>100 미만:</b> 🟢 약달러 (글로벌 자금이 주식·신흥국 유입)<br>• <b>100~105:</b> 🟡 보통 구간<br>• <b>105 이상:</b> 🟠 강달러 (미국 대기업 실적·증시 부담)",
        "미국 10년물 금리": "• <b>4.0% 미만:</b> 🟢 저금리 (나스닥·반도체 강력 호재)<br>• <b>4.0~4.5%:</b> 🟡 적정 구간<br>• <b>4.5~5.0%:</b> 🟠 고금리 부담<br>• <b>5.0% 이상:</b> 🔴 채권으로 돈이 빠져나가 기술주 압박",
        "미국채 2년물 선물": "• <b>선물 가격 상승(+):</b> 🟢 2년물 금리 하락 = 연준 금리 인하 기대 (증시 호재)<br>• <b>선물 가격 하락(-):</b> 🟠 2년물 금리 상승 = 연준 긴축·고금리 부담",
        "S&P500 선물": "• <b>상승 추세(+):</b> 🟢 미국 장 마감 후에도 글로벌 매수세 유입<br>• <b>하락 추세(-):</b> 🟠 야간·선물 시장 위험회피 심리",
        "구리 선물": "• <b>상승 추세:</b> 🟢 전 세계 공장·AI 데이터센터가 활발히 돌아가는 경기 호황 신호<br>• <b>급락 추세:</b> 🔴 실물 경기 침체 우려 신호 (닥터 코퍼)",
        "WTI 원유": "• <b>$60~$80:</b> 🟢 물가와 경기가 모두 안정된 최적 구간<br>• <b>$90 이상 급등:</b> 🔴 물가(인플레) 자극 → 금리 인하 막힘 (악재)<br>• <b>$55 이하 급락:</b> 🟠 경기 침체 공포 신호",
        "금 선물": "• <b>주식과 동반 상승:</b> 🟢 시중에 돈이 많이 풀리는 유동성 장세<br>• <b>주식 하락 + 금만 급등:</b> 🟠 전쟁·금융위기 안전자산 피난 신호",
        "은 선물": "• <b>금과 동반 상승:</b> 🟢 유동성·산업 수요 모두 활발<br>• <b>급락:</b> 🟠 산업 경기 둔화 및 위험자산 축소 신호",
        "옥수수 선물": "• <b>안정 흐름:</b> 🟢 식료품 물가(CPI) 안정<br>• <b>단기 +5% 이상 급등:</b> 🟠 기후·공급망 충격으로 헤드라인 물가 자극 경계",
        "대두 선물": "• <b>안정 흐름:</b> 🟢 글로벌 농산물·무역 흐름 원활<br>• <b>급등/급락:</b> 🟠 미·중 무역 갈등 또는 식량 인플레 변동성 신호",
    }

    def _macro_status_badge(name: str, val: float, c20: float) -> str:
        if name == "VIX 공포지수":
            if val >= 40: return "🚨 극단 공포(바닥찬스)"
            if val >= 30: return "🔴 공포 구간"
            if val >= 20: return "🟡 긴장 구간"
            return "🟢 평온(정상)"
        if name == "하이일드 신용스프레드":
            if val >= 6.0: return "🔴 신용경색 경계"
            if val >= 4.0: return "🟡 슬슬 경계"
            return "🟢 기업 안전"
        if name == "달러 인덱스":
            if val >= 105: return "🟠 강달러(부담)"
            if val < 100: return "🟢 약달러(호재)"
            return "🟡 보통 구간"
        if name == "미국 10년물 금리":
            if val >= 5.0: return "🔴 고금리 압박"
            if val >= 4.5: return "🟠 금리 부담"
            if val < 4.0: return "🟢 저금리 호재"
            return "🟡 적정 구간"
        if name == "미국채 2년물 선물":
            return "🟢 완화 기대" if c20 >= 0 else "🟠 긴축 경계"
        if name == "S&P500 선물":
            return "🟢 상승 흐름" if c20 >= 0 else "🟠 약세 흐름"
        if name == "구리 선물":
            return "🟢 경기 회복세" if c20 >= 0 else "🟠 경기 둔화세"
        if name == "WTI 원유":
            if val >= 90: return "🔴 물가 부담"
            if val <= 55: return "🟠 침체 우려"
            return "🟢 안정 구간"
        if name == "금 선물":
            return "🟡 안전자산 강세" if c20 >= 2.0 else "🟢 안정 흐름"
        if name == "은 선물":
            return "🟢 산업·금속 강세" if c20 >= 0 else "🟠 금속 조정"
        if name in ("옥수수 선물", "대두 선물"):
            if c20 >= 5.0: return "🟠 식량물가 자극"
            if c20 <= -5.0: return "🟢 물가 안정"
            return "🟢 안정 구간"
        return "🟡 참고"

    default_src = {
        "VIX 공포지수": "Yahoo Finance (^VIX)",
        "하이일드 신용스프레드": "❌ FRED 실패 → Yahoo (IEF/HYG 대체)" if "FRED_HY_OAS" in h_fred_fail else "FRED (BAMLH0A0HYM2)",
        "달러 인덱스": "Yahoo Finance (DX-Y.NYB)",
        "미국 10년물 금리": "❌ FRED 실패 → Yahoo (^TNX 대체)" if "FRED_DGS10" in h_fred_fail else "FRED (DGS10)",
        "미국채 2년물 선물": "Yahoo Finance (ZT=F)",
        "S&P500 선물": "Yahoo Finance (ES=F)",
        "구리 선물": "Yahoo Finance (HG=F)",
        "WTI 원유": "Yahoo Finance (CL=F)",
        "금 선물": "Yahoo Finance (GC=F)",
        "은 선물": "Yahoo Finance (SI=F)",
        "옥수수 선물": "Yahoo Finance (ZC=F)",
        "대두 선물": "Yahoo Finance (ZS=F)",
    }
    gen_ts = brief.get("generated_at_kst", "")[:16] + " KST"
    pulse_cards = []
    for k, v in eng1.get("macro_pulse", {}).items():
        src = v.get("source") or default_src.get(k, "Yahoo Finance")
        fts = v.get("fetched_at") or gen_ts
        st_code = v.get("status", "FALLBACK" if "❌" in src else "OK")
        if st_code == "FAILED" or v.get("now") is None or v.get("chg_20d_pct") is None or v.get("chg_5d_pct") is None:
            pulse_cards.append(f"""
            <div class="subcard" style="border-color:#b91c1c; background:#251419;">
              <div class="muted">{k}</div>
              <div style="font-size:16px;font-weight:bold;color:#f87171;margin:6px 0;">❌ 수집 실패</div>
              <div class="src-tag warn">{src}<br>시각: {fts}</div>
            </div>
            """)
        else:
            c5 = v["chg_5d_pct"]
            c20 = v["chg_20d_pct"]
            src_cls = "src-tag warn" if st_code == "FALLBACK" else "src-tag"
            st_badge = _macro_status_badge(k, float(v["now"]), float(c20))
            guide_html = pulse_guide.get(k, "")
            spark_svg = _svg_sparkline(spark_map.get(k), "var(--up)" if c20 >= 0 else "var(--down)")
            pulse_cards.append(f"""
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
                <span class="muted" style="font-weight:600;color:#cbd5e1;">{k}</span>
                <span style="font-size:11px;padding:2px 6px;border-radius:999px;background:rgba(30,41,59,0.9);border:1px solid rgba(148,163,184,0.2);">{st_badge}</span>
              </div>
              <div class="kpi-num" style="margin:6px 0 4px 0;color:#fff;">{v['now']}</div>
              <div style="font-size:12px;">5일 {_fmt_signed(c5, '', 2)} <span class="muted">/</span> 20일 {_fmt_signed(c20, '', 2)}</div>
              {spark_svg}
              <div class="muted" style="font-size:11.5px;margin-top:2px;">{pulse_help.get(k, '')}</div>
              <details class="mini-help">
                <summary>ℹ️ 숫자 기준 보기 ▾</summary>
                <div class="mini-help-body">{guide_html}</div>
              </details>
              <div class="{src_cls}">📡 {src}<br>🕒 {fts}</div>
            </div>
            """)

    # 66-Year Historical Twins
    twin_rows = []
    for i, tw in enumerate(eng2.get("top_historical_twins", [])[:5], 1):
        r1y = tw.get("after_1y_ret_pct")
        r1y_html = _fmt_signed(r1y, "%", 1) if r1y is not None else "<span class='muted'>-</span>"
        twin_rows.append(
            f"<tr><td class='nw'>#{i}</td><td class='nw'><b>{tw['date']}</b></td><td class='nw'>{tw['similarity_score']}점</td>"
            f"<td class='nw'>{_fmt_signed(tw['after_3m_ret_pct'], '%', 1)}</td>"
            f"<td class='nw'>{_fmt_signed(tw['after_6m_ret_pct'], '%', 1)} <span class='muted'>(최저 <span class='dn'>{tw['after_6m_worst_dd_pct']:.1f}%</span>)</span></td>"
            f"<td class='nw'>{r1y_html}</td></tr>"
        )

    # 40-Year Top 6 Strategies
    def _strat_pill(sig: str) -> str:
        s = str(sig)
        if any(w in s for w in ("매수", "레버리지", "풀가동", "진입", "상승", "공격", "TQQQ", "QLD", "SOXL", "100%")):
            return f"<span class='tag-up'>▲ {s}</span>"
        if any(w in s for w in ("현금", "방어", "중단", "청산", "하락", "대기", "0%")):
            return f"<span class='tag-dn'>▼ {s}</span>"
        return f"<span class='tag-neu'>● {s}</span>"

    strat_rows = "".join(
        f"<tr><td>#{s['rank']}</td><td><b>{s['name']}</b></td><td>{s['eff_score']}</td><td>{_strat_pill(s['today_signal'])}</td></tr>"
        for s in eng3
    )

    # v1.1 Weekly Autonomous Evolution & Adversarial Bull vs Trap Panel
    if eng6_evo.get("status") == "OK":
        evo_gen = eng6_evo.get("generation", 1)
        evo_champ = eng6_evo.get("champion_summary", {})
        evo_elim = eng6_evo.get("eliminated_summary", {})
        adv = eng6_evo.get("adversarial_pair", {})
        evo_ts = eng6_evo.get("updated_at", gen_ts)
        # v2.0 DGM 4-Archive Tree + FinCon Reflection Memory
        dgm_list = eng6_evo.get("dgm_archive", [])
        dgm_pills = "".join(
            f"<span class='pill'>🧬 <b>{a['group']}</b>: {a['hit_5d_1y_pct']}% (GRPO {_fmt_signed(a['grpo_adv'], 'σ', 2, False)})</span>"
            for a in dgm_list
        )
        ref_lessons = "".join(f"<li style='margin-bottom:4px;'>{_colorize_kr(ls)}</li>" for ls in eng9_ref.get("lessons", []))
        ref_box_html = f"""
        <div class="subcard" style="margin-top:12px;">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px;">
            <b style="font-size:13.5px;color:var(--text);">📝 AI 오답 교훈 메모리 (FinCon Verbal RL) &amp; DGM 4인 명예의 전당</b>
            <span class="pill">오답 반성 확신 보정: <b>{int(round(float(eng9_ref.get('confidence_factor', 1.0))*100))}%</b></span>
          </div>
          <ul style="margin:0 0 10px 0;padding-left:18px;font-size:12.5px;color:var(--text-2);line-height:1.55;">{ref_lessons}</ul>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">{dgm_pills}</div>
          <div class="src-tag">📡 출처: v2.0 SEC(약점 1.8배) · DGM(4인 아카이브 교배) · FinCon 오답 복기 &nbsp;|&nbsp; 🕒 {eng9_ref.get('updated_at', evo_ts)}</div>
        </div>
        """ if (ref_lessons or dgm_pills) else ""

        evolution_panel_html = f"""
        <div class="grid2" style="margin-top:14px;margin-bottom:0;gap:12px;">
          <div class="subcard" style="border-left:4px solid #a855f7;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:5px;">
              <b style="font-size:13.5px;color:#e9d5ff;">🧬 주간 자동 진화 리그 (현재 Gen {evo_gen})</b>
              <span class="pill" style="font-size:11px;">후보 {eng6_evo.get('candidates_tested', 12)}명 · SEC 약점 {eng6_evo.get('sec_weakness_days', '-')}일</span>
            </div>
            <div style="font-size:13px;color:#fff;font-weight:bold;margin-bottom:5px;">{eng6_evo.get('outcome_kr', '')}</div>
            <div class="muted" style="font-size:12px;">
              🏆 진화 챔피언: <b>{evo_champ.get('label','-')}</b> (오늘 5일 상승 <b>{evo_champ.get('today_p5_up_pct','-')}%</b> · 다양성 보너스 +{evo_champ.get('diversity_bonus',0)})<br>
              🔻 이번 주 최하위 탈락: {evo_elim.get('label','-')} (점수 {evo_elim.get('fitness_score','-')}) · 매주 일요일 21:00 KST 자동 진화
            </div>
            <div class="src-tag">📡 출처: 주간 진화 토너먼트 v2.0 (SEC 1.8x + DGM 아카이브 + GRPO + KL) · 🕒 {evo_ts}</div>
          </div>
          <div class="subcard" style="border-left:4px solid {adv.get('verdict_color', '#eab308')};">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:5px;">
              <b style="font-size:13.5px;color:#fff;">⚔️ 공격수 AI vs 감별사 AI (적대적 검증)</b>
              <span class="pill" style="font-size:11px;">GAN 스타일 공방</span>
            </div>
            <div style="font-size:13.5px;font-weight:bold;color:#fff;margin-bottom:6px;">{_colorize_kr(adv.get('verdict_kr', ''))}</div>
            <div style="display:flex;gap:8px;flex-wrap:wrap;font-size:12px;margin-bottom:4px;">
              <span class="pill">🗡️ 공격수(상승 기회): <span class="up">{adv.get('bull_hunter_prob_pct', 50)}%</span></span>
              <span class="pill">🛡️ 감별사(가짜반등 함정): <span class="dn">{adv.get('trap_detector_prob_pct', 25)}%</span></span>
            </div>
            <div class="src-tag">📡 출처: 적대적 함정 탐지기 (5일 -2% 이상 급락 패턴 학습) · 🕒 {evo_ts}</div>
          </div>
        </div>
        {ref_box_html}
        """
    else:
        evolution_panel_html = ""

    # v3.5 Transparent AI Performance & Evolution Proof Card (100% real state metrics)
    scored_experts = [x for x in (eng5_league.get("leaderboard", []) if league_ok else []) if x.get("scored_days", 0) >= 50 and x.get("hit_5d_1y_pct") is not None]
    top3_avg_hit = round(sum(float(x["hit_5d_1y_pct"]) for x in scored_experts[:3]) / max(1, len(scored_experts[:3])), 1) if scored_experts else 0.0
    worst_ex = min(scored_experts, key=lambda x: float(x["hit_5d_1y_pct"])) if scored_experts else None
    worst_hit = float(worst_ex["hit_5d_1y_pct"]) if worst_ex else 0.0
    spread_pp = round(top3_avg_hit - worst_hit, 1) if scored_experts else 0.0
    warmup_d = int(eng5_league.get("warmup_days_scored", 250)) if league_ok else 0
    evo_ok_v35 = eng6_evo.get("status") == "OK"
    evo_gen_v35 = int(eng6_evo.get("generation", 0)) if evo_ok_v35 else 0
    dgm_list_v35 = eng6_evo.get("dgm_archive", []) if evo_ok_v35 else []
    sec_days_v35 = int(eng6_evo.get("sec_weakness_days", 0)) if evo_ok_v35 else 0

    # Inline SVG bar chart comparing top 6 scored AI experts vs 50.0% coin-flip baseline
    svg_rows = []
    bar_experts = scored_experts[:6]
    svg_h = max(120, 32 + len(bar_experts) * 38)
    x0, chart_w = 138, 225
    def _xp(pct_v):
        v = max(35.0, min(65.0, float(pct_v)))
        return round(x0 + ((v - 35.0) / 30.0) * chart_w, 1)
    x_50 = _xp(50.0)
    for idx_b, ex in enumerate(bar_experts):
        y_b = 22 + idx_b * 38
        nm_short = str(ex.get("name_kr", ""))[:10]
        h1y = float(ex.get("hit_5d_1y_pct") or 0.0)
        hreg = float(ex.get("hit_regime_pct") or 0.0)
        wt = float(ex.get("weight_pct") or 0.0)
        col1 = "#089981" if h1y >= 50.0 else "#64748b"
        col2 = "#6365ff" if hreg >= 50.0 else "#94a3b8"
        w1 = max(2.0, _xp(h1y) - x0)
        w2 = max(2.0, _xp(hreg) - x0)
        svg_rows.append(
            f'<text x="4" y="{y_b + 11}" fill="var(--text)" font-size="11" font-weight="600">{nm_short}</text>'
            f'<text x="4" y="{y_b + 24}" fill="var(--text-3)" font-size="9.5">발언권 {wt:.1f}%</text>'
            f'<rect x="{x0}" y="{y_b + 2}" width="{chart_w}" height="8" rx="3" fill="rgba(148,163,184,0.12)"/>'
            f'<rect x="{x0}" y="{y_b + 2}" width="{w1:.1f}" height="8" rx="3" fill="{col1}"/>'
            f'<text x="{x0 + chart_w + 6}" y="{y_b + 9}" fill="{col1}" font-size="10" font-weight="700">{h1y:.1f}%</text>'
            f'<rect x="{x0}" y="{y_b + 14}" width="{chart_w}" height="7" rx="3" fill="rgba(148,163,184,0.10)"/>'
            f'<rect x="{x0}" y="{y_b + 14}" width="{w2:.1f}" height="7" rx="3" fill="{col2}"/>'
            f'<text x="{x0 + chart_w + 6}" y="{y_b + 21}" fill="var(--text-2)" font-size="9.5">{hreg:.1f}%</text>'
        )
    proof_svg = (
        f'<svg viewBox="0 0 412 {svg_h}" style="width:100%;height:auto;display:block;" role="img" aria-label="AI 모델별 1년 적중률 비교">'
        f'<line x1="{x_50}" y1="14" x2="{x_50}" y2="{svg_h - 10}" stroke="rgba(250,204,21,0.7)" stroke-width="1.2" stroke-dasharray="3 3"/>'
        f'<text x="{x_50}" y="11" text-anchor="middle" fill="#eab308" font-size="9.5" font-weight="700">동전던지기 50%</text>'
        f'{"".join(svg_rows)}'
        f'</svg>'
    ) if bar_experts else '<div class="muted" style="font-size:12px;">채점 누적 대기 중입니다.</div>'

    # Deduplicated Evolution Generation History (keep latest entry per (date, generation))
    hist_raw = eng6_evo.get("history", []) if evo_ok_v35 else []
    hist_dedup = {}
    for h_item in hist_raw:
        hk = (str(h_item.get("date", "")), int(h_item.get("generation", 0)))
        hist_dedup[hk] = h_item
    hist_rows = []
    for h_item in list(hist_dedup.values())[-5:][::-1]:
        prom_badge = "<span class='tag-up' style='font-size:10px;'>승격</span>" if h_item.get("promoted") else "<span class='tag-neu' style='font-size:10px;'>유지</span>"
        hist_rows.append(
            f"<tr>"
            f"<td class='nw'>{h_item.get('date','-')}</td>"
            f"<td class='nw'><b>Gen {h_item.get('generation','-')}</b> {prom_badge}</td>"
            f"<td class='nw'>{h_item.get('hit_5d_1y_pct','-')}%</td>"
            f"<td class='nw'><b>{h_item.get('fitness_score','-')}</b></td>"
            f"</tr>"
        )
    dgm_rows = []
    for dm in dgm_list_v35[:4]:
        dgm_rows.append(
            f"<tr>"
            f"<td><b>{dm.get('group','-')}</b></td>"
            f"<td class='nw'>{dm.get('hit_5d_1y_pct','-')}%</td>"
            f"<td class='nw'>{dm.get('grpo_adv',0):+.2f}σ</td>"
            f"<td class='nw'><b>{dm.get('fitness_score','-')}</b></td>"
            f"</tr>"
        )

    ai_proof_html = f"""
    <div class="card" id="aiProofCard">
      <div class="card-hdr">
        <h2><span class="sec-num">PF</span>AI 실전 적중 &amp; 진화 성적 증명 보드</h2>
        <span class="pill" style="font-size:11px;">가공 없는 실측 기록 · 기준일 {eng5_league.get('as_of_date', brief.get('us_market_close_date',''))}</span>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 모든 수치는 실제 저장된 채점 로그(<code>prediction_log</code> · <code>league_daily_log</code> · <code>evolution_genome</code>)에서 그대로 집계한 성적표입니다. 50% 동전 던지기 대비 각 모델의 위치와, 실력이 낮은 모델의 발언권을 얼마나 줄였는지 투명하게 보여줍니다.</div>
      <div class="pgrid" style="grid-template-columns:repeat(auto-fit,minmax(170px,1fr));margin-bottom:14px;">
        <div class="subcard" style="padding:11px 13px;">
          <div class="muted" style="font-size:11.5px;">1년 실전 검증 기간</div>
          <div style="font-size:20px;font-weight:800;font-family:'JetBrains Mono',monospace;color:var(--text);">{warmup_d}거래일</div>
          <div class="muted" style="font-size:11px;">{league_cnt}개 모델 매일 채점</div>
        </div>
        <div class="subcard" style="padding:11px 13px;">
          <div class="muted" style="font-size:11.5px;">상위 3인 vs 최하위 격차</div>
          <div style="font-size:20px;font-weight:800;font-family:'JetBrains Mono',monospace;" class="{'up' if spread_pp >= 0 else 'dn'}">{spread_pp:+.1f}%p</div>
          <div class="muted" style="font-size:11px;">Top3 {top3_avg_hit:.1f}% vs {worst_hit:.1f}%</div>
        </div>
        <div class="subcard" style="padding:11px 13px;">
          <div class="muted" style="font-size:11.5px;">세대 진화 아카이브</div>
          <div style="font-size:20px;font-weight:800;font-family:'JetBrains Mono',monospace;color:var(--primary);">Gen {evo_gen_v35}</div>
          <div class="muted" style="font-size:11px;">DGM {len(dgm_list_v35)}종 · 약점시험 {sec_days_v35}일</div>
        </div>
        <div class="subcard" style="padding:11px 13px;">
          <div class="muted" style="font-size:11.5px;">실전 누적 채점 현황</div>
          <div style="font-size:20px;font-weight:800;font-family:'JetBrains Mono',monospace;color:var(--text);">{total_scored}/{total_logged}건</div>
          <div class="muted" style="font-size:11px;">라이브 {live_days_cnt}일차 (즉시채점 {live_hit_cnt}/{live_scored_cnt})</div>
        </div>
      </div>
      <div class="grid2" style="gap:12px;margin-bottom:0;">
        <div class="subcard" style="padding:12px 14px;">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <b style="font-size:13px;color:var(--text);">상위 6개 모델 적중률 (vs 50% 기준)</b>
            <span style="font-size:10.5px;" class="muted"><span style="color:#089981;">■</span> 1년 5일 &nbsp;<span style="color:#6365ff;">■</span> 현 장세({eng5_league.get('today_regime','횡보장')})</span>
          </div>
          {proof_svg}
        </div>
        <div class="subcard" style="padding:12px 14px;">
          <b style="font-size:13px;color:var(--text);display:block;margin-bottom:6px;">DGM 4대 유전자 아카이브 &amp; 세대 기록</b>
          <div class="tbl-wrap" style="margin-bottom:8px;">
            <table style="font-size:11.8px;">
              <tr><th>전략군</th><th>1년 적중</th><th>GRPO</th><th>종합점수</th></tr>
              {''.join(dgm_rows) if dgm_rows else '<tr><td colspan="4" class="muted">기록 준비 중</td></tr>'}
            </table>
          </div>
          <div class="tbl-wrap">
            <table style="font-size:11.8px;">
              <tr><th>날짜</th><th>세대</th><th>1년 적중</th><th>적합도</th></tr>
              {''.join(hist_rows) if hist_rows else '<tr><td colspan="4" class="muted">기록 준비 중</td></tr>'}
            </table>
          </div>
        </div>
      </div>
      <div class="sec-src">📡 출처: state/expert_league.json · state/evolution_genome.json · prediction_log.parquet · league_daily_log.parquet &nbsp;|&nbsp; 🕒 {gen_ts}</div>
    </div>
    """

    # v1.6 Auto One-Line Market Commentary + Quant TOOLS Board + Curated Links
    if eng7_tools.get("status") == "OK":
        olc = eng7_tools.get("one_line_commentary", {})
        t_ts = eng7_tools.get("fetched_at", gen_ts)
        olc_bullets = "".join(f"<li style='margin-bottom:5px;'>{_colorize_kr(b)}</li>" for b in olc.get("bullets", []))
        one_line_html = f"""
        <div class="card" style="margin-bottom:16px;">
          <div class="card-hdr">
            <h2><span class="sec-num">02</span>오늘의 미장 자동 한줄시황</h2>
            <span class="pill">기준일 {eng7_tools.get('as_of_date', brief['us_market_close_date'])}</span>
          </div>
          <div class="explain">👉 <b>이 카드 읽는 법:</b> 매일 미국 장 마감 직후 지수·반도체·10년물 금리·원유·이평선 흐름을 AI가 3줄로 자동 요약해 주는 모닝 시황 브리핑입니다.</div>
          <div style="font-size:16px;font-weight:700;color:var(--text);margin-bottom:10px;line-height:1.45;">{_colorize_kr(olc.get('headline',''))}</div>
          <ul style="margin:0;padding-left:18px;font-size:13.5px;color:var(--text-2);line-height:1.65;">{olc_bullets}</ul>
          <div id="liveNewsStrip" style="margin-top:12px;padding-top:10px;border-top:1px solid var(--border);font-size:12.5px;color:var(--text-2);">
            <span class="muted">⚡ 실시간 미장 속보 레이더 확인 중...</span>
          </div>
          <div class="sec-src">📡 출처: Yahoo Finance (^GSPC · ^IXIC · ^DJI · SOXX · ^TNX · CL=F · ^VIX) &nbsp;|&nbsp; 🕒 생성시각: {t_ts}</div>
        </div>
        """

        tls = eng7_tools.get("tools", {})
        cop = tls.get("coppock_spx", {})
        fgi = tls.get("fear_greed", {})
        esb = tls.get("es_basis", {})
        vxt = tls.get("vix_term", {})

        # 1) SVG 24-Month Coppock Area Chart with 0-baseline
        cop_vals = cop.get("series_24m") or []
        cop_svg = ""
        if len(cop_vals) >= 4:
            c_mn = min(min(cop_vals), -5.0)
            c_mx = max(max(cop_vals), 5.0)
            c_span = max(c_mx - c_mn, 1e-6)
            cw, ch = 260, 66
            zero_y = round(ch - 6 - ((0.0 - c_mn) / c_span) * (ch - 12), 1)
            c_pts = []
            for ci, cv in enumerate(cop_vals):
                cx = round((ci / (len(cop_vals) - 1)) * cw, 1)
                cy = round(ch - 6 - ((cv - c_mn) / c_span) * (ch - 12), 1)
                c_pts.append((cx, cy))
            poly_s = " ".join(f"{x},{y}" for x, y in c_pts)
            area_s = f"0,{zero_y} {poly_s} {cw},{zero_y}"
            c_clr = "#22c55e" if (cop.get("value") or 0) >= 0 else "#ef4444"
            lx, ly = c_pts[-1]
            cop_svg = (
                f"<svg viewBox='0 0 {cw} {ch}' style='width:100%;height:68px;display:block;margin:8px 0 6px 0;overflow:visible;'>"
                f"<line x1='0' y1='{zero_y}' x2='{cw}' y2='{zero_y}' stroke='rgba(255,255,255,0.22)' stroke-dasharray='3,3' stroke-width='1' />"
                f"<polygon points='{area_s}' fill='{c_clr}' fill-opacity='0.14' />"
                f"<polyline fill='none' stroke='{c_clr}' stroke-width='2' stroke-linecap='round' stroke-linejoin='round' points='{poly_s}' />"
                f"<circle cx='{lx}' cy='{ly}' r='3.5' fill='{c_clr}' />"
                f"<text x='2' y='{max(10, zero_y-3)}' fill='#71717a' font-size='9'>0선</text>"
                f"<text x='{cw-46}' y='11' fill='#71717a' font-size='9'>최근 24개월</text>"
                f"</svg>"
            )

        # 2) SVG Semicircle Analog Gauge for Fear & Greed (0~100)
        fgi_sc = float(fgi.get("score") if fgi.get("score") is not None else 50.0)
        fgi_ang = -90.0 + (np.clip(fgi_sc, 0.0, 100.0) / 100.0) * 180.0
        fgi_clr = "#ef4444" if fgi_sc <= 25 else ("#f97316" if fgi_sc <= 45 else ("#eab308" if fgi_sc <= 55 else ("#22c55e" if fgi_sc <= 75 else "#ef4444")))
        fgi_svg = (
            f"<svg viewBox='0 0 200 108' style='width:100%;max-width:210px;height:96px;display:block;margin:4px auto 2px auto;'>"
            f"<path d='M 20 92 A 80 80 0 0 1 180 92' fill='none' stroke='rgba(255,255,255,0.1)' stroke-width='14' stroke-linecap='round' />"
            f"<path d='M 20 92 A 80 80 0 0 1 56 26' fill='none' stroke='#ef4444' stroke-width='14' stroke-linecap='round' opacity='0.85' />"
            f"<path d='M 56 26 A 80 80 0 0 1 100 12' fill='none' stroke='#f59e0b' stroke-width='14' opacity='0.85' />"
            f"<path d='M 100 12 A 80 80 0 0 1 144 26' fill='none' stroke='#22c55e' stroke-width='14' opacity='0.85' />"
            f"<path d='M 144 26 A 80 80 0 0 1 180 92' fill='none' stroke='#10b981' stroke-width='14' stroke-linecap='round' opacity='0.85' />"
            f"<g transform='rotate({fgi_ang:.1f} 100 92)'>"
            f"<line x1='100' y1='92' x2='100' y2='24' stroke='#f4f4f5' stroke-width='2.6' stroke-linecap='round' />"
            f"<circle cx='100' cy='92' r='5' fill='#f4f4f5' />"
            f"</g>"
            f"<text x='18' y='106' fill='#71717a' font-size='9'>0 공포</text>"
            f"<text x='89' y='106' fill='#71717a' font-size='9'>50</text>"
            f"<text x='152' y='106' fill='#71717a' font-size='9'>100 탐욕</text>"
            f"</svg>"
        )

        # 3) Diverging Bar Gauge for S&P500 Futures Basis (ES=F - ^GSPC)
        b_pt = float(esb.get("basis_pt") or 0.0)
        b_mag = min(50.0, (abs(b_pt) / 100.0) * 50.0)
        b_left = 50.0 if b_pt >= 0 else (50.0 - b_mag)
        b_clr = "#22c55e" if b_pt >= 0 else "#ef4444"
        basis_bar_html = (
            f"<div style='margin:10px 0 8px 0;'>"
            f"<div style='position:relative;height:10px;border-radius:999px;background:rgba(255,255,255,0.08);overflow:hidden;'>"
            f"<div style='position:absolute;left:50%;top:0;bottom:0;width:1px;background:rgba(255,255,255,0.35);z-index:2;'></div>"
            f"<div style='position:absolute;left:{b_left:.1f}%;width:{max(2.0, b_mag):.1f}%;top:0;bottom:0;background:{b_clr};border-radius:999px;'></div>"
            f"</div>"
            f"<div style='display:flex;justify-content:space-between;font-size:10.5px;color:#71717a;margin-top:4px;'>"
            f"<span>-100pt 백워데이션</span><span>0 기준</span><span>+100pt 콘탱고</span></div>"
            f"</div>"
        )

        # 4) 3-Bar Comparison for VIX / VIX3M / VXN + 1.0 Inversion Marker
        v1 = float(vxt.get("vix") or 0.0)
        v3 = float(vxt.get("vix3m") or 0.0)
        vxn = float(vxt.get("vxn") or 0.0)
        vmax = max(v1, v3, vxn, 35.0)
        vix_bars_html = (
            f"<div style='margin:8px 0 6px 0;display:flex;flex-direction:column;gap:5px;font-size:11.5px;'>"
            f"<div style='display:grid;grid-template-columns:64px 1fr 40px;align-items:center;gap:8px;'><span class='muted'>VIX (단기)</span><div class='wtrack'><div class='wfill' style='width:{min(100, v1/vmax*100):.1f}%;background:#38bdf8;'></div></div><b>{v1:.1f}</b></div>"
            f"<div style='display:grid;grid-template-columns:64px 1fr 40px;align-items:center;gap:8px;'><span class='muted'>VIX3M (3개월)</span><div class='wtrack'><div class='wfill' style='width:{min(100, v3/vmax*100):.1f}%;background:#a1a1aa;'></div></div><b>{v3:.1f}</b></div>"
            f"<div style='display:grid;grid-template-columns:64px 1fr 40px;align-items:center;gap:8px;'><span class='muted'>VXN (나스닥)</span><div class='wtrack'><div class='wfill' style='width:{min(100, vxn/vmax*100):.1f}%;background:#f59e0b;'></div></div><b>{vxn:.1f}</b></div>"
            f"</div>"
        )

        quant_tools_html = f"""
        <div class="card">
          <h2><span class="sec-num">06</span>퀀트 TOOLS 보드 (장기 바닥 · 공포탐욕 · 선물 베이시스 · 변동성)</h2>
          <div class="explain">👉 <b>이 카드 읽는 법:</b> 전문 선물·옵션 트레이더들이 보는 4가지 핵심 시각화 지표입니다. <b>코폭 0선 아래 반전 + 공포탐욕 25 이하 + VIX/VIX3M 1.0 돌파</b>가 겹치면 역사적 대바닥 세일 구간입니다.</div>
          <div class="grid2" style="margin-bottom:0;gap:12px;">
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
                <span class="muted" style="font-weight:600;color:var(--text);">코폭 곡선 (Coppock · S&amp;P500 월봉)</span>
                <span class="pill">{cop.get('badge','-')}</span>
              </div>
              <div style="font-size:21px;font-weight:800;margin:4px 0 0 0;"><span class="{_cls_sign(cop.get('value', 0))}">{cop.get('value','-')}</span> <span class="muted" style="font-size:12.5px;">(전월 대비 {_fmt_signed(cop.get('delta',0), '', 2)})</span></div>
              {cop_svg}
              <div class="muted" style="font-size:12.5px;">{_colorize_kr(cop.get('signal_kr',''))}</div>
              <details class="mini-help"><summary>ℹ️ 숫자 기준 보기 ▾</summary><div class="mini-help-body">• <b>0 아래에서 상승 반전:</b> 🚨 역사적 장기 대바닥 매수 신호<br>• <b>0 위 상승:</b> 🟢 중장기 상승장 건강<br>• <b>0 위 하락:</b> 🟡 상승 탄력 둔화·숨 고르기</div></details>
            </div>
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
                <span class="muted" style="font-weight:600;color:var(--text);">미국 공포탐욕 온도계 (0~100점)</span>
                <span class="pill">{fgi.get('badge','-')}</span>
              </div>
              {fgi_svg}
              <div style="text-align:center;font-size:20px;font-weight:800;color:{fgi_clr};margin-bottom:4px;">{fgi.get('score','-')}점 <span class="muted" style="font-size:12px;">/ 100</span></div>
              <div class="muted" style="font-size:12.5px;">{_colorize_kr(fgi.get('signal_kr',''))}</div>
              <details class="mini-help"><summary>ℹ️ 숫자 기준 보기 ▾</summary><div class="mini-help-body">• <b>0~25점:</b> 🚨 극단적 공포 (대중 투매 → 분할 매수 찬스)<br>• <b>45~55점:</b> 🟡 중립 눈치보기<br>• <b>75~100점:</b> 🔴 극단적 탐욕 (단기 과열 주의)</div></details>
            </div>
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
                <span class="muted" style="font-weight:600;color:var(--text);">S&amp;P500 선물 베이시스 (ES=F − 현물)</span>
                <span class="pill">{esb.get('badge','-')}</span>
              </div>
              <div style="font-size:21px;font-weight:800;margin:6px 0 2px 0;">{_fmt_signed(esb.get('basis_pt',0), 'pt', 2)} <span class="muted" style="font-size:12.5px;">({_fmt_signed(esb.get('basis_pct',0), '%', 2, False)})</span></div>
              {basis_bar_html}
              <div class="muted" style="font-size:12.5px;">{_colorize_kr(esb.get('signal_kr',''))}</div>
              <details class="mini-help"><summary>ℹ️ 숫자 기준 보기 ▾</summary><div class="mini-help-body">• <b>양수(+) 콘탱고:</b> 🟢 정상적인 상승·안정 시장<br>• <b>음수(-) 백워데이션:</b> 🔴 기관들이 급하게 선물 매도(헤지) 중이라는 경계 신호</div></details>
            </div>
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;">
                <span class="muted" style="font-weight:600;color:var(--text);">변동성 기간구조 (VIX ÷ VIX3M)</span>
                <span class="pill">{vxt.get('badge','-')}</span>
              </div>
              <div style="font-size:21px;font-weight:800;margin:4px 0 2px 0;"><span class="{'dn' if float(vxt.get('ratio') or 0) >= 1.0 else ('up' if float(vxt.get('ratio') or 0) < 0.90 else 'neu')}">{vxt.get('ratio','-')}</span> <span class="muted" style="font-size:12px;">(1.0 돌파 시 공포 역전)</span></div>
              {vix_bars_html}
              <div class="muted" style="font-size:12.5px;">{_colorize_kr(vxt.get('signal_kr',''))}</div>
              <details class="mini-help"><summary>ℹ️ 숫자 기준 보기 ▾</summary><div class="mini-help-body">• <b>0.90 미만:</b> 🟢 평온한 정상 구조<br>• <b>0.90~1.00:</b> 🟡 단기 긴장 고조<br>• <b>1.00 이상 역전:</b> 🚨 단기 공포가 장기 공포를 역전한 투매 끝물(바닥 임박) 신호!</div></details>
            </div>
          </div>
          <div class="sec-src">📡 출처: Yahoo Finance 실시간 (^GSPC 월봉 · ES=F · ^VIX · ^VIX3M · ^VXN · HYG/IEF) &nbsp;|&nbsp; 🕒 계산시각: {t_ts}</div>
        </div>
        """
    else:
        one_line_html = ""
        quant_tools_html = ""

    curated_links_modal_html = """
    <div id="linksModal" class="modal-backdrop" onclick="if(event.target===this) toggleLinksModal(false)">
      <div class="modal-card">
        <div class="card-hdr" style="margin-bottom:14px;">
          <h2 style="margin:0;">🔗 퀀트 필수 바로가기 링크</h2>
          <button class="btn dark" onclick="toggleLinksModal(false)">✕ 닫기</button>
        </div>
        <div class="grid3">
          <div class="subcard">
            <div style="font-weight:700;font-size:13.5px;margin-bottom:8px;color:var(--text);">📊 시세 · 히트맵</div>
            <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
              <a href="https://finviz.com/map.ashx" target="_blank" style="color:var(--text-2);text-decoration:none;">• Finviz S&amp;P 500 섹터 히트맵 ↗</a>
              <a href="https://kr.investing.com/indices/indices-futures" target="_blank" style="color:var(--text-2);text-decoration:none;">• 인베스팅닷컴 글로벌 지수 선물 ↗</a>
              <a href="https://tradingeconomics.com/calendar" target="_blank" style="color:var(--text-2);text-decoration:none;">• 트레이딩이코노믹스 경제 캘린더 ↗</a>
              <a href="https://finance.naver.com/" target="_blank" style="color:var(--text-2);text-decoration:none;">• 네이버 금융 (국내·해외 시세) ↗</a>
            </div>
          </div>
          <div class="subcard">
            <div style="font-weight:700;font-size:13.5px;margin-bottom:8px;color:var(--text);">🏦 연준 · 공포 · 거시지표</div>
            <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
              <a href="https://www.cmegroup.com/markets/interest-rates/cme-fedwatch-tool.html" target="_blank" style="color:var(--text-2);text-decoration:none;">• CME FedWatch (연준 금리 확률) ↗</a>
              <a href="https://edition.cnn.com/markets/fear-and-greed" target="_blank" style="color:var(--text-2);text-decoration:none;">• CNN 공포·탐욕 지수 (원본) ↗</a>
              <a href="https://www.chicagofed.org/research/data/nfci/current-data" target="_blank" style="color:var(--text-2);text-decoration:none;">• 시카고 연은 금융환경지수 (NFCI) ↗</a>
              <a href="https://fred.stlouisfed.org/" target="_blank" style="color:var(--text-2);text-decoration:none;">• 미국 연준 FRED 경제 데이터베이스 ↗</a>
            </div>
          </div>
          <div class="subcard">
            <div style="font-weight:700;font-size:13.5px;margin-bottom:8px;color:var(--text);">📰 리서치 · 뉴스 · 국내</div>
            <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
              <a href="https://www.kcif.or.kr/" target="_blank" style="color:var(--text-2);text-decoration:none;">• 국제금융센터 (KCIF 글로벌 리포트) ↗</a>
              <a href="https://www.marketwatch.com/" target="_blank" style="color:var(--text-2);text-decoration:none;">• 마켓와치 (미국 증시 속보) ↗</a>
              <a href="https://data.krx.co.kr/" target="_blank" style="color:var(--text-2);text-decoration:none;">• KRX 정보데이터시스템 (공매도·수급) ↗</a>
              <a href="https://www.google.com/search?q=site%3Ayardeni.com+filetype%3Apdf" target="_blank" style="color:var(--text-2);text-decoration:none;">• 야데니 리서치 PDF 자료 검색 ↗</a>
            </div>
          </div>
        </div>
      </div>
    </div>
    """

    # v2.5 Ultra-Clean AI Advice Hero Card + Tap/Click Frosted-Glass Detail Popup
    orch_modal_html = ""
    if eng8_orch.get("status") == "OK":
        o_cb = eng8_orch.get("circuit_breaker", {})
        o_cv = eng8_orch.get("convergence", {})
        o_fa = eng8_orch.get("final_allocation", {})
        o_ts = eng8_orch.get("computed_at", gen_ts)
        o_horizons = eng8_orch.get("horizons", [])

        cb_cnt = int(o_cb.get("triggered_count", 0))
        cb_total = max(len(o_cb.get("checks", [])), 5)
        adj_pct = int(o_fa.get("adjusted_deploy_pct", 0))
        raw_pct = int(o_fa.get("raw_kelly_pct", 0))
        conv_pct = float(o_cv.get("score_pct", 60.0))

        # Plain-Korean horizon labels & mood mapping (consistent colors + zero jargon!)
        _h_plain = {
            "ultra_short": ("오늘~내일", "실시간 베팅·선물 분위기"),
            "short": ("이번 주 (1~5일)", "AI 전문가 9명 단기 예측"),
            "medium": ("이번 달 (1~2달)", "글로벌 원자재·금리·투자심리"),
            "long": ("올해 (6개월~1년)", "66년 과거 통계·장기 추세"),
        }

        def _mood_info(sc: float):
            if sc >= 58.0:
                return ("상승 유리", "up", "var(--up)")
            if sc >= 55.0:
                return ("약간 좋음", "up", "var(--up)")
            if sc <= 44.9:
                return ("조심·약세", "dn", "var(--down)")
            return ("눈치 보기", "neu", "var(--warn)")

        h_cards = []
        h_scores = {}
        for h in o_horizons:
            hk = h.get("key", "")
            sc = float(h.get("score", 50.0))
            h_scores[hk] = sc
            p_title, p_sub = _h_plain.get(hk, (h.get("name", ""), ""))
            mood_txt, h_cls, h_bar = _mood_info(sc)
            h_cards.append(f"""
            <div class="subcard" style="padding:12px 13px;">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;">
                <span style="font-weight:700;font-size:13px;color:var(--text);">{p_title}</span>
                <span class="{h_cls}" style="font-size:11.5px;">{mood_txt}</span>
              </div>
              <div class="{h_cls}" style="font-size:19px;font-weight:800;margin:4px 0 2px 0;">{sc:.1f}점</div>
              <div class="wtrack" style="margin-bottom:6px;"><div class="wfill" style="width:{min(100, sc):.0f}%;background:{h_bar};"></div></div>
              <div style="font-size:11.5px;color:var(--text-2);">{p_sub}</div>
              <div class="muted" style="font-size:10.8px;margin-top:3px;opacity:0.8;">참고: {_colorize_kr(h.get('basis',''))}</div>
            </div>
            """)

        # Plain-Korean 5 safety check translations
        _cb_plain_map = [
            ("연변동성", "주가 출렁임 심함", "나스닥이 평소보다 크게 흔들리는지"),
            ("신용경색", "기업 부도 위험", "부실기업 대출 이자가 급등하는지"),
            ("백워데이션", "기관 급매도 신호", "기관들이 선물 시장에서 급히 던지는지"),
            ("기간구조", "단기 공포 폭발", "당장 내일 공포가 장기 공포를 넘었는지"),
            ("동반 붕괴", "주식·채권·금 동반 폭락", "현금 확보를 위해 전 자산을 투매하는지"),
        ]

        def _translate_cb(raw_name: str):
            for kw, easy_name, easy_desc in _cb_plain_map:
                if kw in raw_name:
                    return easy_name, easy_desc
            return raw_name, "시장 이상 신호 점검"

        triggered_easy_names = []
        cb_rows_html = []
        for c in o_cb.get("checks", []):
            e_name, e_desc = _translate_cb(c.get("name", ""))
            is_trig = bool(c.get("triggered"))
            if is_trig:
                triggered_easy_names.append(e_name)
            st_tag = "<span class='tag-dn'>🔴 경고</span>" if is_trig else "<span class='tag-up'>🟢 안전</span>"
            row_bd = "rgba(239,68,68,0.4)" if is_trig else "var(--border)"
            cb_rows_html.append(f"""
            <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;padding:9px 11px;border-radius:8px;background:rgba(255,255,255,0.03);border:1px solid {row_bd};">
              <div>
                <div style="font-size:13px;font-weight:700;color:var(--text);">{st_tag} &nbsp;{e_name}</div>
                <div class="muted" style="font-size:11.5px;margin-top:2px;">{e_desc}</div>
              </div>
              <div style="text-align:right;white-space:nowrap;">
                <div style="font-size:12.5px;font-weight:700;color:{'var(--down)' if is_trig else 'var(--text-2)'};">{c.get('val','')}</div>
                <div class="muted" style="font-size:10.5px;">{c.get('name','')}</div>
              </div>
            </div>
            """)

        # Plain-Korean hero headline & 3 compact summary chips
        short_mood, short_cls, _ = _mood_info(h_scores.get("short", 50.0))
        long_mood, long_cls, _ = _mood_info(h_scores.get("long", 50.0))

        if cb_cnt >= 2:
            hero_badge_cls = "tag-dn"
            hero_badge_txt = f"🔴 매수 멈춤 ({cb_cnt}/{cb_total} 경고)"
            hero_headline = "폭락 위험 신호가 여러 개 켜졌습니다. 오늘은 신규 매수를 멈추고 현금을 지키세요."
            hero_border = "var(--down)"
        elif all(v >= 58.0 for v in h_scores.values()) and cb_cnt == 0:
            hero_badge_cls = "tag-up"
            hero_badge_txt = "🟢 분할 매수 유리 (경고 0개)"
            hero_headline = "단기부터 장기까지 모두 상승 분위기예요. 대기현금을 편하게 분할 매수하기 좋은 날입니다."
            hero_border = "var(--up)"
        elif all(v <= 44.9 for v in h_scores.values()):
            hero_badge_cls = "tag-dn"
            hero_badge_txt = f"🔴 약세 방어 ({cb_cnt}/{cb_total} 경고)"
            hero_headline = "단기·장기 모두 약세 분위기예요. 성급히 사지 말고 현금을 넉넉히 지켜두세요."
            hero_border = "var(--down)"
        elif cb_cnt == 1:
            hero_badge_cls = "tag-neu"
            hero_badge_txt = f"🟡 조심해서 천천히 (경고 1/{cb_total})"
            hero_headline = "지금은 방향이 애매하고 주가가 많이 출렁여요. 급하게 추격 매수하지 말고 아주 소액만 천천히 접근하세요."
            hero_border = "var(--warn)"
        else:
            hero_badge_cls = "tag-neu"
            hero_badge_txt = "🟡 눈치 보기 (경고 0개)"
            hero_headline = "지금은 오를지 내릴지 눈치 보는 구간이에요. 서두르지 말고 분할로 차분히 대응하세요."
            hero_border = "var(--warn)"

        deploy_cls = "dn" if adj_pct == 0 else ("up" if adj_pct >= 25 else "neu")
        deploy_ex = "오늘은 전액 현금 보관 추천" if adj_pct == 0 else f"예: 100만 원 있으면 {adj_pct}만 원만 매수"
        cb_summary_val = f"5개 모두 안전" if cb_cnt == 0 else (f"{cb_cnt}개 경고 / {cb_total}개 중")
        cb_summary_cls = "up" if cb_cnt == 0 else ("dn" if cb_cnt >= 2 else "neu")
        cb_summary_sub = "특이 위험 신호 없음" if not triggered_easy_names else f"경고: {', '.join(triggered_easy_names)}"

        bn_raw = o_fa.get("bottleneck_name", "안전장치")
        bn_easy = {
            "서킷브레이커": "안전 점검 경고",
            "합의도": "AI 의견 엇갈림",
            "오답반성": "최근 오답 반성 보정",
            "ATR변동성": "최근 주가 출렁임 확대",
        }.get(bn_raw, bn_raw)

        conv_easy = "의견이 잘 모여 있어요" if conv_pct >= 75 else ("의견이 조금 엇갈리고 있어요" if conv_pct >= 55 else "의견이 크게 갈리고 있어요")
        deploy_reason_kr = (
            f"안전 점검 경고가 2개 이상 켜져 신규 매수를 0%로 잠갔습니다."
            if adj_pct == 0 else
            f"원래 추천({raw_pct}%)에서 가장 큰 주의 요인(<b>{bn_easy}</b>)을 반영해 <b>{adj_pct}%</b>로 안전하게 낮췄습니다."
        )

        orchestrator_html = f"""
        <div class="card clickable" style="margin-bottom:16px;border-left:4px solid {hero_border};" onclick="toggleOrchModal(true)" role="button" tabindex="0" onkeydown="if(event.key==='Enter'||event.key===' ') toggleOrchModal(true)">
          <div class="card-hdr" style="margin-bottom:10px;">
            <h2><span class="sec-num">01</span>오늘의 AI 종합 조언 — 지금 사도 될까?</h2>
            <span class="{hero_badge_cls}">{hero_badge_txt}</span>
          </div>
          <div style="font-size:16.5px;font-weight:700;color:var(--text);line-height:1.5;margin-bottom:14px;">{hero_headline}</div>
          <div class="grid3" style="gap:10px;margin-bottom:12px;">
            <div class="subcard" style="padding:12px 14px;">
              <div class="muted" style="font-size:12px;">💰 오늘 추천 투입</div>
              <div class="{deploy_cls} kpi-num" style="margin:4px 0 3px 0;">대기현금의 {adj_pct}%</div>
              <div class="muted" style="font-size:11.5px;">{deploy_ex}</div>
            </div>
            <div class="subcard" style="padding:12px 14px;">
              <div class="muted" style="font-size:12px;">🚨 폭락 위험 안전 점검</div>
              <div class="{cb_summary_cls} kpi-num" style="margin:4px 0 3px 0;">{cb_summary_val}</div>
              <div class="muted" style="font-size:11.5px;">{cb_summary_sub}</div>
            </div>
            <div class="subcard" style="padding:12px 14px;">
              <div class="muted" style="font-size:12px;">📊 기간별 분위기</div>
              <div style="font-size:15.5px;font-weight:800;margin:5px 0 3px 0;">단기 <span class="{short_cls}">{short_mood}</span> · 장기 <span class="{long_cls}">{long_mood}</span></div>
              <div class="muted" style="font-size:11.5px;">AI 의견 일치도 {conv_pct:.0f}%</div>
            </div>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;padding-top:10px;border-top:1px solid var(--border);">
            <span class="muted" style="font-size:11.5px;">🕒 {o_ts} 기준 · 카드를 클릭(터치)하면 상세 근거가 열립니다</span>
            <span class="btn dark" style="padding:5px 12px;font-size:12.5px;">🔍 AI 판단 근거 · 상세 보기 ↗</span>
          </div>
        </div>
        """

        orch_modal_html = f"""
        <div id="orchModal" class="modal-backdrop" onclick="if(event.target===this) toggleOrchModal(false)">
          <div class="modal-card">
            <div class="card-hdr" style="margin-bottom:14px;">
              <div>
                <h2 style="margin:0;">🔍 AI 판단 근거 &amp; 상세 안전 점검</h2>
                <div class="muted" style="font-size:12px;margin-top:3px;">초보자도 이해하기 쉽게 풀어쓴 오늘의 AI 종합 분석 ({o_ts})</div>
              </div>
              <button class="btn dark" onclick="toggleOrchModal(false)">✕ 닫기</button>
            </div>

            <div style="font-size:14px;font-weight:700;color:var(--text);margin-bottom:8px;">1. 기간별 시장 분위기 (언제 기준으로 좋은가?)</div>
            <div class="calc-grid" style="margin-bottom:16px;">{''.join(h_cards)}</div>

            <div class="grid2" style="margin-bottom:0;gap:14px;">
              <div class="subcard">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:6px;flex-wrap:wrap;">
                  <b style="font-size:13.5px;color:var(--text);">2. 🚨 폭락 위험 5가지 안전 점검</b>
                  <span class="{hero_badge_cls}">{cb_cnt}/{cb_total} 경고</span>
                </div>
                <div class="muted" style="font-size:12px;margin-bottom:10px;">5가지 중 <b>2개 이상 경고</b>가 켜지면 신규 매수를 자동으로 멈춥니다.</div>
                <div style="display:flex;flex-direction:column;gap:7px;">{''.join(cb_rows_html)}</div>
              </div>

              <div class="subcard">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:6px;flex-wrap:wrap;">
                  <b style="font-size:13.5px;color:var(--text);">3. 💰 왜 대기현금의 {adj_pct}%만 추천할까?</b>
                  <span class="pill">의견 일치도 {conv_pct:.0f}%</span>
                </div>
                <div style="font-size:22px;font-weight:800;margin:4px 0 8px 0;" class="{deploy_cls}">대기현금의 {adj_pct}% 천천히 투입</div>
                <ul style="margin:0 0 12px 0;padding-left:18px;font-size:13px;color:var(--text-2);line-height:1.65;">
                  <li>AI 전문가들 {conv_easy} (합의도 <b>{conv_pct:.1f}%</b>)</li>
                  <li>{deploy_reason_kr}</li>
                  <li>{deploy_ex} (나머지는 안전하게 현금으로 보유)</li>
                </ul>
                <details class="mini-help">
                  <summary>📐 전문가용 원래 계산식 보기 ▾</summary>
                  <div class="mini-help-body">
                    • <b>공식:</b> {o_fa.get('formula_kr','')}<br>
                    • <b>출처:</b> M3FT 4중 시간축 · RMATS 5대 서킷브레이커 · TradingAgents 합의도
                  </div>
                </details>
              </div>
            </div>
          </div>
        </div>
        """
    else:
        orchestrator_html = ""

    # v2.2 Macro Economist 3-Agent Debate (Hawkish vs Dovish vs Risk/Devil's Advocate)
    if eng10_deb.get("status") == "OK":
        d_reg = eng10_deb.get("regime", {})
        d_deb = eng10_deb.get("debate", {})
        d_ts = eng10_deb.get("computed_at", gen_ts)
        macro_debate_html = f"""
        <div class="card">
          <div class="card-hdr">
            <h2><span class="sec-num">05</span>거시경제학자 3인 논리 토론 &amp; 교차자산 체제</h2>
            <span class="pill" style="border-color:{d_reg.get('color','#f59e0b')};color:{d_reg.get('color','#f59e0b')};font-weight:700;">{d_reg.get('name','-')}</span>
          </div>
          <div class="explain">👉 <b>이 카드 읽는 법:</b> 미국채(2Y·10Y)·금·구리·원유·곡물(옥수수/대두)의 인과 논리를 바탕으로 <b>매파(인플레 경고) · 비둘기파(성장 회복) · 리스크 반증(상관관계 붕괴·ATR)</b> 3명이 억지 합의 없이 독립 토론합니다. (9인 차트 리그와 완전 분리해 '인과 과잉' 차단)</div>
          <div style="font-size:13.5px;color:var(--text);font-weight:600;margin-bottom:10px;">{_colorize_kr(d_reg.get('desc',''))} &nbsp;|&nbsp; {_colorize_kr(d_deb.get('verdict_kr',''))}</div>
          <div class="grid3">
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <b class="dn" style="font-size:13.5px;">🦅 매파 (인플레·긴축 편향교정)</b>
                <span class="tag-dn">{d_deb.get('hawkish_score',50)}점</span>
              </div>
              <div class="muted" style="font-size:12.5px;line-height:1.55;">{_colorize_kr(d_deb.get('hawkish_arg',''))}</div>
            </div>
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <b class="up" style="font-size:13.5px;">🕊️ 비둘기파 (성장·리플레이션)</b>
                <span class="tag-up">{d_deb.get('dovish_score',50)}점</span>
              </div>
              <div class="muted" style="font-size:12.5px;line-height:1.55;">{_colorize_kr(d_deb.get('dovish_arg',''))}</div>
            </div>
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
                <b style="font-size:13.5px;color:#f59e0b;">🛡️ 리스크·반증 (붕괴·ATR 감시)</b>
                <span class="tag-neu">꼬리위험</span>
              </div>
              <div class="muted" style="font-size:12.5px;line-height:1.55;">{_colorize_kr(d_deb.get('risk_arg',''))}</div>
            </div>
          </div>
          <div class="sec-src">📡 출처: arXiv:2606.08283 · arXiv:2609.29701 · Quantpedia (미국채·구리·금·원유·곡물) &nbsp;|&nbsp; 🕒 {d_ts}</div>
        </div>
        """
    else:
        macro_debate_html = ""

    # v3.3 Unified Living Brain Context (links Evolution -> League -> Briefing -> Chart -> 1:2 Popup -> Portfolio)
    evo_champ_row = next((x for x in eng5_league.get("leaderboard", []) if x.get("id") == "E10_EvolvedChampion"), None)
    clean_lessons = [
        re.sub(r"<[^>]+>", "", str(ls)).strip()
        for ls in (eng9_ref.get("lessons") or [])[:4]
        if str(ls).strip()
    ]
    brain_ctx = {
        "evo_gen": int(eng6_evo.get("generation") or 1),
        "evo_champ_label": str((eng6_evo.get("champion_summary") or {}).get("label") or ""),
        "evo_linked": bool(eng5_league.get("evolved_champion_linked", False)),
        "evo_champ_weight": evo_champ_row.get("weight_pct") if evo_champ_row else None,
        "ace_name": str((eng5_league.get("top_ace") or {}).get("name_kr") or ""),
        "ace_5d_prob": float((eng5_league.get("ace_verdict") or {}).get("ace_5d_up_prob_pct") or 50.0),
        "today_regime": str(eng5_league.get("today_regime") or "횡보장"),
        "macro_regime": str((eng10_deb.get("regime") or {}).get("name") or "거시 탐색"),
        "macro_verdict": str((eng10_deb.get("debate") or {}).get("verdict_kr") or ""),
        "cb_count": int((eng8_orch.get("circuit_breaker") or {}).get("triggered_count") or 0),
        "adj_deploy_pct": int((eng8_orch.get("final_allocation") or {}).get("adjusted_deploy_pct") or deploy_pct),
        "confidence_factor_pct": int(round(float(eng9_ref.get("confidence_factor") or 1.0) * 100)),
        "trap_prob": float((eng6_evo.get("adversarial_pair") or {}).get("trap_detector_prob_pct") or 25.0),
        "reflection_lessons": clean_lessons,
    }
    brain_ctx_json = json.dumps(brain_ctx, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=5.0">
<title>나만의 거시경제 퀀트 터미널 ({brief['us_market_close_date']})</title>
<link rel="stylesheet" as="style" crossorigin href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/pretendardvariable-dynamic-subset.min.css" />
<link rel="preconnect" href="https://fonts.googleapis.com" />
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet" />
<script src="https://unpkg.com/lightweight-charts@4.2.0/dist/lightweight-charts.standalone.production.js"></script>
<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
<style>
  :root {{
    /* SaveTicker (오선의 세이브) Low-Glare Soft-Stone Light Mode */
    --bg: #e5e8f0;
    --surface: #f4f6fa;
    --surface-2: #eaeef5;
    --surface-tint: rgba(136, 159, 255, 0.14);
    --surface-hover: #dde3ee;
    --border: rgba(15, 23, 42, 0.09);
    --border-strong: rgba(15, 23, 42, 0.16);
    --text: #1f2428;
    --text-2: #475660;
    --text-3: #898d99;
    --primary: #6365ff;
    --primary-hover: #5254e8;
    --primary-bg: rgba(99, 101, 255, 0.11);
    --accent: #1f2428;
    --up: #089981;
    --down: #f23645;
    --up-bg: rgba(8, 153, 129, 0.13);
    --down-bg: rgba(242, 54, 69, 0.12);
    --up-bd: rgba(8, 153, 129, 0.30);
    --down-bd: rgba(242, 54, 69, 0.28);
    --warn: #c27803;
    --warn-bg: rgba(245, 158, 11, 0.13);
    --warn-bd: rgba(245, 158, 11, 0.32);
    --shadow-card: 0 1px 2px rgba(15, 23, 42, 0.04), 0 4px 14px rgba(15, 23, 42, 0.03);
    --chart-bg: #f4f6fa;
    --rail-w: 68px;
    --topbar-h: 56px;
  }}
  body.dark-theme {{
    /* SaveTicker Dark Charcoal + TradingView Pure Obsidian */
    --bg: #09090a;
    --surface: #131619;
    --surface-2: #1c2026;
    --surface-tint: rgba(133, 134, 255, 0.12);
    --surface-hover: #252a33;
    --border: rgba(255, 255, 255, 0.08);
    --border-strong: rgba(255, 255, 255, 0.16);
    --text: #f5f7fa;
    --text-2: #9dadbc;
    --text-3: #6c727f;
    --primary: #8586ff;
    --primary-hover: #7374f0;
    --primary-bg: rgba(133, 134, 255, 0.16);
    --accent: #f5f7fa;
    --up: #089981;
    --down: #f23645;
    --up-bg: rgba(8, 153, 129, 0.16);
    --down-bg: rgba(242, 54, 69, 0.16);
    --up-bd: rgba(8, 153, 129, 0.36);
    --down-bd: rgba(242, 54, 69, 0.36);
    --warn: #e5a93c;
    --warn-bg: rgba(245, 158, 11, 0.14);
    --warn-bd: rgba(245, 158, 11, 0.35);
    --shadow-card: 0 4px 20px rgba(0, 0, 0, 0.45);
    --chart-bg: #000000;
  }}
  body.kr-colors {{
    --up: #e52538;
    --down: #1c6ef2;
    --up-bg: rgba(240, 68, 82, 0.13);
    --down-bg: rgba(49, 130, 246, 0.13);
    --up-bd: rgba(240, 68, 82, 0.34);
    --down-bd: rgba(49, 130, 246, 0.34);
  }}
  body.dark-theme.kr-colors {{
    --up: #f04452;
    --down: #3182f6;
  }}
  /* Light-mode safety guards for any legacy inline dark colors */
  body:not(.dark-theme) [style*="color:#fff"], body:not(.dark-theme) [style*="color: #fff"] {{ color: var(--text) !important; }}
  body:not(.dark-theme) [style*="color:#cbd5e1"], body:not(.dark-theme) [style*="color:#94a3b8"] {{ color: var(--text-2) !important; }}
  body:not(.dark-theme) [style*="background:rgba(30,41,59"] {{ background: var(--surface-2) !important; color: var(--text) !important; }}
  body:not(.dark-theme) [style*="background:#070b14"] {{ background: var(--surface) !important; color: var(--text) !important; border-color: var(--border-strong) !important; }}
  body:not(.dark-theme) .badge-sm {{ color: #ffffff !important; }}
  .up {{ color: var(--up) !important; font-weight: 700; white-space: nowrap; }}
  .dn {{ color: var(--down) !important; font-weight: 700; white-space: nowrap; }}
  .neu {{ color: var(--warn) !important; font-weight: 600; white-space: nowrap; }}
  .nw {{ white-space: nowrap; }}
  .tag-up {{ display: inline-block; color: var(--up); background: var(--up-bg); border: 1px solid var(--up-bd); padding: 2px 7px; border-radius: 5px; font-size: 11.5px; font-weight: 700; }}
  .tag-dn {{ display: inline-block; color: var(--down); background: var(--down-bg); border: 1px solid var(--down-bd); padding: 2px 7px; border-radius: 5px; font-size: 11.5px; font-weight: 700; }}
  .tag-neu {{ display: inline-block; color: var(--warn); background: var(--warn-bg); border: 1px solid var(--warn-bd); padding: 2px 7px; border-radius: 5px; font-size: 11.5px; font-weight: 600; }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  ::-webkit-scrollbar {{ width: 7px; height: 7px; }}
  ::-webkit-scrollbar-track {{ background: var(--bg); }}
  ::-webkit-scrollbar-thumb {{ background: var(--border-strong); border-radius: 999px; }}
  ::-webkit-scrollbar-thumb:hover {{ background: var(--text-3); }}
  body {{
    font-family: 'Pretendard Variable', 'Pretendard', 'Inter', -apple-system, BlinkMacSystemFont, 'Malgun Gothic', sans-serif;
    background: var(--bg);
    color: var(--text);
    margin: 0;
    line-height: 1.6;
    font-size: 14.5px;
    letter-spacing: -0.012em;
    font-variant-numeric: tabular-nums;
    -webkit-font-smoothing: antialiased;
  }}
  button, a, summary, input, select {{ transition: background 0.16s ease, border-color 0.16s ease, color 0.16s ease, box-shadow 0.16s ease; }}
  button:focus-visible, a:focus-visible, input:focus-visible, select:focus-visible {{
    outline: none;
    box-shadow: 0 0 0 2px rgba(99, 101, 255, 0.35);
  }}
  @media (prefers-reduced-motion: reduce) {{
    * {{ animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; scroll-behavior: auto !important; }}
  }}
  /* SaveTicker Fixed 56px Topbar */
  .topbar {{
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 0 20px;
    height: var(--topbar-h);
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 14px;
    position: sticky;
    top: 0;
    z-index: 40;
  }}
  .brand {{ font-size: 15px; font-weight: 800; color: var(--text); letter-spacing: -0.03em; display: flex; align-items: center; gap: 8px; flex-shrink: 0; }}
  .save-logo {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: var(--text);
    color: var(--surface);
    font-weight: 900;
    font-size: 13px;
    letter-spacing: 0.02em;
    padding: 4px 9px;
    border-radius: 6px;
    transform: skewX(-8deg);
  }}
  .brand span {{ color: var(--text-3); font-weight: 500; font-size: 11.5px; }}
  .ver-tag {{
    background: var(--surface-2);
    color: var(--text-2);
    border: 1px solid var(--border);
    padding: 2px 7px;
    border-radius: 999px;
    font-size: 10.5px;
    font-weight: 600;
    font-family: 'JetBrains Mono', monospace;
  }}
  .top-search {{
    flex: 1;
    max-width: 440px;
    position: relative;
    display: flex;
    align-items: center;
  }}
  .top-search input {{
    width: 100%;
    height: 36px;
    padding: 0 14px 0 36px;
    border-radius: 999px;
    border: 1px solid var(--border-strong);
    background: var(--surface-2);
    color: var(--text);
    font-size: 13px;
  }}
  .top-search input:focus {{ background: var(--surface); border-color: var(--primary); }}
  .top-search svg {{ position: absolute; left: 12px; color: var(--text-3); pointer-events: none; }}
  .nav-pills {{ display: flex; gap: 6px; align-items: center; flex-shrink: 0; }}
  .nav-pill {{
    color: var(--text-2);
    text-decoration: none;
    font-size: 12.5px;
    font-weight: 600;
    padding: 6px 11px;
    border-radius: 8px;
    background: var(--surface);
    border: 1px solid var(--border-strong);
    cursor: pointer;
    white-space: nowrap;
  }}
  .nav-pill:hover {{ background: var(--surface-hover); color: var(--text); }}
  .btn-primary-save {{
    background: var(--primary);
    color: #ffffff !important;
    border: none;
    padding: 7px 14px;
    border-radius: 8px;
    font-size: 12.5px;
    font-weight: 700;
    cursor: pointer;
    white-space: nowrap;
  }}
  .btn-primary-save:hover {{ background: var(--primary-hover); }}
  /* SaveTicker Fixed 68px Left Icon Rail (Desktop) */
  .left-rail {{
    position: fixed;
    top: var(--topbar-h);
    left: 0;
    bottom: 0;
    width: var(--rail-w);
    background: var(--surface);
    border-right: 1px solid var(--border);
    z-index: 35;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: space-between;
    padding: 12px 6px 14px 6px;
  }}
  .rail-group {{ display: flex; flex-direction: column; gap: 6px; width: 100%; align-items: center; }}
  .rail-btn {{
    width: 54px;
    padding: 8px 4px;
    border-radius: 10px;
    border: none;
    background: transparent;
    color: var(--text-2);
    cursor: pointer;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    font-size: 10.5px;
    font-weight: 600;
  }}
  .rail-btn:hover {{ background: var(--surface-hover); color: var(--text); }}
  .rail-btn.tab-active {{ background: var(--primary-bg); color: var(--primary); font-weight: 700; }}
  .rail-btn svg {{ width: 19px; height: 19px; }}
  .sec-num {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 24px;
    height: 22px;
    padding: 0 6px;
    border-radius: 5px;
    background: var(--primary-bg);
    color: var(--primary);
    font-family: 'JetBrains Mono', monospace;
    font-size: 11px;
    font-weight: 700;
    margin-right: 8px;
    vertical-align: 1px;
  }}
  .kpi-num {{
    font-family: 'JetBrains Mono', 'Pretendard Variable', monospace;
    font-size: 25px;
    font-weight: 700;
    letter-spacing: -0.03em;
    line-height: 1.15;
  }}
  .tab-panel {{ display: none; }}
  .tab-panel.active {{ display: block; }}
  .modal-backdrop {{
    display: none;
    position: fixed;
    inset: 0;
    z-index: 80;
    background: rgba(15, 23, 42, 0.55);
    backdrop-filter: blur(5px);
    align-items: center;
    justify-content: center;
    padding: 20px;
  }}
  .modal-backdrop.open {{ display: flex; }}
  .modal-card {{
    background: var(--surface);
    border: 1px solid var(--border-strong);
    border-radius: 16px;
    padding: 22px 24px;
    max-width: 920px;
    width: 100%;
    max-height: 85vh;
    overflow-y: auto;
    box-shadow: 0 16px 48px rgba(15, 23, 42, 0.18);
  }}
  .pf-stock-chip {{
    display: inline-flex;
    align-items: center;
    gap: 3px;
    padding: 1px 7px;
    border-radius: 6px;
    border: 1px solid var(--border-strong);
    background: var(--surface-2);
    color: var(--text);
    font-family: inherit;
    font-weight: 700;
    font-size: 12.6px;
    line-height: 1.45;
    cursor: pointer;
    vertical-align: baseline;
  }}
  .pf-stock-chip:hover {{
    border-color: var(--primary);
    color: var(--primary);
    background: var(--primary-bg);
  }}
  #rrModal .modal-card {{ max-width: 660px; padding: 16px 18px; }}
  .rr-chart-wrap {{
    position: relative;
    width: 100%;
    height: 295px;
    border-radius: 9px;
    overflow: hidden;
    border: 1px solid var(--border-strong);
    background: var(--chart-bg);
    margin: 10px 0;
  }}
  .rr-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-bottom: 10px; }}
  .theme-grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 12px; }}
  @media (max-width: 960px) {{ .theme-grid {{ grid-template-columns: 1fr; }} }}
  .theme-card {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px 15px;
    transition: border-color 0.16s ease;
  }}
  .theme-card:hover {{ border-color: var(--primary); }}
  .flow-bar-row {{
    display: grid;
    grid-template-columns: 44px 1fr 78px;
    align-items: center;
    gap: 8px;
    font-size: 11.8px;
    margin-bottom: 5px;
  }}
  .flow-bar-track {{
    height: 7px;
    border-radius: 999px;
    background: var(--border);
    overflow: hidden;
  }}
  .flow-bar-fill {{ height: 100%; border-radius: 999px; }}
  .theme-chip {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    padding: 4px 9px;
    border-radius: 7px;
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    font-family: inherit;
    font-size: 11.8px;
    font-weight: 600;
    cursor: pointer;
  }}
  .theme-chip:hover {{
    border-color: var(--primary);
    color: var(--primary);
    background: var(--primary-bg);
  }}
  .rr-stat {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 10px;
    font-size: 12px;
  }}
  .dock-item.tab-active {{ color: var(--primary); background: var(--primary-bg); font-weight: 700; }}
  .tape {{
    margin-left: var(--rail-w);
    background: var(--surface);
    border-bottom: 1px solid var(--border);
    padding: 8px 0;
    font-size: 12.2px;
    color: var(--text-2);
    overflow-x: auto;
    overflow-y: hidden;
    white-space: nowrap;
    cursor: grab;
    user-select: none;
    -webkit-user-select: none;
    -webkit-overflow-scrolling: touch;
    scrollbar-width: none;
    -ms-overflow-style: none;
    -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 3%, #000 97%, transparent 100%);
    mask-image: linear-gradient(90deg, transparent 0%, #000 3%, #000 97%, transparent 100%);
  }}
  .tape::-webkit-scrollbar {{ display: none; }}
  .tape.dragging {{ cursor: grabbing; }}
  .tape-track {{
    display: inline-flex;
    align-items: center;
    gap: 24px;
    padding: 0 24px;
    width: max-content;
  }}
  .tape-item {{ display: inline-flex; align-items: center; gap: 5px; }}
  .tape-item::after {{ content: "·"; color: var(--text-3); margin-left: 12px; opacity: 0.45; }}
  .tape b {{ color: var(--text); font-weight: 600; }}
  .wrap {{ max-width: 1120px; margin: 22px auto 72px auto; padding: 0 28px 0 calc(var(--rail-w) + 28px); }}
  body.tab-part3 .wrap {{ max-width: 1520px; padding: 0 18px 0 calc(var(--rail-w) + 18px); }}
  .part-hdr {{
    display: flex;
    align-items: baseline;
    gap: 10px;
    margin: 28px 0 12px 0;
    scroll-margin-top: 76px;
  }}
  .part-badge {{
    font-size: 11.5px;
    font-weight: 700;
    color: var(--primary);
    white-space: nowrap;
  }}
  .part-title {{ font-size: 15.5px; font-weight: 700; color: var(--text); letter-spacing: -0.02em; white-space: nowrap; }}
  .part-line {{ flex: 1; height: 1px; background: var(--border); }}
  .btn {{
    background: var(--primary);
    color: #ffffff;
    text-decoration: none;
    border: none;
    padding: 7px 14px;
    border-radius: 8px;
    font-weight: 600;
    cursor: pointer;
    font-size: 13px;
  }}
  .btn:hover {{ background: var(--primary-hover); }}
  .btn.dark {{
    background: var(--surface);
    color: var(--text);
    border: 1px solid var(--border-strong);
  }}
  .btn.dark:hover {{ background: var(--surface-hover); }}
  .btn.dark.active {{
    background: var(--text);
    border-color: var(--text);
    color: var(--surface);
  }}
  .health {{ padding: 10px 15px; border-radius: 10px; font-size: 12.8px; margin-bottom: 14px; border: 1px solid var(--border); background: var(--surface); color: var(--text-2); box-shadow: var(--shadow-card); }}
  .health.ok {{ border-color: var(--up-bd); color: var(--up); }}
  .health.warn {{ border-color: var(--warn-bd); color: var(--warn); }}
  .card {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 22px 24px;
    margin-bottom: 16px;
    box-shadow: var(--shadow-card);
  }}
  .card-hdr {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; margin-bottom: 6px; }}
  .card h2 {{ margin: 0; font-size: 16.5px; font-weight: 700; color: var(--text); letter-spacing: -0.02em; }}
  .help-toggle {{ margin: 8px 0 14px 0; }}
  .help-toggle summary {{
    list-style: none;
    display: inline-flex;
    align-items: center;
    gap: 5px;
    cursor: pointer;
    font-size: 12px;
    font-weight: 500;
    color: var(--text-2);
    background: var(--surface-2);
    border: 1px solid var(--border);
    padding: 4px 10px;
    border-radius: 6px;
    user-select: none;
  }}
  .help-toggle summary::-webkit-details-marker {{ display: none; }}
  .help-toggle summary:hover {{ color: var(--text); border-color: var(--border-strong); }}
  .help-toggle .explain {{ margin: 10px 0 0 0; }}
  .mini-help {{ margin-top: 8px; }}
  .mini-help summary {{
    list-style: none;
    display: inline-block;
    cursor: pointer;
    font-size: 11.5px;
    font-weight: 500;
    color: var(--text-2);
    background: var(--surface-2);
    border: 1px solid var(--border);
    padding: 3px 9px;
    border-radius: 6px;
    user-select: none;
  }}
  .mini-help summary:hover {{ color: var(--text); border-color: var(--border-strong); }}
  .mini-help summary::-webkit-details-marker {{ display: none; }}
  .mini-help-body {{
    margin-top: 8px;
    padding: 10px 12px;
    border-radius: 8px;
    background: var(--surface-2);
    border: 1px solid var(--border);
    font-size: 12.5px;
    color: var(--text-2);
    line-height: 1.55;
  }}
  .explain {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    padding: 11px 14px;
    border-radius: 8px;
    font-size: 13px;
    color: var(--text-2);
    margin: 10px 0 14px 0;
    line-height: 1.6;
  }}
  .explain b {{ color: var(--text); }}
  .mobile-dock {{ display: none; }}
  .swipe-hint {{ display: none; font-size: 12px; color: var(--text-3); text-align: right; margin-bottom: 6px; }}
  .grid2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 16px; }}
  .grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }}
  .subcard {{
    background: var(--surface-2);
    border: 1px solid var(--border);
    border-radius: 11px;
    padding: 15px 16px;
  }}
  .clickable {{ cursor: pointer; }}
  .clickable:hover {{ border-color: var(--primary); background: var(--surface-hover); }}
  .badge-sm {{ display: inline-block; color: #fff; padding: 3px 9px; border-radius: 6px; font-size: 11.5px; font-weight: 600; margin-bottom: 8px; }}
  .kv {{ font-size: 13.5px; margin-bottom: 3px; color: var(--text); }}
  .muted {{ color: var(--text-2); font-size: 12.5px; }}
  .pill {{
    display: inline-block;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 12px;
    background: var(--surface-2);
    border: 1px solid var(--border);
    color: var(--text-2);
  }}
  .pill b {{ color: var(--text); }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th, td {{ padding: 12px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  th {{ color: var(--text-3); font-weight: 600; font-size: 11.8px; letter-spacing: 0.02em; }}
  tr.w-row:hover {{ background: var(--surface-hover); }}
  .calc-grid {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }}
  .calc-grid label {{ display: block; font-size: 12.2px; color: var(--text-2); margin-bottom: 6px; font-weight: 500; }}
  .calc-grid input, .calc-grid select {{
    width: 100%;
    padding: 9px 12px;
    border-radius: 9px;
    border: 1px solid var(--border-strong);
    background: var(--surface);
    color: var(--text);
    font-size: 14px;
  }}
  .wrow {{ display: grid; grid-template-columns: 160px 1fr 48px; align-items: center; gap: 10px; margin-bottom: 8px; font-size: 13px; }}
  .wtrack {{ background: var(--border); height: 7px; border-radius: 999px; overflow: hidden; }}
  .wfill {{ background: var(--primary); height: 100%; border-radius: 999px; }}
  .wpct {{ text-align: right; font-weight: 600; }}
  .pgrid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 10px; }}
  .src-tag {{ margin-top: 10px; padding-top: 8px; border-top: 1px solid var(--border); font-size: 11px; color: var(--text-3); line-height: 1.45; }}
  .src-tag.warn {{ color: var(--down); }}
  .sec-src {{ font-size: 11.5px; color: var(--text-3); margin-top: 14px; padding-top: 10px; border-top: 1px solid var(--border); }}
  .tbl-wrap {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
  .tbl-wrap table {{ min-width: 520px; }}
  .chart-shell {{ border-radius: 10px; overflow: hidden; background: var(--chart-bg); border: 1px solid var(--border-strong); }}
  .tv-workspace {{ padding: 14px 16px; }}
  .tv-workspace .card-hdr {{ margin-bottom: 8px; }}
  .tv-workspace.tv-fullscreen {{
    position: fixed !important;
    inset: 0 !important;
    z-index: 95 !important;
    margin: 0 !important;
    border-radius: 0 !important;
    max-width: none !important;
    padding: 8px 10px !important;
    background: var(--bg) !important;
    overflow-y: auto !important;
    display: flex;
    flex-direction: column;
  }}
  .tv-workspace.tv-fullscreen .chart-shell {{ flex: 1; display: flex; flex-direction: column; min-height: 0; }}
  .tv-workspace.tv-fullscreen .tv-body {{ flex: 1; min-height: 0; }}
  .tv-workspace.tv-fullscreen #chartContainer {{ height: calc(100vh - 320px) !important; min-height: 360px; }}
  .tv-workspace.tv-fullscreen .tv-sidebar {{ max-height: calc(100vh - 110px); }}
  .tv-topbar {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 8px;
    padding: 6px 10px;
    min-height: 42px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
    flex-wrap: wrap;
  }}
  .tv-tb-group {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
  .tv-sym-inp {{
    width: 118px;
    height: 30px;
    padding: 0 9px;
    border-radius: 6px;
    border: 1px solid var(--border-strong);
    background: var(--surface-2);
    color: var(--text);
    font-size: 12.5px;
    font-weight: 700;
  }}
  .tv-cmp-sel {{
    height: 30px;
    padding: 0 8px;
    border-radius: 6px;
    border: 1px solid var(--border-strong);
    background: var(--surface-2);
    color: var(--text);
    font-size: 12px;
  }}
  .tv-icon-btn {{
    height: 29px;
    min-width: 29px;
    padding: 0 7px;
    border-radius: 6px;
    border: 1px solid var(--border);
    background: var(--surface-2);
    color: var(--text-2);
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 4px;
  }}
  .tv-icon-btn:hover {{ background: var(--surface-hover); color: var(--text); border-color: var(--border-strong); }}
  .tv-icon-btn.active {{ color: var(--primary); border-color: var(--primary); background: var(--primary-bg); }}
  .tv-body {{
    display: grid;
    grid-template-columns: 44px minmax(0, 1fr) 244px;
    background: var(--chart-bg);
  }}
  .tv-body.hide-sidebar {{ grid-template-columns: 44px minmax(0, 1fr); }}
  .tv-body.hide-sidebar .tv-sidebar {{ display: none; }}
  .tv-draw-rail {{
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 4px;
    padding: 8px 4px;
    border-right: 1px solid var(--border);
    background: var(--surface);
    user-select: none;
  }}
  .draw-tool-btn {{
    width: 34px;
    height: 34px;
    border-radius: 7px;
    border: 1px solid transparent;
    background: transparent;
    color: var(--text-2);
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    padding: 0;
  }}
  .draw-tool-btn:hover {{ background: var(--surface-hover); color: var(--text); }}
  .draw-tool-btn.active {{ background: var(--primary-bg); color: var(--primary); border-color: var(--primary); }}
  .draw-tool-btn.magnet-on {{ background: #f5f7fa; color: #09090a; border-color: #f5f7fa; }}
  body:not(.dark-theme) .draw-tool-btn.magnet-on {{ background: #1f2428; color: #ffffff; border-color: #1f2428; }}
  .draw-tool-btn svg {{ width: 17px; height: 17px; }}
  .draw-sep {{ width: 22px; height: 1px; background: var(--border-strong); margin: 3px 0; }}
  .draw-color-dot {{ width: 16px; height: 16px; border-radius: 50%; border: 2px solid rgba(255,255,255,0.75); display: block; }}
  .tv-center {{ min-width: 0; display: flex; flex-direction: column; }}
  .chart-main-wrap {{ position: relative; min-width: 0; }}
  #drawCanvas {{
    position: absolute;
    inset: 0;
    z-index: 4;
    pointer-events: none;
    touch-action: none;
  }}
  #drawCanvas.drawing-active {{ pointer-events: auto; cursor: crosshair; }}
  #drawCanvas.hover-handle {{ pointer-events: auto; cursor: grab; }}
  .tv-legend-stack {{
    position: absolute;
    top: 8px;
    left: 10px;
    z-index: 6;
    display: flex;
    flex-direction: column;
    gap: 3px;
    pointer-events: none;
    max-width: calc(100% - 140px);
  }}
  .tv-leg-row {{
    pointer-events: auto;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 11.2px;
    color: var(--text-2);
    background: rgba(15, 19, 27, 0.72);
    backdrop-filter: blur(4px);
    padding: 2px 8px;
    border-radius: 5px;
    border: 1px solid rgba(148, 163, 184, 0.14);
    width: fit-content;
    max-width: 100%;
    flex-wrap: wrap;
    line-height: 1.4;
  }}
  body:not(.dark-theme) .tv-leg-row {{ background: rgba(237, 240, 245, 0.88); border-color: rgba(15, 23, 42, 0.10); }}
  .tv-eye-btn {{
    border: none;
    background: transparent;
    color: var(--text-2);
    cursor: pointer;
    padding: 0 3px;
    font-size: 12px;
    line-height: 1;
  }}
  .tv-eye-btn:hover {{ color: var(--text); }}
  .tv-eye-btn.off {{ opacity: 0.35; text-decoration: line-through; }}
  .tv-leg-off {{ opacity: 0.45; }}
  .t3-float-box {{
    position: absolute;
    right: 80px;
    bottom: 34px;
    top: auto;
    transform: none;
    z-index: 5;
    pointer-events: none;
    text-align: right;
    font-size: 10.5px;
    line-height: 1.4;
    font-family: 'JetBrains Mono', monospace;
    background: rgba(9, 9, 10, 0.72);
    padding: 4px 8px;
    border-radius: 6px;
    border: 1px solid rgba(255, 255, 255, 0.10);
    color: var(--text-2);
  }}
  body:not(.dark-theme) .t3-float-box {{ background: rgba(244, 246, 250, 0.88); border-color: rgba(15, 23, 42, 0.10); }}
  .draw-sel-bar {{
    position: absolute;
    top: 8px;
    right: 82px;
    z-index: 8;
    display: none;
    align-items: center;
    gap: 5px;
    background: var(--surface);
    border: 1px solid var(--border-strong);
    border-radius: 8px;
    padding: 4px 8px;
    box-shadow: 0 6px 20px rgba(0, 0, 0, 0.35);
    font-size: 11.5px;
  }}
  .draw-sel-bar.open {{ display: inline-flex; }}
  .sel-swatch {{ width: 15px; height: 15px; border-radius: 50%; border: 1.5px solid rgba(255,255,255,0.65); cursor: pointer; padding: 0; }}
  .tv-sidebar {{
    border-left: 1px solid var(--border);
    background: var(--surface);
    display: flex;
    flex-direction: column;
    min-height: 0;
    max-height: 820px;
  }}
  .tv-wl-hdr {{
    padding: 9px 10px 7px 10px;
    border-bottom: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    gap: 6px;
  }}
  .tv-wl-add {{ display: flex; gap: 5px; }}
  .tv-wl-add input {{
    flex: 1;
    min-width: 0;
    height: 28px;
    padding: 0 8px;
    border-radius: 6px;
    border: 1px solid var(--border-strong);
    background: var(--surface-2);
    color: var(--text);
    font-size: 12px;
  }}
  .tv-wl-list {{ flex: 1; overflow-y: auto; padding: 4px 0; }}
  .tv-wl-grp {{
    font-size: 10.5px;
    font-weight: 700;
    color: var(--text-3);
    padding: 7px 10px 3px 10px;
    letter-spacing: 0.03em;
  }}
  .tv-wl-item {{
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto auto;
    align-items: center;
    gap: 8px;
    padding: 5px 10px;
    cursor: pointer;
    font-size: 11.8px;
    border-left: 2px solid transparent;
    border-bottom: 1px solid rgba(255, 255, 255, 0.035);
  }}
  body:not(.dark-theme) .tv-wl-item {{ border-bottom-color: rgba(15, 23, 42, 0.045); }}
  .tv-wl-item:hover {{ background: var(--surface-hover); }}
  .tv-wl-item.active {{ background: var(--primary-bg); border-left-color: var(--primary); }}
  .tv-wl-sym {{ font-weight: 700; color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .tv-wl-sub {{ font-size: 10px; color: var(--text-3); margin-left: 4px; font-weight: 500; }}
  .tv-wl-px {{ text-align: right; font-family: 'JetBrains Mono', monospace; font-size: 11.3px; white-space: nowrap; }}
  .tv-sel-card {{
    border-top: 1px solid var(--border);
    padding: 11px 12px;
    background: var(--surface-2);
    font-size: 12px;
  }}
  .chart-hud {{
    font-size: 11.2px;
    color: var(--text-2);
    line-height: 1.4;
  }}
  #chartContainer {{ width: 100%; height: 530px; background: var(--chart-bg); }}
  @media (max-width: 1080px) {{
    .tv-body {{ grid-template-columns: 44px minmax(0, 1fr); }}
    .tv-sidebar {{ grid-column: 1 / -1; border-left: none; border-top: 1px solid var(--border); max-height: 290px; }}
    .tv-body.hide-sidebar {{ grid-template-columns: 44px minmax(0, 1fr); }}
  }}
  @media (max-width: 768px) {{
    .tv-body, .tv-body.hide-sidebar {{ grid-template-columns: 1fr; }}
    .tv-draw-rail {{
      flex-direction: row;
      overflow-x: auto;
      border-right: none;
      border-bottom: 1px solid var(--border);
      padding: 5px 8px;
      justify-content: flex-start;
    }}
    .draw-sep {{ width: 1px; height: 22px; margin: 0 3px; flex-shrink: 0; }}
    .draw-tool-btn {{ flex-shrink: 0; width: 32px; height: 32px; }}
    .tv-legend-stack {{ max-width: calc(100% - 82px); }}
    .t3-float-box {{ display: none; }}
    .draw-sel-bar {{ right: 8px; top: auto; bottom: 32px; }}
  }}
  .subchart-wrap {{ border-top: 1px solid var(--border); background: var(--chart-bg); position: relative; }}
  .subchart-lbl {{ position: absolute; top: 5px; left: 10px; z-index: 5; font-size: 11px; color: var(--text-2); pointer-events: none; background: var(--surface); opacity: 0.9; padding: 2px 7px; border-radius: 5px; border: 1px solid var(--border); }}
  #rsiContainer {{ width: 100%; height: 115px; }}
  #macdContainer {{ width: 100%; height: 142px; }}
  .chart-ai-bar {{
    border-top: 1px solid var(--border);
    background: var(--surface-2);
    padding: 10px 14px;
    font-size: 13px;
    color: var(--text-2);
    line-height: 1.55;
  }}
  .chart-ai-bar summary {{
    list-style: none;
    cursor: pointer;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .chart-ai-bar summary::-webkit-details-marker {{ display: none; }}
  .chart-ai-detail {{
    margin-top: 10px;
    padding-top: 9px;
    border-top: 1px dashed var(--border-strong);
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    font-size: 12.2px;
  }}
  .chart-ai-item {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 10px;
  }}
  @media (max-width: 960px) {{ .chart-ai-detail {{ grid-template-columns: 1fr; }} }}
  .chart-toolbar {{ display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }}
  .tf-group {{ display: inline-flex; gap: 4px; background: var(--surface-2); padding: 3px; border-radius: 8px; border: 1px solid var(--border); }}
  .tf-btn {{ background: transparent; color: var(--text-2); border: none; padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; }}
  .tf-btn.active {{ background: var(--text); color: var(--surface); }}
  .ind-btn {{ background: var(--surface-2); color: var(--text-2); border: 1px solid var(--border); padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer; }}
  .ind-btn.active {{ color: var(--primary); border-color: var(--primary); background: var(--primary-bg); }}
  @media (max-width: 960px) {{ .grid2, .grid3, .calc-grid {{ grid-template-columns: 1fr; }} .top-search {{ display: none; }} }}
  @media (max-width: 768px) {{
    body {{ font-size: 15px; line-height: 1.6; }}
    .left-rail {{ display: none; }}
    .topbar {{ padding: 8px 10px; height: 52px; gap: 6px; flex-wrap: nowrap; overflow: hidden; }}
    .brand {{ font-size: 13.5px; flex: 0 1 auto; gap: 5px; min-width: 0; white-space: nowrap; }}
    .modal-backdrop {{ align-items: flex-end; padding: 0; }}
    .modal-card {{ border-radius: 18px 18px 0 0; max-height: 86vh; padding: 18px 16px 26px 16px; }}
    .brand #visitBadge, .brand #liveSyncMeta {{ display: none !important; }}
    .nav-pills {{ gap: 4px; flex-shrink: 0; }}
    .nav-pills .nav-pill {{ display: none; }}
    .nav-pills #themeToggleMobile, .nav-pills #colorModeBtn, .nav-pills #liveRefreshBtn {{ display: inline-flex; font-size: 11px; padding: 5px 7px; white-space: nowrap; }}
    .nav-pills #authBtn {{ display: inline-flex; font-size: 11px; padding: 5px 9px; max-width: 112px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
    .topbar .btn {{ white-space: nowrap; font-size: 11.5px; padding: 5px 9px; min-height: 30px; }}
    .tape {{ margin-left: 0; padding: 8px 0; font-size: 13px; }}
    .tape-track {{ gap: 20px; padding: 0 16px; }}
    body.tab-part3 .wrap, .wrap {{ margin: 14px auto 0 auto; padding: 0 12px 96px 12px; }}
    .part-hdr {{ margin: 22px 0 10px 0; scroll-margin-top: 76px; }}
    .part-title {{ font-size: 14.5px; }}
    .card {{ padding: 18px 16px; border-radius: 14px; margin-bottom: 14px; }}
    .card h2 {{ font-size: 16.5px; line-height: 1.35; }}
    .help-toggle summary {{ font-size: 12.5px; padding: 5px 11px; }}
    .explain {{ font-size: 13.8px; padding: 11px 13px; }}
    .subcard {{ padding: 14px 14px; }}
    .kv {{ font-size: 14px; }}
    .muted {{ font-size: 13px; }}
    .pill {{ font-size: 12.5px; padding: 5px 10px; }}
    .badge-sm {{ font-size: 12px; padding: 4px 9px; }}
    .pgrid {{ grid-template-columns: 1fr 1fr; gap: 10px; }}
    .src-tag {{ font-size: 11px; }}
    .sec-src {{ font-size: 11.8px; }}
    .swipe-hint {{ display: block; }}
    .tbl-wrap th:first-child, .tbl-wrap td:first-child {{
      position: sticky;
      left: 0;
      background: var(--surface);
      z-index: 2;
      box-shadow: 4px 0 12px rgba(15, 23, 42, 0.08);
    }}
    table {{ font-size: 13.5px; }}
    th {{ font-size: 12px; white-space: nowrap; }}
    td {{ padding: 11px 8px; }}
    .btn, .btn.dark {{ min-height: 38px; font-size: 13.5px; padding: 7px 13px; }}
    input, select {{ font-size: 16px !important; min-height: 44px; }}
    #chartContainer {{ height: 340px; }}
    #rsiContainer {{ height: 100px; }}
    #macdContainer {{ height: 108px; }}
    .mobile-dock {{
      display: grid;
      grid-template-columns: repeat(6, 1fr);
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      z-index: 50;
      background: var(--surface);
      border-top: 1px solid var(--border);
      padding: 7px 4px calc(7px + env(safe-area-inset-bottom, 0px)) 4px;
    }}
    .dock-item {{
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 2px;
      text-decoration: none;
      color: var(--text-2);
      font-size: 11px;
      font-weight: 500;
      padding: 4px 2px;
      border-radius: 8px;
    }}
    .dock-item span.ico {{ font-size: 17px; line-height: 1.15; }}
    .dock-item:active {{ background: var(--surface-hover); color: var(--text); }}
  }}
</style>
</head>
<body class="dark-theme">
  <div class="topbar">
    <div class="brand">
      <span class="save-logo">QUANT</span>
      <span class="ver-tag">v3.5.1</span>
      <span id="visitBadge" class="ver-tag">방문 확인 중</span>
      <span id="liveSyncMeta">미국 마감: {brief['us_market_close_date']}</span>
    </div>
    <div class="top-search">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input id="globalSearchInp" type="text" placeholder="종목 검색 (예: NVDA, QQQ, 삼성전자 → 엔터로 차트)" onkeydown="if(event.key==='Enter') runGlobalTickerSearch()" />
    </div>
    <div class="nav-pills">
      <button class="nav-pill" id="themeToggleMobile" style="display:none;" onclick="toggleThemeMode()" title="라이트/다크 전환">☀️</button>
      <button class="nav-pill" id="colorModeBtn" onclick="toggleColorScheme()" title="상승·하락 색상 스타일 전환"><span class="up">▲</span><span class="dn">▼</span></button>
      <button class="nav-pill" id="liveRefreshBtn" onclick="refreshLiveMacroAndPoly(true)">새로고침</button>
      <button class="nav-pill" onclick="toggleLinksModal(true)">링크</button>
      <a class="nav-pill" href="40yr_strategy_battle.html" target="_blank">40년 배틀</a>
      <button class="btn-primary-save" id="authBtn" onclick="handleAuthClick()">구글 로그인</button>
    </div>
  </div>

  <aside class="left-rail" aria-label="메인 메뉴">
    <div class="rail-group">
      <button class="rail-btn tab-btn" data-tab="part1" onclick="switchTab('part1')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M18 14h-8"/><path d="M15 18h-5"/><path d="M10 6h8v4h-8V6Z"/></svg>
        <span>브리핑</span>
      </button>
      <button class="rail-btn tab-btn" data-tab="part6" onclick="switchTab('part6')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>
        <span>테마수급</span>
      </button>
      <button class="rail-btn tab-btn" data-tab="part3" onclick="switchTab('part3')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg>
        <span>차트</span>
      </button>
      <button class="rail-btn tab-btn" data-tab="part5" onclick="switchTab('part5')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/></svg>
        <span>내계좌</span>
      </button>
      <button class="rail-btn tab-btn" data-tab="part2" onclick="switchTab('part2')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>
        <span>거시·툴</span>
      </button>
      <button class="rail-btn tab-btn" data-tab="part4" onclick="switchTab('part4')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a4 4 0 0 1 4 4v2h2a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2V6a4 4 0 0 1 4-4z"/><circle cx="9" cy="13" r="1"/><circle cx="15" cy="13" r="1"/></svg>
        <span>AI리그</span>
      </button>
      <button class="rail-btn tab-btn" data-tab="all" onclick="switchTab('all')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7"/><rect x="14" y="3" width="7" height="7"/><rect x="14" y="14" width="7" height="7"/><rect x="3" y="14" width="7" height="7"/></svg>
        <span>전체</span>
      </button>
    </div>
    <button class="rail-btn" id="themeToggleBtn" onclick="toggleThemeMode()" title="라이트 / 다크 모드 전환">
      <svg id="themeIco" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/></svg>
      <span id="themeLbl">라이트</span>
    </button>
  </aside>
  <div class="tape" id="macroTape" title="마우스로 좌우 드래그하거나 올려두면 멈춥니다"><div class="tape-track" id="macroTapeTrack">{tape_html}{tape_html}</div></div>

  <div class="wrap">
    {health_html}

    <!-- PART 1: EXECUTIVE VERDICT -->
    <section class="tab-panel active" data-tab="part1">
    <div class="part-hdr" id="part1" style="margin-top:4px;">
      <span class="part-badge">PART 1</span>
      <span class="part-title">오늘의 결론 — 3초 핵심 파악</span>
      <span class="part-line"></span>
    </div>
    {orchestrator_html}
    {one_line_html}
    <div class="grid2">
      <div class="card" style="margin-bottom:0; border-left: 4px solid {dual_color};">
        <h2><span class="sec-num">03</span>오늘의 핵심 신호등 (대기현금 투입 여부)</h2>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 나스닥 변동성이 <b>28% 이하</b>로 차분할 때만 대기현금을 레버리지(QLD/SOXL)에 넣고, 높을 땐 현금으로 지키는 폭락 방어 신호등입니다.</div>
        <div style="font-size:18.5px;font-weight:800;color:#fff;margin-bottom:8px;">{dual_title}</div>
        <div style="font-size:13.8px;color:#cbd5e1;margin-bottom:14px;">{dual_action}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;font-size:12.5px;">
          <span class="pill">나스닥 연변동성 <b>{vol20_pct}%</b> (기준 18%/28%)</span>
          <span class="pill">VIX 공포지수 <b>{vix_now}</b> (특급찬스 40+)</span>
          <span class="pill">고점 대비 {_fmt_signed(ndx_dd_pct, '%', 1)}</span>
        </div>
        <div class="sec-src">📡 출처: Yahoo Finance (^NDX · ^VIX) &nbsp;|&nbsp; 🕒 수집시각: {gen_ts} &nbsp;|&nbsp; 기준일: {brief['us_market_close_date']}</div>
      </div>

      <div class="card" style="margin-bottom:0;">
        <h2><span class="sec-num">04</span>AI 전문가 대표 판정 &amp; 방향성 확률</h2>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 최근 1년 매일 채점에서 <b>실력이 가장 좋았던 에이스 모델들을 필두</b>로 뽑은 방향성 확률과 66년 역사 확률을 함께 보여줍니다. <b>55% 이상이면 상승 우세</b>입니다.</div>
        {ace_box_html}
        <div class="grid2" style="margin-bottom:0; gap:10px;">
          <div class="subcard">
            <div class="muted">중단기 파동 (5일 ~ 20일 · QQQ)</div>
            <div style="font-size:16.5px;font-weight:bold;margin:4px 0;">상승 <span class="up">{qqq_20_up}%</span> vs 조정 <span class="dn">{round(100-qqq_20_up,1)}%</span></div>
            <div class="muted">5일 <span class="{_cls_prob(qqq_5_up)}">{qqq_5_up}%</span> · 반도체(SOXX) <span class="{_cls_prob(soxx_20_up)}">{soxx_20_up}%</span></div>
          </div>
          <div class="subcard">
            <div class="muted">중장기 (6개월 ~ 1년 · 66년 AI)</div>
            <div style="font-size:16.5px;font-weight:bold;margin:4px 0;">상승 <span class="{_cls_prob(ai_6m_up)}">{ai_6m_up}%</span> <span class="muted">(과거 유사장 {twins_1y_prob}%)</span></div>
            <div class="muted">QQQ 200일 <span class="{_cls_prob(qqq_200_up)}">{qqq_200_up}%</span> · 예상 {_fmt_signed(eng2['ai_expected_6m_ret_pct'], '%', 1, False)}</div>
          </div>
        </div>
        <div class="sec-src">📡 출처: {league_cnt}인 AI 전문가 리그 + 56개 선물 ML + 66년 거시 AI + Polymarket &nbsp;|&nbsp; 🕒 계산시각: {gen_ts}</div>
      </div>
    </div>

    </section>

    <!-- PART 6 (v3.4): KR & US THEME MONEY FLOW / SUPPLY-DEMAND BOARD -->
    <section class="tab-panel" data-tab="part6">
    <div class="part-hdr" id="part6" style="margin-top:4px;">
      <span class="part-badge">THEME FLOW</span>
      <span class="part-title">한·미 테마별 돈의 흐름 — 수급 쏠림 &amp; 관련주 보드</span>
      <span class="part-line"></span>
    </div>
    <div class="card" id="themeFlowCard">
      <div class="card-hdr">
        <h2><span class="sec-num">FL</span>한·미 테마별 수급 쏠림 &amp; 관련주</h2>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <div class="tf-group" id="themeMktToggle">
            <button class="tf-btn active" data-mkt="all" onclick="setThemeMarketFilter('all')">전체</button>
            <button class="tf-btn" data-mkt="kr" onclick="setThemeMarketFilter('kr')">🇰🇷 한국</button>
            <button class="tf-btn" data-mkt="us" onclick="setThemeMarketFilter('us')">🇺🇸 미국</button>
          </div>
          <div class="tf-group" id="themeKrPeriod">
            <button class="tf-btn active" data-p="5d" onclick="setThemeKrPeriod('5d')">5일 누적</button>
            <button class="tf-btn" data-p="1d" onclick="setThemeKrPeriod('1d')">당일 1일</button>
          </div>
          <button class="tv-icon-btn" onclick="loadThemeMoneyFlow(true)" title="실시간 수급 새로고침">↻ 새로고침</button>
        </div>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> <b>한국</b>은 네이버 금융 공개 수급을 바탕으로 <b>외국인·기관·개인 순매수(억 원)</b>를 테마별로 묶어 <b>"쌍끌이 매수 vs 개인만 쏠림"</b>을 한눈에 보여줍니다. <b>미국</b>은 핵심 테마 ETF의 <b>거래량 급증률 + S&amp;P500(SPY) 대비 상대강도</b>로 자금 유입 점수를 매깁니다. 관련주 칩을 누르면 바로 <b>트레이딩뷰 차트·작도</b>로 이동합니다!</div>

      <div id="krThemesSection">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px;">
          <b style="font-size:14px;color:var(--text);">🇰🇷 한국 증시 수급 (외국인 · 기관 · 개인)</b>
          <span class="muted" style="font-size:11.5px;">억 원 단위 · 스마트머니(외인+기관) 순 정렬</span>
        </div>
        <div class="grid2" id="krMarketFlowBox" style="gap:10px;margin-bottom:12px;">
          <div class="subcard muted" style="text-align:center;">코스피 수급 로딩 중...</div>
          <div class="subcard muted" style="text-align:center;">코스닥 수급 로딩 중...</div>
        </div>
        <div class="theme-grid" id="krThemesGrid" style="margin-bottom:14px;">
          <div class="subcard muted" style="grid-column:1/-1;text-align:center;">⏳ 한국 8대 핵심 테마 수급 불러오는 중...</div>
        </div>
        <div class="subcard" style="margin-bottom:16px;padding:12px 14px;">
          <div style="font-size:12.5px;font-weight:700;color:var(--text);margin-bottom:8px;">🔥 네이버 실시간 급등 테마 TOP 8</div>
          <div id="krHotStrip" style="display:flex;flex-wrap:wrap;gap:6px;">
            <span class="muted" style="font-size:12px;">로딩 중...</span>
          </div>
          <div id="krHotStocksDrawer" style="display:none;margin-top:10px;padding-top:10px;border-top:1px dashed var(--border);"></div>
        </div>
      </div>

      <div id="usThemesSection">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px;">
          <b style="font-size:14px;color:var(--text);">🇺🇸 미국 테마 ETF 자금 유입 &amp; 상대강도</b>
          <span id="usSpyRefTxt" class="muted" style="font-size:11.5px;">SPY 대비 상대강도(5일) + 거래량 급증률</span>
        </div>
        <div class="theme-grid" id="usThemesGrid">
          <div class="subcard muted" style="grid-column:1/-1;text-align:center;">⏳ 미국 8대 핵심 테마 자금 흐름 불러오는 중...</div>
        </div>
      </div>

      <div class="sec-src" id="themeSrcFooter">📡 출처: 네이버 금융 공개 수급 + Yahoo Finance 테마 ETF &nbsp;|&nbsp; 탭을 열면 최신 수급을 조회합니다.</div>
    </div>
    </section>

    <!-- PART 3: INTERACTIVE CHART & WATCHLIST -->
    <section class="tab-panel" data-tab="part3">
    <div class="part-hdr" id="part3" style="margin-top:4px;">
      <span class="part-badge">PART 3</span>
      <span class="part-title">차트 & 내 관심 종목 — 지금 들어갈 자리인가?</span>
      <span class="part-line"></span>
    </div>
    <div class="card tv-workspace" id="tvWorkspaceCard">
      <div class="card-hdr">
        <h2><span class="sec-num">07</span>트레이딩뷰 프로 차트 &amp; 자석 작도 워크스페이스</h2>
        <div style="display:flex;gap:5px;flex-wrap:wrap;" id="chartBtns">
          <button class="btn dark active" onclick="loadChart('QQQ', this)">QQQ</button>
          <button class="btn dark" onclick="loadChart('SPY', this)">SPY</button>
          <button class="btn dark" onclick="loadChart('SOXX', this)">SOXX</button>
          <button class="btn dark" onclick="loadChart('QLD', this)">QLD</button>
          <button class="btn dark" onclick="loadChart('SOXL', this)">SOXL</button>
          <button class="btn dark" onclick="loadChart('SCHD', this)">SCHD</button>
          <button class="btn dark" onclick="loadChart('005930.KS', this)">삼성전자</button>
          <button class="btn dark" onclick="loadChart('000660.KS', this)">SK하이닉스</button>
        </div>
      </div>
      <div class="explain">👉 <b>트레이딩뷰급 작도 &amp; 영구 저장:</b> 왼쪽 툴바로 <b>추세선 · 연장선 · 수평선 · 피보나치 · 박스 · 메모 · 측정자</b>를 직접 그어보세요! <b>🧲 자석 모드</b>를 켜두면 캔들의 고가·저가·종가에 착 달라붙습니다. 작도선은 <b>종목·봉별 자동 저장</b>되며, <b>구글 로그인 시 PC와 폰에 영구 동기화</b>됩니다. (단축키: <code>Ctrl+Z</code> 되돌리기 · <code>Delete</code> 삭제 · <code>Esc</code> 취소)</div>
      <div class="chart-shell">
        <div class="tv-topbar">
          <div class="tv-tb-group">
            <input id="tvSymInput" class="tv-sym-inp" type="text" value="QQQ" placeholder="티커/한글명" title="종목 입력 후 Enter" onkeydown="if(event.key==='Enter') jumpChartSymbol()" />
            <div class="tf-group" id="tfBtns">
              <button class="tf-btn active" data-tf="1d" onclick="setTimeframe('1d', this)">일봉</button>
              <button class="tf-btn" data-tf="1wk" onclick="setTimeframe('1wk', this)">주봉</button>
              <button class="tf-btn" data-tf="1mo" onclick="setTimeframe('1mo', this)">월봉</button>
            </div>
            <select id="cmpSelect" class="tv-cmp-sel" title="수익률(%) 비교 종목 겹쳐보기">
              <option value="">+ 비교 종목</option>
              <option value="QQQ">QQQ (나스닥)</option>
              <option value="SOXX">SOXX (반도체)</option>
              <option value="SPY">SPY (S&amp;P500)</option>
              <option value="QLD">QLD (2배)</option>
              <option value="SOXL">SOXL (3배)</option>
              <option value="TQQQ">TQQQ (3배)</option>
              <option value="NVDA">NVDA (엔비디아)</option>
              <option value="005930.KS">삼성전자</option>
              <option value="000660.KS">SK하이닉스</option>
            </select>
            <button class="tv-icon-btn" onclick="addCompareSymbol()" title="선택한 비교 종목 겹치기">+ 겹치기</button>
            <span id="chartTitle" style="font-size:12.5px;font-weight:700;color:var(--text-2);display:none;">QQQ 일봉</span>
          </div>
          <div class="tv-tb-group">
            <span id="chartStatus" class="muted" style="font-size:11.5px;">로딩 중...</span>
            <span id="drawSyncBadge" class="pill" style="font-size:11px;padding:2px 8px;">💾 로컬 저장</span>
            <button class="tv-icon-btn" onclick="switchTab('part5'); setTimeout(() => {{ const el = document.getElementById('rrReviewCard'); if (el) el.scrollIntoView({{ behavior: 'smooth', block: 'start' }}); }}, 80);" title="저장한 1:2 손익비 타점 자동 복기 보기" style="font-size:11px;padding:0 7px;">📋 1:2 복기</button>
            <button class="tv-icon-btn" onclick="undoDrawing()" title="되돌리기 (Ctrl+Z)">↶</button>
            <button class="tv-icon-btn" onclick="redoDrawing()" title="다시 실행 (Ctrl+Y)">↷</button>
            <button class="tv-icon-btn active" id="btnTvSidebar" onclick="toggleTvSidebar()" title="우측 와치리스트 열기/닫기">◨</button>
            <button class="tv-icon-btn" id="btnTvFull" onclick="toggleTvFullscreen()" title="전체화면 집중 모드">⛶</button>
          </div>
        </div>
        <div class="tv-body" id="tvBody">
          <div class="tv-draw-rail" id="drawRail" aria-label="작도 도구">
            <button class="draw-tool-btn active" data-tool="select" onclick="setDrawTool('select')" title="십자선 / 작도 선택·이동 (Esc)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><line x1="12" y1="3" x2="12" y2="21"/><line x1="3" y1="12" x2="21" y2="12"/><circle cx="12" cy="12" r="2.2" fill="currentColor"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="trend" onclick="setDrawTool('trend')" title="추세선 (두 점 클릭)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><line x1="5" y1="19" x2="19" y2="5"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="5" r="2"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="ray" onclick="setDrawTool('ray')" title="추세 연장선 (Ray)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><line x1="4" y1="20" x2="21" y2="3"/><circle cx="4" cy="20" r="2"/><circle cx="11" cy="13" r="2"/><polyline points="16 3 21 3 21 8"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="hline" onclick="setDrawTool('hline')" title="수평 지지·저항선">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><line x1="3" y1="12" x2="21" y2="12"/><circle cx="12" cy="12" r="2.2"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="fib" onclick="setDrawTool('fib')" title="피보나치 되돌림">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><line x1="3" y1="5" x2="21" y2="5"/><line x1="3" y1="10" x2="21" y2="10" stroke-dasharray="2 2"/><line x1="3" y1="14.5" x2="21" y2="14.5"/><line x1="3" y1="19" x2="21" y2="19"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="rect" onclick="setDrawTool('rect')" title="매물대 / 박스 구간">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="4" y="6" width="16" height="12" rx="1.5"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="text" onclick="setDrawTool('text')" title="텍스트 메모">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><polyline points="5 6 5 4 19 4 19 6"/><line x1="12" y1="4" x2="12" y2="20"/><line x1="9" y1="20" x2="15" y2="20"/></svg>
            </button>
            <button class="draw-tool-btn" data-tool="measure" onclick="setDrawTool('measure')" title="수익률 · 봉수 측정자">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="3" y="8" width="18" height="8" rx="1"/><line x1="7" y1="8" x2="7" y2="12"/><line x1="11" y1="8" x2="11" y2="11"/><line x1="15" y1="8" x2="15" y2="12"/><line x1="19" y1="8" x2="19" y2="11"/></svg>
            </button>
            <div class="draw-sep"></div>
            <button class="draw-tool-btn" id="btnDrawColor" onclick="cycleDrawColor()" title="선 색상 변경">
              <span class="draw-color-dot" id="drawColorDot" style="background:#21b8f3;"></span>
            </button>
            <button class="draw-tool-btn magnet-on" id="btnMagnet" onclick="toggleMagnetMode()" title="자석 모드 ON/OFF (캔들 고·저·종가 자동 스냅)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="m6 15-4-4 6.75-6.77a7.79 7.79 0 0 1 11 11L13 22l-4-4 6.39-6.36a2.14 2.14 0 0 0-3-3L6 15"/></svg>
            </button>
            <button class="draw-tool-btn" id="btnHideDraw" onclick="toggleDrawVisibility()" title="모든 작도 숨기기/보이기">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>
            </button>
            <button class="draw-tool-btn" onclick="clearCurrentDrawings()" title="현재 종목·봉 작도 전체 삭제">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M9 6V4h6v2"/></svg>
            </button>
          </div>
          <div class="tv-center">
            <div class="chart-main-wrap">
              <div class="tv-legend-stack">
                <div class="tv-leg-row">
                  <div class="chart-hud" id="chartHud">QQQ · 마우스를 올리면 시·고·저·종·T3가 실시간 표시됩니다</div>
                </div>
                <div class="tv-leg-row" id="maLegRow">
                  <span style="font-weight:700;">MA</span>
                  <span style="color:#e2b93b;">20</span>
                  <span style="color:#5b9bd5;">60</span>
                  <span style="color:#d96b83;">200</span>
                  <button class="tv-eye-btn" id="eyeMa" onclick="toggleIndicator('ma')" title="이평선 표시/숨기기">👁</button>
                </div>
                <div class="tv-leg-row" id="t3LegRow">
                  <span><b>RSI-Adaptive T3</b> <span class="muted" style="font-size:10.5px;">[ChartPrime] 14 5 50 0.7 100</span></span>
                  <span id="t3LegVal" style="color:#21b8f3;font-family:'JetBrains Mono',monospace;">-</span>
                  <button class="tv-eye-btn" id="eyeT3" onclick="toggleIndicator('t3')" title="Adaptive T3 표시/숨기기">👁</button>
                </div>
                <div class="tv-leg-row" style="gap:4px;">
                  <button class="ind-btn active" id="btnRsi" style="padding:1px 7px;font-size:10.8px;" onclick="toggleIndicator('rsi')">RSI(14)</button>
                  <button class="ind-btn active" id="btnMacd" style="padding:1px 7px;font-size:10.8px;" onclick="toggleIndicator('macd')">MACD(4색)</button>
                  <span id="t3LenBadge" class="muted" style="font-size:10.5px;margin-left:4px;">Len: -</span>
                </div>
                <div id="cmpLegendList" style="display:flex;flex-direction:column;gap:3px;"></div>
              </div>
              <div class="t3-float-box" id="t3FloatBox">
                <div style="color:#21b8f3;">▼50</div>
                <div>RSI Adaptive Len: <b id="t3FloatLen" style="color:var(--text);">-</b></div>
                <div style="color:#fd761b;">▲5</div>
              </div>
              <div class="draw-sel-bar" id="drawSelBar">
                <span id="drawSelLbl" style="font-weight:700;color:var(--text);">선택됨</span>
                <button class="sel-swatch" style="background:#21b8f3;" onclick="recolorSelectedDrawing('#21b8f3')" title="시안"></button>
                <button class="sel-swatch" style="background:#facc15;" onclick="recolorSelectedDrawing('#facc15')" title="골드"></button>
                <button class="sel-swatch" style="background:#26a69a;" onclick="recolorSelectedDrawing('#26a69a')" title="그린"></button>
                <button class="sel-swatch" style="background:#ef5350;" onclick="recolorSelectedDrawing('#ef5350')" title="레드"></button>
                <button class="sel-swatch" style="background:#a855f7;" onclick="recolorSelectedDrawing('#a855f7')" title="퍼플"></button>
                <button class="sel-swatch" style="background:#e8edf5;" onclick="recolorSelectedDrawing('#e8edf5')" title="화이트"></button>
                <button class="tv-icon-btn" style="height:22px;padding:0 6px;font-size:11px;color:var(--down);" onclick="deleteSelectedDrawing()">삭제</button>
              </div>
              <div id="chartContainer"></div>
              <canvas id="drawCanvas"></canvas>
            </div>
            <div class="subchart-wrap" id="rsiWrap">
              <div class="subchart-lbl">💜 <b>RSI(14)</b> · <span class="dn">70↑ 과열</span> / <span class="up">30↓ 과매도</span></div>
              <div id="rsiContainer"></div>
            </div>
            <div class="subchart-wrap" id="macdWrap">
              <div class="subchart-lbl" id="macdLbl">📊 <b>MACD(12, 26, 9)</b> · <span style="color:#26a69a;">■가속</span> <span style="color:#b2dfdb;">■둔화</span> / <span style="color:#ff5252;">■하락가속</span> <span style="color:#ffcdd2;">■하락소진</span></div>
              <div id="macdContainer"></div>
            </div>
            <details class="chart-ai-bar" id="chartAiBar">
              <summary>
                <span id="chartAiSummary">🤖 <b>AI 차트 해설:</b> 차트를 불러오면 일봉·주봉·월봉에 맞춰 자동으로 해석해 드립니다.</span>
                <span class="pill" style="font-size:11px;padding:2px 8px;">상세 해석 ▾</span>
              </summary>
              <div class="chart-ai-detail" id="chartAiDetail"></div>
            </details>
          </div>
          <aside class="tv-sidebar" id="tvSidebar">
            <div class="tv-wl-hdr">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <b style="font-size:12.5px;color:var(--text);">와치리스트</b>
                <button class="tv-icon-btn" style="height:22px;min-width:22px;font-size:11px;padding:0 5px;" onclick="refreshWatchlist()" title="시세 새로고침">↻</button>
              </div>
              <div class="tv-wl-add">
                <input id="tvWlInput" type="text" placeholder="종목 추가 (NVDA, 삼성)" onkeydown="if(event.key==='Enter') addTvWatchlistSymbol()" />
                <button class="tv-icon-btn" style="height:28px;min-width:28px;padding:0;" onclick="addTvWatchlistSymbol()">+</button>
              </div>
            </div>
            <div class="tv-wl-list" id="tvWlList">
              <div class="muted" style="padding:12px 10px;font-size:11.5px;">와치리스트 불러오는 중...</div>
            </div>
            <div class="tv-sel-card" id="tvSelectedCard">
              <div style="font-weight:800;font-size:13.5px;color:var(--text);">QQQ</div>
              <div class="muted" style="font-size:11.5px;">종목을 선택하면 요약 지표가 표시됩니다.</div>
            </div>
          </aside>
        </div>
      </div>
      <div class="grid3" style="margin-top:14px;">{''.join(ohlcv_cards)}</div>
      <div class="sec-src">📡 출처: Yahoo Finance 일봉·주봉·월봉 OHLCV + Supabase 클라우드 작도 동기화(RLS 본인 전용) &nbsp;|&nbsp; 🕒 수집시각: {gen_ts}</div>
    </div>

    <div class="card">
      <div class="card-hdr">
        <h2><span class="sec-num">08</span>내 관심 종목 와치리스트 — 실시간 투자 타이밍표</h2>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button class="btn dark" onclick="resetWatchlist()">↺ 기본 6종목 초기화</button>
          <button class="btn dark" onclick="refreshWatchlist()">🔄 와치리스트 새로고침</button>
        </div>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 미국 티커(예: <b>NVDA</b>)나 한글 이름(예: <b>삼성전자, 하이닉스, 엔비디아</b>)을 입력하거나 아래 빠른 추가 버튼을 눌러 자유롭게 추가·삭제할 수 있습니다. <b>종목 이름을 클릭하면 바로 위 캔들차트가 바뀝니다!</b></div>
      <div style="display:flex;gap:10px;flex-wrap:wrap;margin-bottom:8px;">
        <input id="customTicker" type="text" placeholder="추가할 티커 또는 한글 종목명 (예: NVDA, TSLA, 삼성전자, 하이닉스, 005930)"
               style="flex:1;min-width:260px;padding:9px 14px;border-radius:8px;border:1px solid rgba(148,163,184,0.25);background:#070b14;color:#fff;font-size:14px;"
               onkeydown="if(event.key==='Enter') addToWatchlist()">
        <button class="btn" onclick="addToWatchlist()">+ 와치리스트 추가</button>
      </div>
      <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:10px;align-items:center;">
        <span class="muted">빠른 추가:</span>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('QLD')">+ QLD</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('SOXL')">+ SOXL</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('TQQQ')">+ TQQQ</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('NVDA')">+ NVDA</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('TSLA')">+ TSLA</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('AAPL')">+ AAPL</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('MSFT')">+ MSFT</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('AVGO')">+ AVGO</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('TLT')">+ TLT(채권)</button>
        <button class="nav-pill" style="cursor:pointer;" onclick="quickAdd('035420.KS')">+ 네이버</button>
      </div>
      <div id="customStatus" class="muted" style="margin-bottom:8px;"></div>
      <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
      <div class="tbl-wrap">
        <table>
          <thead>
            <tr>
              <th>종목 (클릭=위 차트)</th>
              <th>현재가</th>
              <th>타이밍 점수</th>
              <th>한 줄 판정</th>
              <th>일봉 (등락 · 거래량 · RSI)</th>
              <th>주봉 (등락 · 거래량 · RSI)</th>
              <th>52주 낙폭 / 변동성</th>
              <th>삭제</th>
            </tr>
          </thead>
          <tbody id="watchBody"></tbody>
        </table>
      </div>
    </div>

    </section>

    <!-- PART 5: FINAL ACTION — PORTFOLIO SANDBOX + LOSS-RECOVERY HEDGE COACH + ACCOUNT CALCULATOR -->
    <section class="tab-panel" data-tab="part5">
    <div class="part-hdr" id="part5" style="margin-top:4px;">
      <span class="part-badge">PART 5</span>
      <span class="part-title">내 계좌 샌드박스 &amp; AI 맞춤 코치</span>
      <span class="part-line"></span>
    </div>

    <div class="card" style="border-left:4px solid var(--up);">
      <div class="card-hdr">
        <h2><span class="sec-num">MY</span>내 계좌 샌드박스 — AI 맞춤 포트폴리오 코치</h2>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <div class="tf-group" id="pfCurToggle" title="표시 통화 전환">
            <button class="tf-btn active" data-cur="KRW" onclick="setPfDisplayCurrency('KRW', this)">원 (₩)</button>
            <button class="tf-btn" data-cur="USD" onclick="setPfDisplayCurrency('USD', this)">달러 ($)</button>
          </div>
          <span class="pill" id="pfSyncBadge">💾 로컬 저장</span>
        </div>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 이름·전화번호 같은 개인정보 없이, 오직 <b>보유 종목(티커·수량·평단가)·목표금액·선호하는 투자 방식(드롭다운 선택 + 주관식 메모)</b>만 적어두는 나만의 투자 샌드박스입니다. <b>구글 로그인</b>을 하면 본인 계정만 볼 수 있게 저장되어 PC·폰 어디서나 그대로 불러오며, AI가 오늘 시장 상황과 내 투자 원칙을 합쳐 맞춤 전략을 제안합니다.</div>

      <div class="grid2" style="margin-bottom:10px;gap:10px;">
        <div class="subcard" style="padding:12px 14px;">
          <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">🎯 내 계좌 목표 금액 (만 원)</label>
          <input id="pfTarget" type="number" step="100" value="5000" placeholder="예: 5000" oninput="savePortfolioMeta(false)" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 11px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:14px;">
        </div>
        <div class="subcard" style="padding:12px 14px;">
          <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">🧭 선호하는 투자 방식 (드롭다운 선택)</label>
          <select id="pfHedgeStyle" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 11px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:13.5px;">
            <option value="conservative">🛡️ 안정·배당형 — 원금 방어 · 배당/현금 중심 · 변동성 최소화</option>
            <option value="split">⚖️ 균형·분할매매형 — 하락 시 20~25% 분할 현금화 후 지지선 재매수</option>
            <option value="inverse">🚀 공격·성장형 — 성장·레버리지 집중 · 급락장 1배 인버스 단기 방어</option>
            <option value="cash">💎 장기 적립·존버형 — 매도 없이 신규 현금 비중만 조절하며 장기 보유</option>
            <option value="swing">⚡ 단기 스윙·모멘텀형 — 20일선·RSI 기준 빠른 수익 확정·주도주 교체</option>
          </select>
        </div>
      </div>
      <div class="subcard" style="padding:12px 14px;margin-bottom:12px;">
        <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">✍️ 나만의 투자 방식 · 목표 달성 원칙 (주관식 직접 입력 · 드롭다운과 함께 반영)</label>
        <input id="pfCustomStrategy" type="text" maxlength="240" placeholder="예: 3년 내 5천만 원 목표, 매달 50만 원 적립, 원금 최대한 방어, -15% 손절 원칙, 반도체 비중 30% 이내 등" oninput="savePortfolioMetaDebounced()" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 11px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:13.5px;">
      </div>

      <div id="pfDropZone" onclick="document.getElementById('pfFileInput').click()"
           ondragover="event.preventDefault(); this.style.borderColor='var(--up)';"
           ondragleave="this.style.borderColor='var(--border-strong)';"
           ondrop="handleScreenshotDrop(event)"
           style="border:1px dashed var(--border-strong);border-radius:10px;padding:10px 14px;margin-bottom:12px;background:rgba(38,166,154,0.04);cursor:pointer;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;transition:border-color 0.15s;">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <b style="font-size:13.5px;color:var(--text);">📸 계좌 캡처 자동 등록</b>
          <span class="muted" id="pfScanStatus" style="font-size:12px;">최대 5장 · Ctrl+V · 분석 후 즉시 폐기</span>
        </div>
        <span class="btn dark" style="padding:5px 12px;font-size:12px;white-space:nowrap;">+ 캡처 업로드</span>
        <input id="pfFileInput" type="file" accept="image/*" multiple style="display:none;" onchange="if(this.files&&this.files.length) handleScreenshotFiles(this.files); this.value='';">
      </div>
      <div id="pfScanPreview" style="display:none;margin-bottom:12px;"></div>

      <div class="calc-grid" style="grid-template-columns: 1.2fr 0.8fr 1fr 0.7fr auto; align-items: end; margin-bottom:12px;">
        <div>
          <label>종목 (티커 또는 한글명)</label>
          <input id="pfAddTicker" type="text" placeholder="예: QQQ, NVDA, BTQ, 삼성전자" onkeydown="if(event.key==='Enter') addPortfolioHolding()">
        </div>
        <div>
          <label>보유 수량 (주)</label>
          <input id="pfAddQty" type="number" step="any" placeholder="예: 33.83" onkeydown="if(event.key==='Enter') addPortfolioHolding()">
        </div>
        <div>
          <label>내 평단가</label>
          <input id="pfAddAvg" type="number" step="any" placeholder="예: 121549 또는 85.5" onkeydown="if(event.key==='Enter') addPortfolioHolding()">
        </div>
        <div>
          <label>평단 통화</label>
          <select id="pfAddCur">
            <option value="KRW">원 (₩)</option>
            <option value="USD">달러 ($)</option>
          </select>
        </div>
        <div>
          <button class="btn" style="width:100%;height:42px;" onclick="addPortfolioHolding()">+ 계좌 추가</button>
        </div>
      </div>

      <div id="pfGoalBar" style="margin-bottom:12px;"></div>
      <div class="swipe-hint">← 표를 좌우로 밀어 손익률·AI 진단 보기 →</div>
      <div class="tbl-wrap" style="margin-bottom:12px;">
        <table>
          <thead>
            <tr>
              <th style="cursor:pointer;user-select:none;" onclick="sortPortfolioBy('name')">종목 <span id="pfSort_name" class="muted"></span></th>
              <th style="cursor:pointer;user-select:none;" onclick="sortPortfolioBy('qty')">수량 / 평단 <span id="pfSort_qty" class="muted"></span></th>
              <th style="cursor:pointer;user-select:none;" onclick="sortPortfolioBy('price')">현재가 <span id="pfSort_price" class="muted"></span></th>
              <th style="cursor:pointer;user-select:none;">
                <span onclick="sortPortfolioBy('pnl')">손익률 <span id="pfSort_pnl" class="muted"></span></span>
                <span class="muted">/</span>
                <span onclick="sortPortfolioBy('val')">평가액 <span id="pfSort_val" class="muted">▼</span></span>
              </th>
              <th style="cursor:pointer;user-select:none;" onclick="sortPortfolioBy('risk')">AI 실시간 차트 진단 <span id="pfSort_risk" class="muted"></span></th>
              <th>삭제</th>
            </tr>
          </thead>
          <tbody id="pfBody">
            <tr><td colspan="6" class="muted" style="text-align:center;">보유 종목을 추가하면 AI가 오늘 시장 상황과 합쳐 맞춤 조언을 생성합니다.</td></tr>
          </tbody>
        </table>
      </div>

      <div class="subcard" id="pfAiAdvice" style="font-size:13.5px;line-height:1.65;">
        <span class="muted">🤖 종목을 1개 이상 추가하시면 오늘 시장 안전 점검 결과 + 내 보유 종목 차트 + 선택한 헷징 방식에 맞춘 종합 조언이 자동으로 표시됩니다.</span>
      </div>
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-top:10px;">
        <span class="muted" id="pfFxNote" style="font-size:11.5px;">💱 원/달러 환율 자동 반영 · 개인정보 수집 없음</span>
        <button class="btn dark" style="padding:5px 11px;font-size:12px;" onclick="refreshPortfolioSandbox()">🔄 계좌 시세·AI 조언 새로고침</button>
      </div>
    </div>

    <div class="card" id="rrReviewCard">
      <div class="card-hdr">
        <h2><span class="sec-num">RV</span>내 1:2 손익비 타점 자동 복기</h2>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="pill" id="rrReviewSummary" style="font-size:11.2px;">저장된 타점 없음</span>
          <button class="tv-icon-btn" onclick="renderRrReviewBoard(true)" title="실시간 시세로 다시 채점">↻ 채점 갱신</button>
        </div>
      </div>
      <div class="explain">👉 <b>자동 복기 채점:</b> 위 계좌 처방에서 종목명을 눌러 <b>[메인 차트에 이 1:2 작도선 옮기기]</b>를 실행하면 여기에서 이후 캔들 고가·저가와 현재가를 추적해 <b>🎯 2R 목표 달성 / 🛑 1R 지지 이탈 / ⏳ 진행 중</b>을 자동으로 채점합니다. (구글 로그인 시 PC·폰 클라우드 동기화)</div>
      <div id="rrReviewBody" class="subcard" style="padding:12px 14px;font-size:13px;">
        <span class="muted">내 계좌 종합 처방에서 종목 이름을 눌러 <b>[메인 차트에 이 1:2 작도선 옮기기]</b>를 실행하면 자동으로 복기 리스트에 등록됩니다.</span>
      </div>
    </div>

    <div class="card">
      <h2><span class="sec-num">AI</span>손실 종목 정밀 진단 &amp; 분할 헷징 시뮬레이터</h2>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 물려 있거나 하락 중인 종목의 <b>티커(또는 한글명)·내 평단가·보유 수량</b>을 입력하면, AI가 실시간 차트를 분석해 <b>① 지금 팔면 바닥 투매인지 vs 추가 하락 위험이 큰지</b> 판정하고, <b>② 전량 손절 대신 25~30%만 부분 현금화해 아래 지지선에서 재매수하는 평단가 개선 시나리오</b>를 계산해 드립니다.</div>
      <div class="calc-grid" style="grid-template-columns: 1.2fr 1fr 1fr auto; align-items: end;">
        <div>
          <label>보유 종목 (티커 또는 한글명)</label>
          <input id="hedgeTicker" type="text" placeholder="예: NVDA, TSLA, SOXL, 삼성전자" onkeydown="if(event.key==='Enter') runHedgeCoach()">
        </div>
        <div>
          <label>내 평균 매수가 ($ 또는 원)</label>
          <input id="hedgeAvg" type="number" step="any" placeholder="예: 150 또는 75000" onkeydown="if(event.key==='Enter') runHedgeCoach()">
        </div>
        <div>
          <label>보유 수량 (주)</label>
          <input id="hedgeQty" type="number" step="any" placeholder="예: 20" onkeydown="if(event.key==='Enter') runHedgeCoach()">
        </div>
        <div>
          <button class="btn" style="width:100%;height:42px;" onclick="runHedgeCoach()">🔍 AI 진단</button>
        </div>
      </div>
      <div class="subcard" id="hedgeOut" style="font-size:13.8px;line-height:1.65;">
        <span class="muted">보유 중인 종목과 평단가, 수량을 입력하고 <b>[🔍 AI 진단]</b>을 누르시면 실시간 차트 기반 분할 헷징 전략을 바로 계산해 드립니다. (미국 주식은 달러 기준, 한국 주식은 원화 기준으로 입력)</span>
      </div>
    </div>

    <div class="card">
      <h2><span class="sec-num">RB</span>내 계좌 맞춤 리밸런싱 &amp; 대기현금 계산기</h2>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 위에서 시장 상황·차트·AI 검증을 모두 확인한 뒤, 현재 가지고 계신 금액만 입력하시면 <b>이번 주 얼마를 사고팔지</b> 자동으로 계산해 드립니다. (입력한 금액은 자동 저장)</div>
      <div class="calc-grid">
        <div>
          <label>목표 바벨 비율</label>
          <select id="preset" onchange="calcAction()">
            <option value="30,20,50">총알형 (SCHD 30 / QLD 20 / 현금 50)</option>
            <option value="40,20,40">균형형 (SCHD 40 / QLD 20 / 현금 40)</option>
            <option value="50,20,30">안정형 (SCHD 50 / QLD 20 / 현금 30)</option>
          </select>
        </div>
        <div><label>현재 SCHD 보유액 (만 원)</label><input id="curSchd" type="number" value="500" oninput="calcAction()"></div>
        <div><label>현재 QLD 보유액 (만 원)</label><input id="curQld" type="number" value="500" oninput="calcAction()"></div>
        <div><label>현재 대기현금+월적립금 (만 원)</label><input id="curCash" type="number" value="0" oninput="calcAction()"></div>
      </div>
      <div class="subcard" id="calcOut" style="font-size:14.5px;">계산 중...</div>
    </div>
    </section>

    <!-- PART 2: MACRO & GAMBLER CONSENSUS -->
    <section class="tab-panel" data-tab="part2">
    <div class="part-hdr" id="part2" style="margin-top:4px;">
      <span class="part-badge">PART 2</span>
      <span class="part-title">지금 세상과 돈의 흐름 — 거시경제 & 도박사 심리</span>
      <span class="part-line"></span>
    </div>
    <div class="card">
      <div class="card-hdr">
        <h2><span class="sec-num">03</span>글로벌 거시경제 &amp; 선물시장 힘겨루기</h2>
        <span class="pill">대표 12종 실시간 표시 · <b>AI 내부 총 60개 글로벌 선물 반영</b></span>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 주식 시장의 체력을 좌우하는 핵심 거시·선물 대표 12종(금리·미국채·S&amp;P선물·구리·원유·금·은·옥수수·대두)입니다. 화면에는 가독성을 위해 대표 12종만 실시간 표시하며, <b>실제 AI 엔진 내부에서는 아래 60개 글로벌 선물 전체를 종합 연산</b>합니다.</div>
      <div class="pgrid" id="macroPulseGrid">{''.join(pulse_cards)}</div>
      <details class="mini-help" style="margin-top:12px;">
        <summary>📋 AI 엔진이 내부 분석 중인 60개 글로벌 선물·거시 자산 전체 목록 보기 ▾</summary>
        <div class="mini-help-body" style="line-height:1.7;">
          • <b>글로벌 지수 선물 (7):</b> S&amp;P500(ES) · 나스닥100(NQ) · 다우(YM) · 러셀2000(RTY) · 닛케이(NKD) · 유로스톡스 · 독일 DAX<br>
          • <b>에너지 (8):</b> WTI 원유(CL) · 브렌트유(BZ) · 천연가스(NG) · 휘발유(RB) · 난방유(HO) · 경유 · 우라늄 · 석탄<br>
          • <b>귀금속·산업금속 (8):</b> 금(GC) · 은(SI) · 백금(PL) · 팔라듐(PA) · 구리(HG) · 알루미늄 · 철강 · 철광석<br>
          • <b>곡물·농산물 (8):</b> 옥수수(ZC) · 밀(ZW) · 대두(ZS) · 대두유(ZL) · 대두박(ZM) · 귀리(ZO) · 쌀(ZR) · 카놀라<br>
          • <b>소프트·목재·축산 (8):</b> 커피(KC) · 설탕(SB) · 코코아(CC) · 면화(CT) · 목재(LBR) · 생우(LE) · 비육우(GF) · 돈육(HE)<br>
          • <b>미국채·금리 (8+FRED 7):</b> 연준기금(ZQ) · SOFR · 미국채 2년(ZT) · 5년(ZF) · 10년(ZN/^TNX) · 30년(ZB) · 초장기채(UB) + 하이일드·투자등급 스프레드·기대인플레<br>
          • <b>환율·변동성·크립토 (10):</b> 달러인덱스(DXY) · 유로(6E) · 엔화(6J) · 파운드(6B) · 스위스프랑(6S) · 호주달러(6A) · 캐나다달러(6C) · VIX · VIX3M · 비트코인(BTC)
        </div>
      </details>
    </div>

    {polymarket_section_html}

    {macro_debate_html}

    {quant_tools_html}

    </section>

    <!-- PART 4: AI PROOF & HISTORICAL BACKBONE -->
    <section class="tab-panel" data-tab="part4">
    <div class="part-hdr" id="part4" style="margin-top:4px;">
      <span class="part-badge">PART 4</span>
      <span class="part-title">AI 심층 검증 & 역사적 근거 — 믿을 만한가?</span>
      <span class="part-line"></span>
    </div>
    <div class="card">
      <h2><span class="sec-num">09</span>{league_cnt}인 AI 전문가 리그 — 매일 자가 채점 &amp; 주간 진화</h2>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 기존 5인 + 신입 확률 모델 3인 + 폴리마켓 도박사{' + 주간 진화 챔피언' if league_cnt >= 10 else ''}까지 총 {league_cnt}명이 매일 실전 시험을 봅니다. <b>최근 1년 적중률과 기상청 방식(확신하고 틀리면 큰 감점)</b>으로 채점해 1등 에이스에게 발언권을 몰아주고, 아래 <b>주간 자동 진화 리그</b>에서 매주 일요일 신세대 AI가 경쟁해 진화합니다.</div>
      {league_table_html}
      {evolution_panel_html}
      <div class="sec-src">{league_src_html}</div>
    </div>

    {ai_proof_html}

    <div class="card">
      <h2><span class="sec-num">10</span>56개 글로벌 선물 AI — 지금 싼 자리일까? (위치 게이지)</h2>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 흰 점(●)이 <b>왼쪽(바닥·쌈)</b>에 가까울수록 가격이 싸서 오를 확률이 높고, <b>오른쪽(꼭대기·비쌈)</b>에 가까울수록 단기 과열 구간입니다. '상승확률'은 해당 기간 뒤 지금보다 오를 확률(수익률 아님)을 뜻합니다.</div>
      <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
      <div class="tbl-wrap"><table>
        <tr><th>종목</th><th>5일 (단기)</th><th>20일 (중기)</th><th>200일 (장기)</th></tr>
        {''.join(ml_rows)}
      </table></div>
      <div class="sec-src">📡 출처: Yahoo Finance 60개 선물 (성공 {health.get('yahoo_ok_count','-')}개) · FRED {health.get('fred_ok_count',0)}/7개 {'(❌ FRED 타임아웃 → Yahoo 금리/신용 대체)' if h_fred_fail else '(정상)'} &nbsp;|&nbsp; 🕒 {gen_ts}</div>
    </div>

    <div class="card">
      <h2><span class="sec-num">11</span>66년 역사 속 '오늘과 가장 닮은 날' Top 5</h2>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 1960~2026년 중 금리·물가·주가 흐름이 오늘과 가장 똑같았던 과거 5일을 찾아, <b>그날 샀을 때 3개월·6개월·1년 뒤 실제 수익률</b>을 보여줍니다.</div>
      <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
      <div class="tbl-wrap"><table>
        <tr><th class="nw">#</th><th class="nw">역사 날짜</th><th class="nw">유사도</th><th class="nw">3달 뒤</th><th class="nw">6달 뒤 (중간 최저)</th><th class="nw">1년 뒤</th></tr>
        {''.join(twin_rows)}
      </table></div>
      <div class="sec-src">📡 출처: Yahoo Finance (^GSPC 1960~2026) + FRED 거시 역사 DB {'(❌ 금일 FRED 미수신 → 기존 66년 캐시 유지)' if h_fred_fail else ''} &nbsp;|&nbsp; 🕒 {gen_ts}</div>
    </div>

    <div class="card">
      <h2><span class="sec-num">12</span>40년 생존 배틀 상위 6개 전략의 오늘 판정</h2>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 1986~2026년 40년 동안 가장 성적이 좋았던 6개 전략이 <b>오늘 각각 "들어가라 / 현금 지켜라" 중 무엇을 선택했는지</b> 모아놓은 투표판입니다.</div>
      <div class="tbl-wrap"><table>
        <tr><th>순위</th><th>전략명</th><th>효율</th><th>오늘 판정</th></tr>
        {strat_rows}
      </table></div>
      <div class="sec-src">📡 출처: Yahoo Finance (^NDX · ^GSPC · ^VIX · SCHD 1986~2026) &nbsp;|&nbsp; 🕒 {gen_ts}</div>
    </div>

    </section>
  </div>
  {curated_links_modal_html}
  {orch_modal_html}
  <div id="rrModal" class="modal-backdrop" onclick="if(event.target===this) closeRrPopup()">
    <div class="modal-card" onmouseenter="clearRrCloseTimer()" onmouseleave="scheduleRrCloseIfHover()">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <b id="rrTitle" style="font-size:15.5px;color:var(--text);">종목 1:2 손익비 차트</b>
          <span id="rrAiBadge" class="pill" style="font-size:11px;padding:2px 8px;color:var(--primary);border-color:var(--primary);">🤖 AI 추천: 주봉</span>
        </div>
        <div style="display:flex;align-items:center;gap:6px;">
          <div class="tf-group" id="rrTfBtns">
            <button class="tf-btn" data-tf="1d" onclick="switchRrTimeframe('1d')">일봉</button>
            <button class="tf-btn" data-tf="1wk" onclick="switchRrTimeframe('1wk')">주봉</button>
            <button class="tf-btn" data-tf="1mo" onclick="switchRrTimeframe('1mo')">월봉</button>
          </div>
          <button class="tv-icon-btn" onclick="closeRrPopup()" title="닫기 (Esc)">✕</button>
        </div>
      </div>
      <div id="rrReason" class="muted" style="font-size:12px;">AI가 최적 타임프레임과 1:2 손익비 구간을 계산 중입니다...</div>
      <div class="rr-chart-wrap">
        <div id="rrChartBox" style="width:100%;height:100%;"></div>
        <canvas id="rrCanvas" style="position:absolute;inset:0;z-index:4;pointer-events:none;"></canvas>
      </div>
      <div class="rr-grid" id="rrStats"></div>
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
        <span class="muted" style="font-size:11.5px;">📐 손익비 <b>1 : 2.0</b> 자동 작도 (현재가 → 지지 1R / 목표 2R)</span>
        <button class="btn" style="padding:6px 12px;font-size:12px;" onclick="transferRrToMainChart()">📈 메인 차트에 이 1:2 작도선 옮기기 ↗</button>
      </div>
    </div>
  </div>

<script>
const DEPLOY_PCT = {deploy_pct};
const ORCH_CB_CNT = {int(eng8_orch.get('circuit_breaker', {}).get('triggered_count', 0)) if eng8_orch.get('status') == 'OK' else 0};
const ORCH_ADJ_PCT = {int(eng8_orch.get('final_allocation', {}).get('adjusted_deploy_pct', deploy_pct)) if eng8_orch.get('status') == 'OK' else deploy_pct};
const BRAIN_CTX = {brain_ctx_json};
const SUPABASE_URL = 'https://yugmefcgtawwtgfxvmpj.supabase.co';
const SUPABASE_KEY = 'sb_publishable_UYxl1e7JZVgKl60EBEqrDQ_iXL-ZZhU';
const IS_LOCAL_SERVER = (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost');
const IS_VERCEL = window.location.hostname.endsWith('.vercel.app');
const API_BASE = IS_LOCAL_SERVER ? '' : 'http://127.0.0.1:8765';
const LIVE_RELAY_BASE = IS_VERCEL ? '' : 'https://macro-quant-terminal.vercel.app';

// --- CLIENT-SIDE LIVE YAHOO v8 PARSER (FOR ALL GLOBAL TICKERS ON WEB) ---
function calcRSI(closes, period = 14) {{
  if (closes.length <= period) return 50.0;
  let gains = 0, losses = 0;
  for (let i = closes.length - period; i < closes.length; i++) {{
    const diff = closes[i] - closes[i - 1];
    if (diff > 0) gains += diff; else losses -= diff;
  }}
  const rs = (gains / period) / Math.max(losses / period, 1e-9);
  return Math.round((100 - 100 / (1 + rs)) * 10) / 10;
}}

function calcMA(candles, period) {{
  const out = [];
  for (let i = period - 1; i < candles.length; i++) {{
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += candles[j].close;
    out.push({{ time: candles[i].time, value: Math.round((sum / period) * 100) / 100 }});
  }}
  return out;
}}

async function fetchLiveYahooChart(ticker, range = '1y', interval = '1d') {{
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!IS_VERCEL && !LIVE_RELAY_BASE) return null;
  let tkTry = ticker;
  for (let attempt = 0; attempt < 2; attempt++) {{
    const r = await fetch(`${{base}}/api/chart?ticker=${{encodeURIComponent(tkTry)}}&range=${{encodeURIComponent(range)}}&interval=${{encodeURIComponent(interval)}}`);
    if (r.ok) {{
      const j = await r.json();
      const res = j && j.chart && j.chart.result && j.chart.result[0];
      if (res && res.timestamp && res.timestamp.length > 10) return {{ res, resolvedTicker: tkTry }};
    }}
    if (attempt === 0 && tkTry.endsWith('.KS')) {{
      tkTry = tkTry.replace('.KS', '.KQ'); // Auto-retry KOSDAQ
    }} else break;
  }}
  return null;
}}

function parseYahooToChartData(res, ticker) {{
  const ts = res.timestamp || [];
  const q = (res.indicators && res.indicators.quote && res.indicators.quote[0]) || {{}};
  const byDate = new Map();
  const isKrVol = document.body.classList.contains('kr-colors');
  for (let i = 0; i < ts.length; i++) {{
    const o = q.open[i], h = q.high[i], l = q.low[i], c = q.close[i], v = q.volume[i] || 0;
    if (o == null || h == null || l == null || c == null) continue;
    const dStr = new Date(ts[i] * 1000).toISOString().slice(0, 10);
    byDate.set(dStr, {{
      candle: {{ time: dStr, open: +o.toFixed(2), high: +h.toFixed(2), low: +l.toFixed(2), close: +c.toFixed(2) }},
      vol: {{ time: dStr, value: v, color: c >= o ? (isKrVol ? 'rgba(251,113,133,0.40)' : 'rgba(34,197,94,0.40)') : (isKrVol ? 'rgba(96,165,250,0.40)' : 'rgba(239,68,68,0.40)') }},
    }});
  }}
  const sortedKeys = Array.from(byDate.keys()).sort();
  const candles = sortedKeys.map(k => byDate.get(k).candle);
  const volumes = sortedKeys.map(k => byDate.get(k).vol);
  return {{
    ticker,
    candles,
    volumes,
    ma20: calcMA(candles, 20),
    ma60: calcMA(candles, 60),
    ma200: calcMA(candles, 200),
  }};
}}

function calcRSISeries(candles, period = 14) {{
  if (!candles || candles.length <= period) return [];
  const out = [];
  for (let i = 0; i < period; i++) out.push({{ time: candles[i].time }});
  let avgGain = 0, avgLoss = 0;
  for (let i = 1; i <= period; i++) {{
    const diff = candles[i].close - candles[i - 1].close;
    if (diff > 0) avgGain += diff; else avgLoss -= diff;
  }}
  avgGain /= period;
  avgLoss /= period;
  const rs0 = avgGain / Math.max(avgLoss, 1e-9);
  out.push({{ time: candles[period].time, value: Math.round((100 - 100 / (1 + rs0)) * 100) / 100 }});
  for (let i = period + 1; i < candles.length; i++) {{
    const diff = candles[i].close - candles[i - 1].close;
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? -diff : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
    const rs = avgGain / Math.max(avgLoss, 1e-9);
    out.push({{ time: candles[i].time, value: Math.round((100 - 100 / (1 + rs)) * 100) / 100 }});
  }}
  return out;
}}

function calcEMA(values, period) {{
  const k = 2 / (period + 1);
  const out = new Array(values.length).fill(null);
  if (values.length < period) return out;
  let sum = 0;
  for (let i = 0; i < period; i++) sum += values[i];
  out[period - 1] = sum / period;
  for (let i = period; i < values.length; i++) {{
    out[i] = values[i] * k + out[i - 1] * (1 - k);
  }}
  return out;
}}

function calcMACDSeries(candles, fast = 12, slow = 26, sig = 9) {{
  if (!candles || candles.length < slow + sig) return {{ macd: [], signal: [], hist: [] }};
  const closes = candles.map(c => c.close);
  const emaFast = calcEMA(closes, fast);
  const emaSlow = calcEMA(closes, slow);
  const macdRaw = [];
  const macdIdx = [];
  for (let i = 0; i < closes.length; i++) {{
    if (emaFast[i] != null && emaSlow[i] != null) {{
      macdRaw.push(emaFast[i] - emaSlow[i]);
      macdIdx.push(i);
    }}
  }}
  const sigRaw = calcEMA(macdRaw, sig);
  const macdMap = new Map(), sigMap = new Map(), histMap = new Map();
  const isKr = document.body.classList.contains('kr-colors');
  // TradingView 4-Color Momentum Histogram (accelerate vs decelerate!)
  const upStrong = isKr ? '#f04452' : '#26a69a';
  const upWeak   = isKr ? '#fda4af' : '#b2dfdb';
  const dnStrong = isKr ? '#3182f6' : '#ff5252';
  const dnWeak   = isKr ? '#93c5fd' : '#ffcdd2';
  let prevH = null;
  for (let j = 0; j < macdRaw.length; j++) {{
    const t = candles[macdIdx[j]].time;
    const mVal = Math.round(macdRaw[j] * 1000) / 1000;
    macdMap.set(t, mVal);
    if (sigRaw[j] != null) {{
      const sVal = Math.round(sigRaw[j] * 1000) / 1000;
      const hVal = Math.round((mVal - sVal) * 1000) / 1000;
      let hClr = hVal >= 0 ? upStrong : dnStrong;
      if (prevH !== null) {{
        // Exact Pine Script v6: hist >= 0 ? (hist > hist[1] ? #26a69a : #b2dfdb) : (hist > hist[1] ? #ffcdd2 : #ff5252)
        hClr = hVal >= 0
          ? (hVal > prevH ? upStrong : upWeak)
          : (hVal > prevH ? dnWeak : dnStrong);
      }}
      prevH = hVal;
      sigMap.set(t, sVal);
      histMap.set(t, {{ value: hVal, color: hClr }});
    }}
  }}
  // Pad leading whitespace timestamps so candle/RSI/MACD align pixel-for-pixel!
  const macd = [], signal = [], hist = [];
  let lastH = null, prevLastH = null;
  for (const c of candles) {{
    const t = c.time;
    macd.push(macdMap.has(t) ? {{ time: t, value: macdMap.get(t) }} : {{ time: t }});
    signal.push(sigMap.has(t) ? {{ time: t, value: sigMap.get(t) }} : {{ time: t }});
    if (histMap.has(t)) {{
      const hObj = histMap.get(t);
      prevLastH = lastH;
      lastH = hObj.value;
      hist.push({{ time: t, ...hObj }});
    }} else {{
      hist.push({{ time: t }});
    }}
  }}
  let alertTxt = '';
  if (lastH !== null && prevLastH !== null) {{
    if (prevLastH <= 0 && lastH > 0) alertTxt = '<span class="tag-up" style="margin-left:6px;">🟢 0선 상향돌파 (매수전환)</span>';
    else if (prevLastH >= 0 && lastH < 0) alertTxt = '<span class="tag-dn" style="margin-left:6px;">🔴 0선 하향돌파 (하락전환)</span>';
    else if (lastH >= 0) alertTxt = lastH > prevLastH ? '<span style="color:#26a69a;margin-left:6px;font-weight:700;">▲ 상승 가속</span>' : '<span style="color:#b2dfdb;margin-left:6px;font-weight:700;">● 상승 둔화</span>';
    else alertTxt = lastH > prevLastH ? '<span style="color:#ffcdd2;margin-left:6px;font-weight:700;">▲ 하락 소진</span>' : '<span style="color:#ff5252;margin-left:6px;font-weight:700;">▼ 하락 가속</span>';
  }}
  return {{ macd, signal, hist, alertTxt }};
}}

// Exact Pine Script v6 Port: RSI-Adaptive T3 [ChartPrime] (14, 5, 50, 0.7, 100)
function calcRSIAdaptiveT3(candles, rsiLen = 14, minLen = 5, maxLen = 50, v = 0.7, volat = 100) {{
  if (!candles || candles.length < 30) return {{ main: [], sig: [], upper: [], lower: [], markers: [], lastLen: null }};
  const rsiArr = calcRSISeries(candles, rsiLen);
  const c1 = -(v ** 3);
  const c2 = 3 * (v ** 2) + 3 * (v ** 3);
  const c3 = -6 * (v ** 2) - 3 * v - 3 * (v ** 3);
  const c4 = 1 + 3 * v + (v ** 3) + 3 * (v ** 2);

  let e1 = null, e2 = null, e3 = null, e4 = null, e5 = null, e6 = null;
  const pineEma = (prev, val, length) => {{
    const alpha = 2 / (length + 1);
    return prev === null ? val : alpha * val + (1 - alpha) * prev;
  }};

  const t3Vals = [];
  let lastLen = Math.round((minLen + maxLen) / 2);
  const main = [], sig = [], upper = [], lower = [], markers = [];
  const colUp = '#21b8f3', colDn = '#fd761b';

  for (let i = 0; i < candles.length; i++) {{
    const c = candles[i];
    const rsiVal = (rsiArr[i] && rsiArr[i].value != null) ? rsiArr[i].value : 50.0;
    const rsiScale = 1 - rsiVal / 100;
    const len = Math.max(minLen, Math.min(maxLen, Math.round(minLen + (maxLen - minLen) * rsiScale)));
    lastLen = len;

    e1 = pineEma(e1, c.close, len);
    e2 = pineEma(e2, e1, len);
    e3 = pineEma(e3, e2, len);
    e4 = pineEma(e4, e3, len);
    e5 = pineEma(e5, e4, len);
    e6 = pineEma(e6, e5, len);
    const t3 = c1 * e6 + c2 * e5 + c3 * e4 + c4 * e3;
    t3Vals.push(t3);

    if (i >= rsiLen + 2) {{
      const t3Prev2 = t3Vals[i - 2];
      const t3Col = t3 > t3Prev2 ? colUp : colDn;
      const t3Rnd = Math.round(t3 * 100) / 100;
      const t3P2Rnd = Math.round(t3Prev2 * 100) / 100;
      main.push({{ time: c.time, value: t3Rnd, color: t3Col }});
      sig.push({{ time: c.time, value: t3P2Rnd, color: t3Col }});

      // Exact ta.stdev(t3, volat) population std over last `volat` bars
      if (i >= volat - 1) {{
        const winStart = i - volat + 1;
        let sum = 0;
        for (let k = winStart; k <= i; k++) sum += t3Vals[k];
        const mean = sum / volat;
        let sq = 0;
        for (let k = winStart; k <= i; k++) sq += (t3Vals[k] - mean) ** 2;
        const stdv = Math.sqrt(sq / volat);
        upper.push({{ time: c.time, value: Math.round((t3 + stdv) * 100) / 100 }});
        lower.push({{ time: c.time, value: Math.round((t3 - stdv) * 100) / 100 }});
      }}

      // Crossover / Crossunder diamond flip marker (t3 vs t3[2])
      if (i >= rsiLen + 3) {{
        const prevDiff = t3Vals[i - 1] - t3Vals[i - 3];
        const currDiff = t3 - t3Prev2;
        if ((prevDiff <= 0 && currDiff > 0) || (prevDiff >= 0 && currDiff < 0)) {{
          markers.push({{
            time: c.time,
            position: currDiff > 0 ? 'belowBar' : 'aboveBar',
            color: t3Col,
            shape: 'circle',
            text: '',
            size: 0.35,
          }});
        }}
      }}
    }}
  }}
  return {{ main, sig, upper, lower, markers, lastLen }};
}}

function aggregateCandles(dailyCandles, dailyVols, tf) {{
  if (tf === '1d') return {{ candles: dailyCandles, volumes: dailyVols }};
  const map = new Map();
  const volMap = new Map();
  dailyVols.forEach(v => volMap.set(v.time, v.value || 0));
  for (const c of dailyCandles) {{
    let key = c.time.slice(0, 7) + '-01';
    if (tf === '1wk') {{
      const dt = new Date(c.time + 'T00:00:00Z');
      const day = dt.getUTCDay() || 7;
      dt.setUTCDate(dt.getUTCDate() - day + 1);
      key = dt.toISOString().slice(0, 10);
    }}
    const v = volMap.get(c.time) || 0;
    if (!map.has(key)) {{
      map.set(key, {{ time: key, open: c.open, high: c.high, low: c.low, close: c.close, vol: v }});
    }} else {{
      const b = map.get(key);
      b.high = Math.max(b.high, c.high);
      b.low = Math.min(b.low, c.low);
      b.close = c.close;
      b.vol += v;
    }}
  }}
  const isKrVol = document.body.classList.contains('kr-colors');
  const candles = [], volumes = [];
  Array.from(map.keys()).sort().forEach(k => {{
    const b = map.get(k);
    candles.push({{ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close }});
    volumes.push({{ time: b.time, value: b.vol, color: b.close >= b.open ? (isKrVol ? 'rgba(251,113,133,0.40)' : 'rgba(34,197,94,0.40)') : (isKrVol ? 'rgba(96,165,250,0.40)' : 'rgba(239,68,68,0.40)') }});
  }});
  return {{ candles, volumes }};
}}

function analyzeYahooForWatchlist(res, ticker) {{
  const cd = parseYahooToChartData(res, ticker);
  const c = cd.candles;
  if (c.length < 25) return {{ ticker, error: '데이터가 부족합니다.' }};
  const closes = c.map(x => x.close);
  const vols = cd.volumes.map(x => x.value);
  const last = c[c.length - 1], prev = c[c.length - 2];
  const dRet = ((last.close / prev.close) - 1) * 100;
  const avgVol20 = vols.slice(-21, -1).reduce((a, b) => a + b, 0) / Math.max(1, Math.min(20, vols.length - 1));
  const volRatio = avgVol20 > 0 ? vols[vols.length - 1] / avgVol20 : 1.0;
  const rsi14 = calcRSI(closes, 14);
  const ma20 = closes.slice(-20).reduce((a, b) => a + b, 0) / 20;
  const ma200Arr = closes.slice(-Math.min(200, closes.length));
  const ma200 = ma200Arr.reduce((a, b) => a + b, 0) / ma200Arr.length;
  const vsMa20 = ((last.close / ma20) - 1) * 100;
  const vsMa200 = ((last.close / ma200) - 1) * 100;
  const high52 = Math.max(...closes);
  const dd52 = ((last.close / high52) - 1) * 100;
  const rets20 = [];
  for (let i = closes.length - 20; i < closes.length; i++) rets20.push(closes[i] / closes[i - 1] - 1);
  const meanR = rets20.reduce((a, b) => a + b, 0) / rets20.length;
  const stdR = Math.sqrt(rets20.reduce((a, b) => a + (b - meanR) ** 2, 0) / rets20.length);
  const vol20Pct = stdR * Math.sqrt(252) * 100;

  // Weekly approximation (5 trading days)
  const wPrev = closes[Math.max(0, closes.length - 6)];
  const wRet = ((last.close / wPrev) - 1) * 100;
  const wCloses = closes.filter((_, idx) => (closes.length - 1 - idx) % 5 === 0);
  const wRsi = calcRSI(wCloses, 14);

  let score = 50;
  if (vsMa200 > 0) score += 12; else score -= 10;
  if (vsMa20 > 0) score += 8; else score -= 6;
  if (rsi14 < 35) score += 14; else if (rsi14 > 72) score -= 12;
  if (dRet > 0 && volRatio >= 1.2) score += 10;
  if (dd52 <= -15 && dRet > 0) score += 8;
  score = Math.max(10, Math.min(95, Math.round(score)));

  let verdict = '중립 / 방향성 탐색', vColor = '#eab308';
  if (score >= 70) {{ verdict = '매수 타이밍 유리'; vColor = '#10b981'; }}
  else if (score <= 42) {{ verdict = '과열·하락 경계'; vColor = '#ef4444'; }}
  const pat = dRet >= 1.5 && volRatio >= 1.2 ? '거래량 동반 강세 양봉' : (dRet <= -1.5 ? '단기 매도 압력' : '숨 고르기 캔들');

  return {{
    ticker,
    last_date: last.time,
    close: Math.round(last.close * 100) / 100,
    timing_score: score,
    verdict,
    verdict_color: vColor,
    dd52_pct: Math.round(dd52 * 10) / 10,
    vol20_pct: Math.round(vol20Pct * 10) / 10,
    daily: {{
      ret_pct: Math.round(dRet * 100) / 100,
      vol_ratio: Math.round(volRatio * 100) / 100,
      rsi14,
      pattern: pat,
      vs_ma20_pct: Math.round(vsMa20 * 10) / 10,
      vs_ma200_pct: Math.round(vsMa200 * 10) / 10,
    }},
    weekly: {{
      ret_pct: Math.round(wRet * 100) / 100,
      vol_ratio: Math.round(volRatio * 100) / 100,
      rsi14: wRsi,
    }},
  }};
}}

// --- 1. INTERACTIVE TRADINGVIEW PRO CHART (DARK PRO + 4-COLOR MACD + RSI-ADAPTIVE T3) ---
let chart = null, candleSeries = null, volSeries = null, ma20Series = null, ma60Series = null, ma200Series = null;
let t3MainSeries = null, t3SigSeries = null, t3LowerSeries = null, t3CloudSeries = null;
let rsiChart = null, rsiSeries = null;
let macdChart = null, macdLineSeries = null, macdSigSeries = null, macdHistSeries = null;
let lastLoadedCandles = [], lastLoadedT3Map = new Map();
let currentChartTicker = 'QQQ';
let currentTimeframe = '1d';
let showMaLines = localStorage.getItem('qcc_ind_ma') !== '0';
let showT3Lines = localStorage.getItem('qcc_ind_t3') !== '0';
let showRsiPane = localStorage.getItem('qcc_ind_rsi') !== '0';
let showMacdPane = localStorage.getItem('qcc_ind_macd') !== '0';
let isSyncingCharts = false;

function initChart() {{
  const container = document.getElementById('chartContainer');
  if (typeof LightweightCharts === 'undefined') {{
    document.getElementById('chartStatus').textContent = '차트 라이브러리 로딩 실패 (인터넷 연결 확인)';
    return;
  }}
  const ct = getChartThemeOpts();
  const baseOpts = {{
    layout: ct.layout,
    grid: ct.grid,
    crosshair: {{ mode: LightweightCharts.CrosshairMode.Normal }},
    rightPriceScale: {{ borderColor: ct.rightPriceScale.borderColor, minimumWidth: 72, scaleMargins: {{ top: 0.08, bottom: 0.26 }} }},
    timeScale: {{ borderColor: ct.timeScale.borderColor, rightOffset: 10, barSpacing: 8 }},
  }};
  chart = LightweightCharts.createChart(container, {{
    ...baseOpts,
    width: container.clientWidth,
    height: container.clientHeight || 480,
  }});
  const isKrInit = document.body.classList.contains('kr-colors');
  candleSeries = chart.addCandlestickSeries({{
    upColor: isKrInit ? '#f04452' : '#089981',
    downColor: isKrInit ? '#3182f6' : '#f23645',
    borderVisible: false,
    wickUpColor: isKrInit ? '#f04452' : '#089981',
    wickDownColor: isKrInit ? '#3182f6' : '#f23645',
  }});
  volSeries = chart.addHistogramSeries({{
    priceFormat: {{ type: 'volume' }},
    priceScaleId: '',
  }});
  volSeries.priceScale().applyOptions({{ scaleMargins: {{ top: 0.79, bottom: 0.0 }} }});
  ma20Series = chart.addLineSeries({{ color: '#e2b93b', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: false, visible: showMaLines }});
  ma60Series = chart.addLineSeries({{ color: '#5b9bd5', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: false, visible: showMaLines }});
  ma200Series = chart.addLineSeries({{ color: '#d96b83', lineWidth: 1.8, priceLineVisible: false, lastValueVisible: false, visible: showMaLines }});

  // RSI-Adaptive T3 [ChartPrime] overlay series (exact #21b8f3 / #fd761b / translucent cyan cloud)
  t3CloudSeries = chart.addAreaSeries({{
    topColor: 'rgba(33, 201, 243, 0.08)',
    bottomColor: 'rgba(33, 201, 243, 0.00)',
    lineColor: 'rgba(33, 201, 243, 0.45)',
    lineWidth: 1,
    lineStyle: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
    autoscaleInfoProvider: () => null,
    visible: showT3Lines,
  }});
  t3LowerSeries = chart.addLineSeries({{ color: 'rgba(33,201,243,0.45)', lineWidth: 1, lineStyle: 1, priceLineVisible: false, lastValueVisible: false, visible: showT3Lines }});
  t3SigSeries = chart.addLineSeries({{ color: '#21b8f3', lineWidth: 1.2, priceLineVisible: false, lastValueVisible: false, visible: showT3Lines }});
  t3MainSeries = chart.addLineSeries({{ color: '#21b8f3', lineWidth: 1.7, priceLineVisible: false, visible: showT3Lines }});

  // RSI(14) Synchronized Sub-Chart (exact right-axis alignment minimumWidth: 72)
  const rsiEl = document.getElementById('rsiContainer');
  if (rsiEl) {{
    rsiChart = LightweightCharts.createChart(rsiEl, {{
      ...baseOpts,
      rightPriceScale: {{ borderColor: 'rgba(148,163,184,0.14)', minimumWidth: 72, scaleMargins: {{ top: 0.14, bottom: 0.14 }} }},
      timeScale: {{ borderColor: 'rgba(148,163,184,0.14)', visible: false, rightOffset: 10 }},
      width: rsiEl.clientWidth || container.clientWidth,
      height: rsiEl.clientHeight || 115,
    }});
    rsiSeries = rsiChart.addLineSeries({{ color: '#9c7cf4', lineWidth: 1.7, priceLineVisible: false }});
    rsiSeries.createPriceLine({{ price: 70, color: 'rgba(239,83,80,0.5)', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '70' }});
    rsiSeries.createPriceLine({{ price: 30, color: 'rgba(38,166,154,0.5)', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '30' }});
  }}

  // MACD(12,26,9) Synchronized Sub-Chart (4-Color Momentum Histogram + exact right-axis alignment)
  const macdEl = document.getElementById('macdContainer');
  if (macdEl) {{
    macdChart = LightweightCharts.createChart(macdEl, {{
      ...baseOpts,
      rightPriceScale: {{ borderColor: 'rgba(148,163,184,0.14)', minimumWidth: 72, scaleMargins: {{ top: 0.16, bottom: 0.14 }} }},
      timeScale: {{ borderColor: 'rgba(148,163,184,0.14)', visible: true, rightOffset: 10 }},
      width: macdEl.clientWidth || container.clientWidth,
      height: macdEl.clientHeight || 142,
    }});
    macdHistSeries = macdChart.addHistogramSeries({{ priceLineVisible: false }});
    macdLineSeries = macdChart.addLineSeries({{ color: '#2962ff', lineWidth: 1.6, priceLineVisible: false }});
    macdSigSeries = macdChart.addLineSeries({{ color: '#ff6d00', lineWidth: 1.4, priceLineVisible: false }});
    macdLineSeries.createPriceLine({{ price: 0, color: 'rgba(120,123,134,0.5)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: 'Zero' }});
  }}

  // TradingView-style Live OHLCV + Adaptive T3 HUD on hover
  chart.subscribeCrosshairMove((param) => {{
    const hud = document.getElementById('chartHud');
    if (!hud || !lastLoadedCandles.length) return;
    let bar = null;
    if (param && param.time && param.seriesData) {{
      bar = param.seriesData.get(candleSeries);
    }}
    if (!bar) bar = lastLoadedCandles[lastLoadedCandles.length - 1];
    if (!bar) return;
    const chg = bar.open ? ((bar.close - bar.open) / bar.open) * 100 : 0;
    const cls = chg >= 0 ? 'up' : 'dn';
    const t3v = lastLoadedT3Map.get(bar.time);
    const t3Txt = t3v != null ? ` &nbsp;·&nbsp; <span style="color:#21b8f3;">T3 ${{t3v}}</span>` : '';
    hud.innerHTML = `<b>${{currentChartTicker}}</b> <span class="muted">${{bar.time}}</span> &nbsp; 시 <b>${{bar.open}}</b> 고 <b>${{bar.high}}</b> 저 <b>${{bar.low}}</b> 종 <span class="${{cls}}">${{bar.close}} (${{chg >= 0 ? '+' : ''}}${{chg.toFixed(2)}}%)</span>${{t3Txt}}`;
  }});

  // Apply persisted toggle UI states
  const syncBtnState = (id, on) => {{ const b = document.getElementById(id); if (b) b.classList.toggle('active', on); }};
  syncBtnState('btnRsi', showRsiPane);
  syncBtnState('btnMacd', showMacdPane);
  const eyeMa = document.getElementById('eyeMa'); if (eyeMa) eyeMa.classList.toggle('off', !showMaLines);
  const maLr = document.getElementById('maLegRow'); if (maLr) maLr.classList.toggle('tv-leg-off', !showMaLines);
  const eyeT3 = document.getElementById('eyeT3'); if (eyeT3) eyeT3.classList.toggle('off', !showT3Lines);
  const t3Lr = document.getElementById('t3LegRow'); if (t3Lr) t3Lr.classList.toggle('tv-leg-off', !showT3Lines);
  const t3Fb = document.getElementById('t3FloatBox'); if (t3Fb) t3Fb.style.display = showT3Lines ? 'block' : 'none';
  const rw = document.getElementById('rsiWrap'); if (rw) rw.style.display = showRsiPane ? 'block' : 'none';
  const mw = document.getElementById('macdWrap'); if (mw) mw.style.display = showMacdPane ? 'block' : 'none';
  syncTimeAxisVisibility();

  // Sync zoom & pan from main chart -> RSI & MACD + redraw drawing canvas
  chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {{
    if (isSyncingCharts || !range) return;
    isSyncingCharts = true;
    try {{
      if (rsiChart) rsiChart.timeScale().setVisibleLogicalRange(range);
      if (macdChart) macdChart.timeScale().setVisibleLogicalRange(range);
    }} catch (e) {{}}
    isSyncingCharts = false;
    requestDrawRender();
  }});

  initDrawingEngine();
  window.addEventListener('resize', resizeAllCharts);
}}

function syncTimeAxisVisibility() {{
  if (chart) chart.timeScale().applyOptions({{ visible: !showRsiPane && !showMacdPane }});
  if (rsiChart) rsiChart.timeScale().applyOptions({{ visible: showRsiPane && !showMacdPane }});
  if (macdChart) macdChart.timeScale().applyOptions({{ visible: showMacdPane }});
}}

function resizeAllCharts() {{
  const c = document.getElementById('chartContainer');
  if (!c || c.clientWidth <= 0) return;
  const w = c.clientWidth;
  if (chart) chart.applyOptions({{ width: w, height: c.clientHeight || 530 }});
  const rEl = document.getElementById('rsiContainer');
  if (rsiChart && rEl && showRsiPane) rsiChart.applyOptions({{ width: w, height: rEl.clientHeight || 115 }});
  const mEl = document.getElementById('macdContainer');
  if (macdChart && mEl && showMacdPane) macdChart.applyOptions({{ width: w, height: mEl.clientHeight || 142 }});
  requestDrawRender();
}}

function setTimeframe(tf, btnEl) {{
  currentTimeframe = tf;
  document.querySelectorAll('#tfBtns .tf-btn').forEach(b => b.classList.remove('active'));
  if (btnEl) btnEl.classList.add('active');
  loadChart(currentChartTicker, null, true);
}}

function toggleIndicator(which) {{
  if (which === 'ma') {{
    showMaLines = !showMaLines;
    try {{ localStorage.setItem('qcc_ind_ma', showMaLines ? '1' : '0'); }} catch (e) {{}}
    [ma20Series, ma60Series, ma200Series].forEach(s => {{ if (s) s.applyOptions({{ visible: showMaLines }}); }});
    const em = document.getElementById('eyeMa'); if (em) em.classList.toggle('off', !showMaLines);
    const lr = document.getElementById('maLegRow'); if (lr) lr.classList.toggle('tv-leg-off', !showMaLines);
  }} else if (which === 't3') {{
    showT3Lines = !showT3Lines;
    try {{ localStorage.setItem('qcc_ind_t3', showT3Lines ? '1' : '0'); }} catch (e) {{}}
    [t3MainSeries, t3SigSeries, t3CloudSeries, t3LowerSeries].forEach(s => {{ if (s) s.applyOptions({{ visible: showT3Lines }}); }});
    if (t3MainSeries && !showT3Lines) t3MainSeries.setMarkers([]);
    const lb = document.getElementById('t3LenBadge'); if (lb) lb.style.display = showT3Lines ? 'inline-block' : 'none';
    const et = document.getElementById('eyeT3'); if (et) et.classList.toggle('off', !showT3Lines);
    const tr = document.getElementById('t3LegRow'); if (tr) tr.classList.toggle('tv-leg-off', !showT3Lines);
    const fb = document.getElementById('t3FloatBox'); if (fb) fb.style.display = showT3Lines ? 'block' : 'none';
  }} else if (which === 'rsi') {{
    showRsiPane = !showRsiPane;
    try {{ localStorage.setItem('qcc_ind_rsi', showRsiPane ? '1' : '0'); }} catch (e) {{}}
    const w = document.getElementById('rsiWrap');
    const b = document.getElementById('btnRsi');
    if (w) w.style.display = showRsiPane ? 'block' : 'none';
    if (b) b.classList.toggle('active', showRsiPane);
    syncTimeAxisVisibility();
  }} else if (which === 'macd') {{
    showMacdPane = !showMacdPane;
    try {{ localStorage.setItem('qcc_ind_macd', showMacdPane ? '1' : '0'); }} catch (e) {{}}
    const w = document.getElementById('macdWrap');
    const b = document.getElementById('btnMacd');
    if (w) w.style.display = showMacdPane ? 'block' : 'none';
    if (b) b.classList.toggle('active', showMacdPane);
    syncTimeAxisVisibility();
  }}
  setTimeout(resizeAllCharts, 40);
}}

function updateChartAICommentary(ticker, tf, candles, volumes, rsiData, macdData, t3Data) {{
  const sumEl = document.getElementById('chartAiSummary');
  const detEl = document.getElementById('chartAiDetail');
  if (!sumEl || !detEl || !candles || candles.length < 15) return;

  const tfInfo = {{
    '1d': {{ name: '일봉', horizon: '단기 · 며칠~2주', barWord: '오늘' }},
    '1wk': {{ name: '주봉', horizon: '중기 · 1~3개월', barWord: '이번 주' }},
    '1mo': {{ name: '월봉', horizon: '장기 · 6개월~수년', barWord: '이번 달' }},
  }}[tf] || {{ name: '일봉', horizon: '단기', barWord: '최근' }};

  const last = candles[candles.length - 1];
  const prev = candles[candles.length - 2] || last;
  const retPct = prev.close ? ((last.close / prev.close) - 1) * 100 : 0;
  const retCls = retPct >= 0 ? 'up' : 'dn';

  // Volume ratio vs 20-bar average
  const vArr = (volumes || []).map(x => x.value || 0);
  const vWin = vArr.slice(-21, -1);
  const vAvg = vWin.length ? vWin.reduce((a, b) => a + b, 0) / vWin.length : 0;
  const vLast = vArr.length ? vArr[vArr.length - 1] : 0;
  const vRatio = vAvg > 0 ? vLast / vAvg : 1.0;

  // RSI
  let rsiVal = 50;
  for (let i = rsiData.length - 1; i >= 0; i--) {{
    if (rsiData[i] && rsiData[i].value != null) {{ rsiVal = rsiData[i].value; break; }}
  }}

  // Adaptive T3 trend
  const t3Last = t3Data.main && t3Data.main.length ? t3Data.main[t3Data.main.length - 1] : null;
  const t3Bull = t3Last ? (t3Last.color === '#21b8f3') : (retPct >= 0);
  const aboveT3 = t3Last ? (last.close >= t3Last.value) : true;

  // MACD 4-color state
  const hVals = (macdData.hist || []).filter(x => x && x.value != null).map(x => x.value);
  const hNow = hVals.length ? hVals[hVals.length - 1] : 0;
  const hPrev = hVals.length >= 2 ? hVals[hVals.length - 2] : hNow;
  let macdState = '중립', macdCls = 'neu', macdHint = '방향 탐색 중';
  if (hPrev <= 0 && hNow > 0) {{ macdState = '0선 상향돌파'; macdCls = 'up'; macdHint = '상승 전환 신호 발생'; }}
  else if (hPrev >= 0 && hNow < 0) {{ macdState = '0선 하향돌파'; macdCls = 'dn'; macdHint = '하락 전환 경계'; }}
  else if (hNow >= 0 && hNow > hPrev) {{ macdState = '상승 가속(청록)'; macdCls = 'up'; macdHint = '매수 힘이 커지는 구간'; }}
  else if (hNow >= 0 && hNow <= hPrev) {{ macdState = '상승 둔화(민트)'; macdCls = 'neu'; macdHint = '단기 숨고르기·고점 주의'; }}
  else if (hNow < 0 && hNow > hPrev) {{ macdState = '하락 소진(분홍)'; macdCls = 'up'; macdHint = '매도 힘 빠지며 바닥 다지기'; }}
  else {{ macdState = '하락 가속(빨강)'; macdCls = 'dn'; macdHint = '하락 압력이 커지는 구간'; }}

  // Plain-Korean 1-line synthesis tailored to Daily/Weekly/Monthly!
  let oneLine = '';
  if (t3Bull && aboveT3 && hNow >= 0) {{
    oneLine = rsiVal >= 70
      ? `<span class="up">강한 상승 추세</span>이나 RSI(${{rsiVal.toFixed(0)}})가 <span class="dn">과열권</span>이라 추격 매수보다 눌림목 대기가 유리해요.`
      : `추세(T3)와 MACD 모두 <span class="up">건강한 상승 흐름</span>이에요. ${{vRatio >= 1.1 ? '거래량도 탄탄히 받쳐주고 있습니다.' : '다만 거래량이 차분해 분할 접근이 좋습니다.'}}`;
  }} else if (!t3Bull && hNow < 0 && hNow > hPrev) {{
    oneLine = `추세(T3)는 아직 <span class="dn">조정 구간</span>이지만, MACD가 <span class="up">하락 소진(분홍)</span>으로 돌아서며 바닥을 다지는 중이에요.`;
  }} else if (!t3Bull && !aboveT3) {{
    oneLine = rsiVal <= 33
      ? `<span class="dn">약세 하락 구간</span>이나 RSI(${{rsiVal.toFixed(0)}})가 <span class="up">과매도 바닥권</span>이라 성급한 투매는 주의하세요.`
      : `추세(T3)와 가격이 모두 <span class="dn">하락 우세 구간</span>입니다. 서둘러 잡기보다 반등 확인 후 천천히 접근하세요.`;
  }} else if (t3Bull && !aboveT3) {{
    oneLine = `큰 추세(T3)는 <span class="up">상승</span>이지만 현재 가격이 T3 아래로 눌린 <span class="neu">조정·되돌림 구간</span>이에요. 지지 여부를 지켜보세요.`;
  }} else {{
    oneLine = `<span class="neu">방향 탐색(혼조) 구간</span>이에요. ${{macdHint}} 흐름을 확인하며 분할 대응이 안전합니다.`;
  }}

  const candleDesc = retPct >= 1.5 ? '강한 양봉 상승' : (retPct > 0 ? '완만한 양봉' : (retPct <= -1.5 ? '강한 음봉 압력' : '소폭 조정 음봉'));
  const volDesc = vRatio >= 1.4 ? `<span class="up">${{vRatio.toFixed(2)}}배 (활발한 수급)</span>` : (vRatio <= 0.75 ? `<span class="neu">${{vRatio.toFixed(2)}}배 (거래 한산·힘 약함)</span>` : `<b>${{vRatio.toFixed(2)}}배 (평소 수준)</b>`);
  const rsiDesc = rsiVal >= 70 ? `<span class="dn">${{rsiVal.toFixed(1)}} (과열 주의)</span>` : (rsiVal <= 32 ? `<span class="up">${{rsiVal.toFixed(1)}} (과매도 바닥권)</span>` : `<b>${{rsiVal.toFixed(1)}} (보통)</b>`);

  let brainCrossNote = '';
  if (BRAIN_CTX.cb_count >= 2) {{
    brainCrossNote = `<span class="dn">🚨 거시 경보 ${{BRAIN_CTX.cb_count}}개 — 돌파 추격 금지!</span>`;
  }} else if (BRAIN_CTX.cb_count === 1 || BRAIN_CTX.trap_prob >= 40) {{
    brainCrossNote = `<span class="neu">⚠️ 통합 두뇌 주의(함정 ${{BRAIN_CTX.trap_prob}}%) — 눌림 지지 확인 우선.</span>`;
  }} else if (BRAIN_CTX.ace_5d_prob >= 56) {{
    brainCrossNote = `<span class="up">🟢 통합 두뇌 우호(5일상승 ${{BRAIN_CTX.ace_5d_prob}}%)</span>`;
  }} else {{
    brainCrossNote = `<span class="muted">🧠 통합 두뇌 참고(5일상승 ${{BRAIN_CTX.ace_5d_prob}}%)</span>`;
  }}

  sumEl.innerHTML = `<span>🤖 <b>AI ${{tfInfo.name}}(${{tfInfo.horizon}}) 해설:</b> ${{oneLine}} &nbsp;·&nbsp; ${{brainCrossNote}}</span>`;
  detEl.innerHTML = `
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">① 캔들 · Adaptive T3 추세</div>
      <div>${{tfInfo.barWord}} <span class="${{retCls}}">${{retPct >= 0 ? '▲ +' : '▼ '}}${{retPct.toFixed(2)}}%</span> (${{candleDesc}})</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">T3 추세: <span class="${{t3Bull ? 'up' : 'dn'}}">${{t3Bull ? '상승(시안)' : '하락(주황)'}}</span> · 현재가 T3 ${{aboveT3 ? '위' : '아래'}}</div>
    </div>
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">② 거래량 (수급 힘)</div>
      <div>20봉 평균 대비 ${{volDesc}}</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${{vRatio >= 1.2 ? '의미 있는 자금이 실린 움직임' : '거래량이 적어 가짜 반등·흔들림 주의'}}</div>
    </div>
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">③ RSI · MACD 타이밍</div>
      <div>RSI ${{rsiDesc}} · MACD <span class="${{macdCls}}">${{macdState}}</span></div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${{macdHint}} (Adaptive Len ${{t3Data.lastLen || '-'}})</div>
    </div>
    <div class="chart-ai-item" style="border-color:rgba(133,134,255,0.28);">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">④ 통합 AI 두뇌 교차 검증 (Gen ${{BRAIN_CTX.evo_gen}})</div>
      <div>${{brainCrossNote}}</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">거시: <b>${{escapeHtml(BRAIN_CTX.macro_regime)}}</b> · 오답보정 ${{BRAIN_CTX.confidence_factor_pct}}%</div>
    </div>
  `;
}}

async function loadChart(ticker, btnEl, keepScroll = false) {{
  if (!chart) initChart();
  currentChartTicker = ticker;
  if (btnEl) {{
    document.querySelectorAll('#chartBtns button').forEach(b => b.classList.remove('active'));
    btnEl.classList.add('active');
  }}
  const tfMeta = {{
    '1d': {{ label: '일봉 (2년)', range: '2y', interval: '1d' }},
    '1wk': {{ label: '주봉 (5년)', range: '5y', interval: '1wk' }},
    '1mo': {{ label: '월봉 (장기)', range: 'max', interval: '1mo' }},
  }}[currentTimeframe] || {{ label: '일봉 (2년)', range: '2y', interval: '1d' }};
  document.getElementById('chartTitle').textContent = `📊 ${{ticker}} ${{tfMeta.label}} 캔들차트`;
  document.getElementById('chartStatus').textContent = '⏳ 차트 불러오는 중...';
  try {{
    let d = null;
    if (IS_VERCEL || LIVE_RELAY_BASE) {{
      const live = await fetchLiveYahooChart(ticker, tfMeta.range, tfMeta.interval);
      if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
    }}
    if (!d && IS_LOCAL_SERVER) {{
      const r = await fetch(`${{API_BASE}}/api/ohlcv?ticker=${{encodeURIComponent(ticker)}}`);
      if (r.ok) d = await r.json();
    }}
    if (!d) {{
      const r = await fetch(`static_api/ohlcv_${{encodeURIComponent(ticker)}}.json`);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      d = await r.json();
    }}
    if (d.error) throw new Error(d.error);

    let candles = d.candles, volumes = d.volumes;
    if (currentTimeframe !== '1d' && candles.length > 60) {{
      const d0 = new Date(candles[0].time), d1 = new Date(candles[1].time);
      const dayGap = (d1 - d0) / 86400000;
      if (dayGap <= 4) {{
        const agg = aggregateCandles(candles, volumes, currentTimeframe);
        candles = agg.candles;
        volumes = agg.volumes;
      }}
    }}
    const ma20 = calcMA(candles, 20);
    const ma60 = calcMA(candles, 60);
    const ma200 = calcMA(candles, 200);
    const rsiData = calcRSISeries(candles, 14);
    const macdData = calcMACDSeries(candles, 12, 26, 9);
    const t3Data = calcRSIAdaptiveT3(candles, 14, 5, 50, 0.7, 100);

    lastLoadedCandles = candles;
    lastLoadedT3Map = new Map(t3Data.main.map(x => [x.time, x.value]));
    candleTimeToIdx = new Map(candles.map((c, i) => [c.time, i]));
    candleSeries.setData(candles);
    volSeries.setData(volumes);
    ma20Series.setData(ma20);
    ma60Series.setData(ma60);
    ma200Series.setData(ma200);
    if (t3MainSeries) {{
      t3MainSeries.setData(t3Data.main);
      t3MainSeries.setMarkers(showT3Lines ? t3Data.markers : []);
      t3SigSeries.setData(t3Data.sig);
      if (t3CloudSeries) t3CloudSeries.setData(t3Data.upper);
      t3LowerSeries.setData(t3Data.lower);
    }}
    const symInp = document.getElementById('tvSymInput');
    if (symInp) symInp.value = d.ticker || ticker;
    document.querySelectorAll('.tv-wl-item').forEach(el => el.classList.toggle('active', el.dataset.ticker === (d.ticker || ticker)));
    const hud = document.getElementById('chartHud');
    if (hud && candles.length) {{
      const lb0 = candles[candles.length - 1];
      const chg0 = lb0.open ? ((lb0.close - lb0.open) / lb0.open) * 100 : 0;
      const cls0 = chg0 >= 0 ? 'up' : 'dn';
      const t3v0 = lastLoadedT3Map.get(lb0.time);
      hud.innerHTML = `<b>${{d.ticker}}</b> <span class="muted">${{lb0.time}}</span> &nbsp; 시 <b>${{lb0.open}}</b> 고 <b>${{lb0.high}}</b> 저 <b>${{lb0.low}}</b> 종 <span class="${{cls0}}">${{lb0.close}} (${{chg0 >= 0 ? '+' : ''}}${{chg0.toFixed(2)}}%)</span>${{t3v0 != null ? ` &nbsp;·&nbsp; <span style="color:#21b8f3;">T3 ${{t3v0}}</span>` : ''}}`;
      const t3lv = document.getElementById('t3LegVal');
      if (t3lv) t3lv.textContent = t3v0 != null ? String(t3v0) : '-';
      updateTvSelectedCard(d.ticker || ticker, candles, volumes, rsiData, t3Data);
    }}
    const lb = document.getElementById('t3LenBadge');
    const lVal = t3Data.lastLen != null ? t3Data.lastLen : '-';
    if (lb) lb.textContent = `Len: ${{lVal}}`;
    const fl = document.getElementById('t3FloatLen');
    if (fl) fl.textContent = String(lVal);
    if (rsiSeries) rsiSeries.setData(rsiData);
    if (macdLineSeries && macdSigSeries && macdHistSeries) {{
      macdLineSeries.setData(macdData.macd);
      macdSigSeries.setData(macdData.signal);
      macdHistSeries.setData(macdData.hist);
      const ml = document.getElementById('macdLbl');
      if (ml) ml.innerHTML = `📊 <b>MACD(12, 26, 9)</b> · <span style="color:#26a69a;">■가속</span> <span style="color:#b2dfdb;">■둔화</span> / <span style="color:#ff5252;">■하락가속</span> <span style="color:#ffcdd2;">■하락소진</span> ${{macdData.alertTxt || ''}}`;
    }}
    updateChartAICommentary(d.ticker || ticker, currentTimeframe, candles, volumes, rsiData, macdData, t3Data);
    chart.timeScale().fitContent();
    const vr = chart.timeScale().getVisibleLogicalRange();
    if (vr) {{
      if (rsiChart) rsiChart.timeScale().setVisibleLogicalRange(vr);
      if (macdChart) macdChart.timeScale().setVisibleLogicalRange(vr);
    }}
    activeDrawDraft = null;
    selectedDrawingId = null;
    updateDrawSelectionBar();
    updateDrawSyncBadge();
    requestDrawRender();
    refreshAllCompareOverlays();
    document.getElementById('chartStatus').textContent = `✅ ${{d.ticker}} ${{tfMeta.label}} (${{candles.length}}봉)`;
    if (!btnEl && !keepScroll) document.getElementById('chartContainer').scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  }} catch (err) {{
    document.getElementById('chartStatus').innerHTML = IS_LOCAL_SERVER || IS_VERCEL || LIVE_RELAY_BASE
      ? '<span style="color:#ef5350;">⚠️ 해당 티커의 차트 데이터를 찾지 못했습니다. 티커 철자를 확인해 주세요.</span>'
      : '<span style="color:#e5a93c;">ℹ️ 정적 공유 모드에서는 기본 26종목 차트가 지원됩니다.</span>';
  }}
}}

// --- 1B. PATCH v3.2 TRADINGVIEW PRO DRAWING ENGINE + COMPARE OVERLAYS + SUPABASE SYNC ---
const DRAW_STORAGE_KEY = 'qcc_chart_drawings_v1';
const DRAW_PALETTE = ['#21b8f3', '#facc15', '#26a69a', '#ef5350', '#a855f7', '#e8edf5'];
const CMP_PALETTE = ['#f59e0b', '#a855f7', '#10b981', '#ec4899', '#38bdf8'];
const FIB_LEVELS = [
  {{ r: 0, col: '#94a3b8', fill: 'rgba(148,163,184,0.06)' }},
  {{ r: 0.236, col: '#ef5350', fill: 'rgba(239,83,80,0.06)' }},
  {{ r: 0.382, col: '#f59e0b', fill: 'rgba(245,158,11,0.07)' }},
  {{ r: 0.5, col: '#26a69a', fill: 'rgba(38,166,154,0.08)' }},
  {{ r: 0.618, col: '#21b8f3', fill: 'rgba(33,184,243,0.09)' }},
  {{ r: 0.786, col: '#6365ff', fill: 'rgba(99,101,255,0.07)' }},
  {{ r: 1, col: '#94a3b8', fill: 'rgba(148,163,184,0.04)' }},
];
const DRAW_TOOL_NAMES = {{
  select: '선택', trend: '추세선', ray: '연장선', hline: '수평선',
  fib: '피보나치', rect: '박스', text: '메모', measure: '측정자'
}};

let candleTimeToIdx = new Map();
let allDrawingsMap = {{}};
try {{
  const parsedDraw = JSON.parse(localStorage.getItem(DRAW_STORAGE_KEY) || '{{}}');
  if (parsedDraw && typeof parsedDraw === 'object') allDrawingsMap = parsedDraw;
}} catch (e) {{}}
let drawUndoStack = {{}};
let drawRedoStack = {{}};
let drawTool = 'select';
let drawColorIdx = 0;
let drawColor = DRAW_PALETTE[0];
let magnetEnabled = localStorage.getItem('qcc_draw_magnet') !== '0';
let drawingsVisible = true;
let activeDrawDraft = null;
let selectedDrawingId = null;
let drawHoverCoord = null;
let drawHoverPoint = null;
let drawHoverSnap = false;
let draggingHandle = null; // {{ id, part: 'p1'|'p2' }}
let drawRafId = null;
let drawCloudTimer = null;
let drawEngineInitialized = false;
let compareSeriesMap = new Map();

function getDrawKey(tk = currentChartTicker, tf = currentTimeframe) {{ return `${{tk}}__${{tf}}`; }}
function getDrawingsForKey(key = getDrawKey()) {{
  if (!Array.isArray(allDrawingsMap[key])) allDrawingsMap[key] = [];
  return allDrawingsMap[key];
}}
function formatChartPrice(p) {{
  if (p == null || !isFinite(p)) return '';
  if (String(currentChartTicker).endsWith('.KS') || String(currentChartTicker).endsWith('.KQ')) {{
    return Math.round(p).toLocaleString('ko-KR');
  }}
  return Math.abs(p) < 2 ? p.toFixed(4) : p.toFixed(2);
}}
function hexToRgba(hex, alpha) {{
  const h = String(hex || '#21b8f3').replace('#', '');
  const full = h.length === 3 ? h.split('').map(x => x + x).join('') : h;
  const n = parseInt(full, 16);
  const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  return `rgba(${{r}},${{g}},${{b}},${{alpha}})`;
}}

function pushUndoSnapshot(key) {{
  if (!drawUndoStack[key]) drawUndoStack[key] = [];
  drawUndoStack[key].push(JSON.stringify(getDrawingsForKey(key)));
  if (drawUndoStack[key].length > 30) drawUndoStack[key].shift();
  drawRedoStack[key] = [];
}}

function updateDrawSyncBadge(statusOverride) {{
  const badge = document.getElementById('drawSyncBadge');
  if (!badge) return;
  const cnt = getDrawingsForKey().length;
  const cntTxt = cnt > 0 ? ` (${{cnt}}개)` : '';
  if (statusOverride) {{
    badge.innerHTML = statusOverride;
    return;
  }}
  if (sbClient && sbUser) {{
    badge.innerHTML = `☁️ <span class="up">클라우드 동기화</span>${{cntTxt}}`;
  }} else {{
    badge.innerHTML = `💾 로컬 저장${{cntTxt}}`;
  }}
}}

function saveDrawingsForKey(key = getDrawKey()) {{
  try {{ localStorage.setItem(DRAW_STORAGE_KEY, JSON.stringify(allDrawingsMap)); }} catch (e) {{}}
  updateDrawSyncBadge();
  if (sbClient && sbUser) {{
    const [symbol, timeframe] = key.split('__');
    const payload = getDrawingsForKey(key);
    clearTimeout(drawCloudTimer);
    drawCloudTimer = setTimeout(async () => {{
      try {{
        const {{ error }} = await sbClient.from('user_chart_drawings').upsert({{
          user_id: sbUser.id,
          symbol,
          timeframe,
          drawings: payload,
          updated_at: new Date().toISOString(),
        }}, {{ onConflict: 'user_id,symbol,timeframe' }});
        if (!error) updateDrawSyncBadge(`☁️ <span class="up">클라우드 저장됨</span>${{payload.length ? ` (${{payload.length}}개)` : ''}}`);
        else updateDrawSyncBadge('⚠️ 동기화 지연 (로컬 보관)');
      }} catch (e) {{
        updateDrawSyncBadge('⚠️ 동기화 지연 (로컬 보관)');
      }}
    }}, 450);
  }}
}}

async function syncDrawingsFromSupabase() {{
  if (!sbClient || !sbUser) {{ updateDrawSyncBadge(); return; }}
  try {{
    const {{ data, error }} = await sbClient
      .from('user_chart_drawings')
      .select('symbol, timeframe, drawings')
      .eq('user_id', sbUser.id);
    if (error) return;
    const cloudKeys = new Set();
    if (Array.isArray(data)) {{
      data.forEach(row => {{
        const k = `${{row.symbol}}__${{row.timeframe}}`;
        cloudKeys.add(k);
        if (Array.isArray(row.drawings)) allDrawingsMap[k] = row.drawings;
      }});
    }}
    // Upload local-only drawings created before login so nothing is lost
    const localUpserts = [];
    Object.keys(allDrawingsMap).forEach(k => {{
      if (!cloudKeys.has(k) && Array.isArray(allDrawingsMap[k]) && allDrawingsMap[k].length > 0) {{
        const [symbol, timeframe] = k.split('__');
        if (symbol && timeframe) {{
          localUpserts.push({{
            user_id: sbUser.id,
            symbol,
            timeframe,
            drawings: allDrawingsMap[k],
            updated_at: new Date().toISOString(),
          }});
        }}
      }}
    }});
    if (localUpserts.length > 0) {{
      await sbClient.from('user_chart_drawings').upsert(localUpserts, {{ onConflict: 'user_id,symbol,timeframe' }});
    }}
    try {{ localStorage.setItem(DRAW_STORAGE_KEY, JSON.stringify(allDrawingsMap)); }} catch (e) {{}}
    updateDrawSyncBadge();
    requestDrawRender();
    renderRrReviewBoard(false);
  }} catch (e) {{}}
}}

function setDrawTool(tool) {{
  drawTool = tool;
  activeDrawDraft = null;
  document.querySelectorAll('#drawRail [data-tool]').forEach(b => b.classList.toggle('active', b.dataset.tool === tool));
  const cv = document.getElementById('drawCanvas');
  if (cv) {{
    cv.classList.toggle('drawing-active', tool !== 'select');
    if (tool !== 'select') cv.classList.remove('hover-handle');
  }}
  if (tool !== 'select') {{
    selectedDrawingId = null;
    updateDrawSelectionBar();
  }}
  requestDrawRender();
}}

function cycleDrawColor() {{
  drawColorIdx = (drawColorIdx + 1) % DRAW_PALETTE.length;
  drawColor = DRAW_PALETTE[drawColorIdx];
  const dot = document.getElementById('drawColorDot');
  if (dot) dot.style.background = drawColor;
  if (selectedDrawingId) recolorSelectedDrawing(drawColor);
}}

function toggleMagnetMode() {{
  magnetEnabled = !magnetEnabled;
  try {{ localStorage.setItem('qcc_draw_magnet', magnetEnabled ? '1' : '0'); }} catch (e) {{}}
  const b = document.getElementById('btnMagnet');
  if (b) b.classList.toggle('magnet-on', magnetEnabled);
}}

function toggleDrawVisibility() {{
  drawingsVisible = !drawingsVisible;
  const b = document.getElementById('btnHideDraw');
  if (b) b.style.opacity = drawingsVisible ? '1' : '0.4';
  requestDrawRender();
}}

function undoDrawing() {{
  const key = getDrawKey();
  const stack = drawUndoStack[key];
  if (!stack || !stack.length) return;
  if (!drawRedoStack[key]) drawRedoStack[key] = [];
  drawRedoStack[key].push(JSON.stringify(getDrawingsForKey(key)));
  allDrawingsMap[key] = JSON.parse(stack.pop());
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}}

function redoDrawing() {{
  const key = getDrawKey();
  const stack = drawRedoStack[key];
  if (!stack || !stack.length) return;
  if (!drawUndoStack[key]) drawUndoStack[key] = [];
  drawUndoStack[key].push(JSON.stringify(getDrawingsForKey(key)));
  allDrawingsMap[key] = JSON.parse(stack.pop());
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}}

function clearCurrentDrawings() {{
  const key = getDrawKey();
  const list = getDrawingsForKey(key);
  if (!list.length) return;
  if (!confirm(`${{currentChartTicker}} (${{currentTimeframe}})의 작도 ${{list.length}}개를 모두 삭제할까요?`)) return;
  pushUndoSnapshot(key);
  allDrawingsMap[key] = [];
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}}

function updateDrawSelectionBar() {{
  const bar = document.getElementById('drawSelBar');
  const lbl = document.getElementById('drawSelLbl');
  if (!bar) return;
  if (!selectedDrawingId) {{ bar.classList.remove('open'); return; }}
  const d = getDrawingsForKey().find(x => x.id === selectedDrawingId);
  if (!d) {{ selectedDrawingId = null; bar.classList.remove('open'); return; }}
  if (lbl) lbl.textContent = DRAW_TOOL_NAMES[d.type] || '작도';
  bar.classList.add('open');
}}

function recolorSelectedDrawing(hex) {{
  if (!selectedDrawingId) return;
  const key = getDrawKey();
  const d = getDrawingsForKey(key).find(x => x.id === selectedDrawingId);
  if (!d) return;
  pushUndoSnapshot(key);
  d.color = hex;
  saveDrawingsForKey(key);
  requestDrawRender();
}}

function deleteSelectedDrawing() {{
  if (!selectedDrawingId) return;
  const key = getDrawKey();
  pushUndoSnapshot(key);
  allDrawingsMap[key] = getDrawingsForKey(key).filter(x => x.id !== selectedDrawingId);
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}}

function resolvePointLogical(pt) {{
  if (!pt || !lastLoadedCandles.length) return 0;
  let idx = candleTimeToIdx.get(pt.time);
  if (idx == null) {{
    // Binary search nearest candle date
    let lo = 0, hi = lastLoadedCandles.length - 1;
    while (lo < hi) {{
      const mid = (lo + hi) >> 1;
      if (lastLoadedCandles[mid].time < pt.time) lo = mid + 1;
      else hi = mid;
    }}
    idx = lo;
  }}
  return idx + (Number(pt.futureBars) || 0);
}}

function pointToCoord(pt) {{
  if (!chart || !candleSeries || !pt || !lastLoadedCandles.length) return null;
  let x = null;
  const logical = resolvePointLogical(pt);
  if (!pt.futureBars) {{
    try {{ x = chart.timeScale().timeToCoordinate(pt.time); }} catch (e) {{}}
  }}
  if (x == null) x = chart.timeScale().logicalToCoordinate(logical);
  const y = candleSeries.priceToCoordinate(pt.price);
  if (x == null || y == null) return null;
  return {{ x, y, logical }};
}}

function coordToPoint(x, y, applyMagnet = true) {{
  if (!chart || !candleSeries || !lastLoadedCandles.length) return null;
  const rawLog = chart.timeScale().coordinateToLogical(x);
  let price = candleSeries.coordinateToPrice(y);
  if (rawLog == null || price == null) return null;
  const n = lastLoadedCandles.length;
  const bi = Math.round(rawLog);
  let time, futureBars = 0, snapped = false, snapKind = '', snapX = x, snapY = y;
  if (magnetEnabled && applyMagnet && n > 0) {{
    const lo = Math.max(0, bi - 2);
    const hi = Math.min(n - 1, bi + 2);
    let bestScore = 56, bestBar = null, bestVal = price, bestKind = '', bestBx = x, bestCy = y;
    for (let i = lo; i <= hi; i++) {{
      const bar = lastLoadedCandles[i];
      let bx = null;
      try {{ bx = chart.timeScale().timeToCoordinate(bar.time); }} catch (e) {{}}
      if (bx == null) bx = chart.timeScale().logicalToCoordinate(i);
      if (bx == null || Math.abs(bx - x) > 26) continue;
      const verts = [
        {{ k: 'H', v: bar.high, w: 0.78 }},
        {{ k: 'L', v: bar.low, w: 0.78 }},
        {{ k: 'O', v: bar.open, w: 1.0 }},
        {{ k: 'C', v: bar.close, w: 1.0 }},
      ];
      for (const item of verts) {{
        const cy = candleSeries.priceToCoordinate(item.v);
        if (cy == null) continue;
        const sc = Math.hypot(bx - x, cy - y) * item.w;
        if (sc < bestScore) {{
          bestScore = sc;
          bestBar = bar;
          bestVal = item.v;
          bestKind = item.k;
          bestBx = bx;
          bestCy = cy;
        }}
      }}
    }}
    if (bestBar) {{
      return {{
        time: bestBar.time,
        futureBars: 0,
        price: Number(bestVal),
        snapped: true,
        snapKind: bestKind,
        snapX: bestBx,
        snapY: bestCy,
      }};
    }}
  }}
  if (bi >= 0 && bi < n) {{
    time = lastLoadedCandles[bi].time;
  }} else if (bi >= n) {{
    time = lastLoadedCandles[n - 1].time;
    futureBars = bi - (n - 1);
  }} else {{
    time = lastLoadedCandles[0].time;
    futureBars = bi;
  }}
  return {{ time, futureBars, price: Number(price), snapped, snapKind, snapX, snapY }};
}}

function distPointToSeg(px, py, x1, y1, x2, y2) {{
  const dx = x2 - x1, dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return Math.hypot(px - x1, py - y1);
  let t = ((px - x1) * dx + (py - y1) * dy) / len2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}}

function hitTestHandle(px, py) {{
  if (!selectedDrawingId || !drawingsVisible) return null;
  const d = getDrawingsForKey().find(x => x.id === selectedDrawingId);
  if (!d) return null;
  const c1 = pointToCoord(d.p1);
  if (c1 && Math.hypot(px - c1.x, py - c1.y) <= 10 && d.type !== 'hline') return {{ id: d.id, part: 'p1' }};
  if (d.p2 && d.type !== 'hline' && d.type !== 'text') {{
    const c2 = pointToCoord(d.p2);
    if (c2 && Math.hypot(px - c2.x, py - c2.y) <= 10) return {{ id: d.id, part: 'p2' }};
  }}
  if (d.type === 'hline' && c1 && Math.abs(py - c1.y) <= 8) return {{ id: d.id, part: 'p1' }};
  return null;
}}

function hitTestDrawing(px, py) {{
  if (!drawingsVisible) return null;
  const list = getDrawingsForKey();
  const cEl = document.getElementById('chartContainer');
  const plotW = (cEl ? cEl.clientWidth : 600) - 72;
  for (let i = list.length - 1; i >= 0; i--) {{
    const d = list[i];
    const c1 = pointToCoord(d.p1);
    if (!c1) continue;
    if (d.type === 'hline') {{
      if (px <= plotW && Math.abs(py - c1.y) <= 8) return d.id;
    }} else if (d.type === 'text') {{
      if (Math.abs(px - c1.x) <= 75 && Math.abs(py - c1.y) <= 18) return d.id;
    }} else if (d.p2) {{
      const c2 = pointToCoord(d.p2);
      if (!c2) continue;
      if (d.type === 'trend') {{
        if (distPointToSeg(px, py, c1.x, c1.y, c2.x, c2.y) <= 9) return d.id;
      }} else if (d.type === 'ray') {{
        const dx = c2.x - c1.x, dy = c2.y - c1.y;
        const scale = Math.abs(dx) > 0.1 || Math.abs(dy) > 0.1 ? 3000 / Math.max(1, Math.hypot(dx, dy)) : 1;
        if (distPointToSeg(px, py, c1.x, c1.y, c1.x + dx * scale, c1.y + dy * scale) <= 9) return d.id;
      }} else {{
        const minX = Math.min(c1.x, c2.x) - 6, maxX = Math.max(c1.x, c2.x) + 6;
        const minY = Math.min(c1.y, c2.y) - 6, maxY = Math.max(c1.y, c2.y) + 6;
        if (px >= minX && px <= maxX && py >= minY && py <= maxY) return d.id;
      }}
    }}
  }}
  return null;
}}

function drawHandleDot(ctx, x, y, color) {{
  ctx.save();
  ctx.beginPath();
  ctx.arc(x, y, 5, 0, Math.PI * 2);
  ctx.fillStyle = '#0f131b';
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = color;
  ctx.stroke();
  ctx.restore();
}}

function renderSingleDrawing(ctx, d, plotW, plotH, isSel, isDark) {{
  const c1 = pointToCoord(d.p1);
  if (!c1) return;
  const col = d.color || '#21b8f3';
  ctx.save();

  if (d.type === 'hline') {{
    ctx.beginPath();
    ctx.rect(0, 0, plotW, plotH);
    ctx.clip();
    ctx.strokeStyle = col;
    ctx.lineWidth = isSel ? 2.2 : 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(0, c1.y);
    ctx.lineTo(plotW, c1.y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.restore();
    // Draw right-axis price pill
    if (c1.y >= 4 && c1.y <= plotH - 4) {{
      const pTxt = formatChartPrice(d.p1.price);
      ctx.save();
      ctx.fillStyle = col;
      ctx.fillRect(plotW + 1, c1.y - 9, 70, 18);
      ctx.fillStyle = '#0c1017';
      ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pTxt, plotW + 36, c1.y);
      ctx.restore();
    }}
    return;
  }}

  ctx.beginPath();
  ctx.rect(0, 0, plotW, plotH);
  ctx.clip();

  if (d.type === 'text') {{
    const txt = d.text || '메모';
    ctx.font = 'bold 12px "Pretendard Variable", sans-serif';
    const tw = ctx.measureText(txt).width;
    const bx = c1.x - 6, by = c1.y - 12, bw = tw + 14, bh = 24;
    ctx.fillStyle = isDark ? 'rgba(20,25,35,0.92)' : 'rgba(237,240,245,0.95)';
    ctx.strokeStyle = isSel ? '#facc15' : col;
    ctx.lineWidth = isSel ? 2 : 1.3;
    ctx.beginPath();
    ctx.roundRect ? ctx.roundRect(bx, by, bw, bh, 5) : ctx.rect(bx, by, bw, bh);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = col;
    ctx.textBaseline = 'middle';
    ctx.fillText(txt, c1.x + 1, c1.y);
    ctx.restore();
    return;
  }}

  const c2 = d.p2 ? pointToCoord(d.p2) : null;
  if (!c2) {{ ctx.restore(); return; }}

  if (d.type === 'trend' || d.type === 'ray') {{
    let ex = c2.x, ey = c2.y;
    if (d.type === 'ray') {{
      const dx = c2.x - c1.x, dy = c2.y - c1.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 0.5) {{
        const factor = 3000 / dist;
        ex = c1.x + dx * factor;
        ey = c1.y + dy * factor;
      }}
    }}
    ctx.strokeStyle = col;
    ctx.lineWidth = isSel ? 2.5 : 1.9;
    ctx.beginPath();
    ctx.moveTo(c1.x, c1.y);
    ctx.lineTo(ex, ey);
    ctx.stroke();
    if (isSel) {{
      drawHandleDot(ctx, c1.x, c1.y, col);
      drawHandleDot(ctx, c2.x, c2.y, col);
    }}
  }} else if (d.type === 'rect') {{
    const x = Math.min(c1.x, c2.x), y = Math.min(c1.y, c2.y);
    const rw = Math.abs(c2.x - c1.x), rh = Math.abs(c2.y - c1.y);
    ctx.fillStyle = hexToRgba(col, 0.14);
    ctx.strokeStyle = col;
    ctx.lineWidth = isSel ? 2.2 : 1.4;
    ctx.fillRect(x, y, rw, rh);
    ctx.strokeRect(x, y, rw, rh);
    if (isSel) {{
      drawHandleDot(ctx, c1.x, c1.y, col);
      drawHandleDot(ctx, c2.x, c2.y, col);
    }}
  }} else if (d.type === 'fib') {{
    const xL = Math.min(c1.x, c2.x);
    const xR = Math.max(c1.x, c2.x, xL + 140);
    const pDiff = d.p2.price - d.p1.price;
    const ys = FIB_LEVELS.map(lv => {{
      const pVal = d.p2.price - pDiff * lv.r;
      return {{ ...lv, pVal, y: candleSeries.priceToCoordinate(pVal) }};
    }}).filter(x => x.y != null);
    for (let i = 0; i < ys.length - 1; i++) {{
      const a = ys[i], b = ys[i + 1];
      ctx.fillStyle = a.fill;
      ctx.fillRect(xL, Math.min(a.y, b.y), xR - xL, Math.abs(b.y - a.y));
    }}
    ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
    ctx.textBaseline = 'bottom';
    ys.forEach(lv => {{
      ctx.strokeStyle = lv.col;
      ctx.lineWidth = (lv.r === 0 || lv.r === 1 || lv.r === 0.618) ? 1.5 : 1.0;
      ctx.setLineDash(lv.r === 0 || lv.r === 1 ? [] : [4, 3]);
      ctx.beginPath();
      ctx.moveTo(xL, lv.y);
      ctx.lineTo(xR, lv.y);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = lv.col;
      ctx.fillText(`${{lv.r}} (${{formatChartPrice(lv.pVal)}})`, xL + 4, lv.y - 2);
    }});
    if (isSel) {{
      drawHandleDot(ctx, c1.x, c1.y, col);
      drawHandleDot(ctx, c2.x, c2.y, col);
    }}
  }} else if (d.type === 'measure') {{
    const x = Math.min(c1.x, c2.x), y = Math.min(c1.y, c2.y);
    const rw = Math.abs(c2.x - c1.x), rh = Math.abs(c2.y - c1.y);
    const diffP = d.p2.price - d.p1.price;
    const pct = d.p1.price ? (diffP / d.p1.price) * 100 : 0;
    const bars = Math.round(resolvePointLogical(d.p2) - resolvePointLogical(d.p1));
    const isUp = diffP >= 0;
    const mCol = isUp ? '#26a69a' : '#ef5350';
    ctx.fillStyle = isUp ? 'rgba(38,166,154,0.16)' : 'rgba(239,83,80,0.16)';
    ctx.strokeStyle = mCol;
    ctx.lineWidth = 1.4;
    ctx.fillRect(x, y, rw, rh);
    ctx.strokeRect(x, y, rw, rh);
    const label = `${{isUp ? '▲ +' : '▼ '}}${{pct.toFixed(2)}}% (${{diffP >= 0 ? '+' : ''}}${{formatChartPrice(diffP)}}) · ${{Math.abs(bars)}}봉`;
    ctx.font = 'bold 11.5px "JetBrains Mono", monospace';
    const tw = ctx.measureText(label).width;
    const lx = x + rw / 2 - (tw + 14) / 2;
    const ly = isUp ? y - 26 : y + rh + 6;
    ctx.fillStyle = mCol;
    ctx.fillRect(lx, Math.max(4, Math.min(plotH - 24, ly)), tw + 14, 20);
    ctx.fillStyle = '#0c1017';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, lx + 7, Math.max(14, Math.min(plotH - 14, ly + 10)));
  }}
  ctx.restore();
}}

function requestDrawRender() {{
  if (drawRafId) return;
  drawRafId = requestAnimationFrame(() => {{
    drawRafId = null;
    renderDrawings();
  }});
}}

function renderDrawings() {{
  const cv = document.getElementById('drawCanvas');
  const wrap = document.getElementById('chartContainer');
  if (!cv || !wrap || !chart || !candleSeries) return;
  const w = wrap.clientWidth, h = wrap.clientHeight;
  if (w <= 0 || h <= 0) return;
  const dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {{
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    cv.style.width = w + 'px';
    cv.style.height = h + 'px';
  }}
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (!drawingsVisible || !lastLoadedCandles.length) return;
  const plotW = Math.max(10, w - 72);
  const plotH = Math.max(10, h - 26);
  const isDark = document.body.classList.contains('dark-theme');

  getDrawingsForKey().forEach(d => renderSingleDrawing(ctx, d, plotW, plotH, d.id === selectedDrawingId, isDark));
  if (activeDrawDraft) renderSingleDrawing(ctx, activeDrawDraft, plotW, plotH, true, isDark);

  // Live TradingView dashed crosshair + axis pills + candle-peak snap lock indicator
  if (drawHoverCoord && drawTool !== 'select') {{
    const hx = drawHoverCoord.x, hy = drawHoverCoord.y;
    ctx.save();
    ctx.strokeStyle = isDark ? 'rgba(157, 173, 188, 0.45)' : 'rgba(71, 86, 96, 0.45)';
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(0, hy); ctx.lineTo(plotW, hy);
    ctx.moveTo(hx, 0); ctx.lineTo(hx, plotH);
    ctx.stroke();
    ctx.setLineDash([]);

    if (drawHoverPoint && drawHoverPoint.price != null) {{
      // Right-axis price pill
      const pTxt = formatChartPrice(drawHoverPoint.price);
      ctx.fillStyle = '#363a45';
      ctx.fillRect(plotW + 1, Math.max(0, Math.min(plotH - 18, hy - 9)), 70, 18);
      ctx.fillStyle = '#f5f7fa';
      ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pTxt, plotW + 36, Math.max(9, Math.min(plotH - 9, hy)));

      // Bottom-axis date pill
      if (drawHoverPoint.time) {{
        const dTxt = String(drawHoverPoint.time);
        ctx.font = 'bold 10px "JetBrains Mono", monospace';
        const dtw = ctx.measureText(dTxt).width + 12;
        const dx = Math.max(2, Math.min(plotW - dtw - 2, hx - dtw / 2));
        ctx.fillStyle = '#363a45';
        ctx.fillRect(dx, plotH + 2, dtw, 19);
        ctx.fillStyle = '#f5f7fa';
        ctx.fillText(dTxt, dx + dtw / 2, plotH + 11.5);
      }}
    }}

    if (drawHoverSnap) {{
      ctx.beginPath();
      ctx.arc(hx, hy, 6, 0, Math.PI * 2);
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.8;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(hx, hy, 2.5, 0, Math.PI * 2);
      ctx.fillStyle = '#21b8f3';
      ctx.fill();
      if (drawHoverPoint && drawHoverPoint.snapKind) {{
        const badgeTxt = `${{drawHoverPoint.snapKind}} ${{formatChartPrice(drawHoverPoint.price)}}`;
        ctx.font = 'bold 10px "JetBrains Mono", monospace';
        const btw = ctx.measureText(badgeTxt).width + 10;
        const bx = Math.min(plotW - btw - 4, hx + 10);
        const by = Math.max(4, hy - 22);
        ctx.fillStyle = 'rgba(19, 22, 25, 0.92)';
        ctx.strokeStyle = '#21b8f3';
        ctx.lineWidth = 1;
        ctx.fillRect(bx, by, btw, 16);
        ctx.strokeRect(bx, by, btw, 16);
        ctx.fillStyle = '#21b8f3';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(badgeTxt, bx + 5, by + 8);
      }}
    }}
    ctx.restore();
  }}
}}

function initDrawingEngine() {{
  if (drawEngineInitialized) return;
  drawEngineInitialized = true;
  const cv = document.getElementById('drawCanvas');
  const wrap = document.getElementById('chartContainer');
  if (!cv || !wrap) return;

  const magBtn = document.getElementById('btnMagnet');
  if (magBtn) magBtn.classList.toggle('magnet-on', magnetEnabled);

  const getRelXY = (ev) => {{
    const rect = cv.getBoundingClientRect();
    const src = ev.touches && ev.touches[0] ? ev.touches[0] : (ev.changedTouches && ev.changedTouches[0] ? ev.changedTouches[0] : ev);
    return {{ x: src.clientX - rect.left, y: src.clientY - rect.top }};
  }};

  const onDown = (ev) => {{
    const {{ x, y }} = getRelXY(ev);
    const key = getDrawKey();
    if (drawTool === 'select') {{
      const hdl = hitTestHandle(x, y);
      if (hdl) {{
        ev.preventDefault();
        pushUndoSnapshot(key);
        draggingHandle = hdl;
        cv.classList.add('hover-handle');
        return;
      }}
      const hitId = hitTestDrawing(x, y);
      if (hitId) {{
        selectedDrawingId = hitId;
        updateDrawSelectionBar();
        requestDrawRender();
      }} else if (selectedDrawingId) {{
        selectedDrawingId = null;
        updateDrawSelectionBar();
        requestDrawRender();
      }}
      return;
    }}
    ev.preventDefault();
    const pt = coordToPoint(x, y, true);
    if (!pt) return;
    if (drawTool === 'hline') {{
      pushUndoSnapshot(key);
      getDrawingsForKey(key).push({{ id: 'd_' + Date.now(), type: 'hline', color: drawColor, p1: pt }});
      saveDrawingsForKey(key);
      setDrawTool('select');
      return;
    }}
    if (drawTool === 'text') {{
      const txt = prompt('차트에 표시할 메모를 입력하세요:');
      if (txt && txt.trim()) {{
        pushUndoSnapshot(key);
        getDrawingsForKey(key).push({{ id: 'd_' + Date.now(), type: 'text', color: drawColor, p1: pt, text: txt.trim().slice(0, 60) }});
        saveDrawingsForKey(key);
      }}
      setDrawTool('select');
      return;
    }}
    if (!activeDrawDraft) {{
      activeDrawDraft = {{ id: 'd_' + Date.now(), type: drawTool, color: drawColor, p1: pt, p2: {{ ...pt }} }};
    }} else {{
      activeDrawDraft.p2 = pt;
      pushUndoSnapshot(key);
      getDrawingsForKey(key).push(activeDrawDraft);
      activeDrawDraft = null;
      saveDrawingsForKey(key);
      if (drawTool !== 'trend' && drawTool !== 'ray') setDrawTool('select');
    }}
    requestDrawRender();
  }};

  const onMove = (ev) => {{
    const {{ x, y }} = getRelXY(ev);
    if (draggingHandle) {{
      const pt = coordToPoint(x, y, true);
      if (pt) {{
        const d = getDrawingsForKey().find(it => it.id === draggingHandle.id);
        if (d) {{
          d[draggingHandle.part] = pt;
          requestDrawRender();
        }}
      }}
      return;
    }}
    if (drawTool === 'select') {{
      const hdl = hitTestHandle(x, y);
      cv.classList.toggle('hover-handle', Boolean(hdl));
      return;
    }}
    const pt = coordToPoint(x, y, true);
    if (pt) {{
      drawHoverPoint = pt;
      if (pt.snapped && pt.snapX != null && pt.snapY != null) {{
        drawHoverCoord = {{ x: pt.snapX, y: pt.snapY }};
      }} else {{
        const sc = pointToCoord(pt);
        drawHoverCoord = sc ? {{ x: sc.x, y: sc.y }} : {{ x, y }};
      }}
      drawHoverSnap = Boolean(pt.snapped);
      if (activeDrawDraft) activeDrawDraft.p2 = pt;
      requestDrawRender();
    }}
  }};

  const onUp = () => {{
    if (draggingHandle) {{
      draggingHandle = null;
      saveDrawingsForKey(getDrawKey());
      requestDrawRender();
    }}
  }};

  cv.addEventListener('pointerdown', onDown);
  cv.addEventListener('pointermove', onMove);
  cv.addEventListener('pointerleave', () => {{
    drawHoverCoord = null;
    drawHoverPoint = null;
    drawHoverSnap = false;
    requestDrawRender();
  }});
  wrap.addEventListener('pointermove', onMove);
  window.addEventListener('pointermove', (ev) => {{ if (draggingHandle) onMove(ev); }});
  window.addEventListener('pointerup', onUp);
  // Also allow selecting drawings when canvas is click-through in select mode + sync axis drag
  wrap.addEventListener('click', (ev) => {{
    if (drawTool !== 'select' || draggingHandle) return;
    const {{ x, y }} = getRelXY(ev);
    const hitId = hitTestDrawing(x, y);
    if (hitId !== selectedDrawingId) {{
      selectedDrawingId = hitId;
      updateDrawSelectionBar();
      requestDrawRender();
    }}
  }});
  wrap.addEventListener('wheel', () => requestDrawRender(), {{ passive: true }});
  wrap.addEventListener('pointermove', (ev) => {{ if (ev.buttons) requestDrawRender(); }});

  window.addEventListener('keydown', (ev) => {{
    const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toUpperCase() : '';
    const typing = (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT');
    if (ev.key === 'Escape') {{
      if (activeDrawDraft) {{ activeDrawDraft = null; requestDrawRender(); }}
      else if (drawTool !== 'select') setDrawTool('select');
      else {{
        const card = document.getElementById('tvWorkspaceCard');
        if (card && card.classList.contains('tv-fullscreen')) toggleTvFullscreen();
      }}
      return;
    }}
    if (typing) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z' && !ev.shiftKey) {{
      ev.preventDefault(); undoDrawing();
    }} else if ((ev.ctrlKey || ev.metaKey) && (ev.key.toLowerCase() === 'y' || (ev.shiftKey && ev.key.toLowerCase() === 'z'))) {{
      ev.preventDefault(); redoDrawing();
    }} else if ((ev.key === 'Delete' || ev.key === 'Backspace') && selectedDrawingId) {{
      ev.preventDefault(); deleteSelectedDrawing();
    }}
  }});
}}

function jumpChartSymbol() {{
  const inp = document.getElementById('tvSymInput');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  loadChart(normalizeTicker(raw), null, true);
}}

function addTvWatchlistSymbol() {{
  const inp = document.getElementById('tvWlInput');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  const norm = normalizeTicker(raw);
  if (!norm) return;
  const list = getWatchlist();
  if (!list.includes(norm) && list.length < 20) {{
    list.push(norm);
    persistWatchlistChange(list);
  }}
  if (inp) inp.value = '';
  refreshWatchlist();
}}

function toggleTvSidebar() {{
  const body = document.getElementById('tvBody');
  const btn = document.getElementById('btnTvSidebar');
  if (!body) return;
  const hide = body.classList.toggle('hide-sidebar');
  if (btn) btn.classList.toggle('active', !hide);
  setTimeout(resizeAllCharts, 40);
}}

function toggleTvFullscreen() {{
  const card = document.getElementById('tvWorkspaceCard');
  const btn = document.getElementById('btnTvFull');
  if (!card) return;
  const on = card.classList.toggle('tv-fullscreen');
  if (btn) btn.classList.toggle('active', on);
  if (btn) btn.textContent = on ? '✕' : '⛶';
  document.body.style.overflow = on ? 'hidden' : '';
  setTimeout(resizeAllCharts, 60);
}}

function renderTvSidebarWatchlist(rows) {{
  const box = document.getElementById('tvWlList');
  if (!box || !Array.isArray(rows)) return;
  const kr = rows.filter(r => r && r.ticker && (r.ticker.endsWith('.KS') || r.ticker.endsWith('.KQ')));
  const us = rows.filter(r => r && r.ticker && !(r.ticker.endsWith('.KS') || r.ticker.endsWith('.KQ')));
  const renderRows = (arr) => arr.map(r => {{
    const tk = r.ticker;
    const isKr = tk.endsWith('.KS') || tk.endsWith('.KQ');
    const lbl = (TICKER_LABELS[tk] || tk).replace(/\\s*\\([^)]+\\)$/, '');
    const px = r.error ? '-' : (isKr ? Math.round(r.close).toLocaleString('ko-KR') : '$' + Number(r.close).toFixed(2));
    const ret = r.daily ? r.daily.ret_pct : null;
    const rCls = ret == null ? 'muted' : (ret >= 0 ? 'up' : 'dn');
    const rTxt = ret == null ? '-' : `${{ret >= 0 ? '+' : ''}}${{Number(ret).toFixed(2)}}%`;
    const active = tk === currentChartTicker ? 'active' : '';
    return `
      <div class="tv-wl-item ${{active}}" data-ticker="${{tk}}" onclick="loadChart('${{tk}}', null, true)">
        <div style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
          <span class="tv-wl-sym">${{isKr ? tk.replace(/\\.K[SQ]$/, '') : tk}}</span><span class="tv-wl-sub">${{lbl}}</span>
        </div>
        <div class="tv-wl-px" style="color:var(--text);font-weight:700;">${{px}}</div>
        <div class="tv-wl-px ${{rCls}}" style="font-size:10.8px;min-width:50px;">${{rTxt}}</div>
      </div>`;
  }}).join('');
  box.innerHTML =
    (kr.length ? `<div class="tv-wl-grp">🇰🇷 국내주식 (${{kr.length}})</div>${{renderRows(kr)}}` : '') +
    (us.length ? `<div class="tv-wl-grp">🇺🇸 해외주식 (${{us.length}})</div>${{renderRows(us)}}` : '') ||
    '<div class="muted" style="padding:12px 10px;font-size:11.5px;">종목을 추가해 보세요!</div>';
}}

function updateTvSelectedCard(tk, candles, volumes, rsiData, t3Data) {{
  const el = document.getElementById('tvSelectedCard');
  if (!el || !candles || !candles.length) return;
  const last = candles[candles.length - 1];
  const prev = candles[candles.length - 2] || last;
  const ret = prev.close ? ((last.close / prev.close) - 1) * 100 : 0;
  const isKr = String(tk).endsWith('.KS') || String(tk).endsWith('.KQ');
  const pxTxt = isKr ? Math.round(last.close).toLocaleString('ko-KR') + '원' : '$' + Number(last.close).toFixed(2);
  const rCls = ret >= 0 ? 'up' : 'dn';
  let rsiVal = '-';
  for (let i = (rsiData || []).length - 1; i >= 0; i--) {{
    if (rsiData[i] && rsiData[i].value != null) {{ rsiVal = rsiData[i].value.toFixed(1); break; }}
  }}
  const vArr = (volumes || []).map(x => x.value || 0);
  const vWin = vArr.slice(-21, -1);
  const vAvg = vWin.length ? vWin.reduce((a, b) => a + b, 0) / vWin.length : 0;
  const vRatio = vAvg > 0 ? (vArr[vArr.length - 1] / vAvg).toFixed(2) + 'x' : '-';
  const t3Last = t3Data && t3Data.main && t3Data.main.length ? t3Data.main[t3Data.main.length - 1] : null;
  const t3Txt = t3Last ? (t3Last.color === '#21b8f3' ? '<span style="color:#21b8f3;">상승(시안)</span>' : '<span style="color:#fd761b;">하락(주황)</span>') : '-';
  el.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:6px;">
      <b style="font-size:13px;color:var(--text);">${{TICKER_LABELS[tk] || tk}}</b>
    </div>
    <div style="font-family:'JetBrains Mono',monospace;font-size:18px;font-weight:700;color:var(--text);margin:3px 0 2px 0;">${{pxTxt}}</div>
    <div class="${{rCls}}" style="font-size:11.5px;margin-bottom:7px;">${{ret >= 0 ? '▲ +' : '▼ '}}${{ret.toFixed(2)}}% · ${{last.time}}</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;font-size:11px;color:var(--text-2);padding-top:6px;border-top:1px solid var(--border);">
      <div>거래량 <b>${{vRatio}}</b></div>
      <div>RSI <b>${{rsiVal}}</b></div>
      <div style="grid-column:1 / -1;">T3 추세: <b>${{t3Txt}}</b></div>
    </div>
  `;
}}

function renderCompareLegend() {{
  const box = document.getElementById('cmpLegendList');
  if (!box) return;
  const rows = [];
  compareSeriesMap.forEach((info, tk) => {{
    rows.push(`
      <div class="tv-leg-row ${{info.visible ? '' : 'tv-leg-off'}}">
        <span style="width:9px;height:2px;background:${{info.color}};display:inline-block;"></span>
        <b style="color:${{info.color}};">${{tk}}</b> <span class="muted" style="font-size:10px;">(%)</span>
        <button class="tv-eye-btn ${{info.visible ? '' : 'off'}}" onclick="toggleCompareVisibility('${{tk}}')" title="표시/숨기기">👁</button>
        <button class="tv-eye-btn" onclick="removeCompareSymbol('${{tk}}')" title="비교 제거">✕</button>
      </div>`);
  }});
  box.innerHTML = rows.join('');
}}

async function fetchAndPlotCompare(tk) {{
  if (!chart || !lastLoadedCandles.length) return;
  const tfMeta = {{
    '1d': {{ range: '2y', interval: '1d' }},
    '1wk': {{ range: '5y', interval: '1wk' }},
    '1mo': {{ range: 'max', interval: '1mo' }},
  }}[currentTimeframe] || {{ range: '2y', interval: '1d' }};
  try {{
    let d = null;
    if (IS_VERCEL || LIVE_RELAY_BASE) {{
      const live = await fetchLiveYahooChart(tk, tfMeta.range, tfMeta.interval);
      if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
    }} else if (IS_LOCAL_SERVER) {{
      const r = await fetch(`${{API_BASE}}/api/ohlcv?ticker=${{encodeURIComponent(tk)}}`);
      if (r.ok) d = await r.json();
    }} else {{
      const r = await fetch(`static_api/ohlcv_${{encodeURIComponent(tk)}}.json`);
      if (r.ok) d = await r.json();
    }}
    if (!d || !d.candles || !d.candles.length) return;
    const baseTime = lastLoadedCandles[0].time;
    const aligned = d.candles.filter(c => c.time >= baseTime);
    if (!aligned.length || !aligned[0].close) return;
    const baseClose = aligned[0].close;
    const pctData = aligned.map(c => ({{ time: c.time, value: Number((((c.close / baseClose) - 1) * 100).toFixed(2)) }}));
    const info = compareSeriesMap.get(tk);
    if (!info) return;
    if (!info.series) {{
      try {{
        chart.priceScale('cmp').applyOptions({{ scaleMargins: {{ top: 0.08, bottom: 0.26 }}, borderVisible: false }});
      }} catch (e) {{}}
      info.series = chart.addLineSeries({{
        color: info.color,
        lineWidth: 1.5,
        priceScaleId: 'cmp',
        priceLineVisible: false,
        lastValueVisible: true,
        priceFormat: {{ type: 'custom', formatter: (v) => (v >= 0 ? '+' : '') + Number(v).toFixed(1) + '%' }},
        visible: info.visible,
      }});
    }}
    info.series.setData(pctData);
    renderCompareLegend();
  }} catch (e) {{}}
}}

async function addCompareSymbol() {{
  const sel = document.getElementById('cmpSelect');
  const tk = sel ? sel.value : '';
  if (!tk || tk === currentChartTicker) return;
  if (sel) sel.value = '';
  if (compareSeriesMap.has(tk)) return;
  if (compareSeriesMap.size >= 5) {{
    alert('비교 종목은 최대 5개까지 겹쳐 볼 수 있습니다.');
    return;
  }}
  const color = CMP_PALETTE[compareSeriesMap.size % CMP_PALETTE.length];
  compareSeriesMap.set(tk, {{ series: null, color, visible: true }});
  await fetchAndPlotCompare(tk);
}}

function toggleCompareVisibility(tk) {{
  const info = compareSeriesMap.get(tk);
  if (!info) return;
  info.visible = !info.visible;
  if (info.series) info.series.applyOptions({{ visible: info.visible }});
  renderCompareLegend();
}}

function removeCompareSymbol(tk) {{
  const info = compareSeriesMap.get(tk);
  if (info && info.series && chart) {{
    try {{ chart.removeSeries(info.series); }} catch (e) {{}}
  }}
  compareSeriesMap.delete(tk);
  renderCompareLegend();
}}

function refreshAllCompareOverlays() {{
  compareSeriesMap.forEach((_info, tk) => fetchAndPlotCompare(tk));
}}

// --- 2. ACCOUNT CALCULATOR ---
function loadSaved() {{
  ['preset','curSchd','curQld','curCash'].forEach(id => {{
    const v = localStorage.getItem('qcc_' + id);
    if (v !== null) document.getElementById(id).value = v;
  }});
}}

function calcAction() {{
  const preset = document.getElementById('preset').value;
  const [ws, wq, wc] = preset.split(',').map(x => Number(x) / 100);
  const schd = Number(document.getElementById('curSchd').value) || 0;
  const qld = Number(document.getElementById('curQld').value) || 0;
  const cash = Number(document.getElementById('curCash').value) || 0;
  ['preset','curSchd','curQld','curCash'].forEach(id => localStorage.setItem('qcc_' + id, document.getElementById(id).value));

  const tot = schd + qld + cash;
  const diffS = Math.round(tot * ws - schd);
  const diffQ = Math.round(tot * wq - qld);
  const tgtC = tot * wc;
  const deployAmt = Math.round(tgtC * (DEPLOY_PCT / 100));
  const keepCash = Math.round(tgtC - deployAmt);
  const fmt = n => `<span class="${{n >= 0 ? 'up' : 'dn'}}">${{n >= 0 ? '▲ +' : '▼ '}}${{n.toLocaleString()}}만 원</span>`;

  document.getElementById('calcOut').innerHTML = `
    <b>총 자산: ${{tot.toLocaleString()}}만 원</b><br>
    • <b>기본 바벨 리밸런싱:</b> SCHD ${{fmt(diffS)}} &nbsp;|&nbsp; QLD ${{fmt(diffQ)}}<br>
    • <b>대기현금 주머니 (목표 ${{Math.round(tgtC).toLocaleString()}}만 원):</b>
      오늘 신호 기준 <span class="up">레버리지 투입 ${{deployAmt.toLocaleString()}}만 원 (${{DEPLOY_PCT}}%)</span> / <b>현금 유지 ${{keepCash.toLocaleString()}}만 원</b>
  `;
}}

// --- 3. PERSISTENT WATCHLIST (WORKS ON BOTH LOCAL & GITHUB PAGES WEB) ---
const DEFAULT_WATCHLIST = ['SPY', 'QQQ', 'SOXX', '005930.KS', '000660.KS', 'SCHD'];
const WL_STORAGE_KEY = 'qcc_watchlist_v2';
const TICKER_LABELS = {{
  'SPY': 'S&P 500 (SPY)', 'QQQ': '나스닥100 (QQQ)', 'SOXX': '반도체 ETF (SOXX)',
  '005930.KS': '삼성전자 (005930)', '000660.KS': 'SK하이닉스 (000660)', 'SCHD': '슈드 배당 (SCHD)',
  '035420.KS': '네이버 (035420)', '005380.KS': '현대차 (005380)',
  '204320.KS': 'HL만도 (204320)', '006400.KS': '삼성SDI (006400)', '035720.KS': '카카오 (035720)',
  'QLD': '나스닥 2배 (QLD)', 'TQQQ': '나스닥 3배 (TQQQ)', 'SOXL': '반도체 3배 (SOXL)',
  'TSLA': '테슬라 (TSLA)', 'NVDA': '엔비디아 (NVDA)', 'AAPL': '애플 (AAPL)', 'MSFT': '마이크로소프트 (MSFT)',
  'GSIT': 'GSI 테크놀로지 (GSIT)', 'BTQ': 'BTQ 테크놀로지스 (BTQ)', 'DVLT': 'Datavault AI (DVLT)',
  'OPEN': '오픈도어 테크놀로지스 (OPEN)', 'RAM': 'RAM (RAM)',
  'TLT': '미국 장기채 (TLT)', 'GLD': '금 ETF (GLD)', 'IBIT': '비트코인 ETF (IBIT)'
}};
const TICKER_ALIASES = {{
  'S&P': 'SPY', 'S&P500': 'SPY', 'SP500': 'SPY', '나스닥': 'QQQ', '반도체': 'SOXX', '슈드': 'SCHD',
  '삼성전자': '005930.KS', '삼성': '005930.KS', 'SK하이닉스': '000660.KS', 'SK 하이닉스': '000660.KS', '하이닉스': '000660.KS',
  '네이버': '035420.KS', '현대차': '005380.KS', '엔비디아': 'NVDA', '테슬라': 'TSLA', '애플': 'AAPL',
  '마소': 'MSFT', '마이크로소프트': 'MSFT', '구글': 'GOOGL', '아마존': 'AMZN', '메타': 'META', '브로드컴': 'AVGO', '팔란티어': 'PLTR'
}};

function normalizeTicker(raw) {{
  const s = raw.trim();
  if (!s) return '';
  const up = s.toUpperCase();
  if (TICKER_ALIASES[s]) return TICKER_ALIASES[s];
  if (TICKER_ALIASES[up]) return TICKER_ALIASES[up];
  return /^\\d{{6}}$/.test(up) ? up + '.KS' : up;
}}

function getWatchlist() {{
  try {{
    const saved = JSON.parse(localStorage.getItem(WL_STORAGE_KEY) || 'null');
    if (Array.isArray(saved) && saved.length > 0) return saved;
  }} catch (e) {{}}
  return [...DEFAULT_WATCHLIST];
}}

let wlCloudTimer = null;
function persistWatchlistChange(list) {{
  try {{ localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(list)); }} catch (e) {{}}
  if (sbClient && sbUser) {{
    clearTimeout(wlCloudTimer);
    wlCloudTimer = setTimeout(() => persistPortfolio(), 400);
  }}
}}

function quickAdd(tk) {{
  const list = getWatchlist();
  if (!list.includes(tk) && list.length < 20) {{
    list.push(tk);
    persistWatchlistChange(list);
  }}
  refreshWatchlist();
}}

function resetWatchlist() {{
  persistWatchlistChange([...DEFAULT_WATCHLIST]);
  refreshWatchlist();
}}

function addToWatchlist() {{
  const inp = document.getElementById('customTicker');
  const raw = inp.value.trim();
  if (!raw) return;
  const list = getWatchlist();
  raw.split(',').map(normalizeTicker).filter(Boolean).forEach(norm => {{
    if (!list.includes(norm) && list.length < 20) list.push(norm);
  }});
  persistWatchlistChange(list);
  inp.value = '';
  refreshWatchlist();
}}

function removeFromWatchlist(tk) {{
  persistWatchlistChange(getWatchlist().filter(x => x !== tk));
  refreshWatchlist();
}}

async function refreshWatchlist() {{
  const list = getWatchlist();
  const st = document.getElementById('customStatus');
  const tbody = document.getElementById('watchBody');
  if (list.length === 0) {{
    tbody.innerHTML = '<tr><td colspan="8" class="muted" style="text-align:center;">와치리스트가 비어 있습니다. 위 입력창이나 빠른 추가 버튼으로 종목을 넣어보세요!</td></tr>';
    st.innerHTML = '';
    return;
  }}
  st.innerHTML = `⏳ 와치리스트 ${{list.length}}개 종목 불러오는 중...`;
  try {{
    let rows = [];
    if (IS_LOCAL_SERVER) {{
      const resp = await fetch(`${{API_BASE}}/api/analyze?ticker=${{encodeURIComponent(list.join(','))}}`);
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const data = await resp.json();
      rows = data.results || [];
      st.innerHTML = `✅ ${{rows.length}}개 종목 실시간 분석 완료 (종목명 클릭 시 바로 위 캔들차트가 열립니다!)`;
    }} else if (IS_VERCEL || LIVE_RELAY_BASE) {{
      // Live ALL-ticker mode via Vercel Serverless Yahoo Relay!
      let catalog = {{}};
      try {{
        const cResp = await fetch(`static_api/watchlist.json`);
        if (cResp.ok) {{
          const cData = await cResp.json();
          (cData.results || []).forEach(item => {{ if (item.ticker) catalog[item.ticker] = item; }});
        }}
      }} catch (e) {{}}
      rows = await Promise.all(list.map(async tk => {{
        try {{
          const live = await fetchLiveYahooChart(tk);
          if (live) return analyzeYahooForWatchlist(live.res, live.resolvedTicker);
        }} catch (e) {{}}
        if (catalog[tk]) return catalog[tk];
        return {{ ticker: tk, error: '해당 티커를 찾지 못했습니다. (미국 티커 또는 한국 6자리 코드 확인)' }};
      }}));
      st.innerHTML = `✅ 실시간 웹 모드: 전 세계 모든 티커 무제한 조회 가능 (${{rows.length}}개 표시 중)`;
    }} else {{
      const resp = await fetch(`static_api/watchlist.json`);
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const data = await resp.json();
      const catalog = {{}};
      (data.results || []).forEach(item => {{ if (item.ticker) catalog[item.ticker] = item; }});
      rows = list.map(tk => catalog[tk] || {{
        ticker: tk,
        error: '웹 공유 모드 기본 26개 인기 종목 외 티커입니다 (Vercel 실시간 웹 또는 내 PC 버전에서 전 세계 모든 티커 조회 가능)'
      }});
      st.innerHTML = `✅ 웹 공유 모드: 내 와치리스트 ${{list.length}}개 표시 중 (인기 26종목 자유 추가·삭제 & 차트 지원!)`;
    }}
    tbody.innerHTML = rows.map(r => {{
      const tk = r.ticker || '';
      const dispName = TICKER_LABELS[tk] || tk;
      if (r.error) {{
        return `<tr><td><b>${{dispName}}</b></td><td colspan="6" style="color:#facc15;font-size:12.5px;">${{r.error}}</td><td><button class="btn dark" style="padding:4px 8px;" onclick="removeFromWatchlist('${{tk}}')">✕</button></td></tr>`;
      }}
      const d = r.daily, w = r.weekly;
      const dCls = d.ret_pct >= 0 ? 'up' : 'dn';
      const wCls = w.ret_pct >= 0 ? 'up' : 'dn';
      const m20Cls = d.vs_ma20_pct >= 0 ? 'up' : 'dn';
      const m200Cls = d.vs_ma200_pct >= 0 ? 'up' : 'dn';
      const scCls = r.timing_score >= 65 ? 'up' : (r.timing_score <= 45 ? 'dn' : 'neu');
      const priceTxt = tk.endsWith('.KS') ? Number(r.close).toLocaleString() + '원' : '$' + r.close;
      return `
        <tr class="w-row">
          <td style="cursor:pointer;" onclick="loadChart('${{tk}}')"><b style="font-size:14.5px;color:#38bdf8;text-decoration:underline;">${{dispName}}</b><br><span class="muted">${{r.last_date}}</span></td>
          <td><b>${{priceTxt}}</b></td>
          <td class="${{scCls}}" style="font-size:15.5px;">${{r.timing_score}}점</td>
          <td><span class="badge-sm" style="background:${{r.verdict_color}};margin:0;">${{r.verdict}}</span></td>
          <td><span class="${{dCls}}">${{d.ret_pct >= 0 ? '▲ +' : '▼ '}}${{d.ret_pct}}%</span> · Vol <b>${{d.vol_ratio}}x</b> · RSI ${{d.rsi14}}<br><span class="muted">${{d.pattern}}</span></td>
          <td><span class="${{wCls}}">${{w.ret_pct >= 0 ? '▲ +' : '▼ '}}${{w.ret_pct}}%</span> · Vol <b>${{w.vol_ratio}}x</b> · RSI ${{w.rsi14}}<br><span class="muted">20일 <span class="${{m20Cls}}">${{d.vs_ma20_pct >= 0 ? '+' : ''}}${{d.vs_ma20_pct}}%</span> / 200일 <span class="${{m200Cls}}">${{d.vs_ma200_pct >= 0 ? '+' : ''}}${{d.vs_ma200_pct}}%</span></span></td>
          <td>낙폭 <span class="dn">${{r.dd52_pct}}%</span><br><span class="muted">변동성 ${{r.vol20_pct}}%</span></td>
          <td><button class="btn dark" style="padding:4px 8px;" onclick="removeFromWatchlist('${{tk}}')">✕</button></td>
        </tr>
      `;
    }}).join('');
    renderTvSidebarWatchlist(rows);
  }} catch (err) {{
    st.innerHTML = '<span style="color:#f87171;">⚠️ 실시간 분석 서버가 꺼져 있습니다. <b>나만의_퀀트_상황실_열기.bat</b>을 더블클릭해서 열어주세요!</span>';
  }}
}}

// --- 4. PATCH v1.2 LIVE 5-MINUTE EDGE-CACHED AUTO-REFRESH (MACRO + POLYMARKET) ---
const MACRO_HELP_JS = {{
  "VIX 공포지수": "월가 공포 온도계 (낮을수록 평온)",
  "하이일드 신용스프레드": "부실기업 대출 가산금리 (낮을수록 안전)",
  "달러 인덱스": "미국 달러의 힘 (낮을수록 증시 우호)",
  "미국 10년물 금리": "전 세계 금리의 기준 (낮을수록 기술주 호재)",
  "미국채 2년물 선물": "연준 기준금리 선행 지표 (가격↑ = 금리인하 기대)",
  "S&P500 선물": "24시간 거래되는 미국 증시 대표 선물",
  "구리 선물": "실물 경기 온도계 (오를수록 경기 호황)",
  "WTI 원유": "국제 유가·물가 압력 (안정적일수록 좋음)",
  "금 선물": "위기·인플레 피난처 (안전자산 선호도)",
  "은 선물": "귀금속 + 태양광·산업재 동반 온도계",
  "옥수수 선물": "식량·사료 물가 선행 (급등 시 인플레 압력)",
  "대두 선물": "글로벌 곡물·무역(미중 관세) 민감 지표"
}};
const MACRO_GUIDE_JS = {{
  "VIX 공포지수": "• <b>20 미만:</b> 🟢 평온 (상승장 유리)<br>• <b>20~30:</b> 🟡 긴장 (출렁임 주의)<br>• <b>30~40:</b> 🟠 공포 (급락·방어 구간)<br>• <b>40 이상:</b> 🚨 극단적 공포 (역사적 바닥 세일 찬스!)",
  "하이일드 신용스프레드": "• <b>4.0 미만:</b> 🟢 기업 부도위험 낮음 (주식 호재)<br>• <b>4.0~6.0:</b> 🟡 경기 둔화 경계<br>• <b>6.0 이상:</b> 🔴 기업 줄도산 공포 (방어 필수)",
  "달러 인덱스": "• <b>100 미만:</b> 🟢 약달러 (글로벌 자금 주식 유입)<br>• <b>100~105:</b> 🟡 보통 구간<br>• <b>105 이상:</b> 🟠 강달러 (증시 부담)",
  "미국 10년물 금리": "• <b>4.0% 미만:</b> 🟢 저금리 (나스닥·반도체 호재)<br>• <b>4.0~4.5%:</b> 🟡 적정 구간<br>• <b>4.5~5.0%:</b> 🟠 고금리 부담<br>• <b>5.0% 이상:</b> 🔴 채권으로 자금 이탈, 기술주 압박",
  "미국채 2년물 선물": "• <b>가격 상승(+):</b> 🟢 2년물 금리 하락 = 연준 금리 인하 기대 (증시 호재)<br>• <b>가격 하락(-):</b> 🟠 2년물 금리 상승 = 연준 긴축 부담",
  "S&P500 선물": "• <b>상승 추세(+):</b> 🟢 글로벌 야간·선물 매수세 유입<br>• <b>하락 추세(-):</b> 🟠 선물 시장 위험회피 심리",
  "구리 선물": "• <b>상승 추세:</b> 🟢 실물 경기·AI 데이터센터 호황 신호<br>• <b>급락 추세:</b> 🔴 실물 경기 침체 우려 신호",
  "WTI 원유": "• <b>$60~$80:</b> 🟢 물가·경기 안정 구간<br>• <b>$90 이상:</b> 🔴 물가 자극 → 금리 인하 막힘<br>• <b>$55 이하:</b> 🟠 경기 침체 공포",
  "금 선물": "• <b>주식과 동반 상승:</b> 🟢 유동성 장세<br>• <b>주식 하락 + 금 급등:</b> 🟠 위기 안전자산 피난 신호",
  "은 선물": "• <b>금과 동반 상승:</b> 🟢 유동성·산업 수요 활발<br>• <b>급락:</b> 🟠 산업 경기 둔화 신호",
  "옥수수 선물": "• <b>안정 흐름:</b> 🟢 식료품 물가(CPI) 안정<br>• <b>단기 +5% 급등:</b> 🟠 공급망·기후 인플레 압력 경계",
  "대두 선물": "• <b>안정 흐름:</b> 🟢 글로벌 곡물·무역 흐름 원활<br>• <b>급등/급락:</b> 🟠 미중 무역·식량 물가 변동성 신호"
}};
const POLY_GUIDE_JS = {{
  "연준/금리": "연준(미국 중앙은행) 금리 결정 베팅입니다. <b>금리 인하 확률이 높을수록 주식 호재</b>, <b>인상·동결 확률이 높으면 주가에 부담</b>입니다.",
  "거시/지정학": "전쟁·해상 물류·경기침체 베팅입니다. <b>갈등 해소·침체 회피가 높으면 호재</b>, <b>긴장 지속이면 유가·증시 부담</b> 신호입니다.",
  "금융/AI": "AI 기업 부도·신용 강등 베팅입니다. <b>부도 확률이 낮으면 AI·반도체 투자 심리가 건강함</b>을 뜻합니다.",
  "크립토 위험선호": "비트코인은 글로벌 위험자산 선호 온도계입니다. <b>상승 베팅이 몰릴수록 나스닥·레버리지 심리도 강해집니다.</b>"
}};

function macroBadgeJS(name, val, c20) {{
  if (name === "VIX 공포지수") return val >= 40 ? "🚨 극단 공포(바닥찬스)" : val >= 30 ? "🔴 공포 구간" : val >= 20 ? "🟡 긴장 구간" : "🟢 평온(정상)";
  if (name === "하이일드 신용스프레드") return val >= 6 ? "🔴 신용경색 경계" : val >= 4 ? "🟡 슬슬 경계" : "🟢 기업 안전";
  if (name === "달러 인덱스") return val >= 105 ? "🟠 강달러(부담)" : val < 100 ? "🟢 약달러(호재)" : "🟡 보통 구간";
  if (name === "미국 10년물 금리") return val >= 5 ? "🔴 고금리 압박" : val >= 4.5 ? "🟠 금리 부담" : val < 4 ? "🟢 저금리 호재" : "🟡 적정 구간";
  if (name === "미국채 2년물 선물") return c20 >= 0 ? "🟢 완화 기대" : "🟠 긴축 경계";
  if (name === "S&P500 선물") return c20 >= 0 ? "🟢 상승 흐름" : "🟠 약세 흐름";
  if (name === "구리 선물") return c20 >= 0 ? "🟢 경기 회복세" : "🟠 경기 둔화세";
  if (name === "WTI 원유") return val >= 90 ? "🔴 물가 부담" : val <= 55 ? "🟠 침체 우려" : "🟢 안정 구간";
  if (name === "금 선물") return c20 >= 2 ? "🟡 안전자산 강세" : "🟢 안정 흐름";
  if (name === "은 선물") return c20 >= 0 ? "🟢 산업·금속 강세" : "🟠 금속 조정";
  if (name === "옥수수 선물" || name === "대두 선물") return c20 >= 5 ? "🟠 식량물가 자극" : "🟢 안정 구간";
  return "🟡 참고";
}}

async function refreshLiveMacroAndPoly(manual = false) {{
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!base && !IS_VERCEL) return;
  const btn = document.getElementById('liveRefreshBtn');
  if (btn && manual) btn.textContent = '⏳ 갱신 중...';
  try {{
    const [mResp, pResp] = await Promise.all([
      fetch(`${{base}}/api/macro`).catch(() => null),
      fetch(`${{base}}/api/polymarket`).catch(() => null),
    ]);

    if (mResp && mResp.ok) {{
      const md = await mResp.json();
      if (md && md.macro_pulse) {{
        const tapeEl = document.getElementById('macroTape');
        const gridEl = document.getElementById('macroPulseGrid');
        const metaEl = document.getElementById('liveSyncMeta');
        const tapeArr = [], cardArr = [];
        for (const [k, v] of Object.entries(md.macro_pulse)) {{
          if (!v || v.now == null || v.chg_5d_pct == null || v.chg_20d_pct == null || v.status === 'FAILED') {{
            tapeArr.push(`<span class='tape-item'><b>${{k}}</b> <span style='color:#f87171;'>❌ 수집실패</span></span>`);
            cardArr.push(`<div class="subcard" style="border-color:#b91c1c;background:#251419;"><div class="muted">${{k}}</div><div style="font-size:16px;font-weight:bold;color:#f87171;margin:6px 0;">❌ 수집 실패</div><div class="src-tag warn">${{v ? v.source : '응답 없음'}}<br>🕒 ${{md.fetched_at}}</div></div>`);
          }} else {{
            const c5 = Number(v.chg_5d_pct), c20 = Number(v.chg_20d_pct);
            const c5Cls = c5 >= 0 ? 'up' : 'dn';
            const c20Cls = c20 >= 0 ? 'up' : 'dn';
            const arr5 = c5 >= 0 ? '▲ +' : '▼ ', arr20 = c20 >= 0 ? '▲ +' : '▼ ';
            tapeArr.push(`<span class='tape-item'><b>${{k}}</b> ${{v.now}} (<span class='${{c5Cls}}'>${{arr5}}${{c5.toFixed(2)}}</span>)</span>`);
            const badge = macroBadgeJS(k, Number(v.now), c20);
            const srcCls = v.status === 'FALLBACK' ? 'src-tag warn' : 'src-tag';
            cardArr.push(`
              <div class="subcard">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
                  <span class="muted" style="font-weight:600;color:#cbd5e1;">${{k}}</span>
                  <span style="font-size:11px;padding:2px 6px;border-radius:999px;background:rgba(30,41,59,0.9);border:1px solid rgba(148,163,184,0.2);">${{badge}}</span>
                </div>
                <div class="kpi-num" style="margin:6px 0 4px 0;color:#fff;">${{v.now}}</div>
                <div style="font-size:12px;">5일 <span class="${{c5Cls}}">${{arr5}}${{c5.toFixed(2)}}</span> <span class="muted">/</span> 20일 <span class="${{c20Cls}}">${{arr20}}${{c20.toFixed(2)}}</span></div>
                <div class="muted" style="font-size:11.5px;margin-top:4px;">${{MACRO_HELP_JS[k] || ''}}</div>
                <details class="mini-help"><summary>ℹ️ 숫자 기준 보기 ▾</summary><div class="mini-help-body">${{MACRO_GUIDE_JS[k] || ''}}</div></details>
                <div class="${{srcCls}}">📡 ${{v.source}}<br>🕒 ${{v.fetched_at}}</div>
              </div>`);
          }}
        }}
        const tapeTrackEl = document.getElementById('macroTapeTrack');
        if (tapeTrackEl) {{
          const oneSet = tapeArr.join('');
          tapeTrackEl.innerHTML = oneSet + oneSet;
        }} else if (tapeEl) {{
          tapeEl.innerHTML = tapeArr.join('');
        }}
        if (gridEl) gridEl.innerHTML = cardArr.join('');
        if (metaEl) metaEl.innerHTML = `🟢 실시간 시세: <b>${{md.fetched_at}}</b> · AI 기준: {brief['us_market_close_date']}`;
      }}
    }}

    if (pResp && pResp.ok) {{
      const pd = await pResp.json();
      if (pd && pd.status === 'OK' && Array.isArray(pd.top_markets) && pd.top_markets.length > 0) {{
        const probEl = document.getElementById('polyProbVal');
        const riskEl = document.getElementById('polyRiskVal');
        const sumEl = document.getElementById('polySummaryTxt');
        const gridEl = document.getElementById('polyCardsGrid');
        const srcEl = document.getElementById('polySrcLine');
        if (probEl) {{
          probEl.textContent = pd.gambler_up_prob_pct + '%';
          probEl.className = pd.gambler_up_prob_pct >= 54 ? 'up' : (pd.gambler_up_prob_pct <= 46 ? 'dn' : 'neu');
        }}
        if (riskEl) riskEl.textContent = pd.risk_on_score_0_100 + ' / 100';
        if (sumEl) sumEl.textContent = pd.summary_kr || '';
        if (srcEl) srcEl.innerHTML = `📡 출처: ${{pd.source}} &nbsp;|&nbsp; 🕒 수집시각: ${{pd.fetched_at}}`;
        if (gridEl) {{
          gridEl.innerHTML = pd.top_markets.map(pm => {{
            const tCls = pm.sentiment_tilt > 0.05 ? 'up' : (pm.sentiment_tilt < -0.05 ? 'dn' : 'neu');
            const badge = pm.sentiment_tilt > 0.05 ? "<span class='tag-up'>▲ 주식 호재</span>" : (pm.sentiment_tilt < -0.05 ? "<span class='tag-dn'>▼ 주식 경계</span>" : "<span class='tag-neu'>● 중립 참고</span>");
            const volK = '$' + Math.round(pm.volume_24h_usd / 1000).toLocaleString() + 'K';
            const gTxt = POLY_GUIDE_JS[pm.category] || '실제 현금이 걸린 글로벌 예측 시장 실시간 확률입니다.';
            return `
              <div class="subcard">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;gap:4px;flex-wrap:wrap;">
                  <span class="pill" style="font-size:11px;">${{pm.category}} ${{badge}}</span>
                  <span class="muted">24h 베팅액 ${{volK}}</span>
                </div>
                <div style="font-size:13.2px;font-weight:bold;color:#fff;margin-bottom:6px;line-height:1.35;">${{pm.title}}</div>
                <div class="${{tCls}}" style="font-size:14.5px;margin-bottom:4px;">▶ 유력: ${{pm.lead_outcome}} (${{pm.lead_prob_pct}}%)</div>
                <div class="muted" style="font-size:12px;margin-bottom:6px;">${{pm.interp_kr}}</div>
                <details class="mini-help"><summary>ℹ️ 이게 주식에 무슨 뜻? ▾</summary><div class="mini-help-body">${{gTxt}}</div></details>
              </div>`;
          }}).join('');
        }}
      }}
    }}
  }} catch (e) {{}}
  if (btn) btn.textContent = '🔄 실시간 갱신';
}}

// --- 5. PATCH v1.7 VISITOR COUNTER & AI LOSS-RECOVERY SPLIT-HEDGE COACH ---
async function loadVisitCounter() {{
  const el = document.getElementById('visitBadge');
  if (!el) return;
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!base && !IS_VERCEL) {{ el.style.display = 'none'; return; }}
  const counted = sessionStorage.getItem('qcc_visit_counted');
  const mode = counted ? 'get' : 'hit';
  try {{
    const r = await fetch(`${{base}}/api/visits?mode=${{mode}}`);
    if (r.ok) {{
      const d = await r.json();
      if (d && d.ok && d.total != null) {{
        sessionStorage.setItem('qcc_visit_counted', '1');
        el.textContent = `👁️ 오늘 ${{Number(d.today || 1).toLocaleString()}} · 누적 ${{Number(d.total).toLocaleString()}}`;
        return;
      }}
    }}
  }} catch (e) {{}}
  el.style.display = 'none';
}}

function loadHedgeSaved() {{
  ['hedgeTicker', 'hedgeAvg', 'hedgeQty'].forEach(id => {{
    const v = localStorage.getItem('qcc_' + id);
    if (v !== null && document.getElementById(id)) document.getElementById(id).value = v;
  }});
}}

async function runHedgeCoach() {{
  const rawTk = (document.getElementById('hedgeTicker').value || '').trim();
  const avgP = Number(document.getElementById('hedgeAvg').value);
  const qty = Number(document.getElementById('hedgeQty').value);
  const out = document.getElementById('hedgeOut');
  if (!rawTk || !(avgP > 0) || !(qty > 0)) {{
    out.innerHTML = '<span style="color:#f59e0b;">⚠️ 종목명(예: NVDA, 삼성전자), 평균 매수가, 보유 수량을 모두 입력해 주세요.</span>';
    return;
  }}
  localStorage.setItem('qcc_hedgeTicker', rawTk);
  localStorage.setItem('qcc_hedgeAvg', String(avgP));
  localStorage.setItem('qcc_hedgeQty', String(qty));

  const normTk = normalizeTicker(rawTk);
  out.innerHTML = `⏳ <b>${{normTk}}</b> 실시간 1년 차트를 불러와 추가 하락 위험도와 분할 헷징 지지선을 계산 중...`;

  try {{
    let cd = null;
    if (IS_LOCAL_SERVER) {{
      const r = await fetch(`${{API_BASE}}/api/ohlcv?ticker=${{encodeURIComponent(normTk)}}`);
      if (r.ok) cd = await r.json();
    }} else {{
      const live = await fetchLiveYahooChart(normTk);
      if (live) cd = parseYahooToChartData(live.res, live.resolvedTicker);
    }}
    if (!cd || !cd.candles || cd.candles.length < 30) {{
      out.innerHTML = `<span style="color:#ef4444;">❌ <b>${{normTk}}</b>의 실시간 시세를 찾지 못했습니다. 미국 티커(예: NVDA) 또는 한국 6자리 코드(예: 005930)를 확인해 주세요.</span>`;
      return;
    }}

    const c = cd.candles;
    const closes = c.map(x => x.close);
    const highs = c.map(x => x.high);
    const lows = c.map(x => x.low);
    const nowP = closes[closes.length - 1];
    const isKR = (cd.ticker || normTk).endsWith('.KS') || (cd.ticker || normTk).endsWith('.KQ');
    const fmtP = p => isKR ? Math.round(p).toLocaleString() + '원' : '$' + Number(p).toFixed(2);

    const pnlPct = ((nowP / avgP) - 1) * 100;
    const needUpPct = pnlPct < 0 ? ((avgP / nowP) - 1) * 100 : 0;
    const rsi14 = calcRSI(closes, 14);
    const ma20 = closes.slice(-20).reduce((a, b) => a + b, 0) / 20;
    const ma60 = closes.slice(-Math.min(60, closes.length)).reduce((a, b) => a + b, 0) / Math.min(60, closes.length);
    const ma200 = closes.slice(-Math.min(200, closes.length)).reduce((a, b) => a + b, 0) / Math.min(200, closes.length);
    const vs20 = ((nowP / ma20) - 1) * 100;
    const vs60 = ((nowP / ma60) - 1) * 100;
    const vs200 = ((nowP / ma200) - 1) * 100;

    // 14-day ATR (volatility range) for realistic support re-entry zones
    let atrSum = 0;
    const atrN = Math.min(14, c.length - 1);
    for (let i = c.length - atrN; i < c.length; i++) {{
      const tr = Math.max(highs[i] - lows[i], Math.abs(highs[i] - closes[i - 1]), Math.abs(lows[i] - closes[i - 1]));
      atrSum += tr;
    }}
    const atr14 = atrSum / atrN;
    const atrPct = (atr14 / nowP) * 100;

    // Downside Risk Score (0~100): higher = stronger downtrend risk, lower = oversold bounce likely
    let risk = 50;
    if (vs200 < 0) risk += 15; else risk -= 12;
    if (vs60 < 0) risk += 10; else risk -= 8;
    if (vs20 < -2) risk += 8; else if (vs20 > 2) risk -= 6;
    if (ma20 < ma60) risk += 7; else risk -= 6;
    if (rsi14 <= 32) risk -= 24;       // Oversold brake! Selling here risks selling at the bottom
    else if (rsi14 <= 40) risk -= 8;
    else if (rsi14 >= 68) risk += 10;  // Bounce resistance
    risk = Math.max(15, Math.min(85, Math.round(risk)));
    const bounceProb = 100 - risk;

    // Support re-entry prices (1st support = -2.2 ATR or -7%, 2nd support = -4.0 ATR or -14%)
    const drop1 = Math.max(0.06, Math.min(0.12, (atrPct * 2.2) / 100));
    const drop2 = Math.max(0.12, Math.min(0.22, (atrPct * 4.0) / 100));
    const sup1 = nowP * (1 - drop1);
    const sup2 = nowP * (1 - drop2);
    const rebuyAvg = (sup1 + sup2) / 2;

    // Split-hedge math (30% trim -> rebuy at avg of sup1 & sup2)
    const trimFrac = risk >= 60 ? 0.30 : 0.20;
    const trimQty = Math.max(1, Math.round(qty * trimFrac));
    const cashFreed = trimQty * nowP;
    const rebuyQty = cashFreed / rebuyAvg;
    const extraShares = Math.max(0, rebuyQty - trimQty);
    const newTotalQty = (qty - trimQty) + rebuyQty;
    const newAvgP = (qty * avgP) / newTotalQty; // same original invested cost spread over more shares!

    let verdictTitle = '', verdictColor = '#f59e0b', actionHtml = '';
    if (rsi14 <= 33) {{
      verdictTitle = '🛡️ 바닥 투매 주의 — 지금은 팔지 말고 반등 대기가 유리합니다';
      verdictColor = '#22c55e';
      actionHtml = `
        • <b>AI 진단:</b> 현재 RSI가 <b>${{rsi14}}</b>로 이미 단기 과매도(너무 많이 빠진 자리)입니다. 지금 겁나서 팔면 <b>최저점에 던지고 바로 반등 구경할 위험</b>이 큽니다.<br>
        • <b>권장 대응:</b> 당장 손절 대신 보유 유지 → 단기 반등으로 <b>20일선(${{fmtP(ma20)}})</b> 부근까지 올라올 때 부담되는 비중의 20% 정도만 덜어내는 편이 훨씬 안전합니다.
      `;
    }} else if (risk >= 60) {{
      verdictTitle = `⚡ 하락 추세 경계 (추가 하락 위험 ${{risk}}%) — 전량 매도 금지, 30% 분할 헷징 고려`;
      verdictColor = '#ef4444';
      actionHtml = `
        • <b>AI 진단:</b> 20일선(${{vs20.toFixed(1)}}%)·60일선(${{vs60.toFixed(1)}}%)·200일선(${{vs200.toFixed(1)}}%) 대비 약세 흐름이라 추가 하락 위험이 높습니다.<br>
        • <b>안전한 분할 헷징 시나리오 (전량 손절 절대 금지!):</b><br>
          &nbsp;&nbsp;1) 보유 <b>${{qty}}주 중 ${{trimQty}}주(약 30%)</b>만 지금 현금화 (확보 현금 약 <b>${{fmtP(cashFreed)}}</b>)<br>
          &nbsp;&nbsp;2) 만약 더 빠지면 → <b>1차 지지선 ${{fmtP(sup1)}} (-${{(drop1*100).toFixed(0)}}%)</b>에 절반 재매수, <b>2차 지지선 ${{fmtP(sup2)}} (-${{(drop2*100).toFixed(0)}}%)</b>에 나머지 재매수<br>
          &nbsp;&nbsp;3) <b>기대 효과:</b> 추가 돈을 안 넣어도 보유 수량이 <b>+${{extraShares.toFixed(1)}}주</b> 늘어나고, 내 평단가가 <b>${{fmtP(avgP)}} → ${{fmtP(newAvgP)}}</b>로 낮아집니다! (반대로 바로 반등해도 나머지 70% 물량이 수익 회복에 참여)
      `;
    }} else {{
      verdictTitle = `⚖️ 중립·방향성 탐색 (하락 위험 ${{risk}}% / 반등 ${{bounceProb}}%) — 성급한 손절보다 기준선 대기`;
      verdictColor = '#f59e0b';
      actionHtml = `
        • <b>AI 진단:</b> 뚜렷한 붕괴도, 극단적 과매도도 아닌 숨 고르기 구간입니다. 지금 성급하게 팔면 수수료·세금만 내고 방향을 놓치기 쉽습니다.<br>
        • <b>대응 기준선:</b> <b>20일선(${{fmtP(ma20)}})</b> 위로 안착하면 보유 유지 / 반대로 <b>1차 지지선(${{fmtP(sup1)}})</b>이 깨질 때만 <b>${{trimQty}}주(20%)</b> 부분 방어 현금화 후 <b>${{fmtP(sup2)}}</b> 부근 재매수를 검토하세요.
      `;
    }}

    // Option B (v2.1 M3FT Dynamic Inverse Beta Hedge): keep 100% spot shares, offset downside with 1x inverse ETF
    const curVal = qty * nowP;
    const invEtf = isKR ? 'KODEX 인버스 (114800 · 1배)' : 'PSQ (나스닥 1배 인버스) 또는 SH (S&P 1배 인버스)';
    const dynHedgeRatio = risk >= 60 ? Math.min(0.45, Math.max(0.25, risk / 180)) : (risk >= 45 ? 0.20 : 0.0);
    const dynHedgeAmt = curVal * dynHedgeRatio;
    const optionBHtml = dynHedgeRatio > 0
      ? `<div style="margin-top:10px;padding:10px 12px;border-radius:8px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
           <b>🛡️ [옵션 B · M3FT 동적 인버스 베타 헷징] 현물을 팔기 싫을 때:</b><br>
           • 보유 중인 <b>${{cd.ticker || normTk}} ${{qty}}주</b>를 1주도 팔지 않고 그대로 유지하면서,<br>
           • 현재 평가액(<b>${{fmtP(curVal)}}</b>)의 <b>약 ${{Math.round(dynHedgeRatio*100)}}% (약 ${{fmtP(dynHedgeAmt)}})</b> 규모로 <b>${{invEtf}}</b>를 별도 단기 방어용으로 매수해 시장 하락분(베타)을 부분 상쇄합니다.<br>
           <span class="muted">• 20일선(${{fmtP(ma20)}}) 회복 시 인버스만 정리! (※ 레버리지 인버스 2~3배는 음의 복리 위험이 커 1배 인버스만 권장)</span>
         </div>`
      : `<div style="margin-top:10px;padding:9px 12px;border-radius:8px;background:rgba(255,255,255,0.03);border:1px solid var(--border);font-size:12.5px;color:var(--text-2);">
           🛡️ <b>[옵션 B · 동적 인버스 헷징]:</b> 현재 하락 위험(${{risk}}%)이 낮거나 과매도 구간이므로 <b>인버스 헷지 필요 비중 0%</b> (불필요한 헷지 비용 절약)
         </div>`;

    const pnlCls = pnlPct >= 0 ? 'up' : 'dn';
    out.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
        <b style="font-size:15.5px;color:${{verdictColor}};">${{verdictTitle}}</b>
        <span class="pill">${{cd.ticker || normTk}} 현재가 <b>${{fmtP(nowP)}}</b></span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
        <span class="pill">현재 손익률: <span class="${{pnlCls}}">${{pnlPct >= 0 ? '▲ +' : '▼ '}}${{pnlPct.toFixed(1)}}%</span></span>
        <span class="pill">본전 필요 상승률: <span class="up">+${{needUpPct.toFixed(1)}}%</span></span>
        <span class="pill">추가 하락 위험도: <span class="dn">${{risk}}%</span></span>
        <span class="pill">과매도 반등 가능성: <span class="up">${{bounceProb}}%</span></span>
        <span class="pill">RSI(14): <b>${{rsi14}}</b></span>
      </div>
      <div style="margin-bottom:8px;">${{actionHtml}}</div>
      ${{optionBHtml}}
      <div class="src-tag" style="color:var(--text-3);">
        ⚠️ <b>중요 안전 안내:</b> 어떤 AI도 단기 저점을 100% 맞출 수 없습니다. 한 번에 전량 매도·재매수(올인)는 반등 시 손실만 확정할 위험이 크므로, 반드시 <b>분할 대응(옵션 A) 또는 1배 인버스 부분 헷징(옵션 B) 참고용</b>으로만 활용해 주세요.
      </div>
    `;
  }} catch (err) {{
    out.innerHTML = '<span style="color:#ef4444;">⚠️ 시세 조회 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.</span>';
  }}
}}

// --- 6. PATCH v1.8 TABBED APP SWITCHER & LINKS MODAL ---
function switchTab(tabId) {{
  document.body.classList.toggle('tab-part3', tabId === 'part3');
  const panels = document.querySelectorAll('.tab-panel');
  panels.forEach(p => {{
    if (tabId === 'all' || p.dataset.tab === tabId) p.classList.add('active');
    else p.classList.remove('active');
  }});
  document.querySelectorAll('.tab-btn').forEach(b => {{
    if (b.dataset.tab === tabId) b.classList.add('tab-active');
    else b.classList.remove('tab-active');
  }});
  try {{ sessionStorage.setItem('qcc_active_tab', tabId); }} catch (e) {{}}
  window.scrollTo({{ top: 0, behavior: 'instant' }});
  if (tabId === 'part3' || tabId === 'all') {{
    setTimeout(() => {{
      resizeAllCharts();
      if (chart) chart.timeScale().fitContent();
      if (rsiChart) rsiChart.timeScale().fitContent();
      if (macdChart) macdChart.timeScale().fitContent();
    }}, 60);
  }}
  if (tabId === 'part6' || tabId === 'all') {{
    if (!themeFlowData) loadThemeMoneyFlow(false);
  }}
}}

function toggleLinksModal(open) {{
  const m = document.getElementById('linksModal');
  if (m) m.classList.toggle('open', !!open);
}}

function toggleOrchModal(open) {{
  const m = document.getElementById('orchModal');
  if (m) m.classList.toggle('open', !!open);
}}

document.addEventListener('keydown', (e) => {{
  if (e.key === 'Escape') {{
    toggleLinksModal(false);
    toggleOrchModal(false);
    closeRrPopup();
  }}
}});

async function loadLiveBreakingNews() {{
  const el = document.getElementById('liveNewsStrip');
  if (!el) return;
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!base && !IS_VERCEL) {{ el.style.display = 'none'; return; }}
  try {{
    const r = await fetch(`${{base}}/api/news`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const d = await r.json();
    if (!d || d.status !== 'OK' || !Array.isArray(d.items) || d.items.length === 0) {{
      el.innerHTML = `<span class="muted">⚠️ 실시간 속보 피드 일시 지연 (${{d ? d.fetched_at : ''}})</span>`;
      return;
    }}
    const summaryTxt = d.shock_count > 0
      ? `⚡ 실시간 미국 속보 ${{d.items.length}}건 (충격 키워드 ${{d.shock_count}}건 · ${{d.fetched_at}}) 보기 ▾`
      : `📰 실시간 미국 증시 속보 ${{d.items.length}}건 (${{d.fetched_at}}) 보기 ▾`;
    const rows = d.items.map((it, idx) => {{
      const tagClr = it.is_shock ? '#e5a93c' : 'var(--text-2)';
      const koHtml = it.title_ko
        ? ` <span style="color:var(--text);font-weight:600;">(${{escapeHtml(it.title_ko)}})</span>`
        : '';
      const safeTitle = escapeHtml(it.title || '');
      const innerTitle = `${{safeTitle}}${{koHtml}}`;
      const titleHtml = it.link
        ? `<a href="${{it.link}}" target="_blank" rel="noopener noreferrer" style="color:var(--text-2);text-decoration:none;">${{innerTitle}} ↗</a>`
        : innerTitle;
      const biasMap = {{
        bullish: '<span class="tag-up" style="font-size:10.5px;">▲ 호재</span>',
        bearish: '<span class="tag-dn" style="font-size:10.5px;">▼ 악재</span>',
        mixed: '<span class="tag-neu" style="font-size:10.5px;">⚖️ 혼조</span>',
        neutral: '<span class="pill" style="font-size:10.2px;padding:1px 6px;">● 중립</span>',
      }};
      const impactHtml = it.impact_note
        ? `<div style="margin-top:3px;padding-left:2px;font-size:11.8px;line-height:1.45;">${{biasMap[it.impact_bias] || biasMap.neutral}}<span class="muted" style="margin-left:5px;">${{escapeHtml(it.impact_note)}}</span></div>`
        : '';
      const sepStyle = idx < d.items.length - 1 ? 'margin-bottom:8px;padding-bottom:7px;border-bottom:1px dashed var(--border);' : 'margin-bottom:2px;';
      return `<div style="${{sepStyle}}line-height:1.45;"><span style="color:${{tagClr}};font-weight:600;margin-right:6px;">[${{escapeHtml(it.tag || '속보')}}]</span>${{titleHtml}}${{impactHtml}}</div>`;
    }}).join('');
    el.innerHTML = `<details class="mini-help" style="margin-top:0;"><summary style="color:${{d.shock_count > 0 ? '#e5a93c' : 'var(--text-2)'}};">${{summaryTxt}}</summary><div class="mini-help-body">${{rows}}</div></details>`;
  }} catch (e) {{
    el.innerHTML = '<span class="muted">⚠️ 실시간 속보 피드 연결 지연</span>';
  }}
}}

function applyColorScheme(mode) {{
  const isKr = (mode === 'kr');
  document.body.classList.toggle('kr-colors', isKr);
  const btn = document.getElementById('colorModeBtn');
  if (btn) {{
    btn.innerHTML = isKr
      ? '🎨 <span class="up">빨강↑</span>/<span class="dn">파랑↓</span>'
      : '🎨 <span class="up">초록↑</span>/<span class="dn">빨강↓</span>';
  }}
  if (candleSeries) {{
    const u = isKr ? '#f04452' : '#089981';
    const d = isKr ? '#3182f6' : '#f23645';
    candleSeries.applyOptions({{ upColor: u, downColor: d, wickUpColor: u, wickDownColor: d }});
  }}
}}

function toggleColorScheme() {{
  const next = document.body.classList.contains('kr-colors') ? 'us' : 'kr';
  try {{ localStorage.setItem('qcc_color_mode', next); }} catch (e) {{}}
  applyColorScheme(next);
}}

// --- 7. PATCH v2.7.2 SEAMLESS INTERACTIVE LED TICKER MARQUEE (MOUSE + TOUCH DRAG) ---
function initTickerMarquee() {{
  const el = document.getElementById('macroTape');
  if (!el) return;
  let paused = false;
  let isDown = false;
  let startX = 0;
  let startScroll = 0;
  let resumeTimer = null;
  let acc = 0;

  const pauseBriefly = (ms = 1200) => {{
    paused = true;
    clearTimeout(resumeTimer);
    resumeTimer = setTimeout(() => {{ if (!isDown) paused = false; }}, ms);
  }};

  el.addEventListener('mouseenter', () => {{ paused = true; clearTimeout(resumeTimer); }});
  el.addEventListener('mouseleave', () => {{ isDown = false; el.classList.remove('dragging'); paused = false; }});

  // Mouse drag
  el.addEventListener('mousedown', (e) => {{
    isDown = true;
    paused = true;
    el.classList.add('dragging');
    startX = e.pageX;
    startScroll = el.scrollLeft;
  }});
  window.addEventListener('mouseup', () => {{
    if (!isDown) return;
    isDown = false;
    el.classList.remove('dragging');
    pauseBriefly(900);
  }});
  window.addEventListener('mousemove', (e) => {{
    if (!isDown) return;
    e.preventDefault();
    const walk = (e.pageX - startX) * 1.2;
    el.scrollLeft = startScroll - walk;
    const half = el.scrollWidth / 2;
    if (half > 0) {{
      if (el.scrollLeft >= half) {{ el.scrollLeft -= half; startScroll -= half; }}
      else if (el.scrollLeft <= 0) {{ el.scrollLeft += half; startScroll += half; }}
    }}
  }});

  // Wheel horizontal scrub
  el.addEventListener('wheel', (e) => {{
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {{
      e.preventDefault();
      el.scrollLeft += e.deltaY * 0.8;
      pauseBriefly(1200);
    }}
  }}, {{ passive: false }});

  // Touch drag (native smooth scroll + auto pause/resume)
  el.addEventListener('touchstart', () => {{ paused = true; clearTimeout(resumeTimer); }}, {{ passive: true }});
  el.addEventListener('touchend', () => {{ pauseBriefly(1400); }}, {{ passive: true }});

  // Smooth slow LED glide (~32px/sec)
  function step() {{
    if (!paused && !isDown && document.visibilityState === 'visible') {{
      const half = el.scrollWidth / 2;
      if (half > 50) {{
        acc += 0.55;
        if (acc >= 1) {{
          const move = Math.floor(acc);
          acc -= move;
          el.scrollLeft += move;
          if (el.scrollLeft >= half) el.scrollLeft -= half;
        }}
      }}
    }}
    requestAnimationFrame(step);
  }}
  requestAnimationFrame(step);
}}

// --- 8. PATCH v3.0 SUPABASE GOOGLE AUTH + PRIVATE PORTFOLIO SANDBOX & AI COACH ---
let sbClient = null;
let sbUser = null;
const PF_LOCAL_KEY = 'qcc_portfolio_sandbox_v3';
let pfState = {{ target_amount: 5000, hedge_style: 'split', custom_strategy: '', holdings: [] }};
let pfMetaSaveTimer = null;

const STYLE_LABELS = {{
  conservative: '🛡️ 안정·배당형',
  split: '⚖️ 균형·분할매매형',
  inverse: '🚀 공격·성장형',
  cash: '💎 장기 적립·존버형',
  swing: '⚡ 단기 스윙·모멘텀형',
}};

function escapeHtml(s) {{
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}}

function loadLocalPortfolio() {{
  try {{
    const raw = JSON.parse(localStorage.getItem(PF_LOCAL_KEY) || 'null');
    if (raw && typeof raw === 'object') {{
      pfState = {{
        target_amount: Number(raw.target_amount) || 5000,
        hedge_style: raw.hedge_style || 'split',
        custom_strategy: String(raw.custom_strategy || '').slice(0, 240),
        holdings: Array.isArray(raw.holdings) ? raw.holdings : [],
      }};
    }}
  }} catch (e) {{}}
  applyPortfolioInputs();
}}

function applyPortfolioInputs() {{
  const tEl = document.getElementById('pfTarget');
  const hEl = document.getElementById('pfHedgeStyle');
  const cEl = document.getElementById('pfCustomStrategy');
  if (tEl) tEl.value = pfState.target_amount || 5000;
  if (hEl) hEl.value = pfState.hedge_style || 'split';
  if (cEl) cEl.value = pfState.custom_strategy || '';
}}

async function persistPortfolio() {{
  try {{ localStorage.setItem(PF_LOCAL_KEY, JSON.stringify(pfState)); }} catch (e) {{}}
  const badge = document.getElementById('pfSyncBadge');
  if (sbClient && sbUser) {{
    try {{
      const {{ error }} = await sbClient.from('user_portfolios').upsert({{
        user_id: sbUser.id,
        target_amount: Number(pfState.target_amount) || 0,
        currency: 'KRW',
        hedge_style: pfState.hedge_style || 'split',
        custom_strategy: String(pfState.custom_strategy || '').slice(0, 240),
        holdings: pfState.holdings || [],
        watchlist: getWatchlist(),
        updated_at: new Date().toISOString(),
      }}, {{ onConflict: 'user_id' }});
      if (!error && badge) {{
        badge.innerHTML = '☁️ <span class="up">구글 클라우드 저장 완료</span>';
      }} else if (error && badge) {{
        badge.innerHTML = '⚠️ 클라우드 저장 지연 (로컬 보관됨)';
      }}
    }} catch (e) {{}}
  }}
}}

async function syncFromSupabase() {{
  if (!sbClient || !sbUser) return;
  const badge = document.getElementById('pfSyncBadge');
  try {{
    const {{ data, error }} = await sbClient
      .from('user_portfolios')
      .select('target_amount, hedge_style, custom_strategy, holdings, watchlist')
      .eq('user_id', sbUser.id)
      .maybeSingle();
    if (!error && data) {{
      pfState = {{
        target_amount: Number(data.target_amount) || 5000,
        hedge_style: data.hedge_style || 'split',
        custom_strategy: String(data.custom_strategy || '').slice(0, 240),
        holdings: Array.isArray(data.holdings) ? data.holdings : [],
      }};
      try {{ localStorage.setItem(PF_LOCAL_KEY, JSON.stringify(pfState)); }} catch (e) {{}}
      if (Array.isArray(data.watchlist) && data.watchlist.length > 0) {{
        try {{ localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(data.watchlist.slice(0, 20))); }} catch (e) {{}}
        refreshWatchlist();
      }} else if (JSON.stringify(getWatchlist()) !== JSON.stringify(DEFAULT_WATCHLIST)) {{
        persistPortfolio();
      }}
      applyPortfolioInputs();
      if (badge) badge.innerHTML = '☁️ <span class="up">구글 계정 동기화 중</span>';
      refreshPortfolioSandbox();
      await syncDrawingsFromSupabase();
    }} else if (!error && !data && pfState.holdings.length > 0) {{
      // Migrate existing local sandbox into cloud on first login
      await persistPortfolio();
      await syncDrawingsFromSupabase();
    }} else if (!error && badge) {{
      badge.innerHTML = '☁️ <span class="up">구글 계정 연결됨</span>';
      await syncDrawingsFromSupabase();
    }}
  }} catch (e) {{}}
}}

function updateAuthUI(user) {{
  sbUser = user || null;
  const btn = document.getElementById('authBtn');
  const badge = document.getElementById('pfSyncBadge');
  if (sbUser) {{
    const shortId = (sbUser.email || '내 계정').split('@')[0].slice(0, 12);
    if (btn) btn.innerHTML = `🟢 ${{shortId}} · 로그아웃`;
    if (badge) badge.innerHTML = '☁️ <span class="up">구글 계정 동기화 중</span>';
  }} else {{
    if (btn) btn.innerHTML = '🔐 구글 로그인';
    if (badge) badge.innerHTML = '💾 로컬 저장 (구글 로그인 시 클라우드 동기화)';
  }}
  updateDrawSyncBadge();
}}

async function initSupabaseAuth() {{
  if (typeof window.supabase === 'undefined') return;
  try {{
    sbClient = window.supabase.createClient(SUPABASE_URL, SUPABASE_KEY);
    const {{ data }} = await sbClient.auth.getSession();
    updateAuthUI(data && data.session ? data.session.user : null);
    if (sbUser) await syncFromSupabase();
    sbClient.auth.onAuthStateChange(async (_event, session) => {{
      updateAuthUI(session ? session.user : null);
      if (session && session.user) await syncFromSupabase();
    }});
  }} catch (e) {{}}
}}

async function handleAuthClick() {{
  if (!sbClient) {{
    alert('인증 모듈을 불러오는 중입니다. 잠시 후 다시 눌러주세요.');
    return;
  }}
  if (sbUser) {{
    if (confirm('로그아웃 하시겠습니까? (클라우드에 저장된 계좌는 안전하게 유지됩니다)')) {{
      await sbClient.auth.signOut();
      updateAuthUI(null);
    }}
    return;
  }}
  try {{
    const {{ error }} = await sbClient.auth.signInWithOAuth({{
      provider: 'google',
      options: {{ redirectTo: window.location.origin + window.location.pathname }},
    }});
    if (error) {{
      alert('구글 로그인 연결 전입니다: ' + error.message);
    }}
  }} catch (e) {{
    alert('구글 로그인 중 오류가 발생했습니다.');
  }}
}}

function savePortfolioMeta(refetch = false) {{
  const tEl = document.getElementById('pfTarget');
  const hEl = document.getElementById('pfHedgeStyle');
  const cEl = document.getElementById('pfCustomStrategy');
  pfState.target_amount = Math.max(0, Number(tEl ? tEl.value : 5000) || 0);
  pfState.hedge_style = hEl ? hEl.value : 'split';
  pfState.custom_strategy = cEl ? String(cEl.value || '').trim().slice(0, 240) : '';
  persistPortfolio();
  if (refetch || !pfLastAnalyzed.length) refreshPortfolioSandbox();
  else renderPortfolioTableAndAdvice();
}}

function savePortfolioMetaDebounced() {{
  const tEl = document.getElementById('pfTarget');
  const hEl = document.getElementById('pfHedgeStyle');
  const cEl = document.getElementById('pfCustomStrategy');
  pfState.target_amount = Math.max(0, Number(tEl ? tEl.value : 5000) || 0);
  pfState.hedge_style = hEl ? hEl.value : 'split';
  pfState.custom_strategy = cEl ? String(cEl.value || '').trim().slice(0, 240) : '';
  if (pfLastAnalyzed.length) renderPortfolioTableAndAdvice();
  clearTimeout(pfMetaSaveTimer);
  pfMetaSaveTimer = setTimeout(() => persistPortfolio(), 450);
}}

function addPortfolioHolding() {{
  const tkInp = document.getElementById('pfAddTicker');
  const qtyInp = document.getElementById('pfAddQty');
  const avgInp = document.getElementById('pfAddAvg');
  const curSel = document.getElementById('pfAddCur');
  const rawName = (tkInp ? tkInp.value : '').trim();
  const normTk = normalizeTicker(rawName);
  const qty = Number(qtyInp ? qtyInp.value : 0);
  const avg = Number(avgInp ? avgInp.value : 0);
  const avgCur = (curSel ? curSel.value : 'KRW').toUpperCase();
  if (!normTk || !(qty > 0) || !(avg > 0)) {{
    alert('종목명(예: QQQ, NVDA, 삼성전자), 수량, 평단가를 모두 입력해 주세요.');
    return;
  }}
  const item = {{ ticker: normTk, name_kr: rawName !== normTk ? rawName : '', qty, avg_price: avg, avg_currency: avgCur }};
  const idx = pfState.holdings.findIndex(h => h.ticker === normTk);
  if (idx >= 0) {{
    pfState.holdings[idx] = item;
  }} else if (pfState.holdings.length < 30) {{
    pfState.holdings.push(item);
  }}
  if (tkInp) tkInp.value = '';
  if (qtyInp) qtyInp.value = '';
  if (avgInp) avgInp.value = '';
  persistPortfolio();
  refreshPortfolioSandbox();
}}

let pfDisplayCurrency = localStorage.getItem('qcc_pf_disp_cur') || 'KRW';
let pfSortKey = localStorage.getItem('qcc_pf_sort_key') || 'val';
let pfSortDir = localStorage.getItem('qcc_pf_sort_dir') || 'desc';
let pfLastAnalyzed = [];

function sortPortfolioBy(key) {{
  if (pfSortKey === key) {{
    pfSortDir = (pfSortDir === 'desc') ? 'asc' : 'desc';
  }} else {{
    pfSortKey = key;
    pfSortDir = (key === 'name') ? 'asc' : 'desc';
  }}
  try {{
    localStorage.setItem('qcc_pf_sort_key', pfSortKey);
    localStorage.setItem('qcc_pf_sort_dir', pfSortDir);
  }} catch (e) {{}}
  renderPortfolioTableAndAdvice();
}}

function updatePfSortIcons() {{
  ['name', 'qty', 'price', 'pnl', 'val', 'risk'].forEach(k => {{
    const el = document.getElementById('pfSort_' + k);
    if (!el) return;
    if (k === pfSortKey) el.innerHTML = pfSortDir === 'asc' ? '<span class="up">▲</span>' : '<span class="dn">▼</span>';
    else el.textContent = '⇅';
  }});
}}

function setPfDisplayCurrency(cur, btnEl) {{
  pfDisplayCurrency = (cur === 'USD') ? 'USD' : 'KRW';
  try {{ localStorage.setItem('qcc_pf_disp_cur', pfDisplayCurrency); }} catch (e) {{}}
  document.querySelectorAll('#pfCurToggle .tf-btn').forEach(b => {{
    b.classList.toggle('active', b.dataset.cur === pfDisplayCurrency);
  }});
  if (pfLastAnalyzed.length) renderPortfolioTableAndAdvice();
  else refreshPortfolioSandbox();
}}

function removePortfolioHolding(tk) {{
  pfState.holdings = pfState.holdings.filter(h => h.ticker !== tk);
  persistPortfolio();
  refreshPortfolioSandbox();
}}

// --- 8B. PATCH v3.1 ACCOUNT SCREENSHOT AI AUTO-IMPORTER (GEMINI VISION + LOCAL OCR FALLBACK) ---
let scannedCandidates = [];

function compressImageToBase64(file, maxW = 1280, maxH = 2200, quality = 0.88) {{
  return new Promise((resolve, reject) => {{
    const reader = new FileReader();
    reader.onload = () => {{
      const img = new Image();
      img.onload = () => {{
        const scale = Math.min(1, maxW / Math.max(img.width, 1), maxH / Math.max(img.height, 1));
        const w = Math.round(img.width * scale);
        const h = Math.round(img.height * scale);
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, w, h);
        const dataUrl = canvas.toDataURL('image/jpeg', quality);
        resolve(dataUrl.split(',')[1]);
      }};
      img.onerror = reject;
      img.src = reader.result;
    }};
    reader.onerror = reject;
    reader.readAsDataURL(file);
  }});
}}

function renderScanPreview(list, engineLabel) {{
  scannedCandidates = list || [];
  const box = document.getElementById('pfScanPreview');
  if (!box) return;
  if (!scannedCandidates.length) {{
    box.style.display = 'block';
    box.innerHTML = `<div class="subcard" style="border-color:rgba(239,83,80,0.4);"><span class="dn">⚠️ 스크린샷에서 종목·수량·평단가를 찾지 못했습니다.</span> <span class="muted">글자가 잘 보이도록 보유 종목 화면만 캡처해서 다시 올려보세요.</span></div>`;
    return;
  }}
  const rowsHtml = scannedCandidates.map((it, idx) => {{
    const cur = (it.avg_currency || it.currency || 'KRW').toUpperCase() === 'USD' ? 'USD' : 'KRW';
    return `
    <tr>
      <td><input type="checkbox" id="scChk_${{idx}}" checked></td>
      <td><input id="scTk_${{idx}}" value="${{normalizeTicker(it.ticker || it.name_kr || '')}}" style="width:102px;padding:5px 7px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.5px;"></td>
      <td><input id="scQty_${{idx}}" type="number" step="any" value="${{it.qty}}" style="width:76px;padding:5px 7px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.5px;"></td>
      <td><input id="scAvg_${{idx}}" type="number" step="any" value="${{it.avg_price}}" style="width:98px;padding:5px 7px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.5px;"></td>
      <td><select id="scCur_${{idx}}" style="padding:5px 6px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12px;"><option value="KRW" ${{cur==='KRW'?'selected':''}}>원(KRW)</option><option value="USD" ${{cur==='USD'?'selected':''}}>달러($)</option></select></td>
      <td class="muted" style="font-size:11.5px;">${{it.name_kr || ''}}</td>
    </tr>`;
  }}).join('');
  box.style.display = 'block';
  box.innerHTML = `
    <div class="subcard" style="border-color:var(--up-bd);">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <b style="font-size:13.5px;color:var(--text);">✨ ${{scannedCandidates.length}}개 종목 인식 완료 <span class="pill" style="font-size:11px;margin-left:4px;">${{engineLabel}}</span></b>
        <div style="display:flex;gap:6px;">
          <button class="btn" style="padding:5px 12px;font-size:12.5px;" onclick="applyScannedHoldings()">✅ 선택 종목 한 번에 계좌 등록</button>
          <button class="btn dark" style="padding:5px 10px;font-size:12px;" onclick="document.getElementById('pfScanPreview').style.display='none'">닫기</button>
        </div>
      </div>
      <div class="muted" style="font-size:11.5px;margin-bottom:8px;">티커·수량·평단가·통화(원/$)를 1초 확인한 뒤 <b>[한 번에 계좌 등록]</b>을 눌러주세요.</div>
      <div class="tbl-wrap"><table>
        <tr><th>선택</th><th>티커</th><th>수량(주)</th><th>평단가</th><th>평단 통화</th><th>인식 종목명</th></tr>
        ${{rowsHtml}}
      </table></div>
    </div>
  `;
}}

function applyScannedHoldings() {{
  let added = 0;
  for (let i = 0; i < scannedCandidates.length; i++) {{
    const chk = document.getElementById('scChk_' + i);
    if (!chk || !chk.checked) continue;
    const tk = normalizeTicker((document.getElementById('scTk_' + i)?.value || '').trim());
    const qty = Number(document.getElementById('scQty_' + i)?.value || 0);
    const avg = Number(document.getElementById('scAvg_' + i)?.value || 0);
    const avgCur = (document.getElementById('scCur_' + i)?.value || 'KRW').toUpperCase();
    const nameKr = (scannedCandidates[i] && scannedCandidates[i].name_kr) ? String(scannedCandidates[i].name_kr) : '';
    if (!tk || !(qty > 0) || !(avg > 0)) continue;
    const item = {{ ticker: tk, name_kr: nameKr, qty, avg_price: avg, avg_currency: avgCur }};
    const idx = pfState.holdings.findIndex(h => h.ticker === tk);
    if (idx >= 0) pfState.holdings[idx] = item;
    else if (pfState.holdings.length < 25) pfState.holdings.push(item);
    added++;
  }}
  const box = document.getElementById('pfScanPreview');
  if (box) box.style.display = 'none';
  if (added > 0) {{
    persistPortfolio();
    refreshPortfolioSandbox();
  }}
}}

function handleScreenshotDrop(e) {{
  e.preventDefault();
  const dz = document.getElementById('pfDropZone');
  if (dz) dz.style.borderColor = 'var(--border-strong)';
  const files = e.dataTransfer && e.dataTransfer.files;
  if (files && files.length) handleScreenshotFiles(files);
}}

async function handleScreenshotFile(file) {{
  return handleScreenshotFiles([file]);
}}

async function handleScreenshotFiles(fileList) {{
  const imgs = Array.from(fileList || []).filter(f => f && f.type && f.type.startsWith('image/')).slice(0, 5);
  if (!imgs.length) {{
    alert('이미지 파일(PNG, JPG, WebP)을 최대 5장까지 올려주세요!');
    return;
  }}
  const st = document.getElementById('pfScanStatus');
  if (st) st.innerHTML = `⏳ <b>AI가 계좌 스크린샷 ${{imgs.length}}장을 동시 분석 중입니다...</b> (2~4초 소요, 분석 후 즉시 폐기)`;
  try {{
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    let usedEngine = 'Gemini Vision';
    const errors = [];
    const results = await Promise.all(imgs.map(async (file) => {{
      const base64 = await compressImageToBase64(file, 1280, 2200, 0.88);
      const r = await fetch(`${{base}}/api/parse-screenshot`, {{
        method: 'POST',
        headers: {{ 'Content-Type': 'application/json' }},
        body: JSON.stringify({{ imageBase64: base64, mimeType: 'image/jpeg' }}),
      }});
      if (!r.ok) {{ errors.push('HTTP ' + r.status); return []; }}
      const j = await r.json();
      if (j && j.status === 'OK') {{
        if (j.model) usedEngine = `Gemini Vision (${{j.model}})`;
        return j.holdings || [];
      }}
      errors.push((j && j.error) ? j.error : '인식 실패');
      return [];
    }}));

    // Merge & deduplicate overlapping holdings across scrolled screenshots!
    const mergedMap = new Map();
    for (const arr of results) {{
      for (const h of arr) {{
        const key = normalizeTicker(h.ticker || h.name_kr || '');
        if (!key) continue;
        if (!mergedMap.has(key)) mergedMap.set(key, {{ ...h, ticker: key }});
      }}
    }}
    const merged = Array.from(mergedMap.values());
    if (!merged.length && errors.length) {{
      if (st) st.innerHTML = `<span class="dn">⚠️ Gemini Vision 인식 실패 (${{errors[0]}}) — 잠시 후 다시 시도해 주세요.</span>`;
      return;
    }}
    renderScanPreview(merged, `${{usedEngine}} · ${{imgs.length}}장 병합`);
    if (st) st.innerHTML = `✅ <b>${{usedEngine}}</b> ${{imgs.length}}장 분석·중복 제거 완료 (${{merged.length}}개 종목)! 확인 후 한 번에 등록하세요.`;
  }} catch (err) {{
    if (st) st.innerHTML = '<span class="dn">⚠️ 이미지 분석 중 오류가 발생했습니다. 다시 시도해 주세요.</span>';
  }}
}}

// Allow Ctrl+V paste of a brokerage screenshot while on Part 5!
document.addEventListener('paste', (e) => {{
  const p5 = document.querySelector('.tab-panel[data-tab="part5"]');
  if (!p5 || !p5.classList.contains('active')) return;
  const items = (e.clipboardData && e.clipboardData.items) || [];
  for (const it of items) {{
    if (it.type && it.type.startsWith('image/')) {{
      const f = it.getAsFile();
      if (f) {{ handleScreenshotFile(f); break; }}
    }}
  }}
}});

async function refreshPortfolioSandbox() {{
  const tbody = document.getElementById('pfBody');
  const goalEl = document.getElementById('pfGoalBar');
  const advEl = document.getElementById('pfAiAdvice');
  const fxEl = document.getElementById('pfFxNote');
  if (!tbody || !advEl) return;

  if (!pfState.holdings || pfState.holdings.length === 0) {{
    tbody.innerHTML = '<tr><td colspan="6" class="muted" style="text-align:center;">아직 등록된 종목이 없습니다. 위 입력창에서 내 보유 종목을 추가해 보세요!</td></tr>';
    if (goalEl) goalEl.innerHTML = '';
    advEl.innerHTML = '<span class="muted">🤖 종목을 1개 이상 추가하시면 오늘 시장 상황과 내 보유 종목 차트를 결합해 맞춤 AI 조언을 만들어 드립니다.</span>';
    return;
  }}

  tbody.innerHTML = `<tr><td colspan="6" class="muted" style="text-align:center;">⏳ ${{pfState.holdings.length}}개 보유 종목 실시간 시세 &amp; AI 차트 진단 중...</td></tr>`;

  // Fetch REAL live USD/KRW FX rate using 1mo range (avoids <=10 timestamp rejection!)
  let usdKrw = 1340;
  let fxLiveOk = false;
  try {{
    const fxLive = await fetchLiveYahooChart('KRW=X', '1mo', '1d');
    if (fxLive && fxLive.res && fxLive.res.meta && Number.isFinite(fxLive.res.meta.regularMarketPrice)) {{
      usdKrw = Number(fxLive.res.meta.regularMarketPrice);
      fxLiveOk = true;
    }}
  }} catch (e) {{}}
  window._lastUsdKrw = usdKrw;
  if (fxEl) fxEl.innerHTML = `💱 적용 환율: <b>1달러 = ${{usdKrw.toLocaleString('ko-KR', {{ minimumFractionDigits: 2, maximumFractionDigits: 2 }})}}원</b> (${{fxLiveOk ? 'Yahoo 실시간' : '기본값'}}) · 개인정보 수집 없음`;

  const analyzed = await Promise.all(pfState.holdings.map(async (h) => {{
    try {{
      const live = await fetchLiveYahooChart(h.ticker, '1y', '1d');
      if (!live) return {{ ...h, error: '시세 조회 실패' }};
      const cd = parseYahooToChartData(live.res, live.resolvedTicker);
      if (!cd.candles || cd.candles.length < 20) return {{ ...h, error: '데이터 부족' }};
      const closes = cd.candles.map(x => x.close);
      const nowP = (live.res.meta && Number.isFinite(live.res.meta.regularMarketPrice))
        ? Number(live.res.meta.regularMarketPrice)
        : closes[closes.length - 1];
      const yhName = (live.res.meta && (live.res.meta.shortName || live.res.meta.longName)) || '';
      const rsi14 = calcRSI(closes, 14);
      const ma20 = closes.slice(-20).reduce((a, b) => a + b, 0) / 20;
      const ma200Arr = closes.slice(-Math.min(200, closes.length));
      const ma200 = ma200Arr.reduce((a, b) => a + b, 0) / ma200Arr.length;
      const isKR = (cd.ticker || h.ticker).endsWith('.KS') || (cd.ticker || h.ticker).endsWith('.KQ');
      // Auto-detect KRW avg_price for US stocks (e.g. Toss Securities KRW display mode!)
      let avgIsKrw = isKR || (String(h.avg_currency || '').toUpperCase() === 'KRW');
      if (!avgIsKrw && !isKR && h.avg_price > nowP * 20) {{
        avgIsKrw = true;
      }}
      const nowP_krw = isKR ? nowP : (nowP * usdKrw);
      const avgP_krw = avgIsKrw ? h.avg_price : (h.avg_price * usdKrw);
      const pnlPct = avgP_krw > 0 ? ((nowP_krw / avgP_krw) - 1) * 100 : 0;
      const valKrw = nowP_krw * h.qty;
      const costKrw = avgP_krw * h.qty;
      const pnlKrw = valKrw - costKrw;
      let atrSum = 0, atrCnt = 0;
      const startAtr = Math.max(1, cd.candles.length - 14);
      for (let i = startAtr; i < cd.candles.length; i++) {{
        const cCur = cd.candles[i], cPrev = cd.candles[i - 1];
        const tr = Math.max(cCur.high - cCur.low, Math.abs(cCur.high - cPrev.close), Math.abs(cCur.low - cPrev.close));
        if (Number.isFinite(tr)) {{ atrSum += tr; atrCnt++; }}
      }}
      const atr14 = atrCnt > 0 ? atrSum / atrCnt : nowP * 0.04;
      const supportPrice = Math.max(nowP * 0.05, nowP - 1.5 * atr14);
      const isLev = /(2X|3X|TQQQ|SQQQ|SOXL|SOXS|QLD|QID|SNXX|NVDL|TSLL|CONL|UPRO|SPXL|레버리지|인버스)/i.test((h.ticker || '') + ' ' + (h.name_kr || '') + ' ' + yhName);
      let risk = 50;
      if (nowP < ma200) risk += 15; else risk -= 12;
      if (nowP < ma20) risk += 10; else risk -= 8;
      if (rsi14 <= 32) risk -= 22; else if (rsi14 >= 70) risk += 12;
      risk = Math.max(15, Math.min(85, Math.round(risk)));
      return {{ ...h, resolved: cd.ticker || h.ticker, yhName, isKR, avgIsKrw, nowP, nowP_krw, rsi14, ma20, ma200, atr14, supportPrice, isLev, pnlPct, valKrw, costKrw, pnlKrw, risk }};
    }} catch (e) {{
      return {{ ...h, error: '조회 오류' }};
    }}
  }}));

  pfLastAnalyzed = analyzed;
  renderPortfolioTableAndAdvice();
  renderRrReviewBoard(false);
}}

function renderPortfolioTableAndAdvice() {{
  const tbody = document.getElementById('pfBody');
  const goalEl = document.getElementById('pfGoalBar');
  const advEl = document.getElementById('pfAiAdvice');
  if (!tbody || !advEl) return;
  updatePfSortIcons();

  const usdKrw = window._lastUsdKrw || 1340;
  const dir = pfSortDir === 'asc' ? 1 : -1;
  const getDispPlain = (it) => {{
    const cleanTk = (it.ticker || '').replace(/\\.(KS|KQ)$/, '');
    if (it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk) return it.name_kr;
    if (TICKER_LABELS[it.ticker]) return TICKER_LABELS[it.ticker];
    return it.yhName || it.ticker || '';
  }};
  const sorted = [...pfLastAnalyzed].sort((a, b) => {{
    if (a.error && !b.error) return 1;
    if (!a.error && b.error) return -1;
    if (a.error && b.error) return 0;
    if (pfSortKey === 'name') return getDispPlain(a).localeCompare(getDispPlain(b), 'ko') * dir;
    if (pfSortKey === 'qty') return ((a.qty || 0) - (b.qty || 0)) * dir;
    if (pfSortKey === 'price') return ((a.nowP_krw || 0) - (b.nowP_krw || 0)) * dir;
    if (pfSortKey === 'pnl') return ((a.pnlPct || 0) - (b.pnlPct || 0)) * dir;
    if (pfSortKey === 'risk') return ((a.risk || 0) - (b.risk || 0)) * dir;
    return ((a.valKrw || 0) - (b.valKrw || 0)) * dir;
  }});

  let totalValKrw = 0, totalCostKrw = 0, levValKrw = 0;
  const adviceLines = [];
  const style = pfState.hedge_style || 'split';
  const styleLabel = STYLE_LABELS[style] || STYLE_LABELS.split;
  const customMemo = String(pfState.custom_strategy || '').trim();

  const highRatePressure = /(고금리|긴축|매파)/.test(String(BRAIN_CTX.macro_regime || '') + ' ' + String(BRAIN_CTX.macro_verdict || '') + ' ' + (BRAIN_CTX.reflection_lessons || []).join(' '));
  tbody.innerHTML = sorted.map(it => {{
    const cleanTk = it.ticker.replace(/\\.(KS|KQ)$/, '');
    const rawBaseName = (it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk)
      ? it.name_kr
      : (TICKER_LABELS[it.ticker] || it.yhName || cleanTk);
    const adviceName = String(rawBaseName || cleanTk).replace(/\\s*\\([^)]+\\)$/, '').trim() || cleanTk;
    const disp = (adviceName.toUpperCase() !== cleanTk.toUpperCase())
      ? `${{adviceName}} <span class="muted" style="font-size:11px;">(${{cleanTk}})</span>`
      : cleanTk;
    const safeSym = String(it.resolved || it.ticker || '').replace(/'/g, '');
    const chip = `<button type="button" class="pf-stock-chip" onmouseenter="scheduleRrPopup('${{safeSym}}')" onmouseleave="cancelRrHoverTimer()" onclick="openRrPopup('${{safeSym}}', true)">📈 ${{escapeHtml(adviceName)}}</button>`;
    if (it.error) {{
      return `<tr><td><b>${{disp}}</b></td><td colspan="4" class="dn">${{it.error}}</td><td><button class="btn dark" style="padding:4px 8px;" onclick="removePortfolioHolding('${{it.ticker}}')">✕</button></td></tr>`;
    }}
    totalValKrw += it.valKrw;
    totalCostKrw += it.costKrw;
    if (it.isLev) levValKrw += it.valKrw;
    const showUsd = (pfDisplayCurrency === 'USD') && !it.isKR;
    const avgP_krw = it.avgIsKrw ? it.avg_price : (it.avg_price * usdKrw);
    const avgP_usd = it.avgIsKrw ? (it.avg_price / usdKrw) : it.avg_price;
    const fmtKrw = n => Math.round(n).toLocaleString('ko-KR') + '원';
    const fmtUsd = (n, maxD = 2) => '$' + Number(n).toLocaleString('en-US', {{ minimumFractionDigits: 2, maximumFractionDigits: maxD }});
    const avgDisp = showUsd ? fmtUsd(avgP_usd, 2) : fmtKrw(avgP_krw);
    const nowMainDisp = it.isKR ? fmtKrw(it.nowP) : (showUsd ? fmtUsd(it.nowP, 4) : fmtKrw(it.nowP_krw));
    const nowSubDisp = !it.isKR ? (showUsd ? fmtKrw(it.nowP_krw) : fmtUsd(it.nowP, 4)) : '';
    const pnlCls = it.pnlPct >= 0 ? 'up' : 'dn';
    const exactValStr = showUsd ? fmtUsd(it.valKrw / usdKrw, 2) : fmtKrw(it.valKrw);
    const exactPnlStr = showUsd
      ? (it.pnlKrw >= 0 ? '+' : '-') + fmtUsd(Math.abs(it.pnlKrw) / usdKrw, 2)
      : (it.pnlKrw >= 0 ? '+' : '') + fmtKrw(it.pnlKrw);
    const valMan = Math.round(it.valKrw / 10000);
    const fmtP = p => it.isKR ? fmtKrw(p) : fmtUsd(p, 2);
    const pnlStr = `${{it.pnlPct >= 0 ? '+' : ''}}${{it.pnlPct.toFixed(1)}}%`;
    const trim25 = Math.max(1, Math.round(it.qty * 0.25));
    const trim15 = Math.max(1, Math.round(it.qty * 0.15));
    const supTxt = fmtP(it.supportPrice || it.nowP * 0.92);
    const ma20Txt = fmtP(it.ma20);
    const invName = it.isKR ? 'KODEX 인버스(1배)' : 'PSQ/SH(1배 인버스)';
    let stTag = '<span class="tag-neu">● 중립 보유</span>';
    if (it.pnlPct <= -70) {{
      stTag = '<span class="tag-dn">🚨 심층 손실(물타기금지)</span>';
      if (it.isLev) {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 레버리지 음의 복리가 누적된 극심한 손실 구간 → 추가 물타기 엄금! 지금 1~2주 분할 매매는 실익이 적으므로, 잔여 평가액(<b>${{exactValStr}}</b>) 정리·교체 여부만 냉정히 결정하세요.`);
      }} else {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 깊은 손실 구간 → 지금 성급한 추가 물타기 금지! 20일선(<b>${{ma20Txt}}</b>) 종가 안착·실적 반등 확인 전까지 관망하며 신규 자금은 다른 주도주로 분산하세요.`);
      }}
    }} else if (it.rsi14 >= 70) {{
      if (it.pnlPct >= 5) {{
        stTag = '<span class="tag-neu">🔥 단기 과열(익절검토)</span>';
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): RSI <b>${{it.rsi14}}</b> 단기 과열 + 수익 구간 → <b>${{trim15}}주(약 15~20%)</b> 분할 익절로 수익 확정·현금 확보 유리.`);
      }} else if (it.pnlPct >= -5) {{
        stTag = '<span class="tag-neu">🔥 단기 과열(본전권)</span>';
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): RSI <b>${{it.rsi14}}</b> 단기 과열권에서 본전 부근 도달 → 단기 숨고르기 대비 <b>${{trim15}}주</b> 소량 비중 축소 또는 20일선(<b>${{ma20Txt}}</b>) 이탈 방어선 설정.`);
      }} else {{
        stTag = '<span class="tag-neu">🔥 반등 과열(추격금지)</span>';
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 손실 중이나 최근 단기 급반등으로 RSI <b>${{it.rsi14}}</b> 과열권${{highRatePressure && it.isLev ? ' (고금리·매파 경계 구간)' : ''}} → 지금 추가 물타기(추격 매수) 금지! 단기 되밀림이 나올 수 있으니 20일선(<b>${{ma20Txt}}</b>) 지지 확인을 기다리거나, 비중이 부담스럽다면 반등 틈타 <b>${{trim15}}주</b>만 리스크 축소 고려.`);
      }}
    }} else if (it.rsi14 <= 33) {{
      stTag = '<span class="tag-up">🛡️ 과매도(투매금지)</span>';
      if (it.pnlPct >= 0) {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 수익 유지 중이나 RSI <b>${{it.rsi14}}</b> 단기 급락 과매도 → 공포 투매보다 20일선(<b>${{ma20Txt}}</b>) 반등 회복 여부 관찰.`);
      }} else {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): RSI <b>${{it.rsi14}}</b> 과매도 바닥권 → 지금 손절하면 최저점 투매 위험! 추가 물타기 없이 20일선(<b>${{ma20Txt}}</b>) 기술적 반등 대기.`);
      }}
    }} else if (it.risk >= 60) {{
      stTag = `<span class="tag-dn">⚡ 하락경계 (${{it.risk}}%)</span>`;
      if (it.pnlPct >= 5) {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 수익 중이나 20일선(<b>${{ma20Txt}}</b>) 아래 하락 전환 경계 → 수익 보존을 위해 <b>${{trim25}}주(약 25%)</b> 분할 익절 후 재진입 대기 권장.`);
      }} else if (it.isLev && it.pnlPct <= -35) {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 레버리지 상품 깊은 손실 + 20일선(<b>${{ma20Txt}}</b>) 아래 약세 → 횡보만 해도 가치가 녹는 구조입니다. 물타기 중단, 반등 시마다 <b>${{trim25}}주</b>씩 현금·현물로 단계 전환 권장.`);
      }} else if (style === 'conservative') {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 20일선(<b>${{ma20Txt}}</b>) 아래 약세 → <b>안정·배당형</b> 기준 추가 매수 중단, 변동성 부담이 크면 반등 시 <b>${{trim25}}주(약 25%)</b> 현금·배당(SCHD 등)으로 전환 고려.`);
      }} else if (style === 'swing') {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 20일선(<b>${{ma20Txt}}</b>) 이탈 약세 → <b>단기 스윙형</b> 기준 추세 훼손 경계! <b>${{supTxt}}</b> 지지 실패 시 <b>${{trim25}}주</b> 우선 정리해 주도주로 자금 회전 고려.`);
      }} else if (style === 'split') {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 20일선(<b>${{ma20Txt}}</b>) 아래 약세 → <b>균형·분할매매형</b> 기준 <b>${{trim25}}주(약 25%)</b>만 유동화해 지지선(<b>${{supTxt}}</b>) 재매수·평단 개선 여력 확보.`);
      }} else if (style === 'inverse') {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 20일선(<b>${{ma20Txt}}</b>) 아래 약세 → <b>공격·성장형</b> 기준 현물 유지 + 평가액 25%(약 <b>${{Math.round(valMan*0.25).toLocaleString()}}만 원</b>) <b>${{invName}}</b> 단기 헷지.`);
      }} else {{
        adviceLines.push(`• ${{chip}} (손익 <span class="${{pnlCls}}">${{pnlStr}}</span>): 20일선(<b>${{ma20Txt}}</b>) 아래 약세 → <b>장기 적립형</b> 기준 성급한 물타기 중단, 20일선(<b>${{ma20Txt}}</b>) 종가 회복 전까지 신규 현금만 분할 대기.`);
      }}
    }} else if (it.nowP >= it.ma20 && it.nowP >= it.ma200) {{
      stTag = '<span class="tag-up">▲ 추세 건강</span>';
    }}
    return `
      <tr class="w-row">
        <td style="cursor:pointer;" onclick="switchTab('part3'); loadChart('${{it.resolved}}')"><b style="color:#38bdf8;text-decoration:underline;">${{disp}}</b></td>
        <td class="nw">${{it.qty}}주<br><span class="muted">평단 ${{avgDisp}}</span></td>
        <td class="nw"><b>${{nowMainDisp}}</b>${{nowSubDisp ? `<br><span class="muted" style="font-size:11px;">${{nowSubDisp}}</span>` : ''}}</td>
        <td class="nw"><span class="${{pnlCls}}">${{it.pnlPct >= 0 ? '▲ +' : '▼ '}}${{it.pnlPct.toFixed(2)}}%</span> <span class="muted" style="font-size:11px;">(${{exactPnlStr}})</span><br><b>${{exactValStr}}</b></td>
        <td>${{stTag}}<br><span class="muted">RSI ${{it.rsi14}} · 20일선 ${{it.nowP >= it.ma20 ? '위' : '아래'}}</span></td>
        <td><button class="btn dark" style="padding:4px 8px;" onclick="removePortfolioHolding('${{it.ticker}}')">✕</button></td>
      </tr>
    `;
  }}).join('');

  const exactTotalVal = Math.round(totalValKrw);
  const exactTotalPnl = Math.round(totalValKrw - totalCostKrw);
  const totalPnlPct = totalCostKrw > 0 ? ((totalValKrw / totalCostKrw) - 1) * 100 : 0;
  const totalPnlCls = totalPnlPct >= 0 ? 'up' : 'dn';
  const targetKrw = Math.max(10000, (Number(pfState.target_amount) || 5000) * 10000);
  const goalPct = Math.min(100, Math.round((exactTotalVal / targetKrw) * 10000) / 100);
  const remainKrw = Math.max(0, targetKrw - exactTotalVal);

  if (goalEl) {{
    goalEl.innerHTML = `
      <div class="subcard" style="padding:12px 14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
          <span style="font-size:13.5px;font-weight:700;color:var(--text);">💼 총 평가액 <b>${{exactTotalVal.toLocaleString('ko-KR')}}원</b> <span class="${{totalPnlCls}}">(${{totalPnlPct >= 0 ? '▲ +' : '▼ '}}${{totalPnlPct.toFixed(2)}}% · ${{exactTotalPnl >= 0 ? '+' : ''}}${{exactTotalPnl.toLocaleString('ko-KR')}}원)</span></span>
          <span class="pill">🎯 목표 ${{(Number(pfState.target_amount)||5000).toLocaleString('ko-KR')}}만 원 중 <b class="up">${{goalPct.toFixed(2)}}%</b> 달성 ${{remainKrw > 0 ? `(남은 금액 ${{remainKrw.toLocaleString('ko-KR')}}원)` : '🎉 목표 달성!'}}</span>
        </div>
        <div class="wtrack" style="height:9px;"><div class="wfill" style="width:${{goalPct}}%;background:var(--up);"></div></div>
      </div>
    `;
  }}

  const levWeightPct = totalValKrw > 0 ? (levValKrw / totalValKrw) * 100 : 0;
  const memoIsCons = /(원금|안전|안정|배당|보수|방어|지키)/.test(customMemo);
  const memoIsLong = /(적립|매달|장기|존버|복리)/.test(customMemo);
  const memoIsSwing = /(단타|스윙|손절|빠르|교체|모멘텀)/.test(customMemo);
  let styleAlignHtml = '';
  if ((style === 'conservative' || memoIsCons) && levWeightPct >= 20) {{
    styleAlignHtml = `<span class="dn">⚠️ 방식 충돌 주의:</span> <b>안정·원금방어</b>를 원하시지만 현재 레버리지(2X/3X) 비중이 <b>${{levWeightPct.toFixed(1)}}%</b>입니다. 반등 구간마다 현물·배당·현금 비중으로 점진 전환하는 것이 목표와 맞습니다.`;
  }} else if (style === 'swing' || memoIsSwing) {{
    styleAlignHtml = `<span class="neu">⚡ 스윙·원칙 실행:</span> 20일선 이탈 종목은 빠르게 비중을 줄이고, RSI 과열이 아닌 20일선 위 주도주로만 교체해 자금 회전율을 높이세요.`;
  }} else if (style === 'cash' || memoIsLong) {{
    styleAlignHtml = `<span class="up">💎 장기 적립 실행:</span> 공포 매도보다 목표 <b>${{(Number(pfState.target_amount)||5000).toLocaleString('ko-KR')}}만 원</b>까지 매달 일정 현금을 우량 지수·주도주에 분할 투입하는 전략이 유리합니다.`;
  }} else if (style === 'inverse' && levWeightPct >= 40) {{
    styleAlignHtml = `<span class="neu">🚀 고변동성 관리:</span> 레버리지 비중이 <b>${{levWeightPct.toFixed(1)}}%</b>로 높습니다. 횡보장 음의 복리를 피하려면 급락장 1배 인버스 단기 방어와 현금 버퍼를 함께 두세요.`;
  }} else {{
    styleAlignHtml = `<span class="up">✅ 원칙 점검:</span> 현재 목표 <b>${{(Number(pfState.target_amount)||5000).toLocaleString('ko-KR')}}만 원</b>(달성률 ${{goalPct.toFixed(1)}}%) 기준으로 종목별 실제 손익률과 20일선 위치를 반영해 대응하세요.`;
  }}
  const memoDispHtml = customMemo ? `<div style="margin-top:4px;" class="muted">📝 내 원칙: <i>"${{escapeHtml(customMemo)}}"</i></div>` : '';

  const mktSummary = ORCH_CB_CNT >= 2
    ? `<span class="dn">🚨 오늘 시장 안전 점검 경고 ${{ORCH_CB_CNT}}개</span> — 신규 매수를 멈추고 방어에 집중하세요.`
    : (ORCH_CB_CNT === 1
      ? `<span class="neu">🟡 오늘 시장 안전 점검 경고 1개 (출렁임 주의)</span> — 신규 매수는 대기현금의 <b>${{ORCH_ADJ_PCT}}%</b> 이내로 천천히 분할 접근하세요.`
      : `<span class="up">🟢 오늘 시장 안전 점검 통과</span> — 대기현금의 <b>${{ORCH_ADJ_PCT}}%</b> 수준으로 차분히 분할 매수 가능한 환경입니다.`);

  const detailHtml = adviceLines.length > 0
    ? adviceLines.join('<br>')
    : '<span class="up">✅ 현재 보유 중인 모든 종목이 뚜렷한 붕괴나 과열 없이 안정적인 흐름입니다. 기존 계획대로 천천히 보유하세요.</span>';

  const prevDeepOut = document.getElementById('pfDeepAiOut');
  const keepDeepHtml = prevDeepOut ? prevDeepOut.innerHTML : '';

  advEl.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
      <b style="color:var(--text);">🤖 AI 오늘의 내 계좌 종합 처방</b>
      <button class="btn" id="pfDeepAiBtn" style="padding:5px 12px;font-size:12px;" onclick="requestDeepPortfolioCoach()">✨ 내 투자방식 반영 AI 심층 처방</button>
    </div>
    <div style="margin-bottom:8px;">• <b>내 투자 방식:</b> <span class="pill" style="font-size:11.5px;padding:2px 8px;">${{styleLabel}}</span> &nbsp;${{styleAlignHtml}}${{memoDispHtml}}</div>
    <div style="margin-bottom:8px;">• <b>시장 환경:</b> ${{mktSummary}}</div>
    <div style="padding-top:8px;border-top:1px dashed var(--border);">
      <div class="muted" style="font-size:11.5px;margin-bottom:6px;">💡 종목 이름에 마우스를 올리거나 터치하면 <b>AI 추천 봉(일·주·월) + 1:2 손익비 작도 팝업</b>이 열립니다.</div>
      ${{detailHtml}}
    </div>
    <div id="pfDeepAiOut" style="margin-top:10px;">${{keepDeepHtml}}</div>
  `;
}}

async function requestDeepPortfolioCoach() {{
  const out = document.getElementById('pfDeepAiOut');
  const btn = document.getElementById('pfDeepAiBtn');
  if (!out || !pfLastAnalyzed.length) {{
    alert('먼저 보유 종목을 1개 이상 추가해 주세요.');
    return;
  }}
  const valid = pfLastAnalyzed.filter(x => !x.error);
  if (!valid.length) return;
  const totalValKrw = valid.reduce((a, b) => a + (b.valKrw || 0), 0);
  const totalCostKrw = valid.reduce((a, b) => a + (b.costKrw || 0), 0);
  const totalPnlPct = totalCostKrw > 0 ? ((totalValKrw / totalCostKrw) - 1) * 100 : 0;
  const style = pfState.hedge_style || 'split';
  const styleLabel = STYLE_LABELS[style] || STYLE_LABELS.split;
  const marketNote = ORCH_CB_CNT >= 2
    ? `시장 안전 점검 경고 ${{ORCH_CB_CNT}}개 (매수 보류·방어 구간)`
    : (ORCH_CB_CNT === 1 ? `시장 안전 점검 경고 1개 (출렁임 주의, 대기현금 ${{ORCH_ADJ_PCT}}% 이내 분할)` : `시장 안전 점검 통과 (대기현금 ${{ORCH_ADJ_PCT}}% 분할 가능)`);

  const payload = {{
    targetAmountMan: Number(pfState.target_amount) || 5000,
    totalValMan: Math.round(totalValKrw / 10000),
    totalPnlPct: Number(totalPnlPct.toFixed(2)),
    styleLabel,
    customStrategy: String(pfState.custom_strategy || '').trim(),
    marketNote,
    brainContext: BRAIN_CTX,
    holdings: valid.map(it => {{
      const cleanTk = String(it.ticker || '').replace(/\\.(KS|KQ)$/, '');
      const nm = (it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk) ? it.name_kr : (TICKER_LABELS[it.ticker] || it.yhName || cleanTk);
      return {{
        name: nm,
        weightPct: totalValKrw > 0 ? Number(((it.valKrw / totalValKrw) * 100).toFixed(1)) : 0,
        pnlPct: Number((it.pnlPct || 0).toFixed(1)),
        rsi14: Number((it.rsi14 || 50).toFixed(1)),
        vsMa20: it.nowP >= it.ma20 ? '위' : '아래',
        isLev: Boolean(it.isLev),
      }};
    }}),
  }};

  if (btn) {{ btn.disabled = true; btn.textContent = '⏳ 심층 분석 중...'; }}
  out.innerHTML = `<div class="subcard" style="padding:10px 12px;border-color:var(--primary);"><span class="muted">✨ Gemini AI가 내 목표(${{payload.targetAmountMan.toLocaleString()}}만 원), <b>${{styleLabel}}</b>${{payload.customStrategy ? ' + 주관식 원칙' : ''}}, 보유 종목 손익률을 종합 분석하고 있습니다... (2~4초)</span></div>`;
  try {{
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${{base}}/api/portfolio-coach`, {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/json' }},
      body: JSON.stringify(payload),
    }});
    const j = await r.json();
    if (!j || j.status !== 'OK' || !j.advice) {{
      throw new Error((j && j.error) ? j.error : '응답 오류');
    }}
    const a = j.advice;
    const items = (a.action_items || []).map(x => `<li style="margin-bottom:4px;">${{escapeHtml(x)}}</li>`).join('');
    out.innerHTML = `
      <div class="subcard" style="padding:13px 15px;border-color:var(--primary);background:var(--primary-bg);">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px;">
          <b style="color:var(--text);font-size:13.5px;">✨ AI 맞춤 심층 처방 — ${{escapeHtml(a.headline || '')}}</b>
          <span class="pill" style="font-size:10.5px;">${{escapeHtml(j.model || 'Gemini')}} · 저장 안 함</span>
        </div>
        <div style="font-size:13px;color:var(--text);line-height:1.6;margin-bottom:8px;">${{escapeHtml(a.goal_gap_strategy || '')}}</div>
        ${{items ? `<ul style="margin:0 0 8px 0;padding-left:18px;font-size:12.8px;color:var(--text);line-height:1.6;">${{items}}</ul>` : ''}}
        ${{a.caution ? `<div style="font-size:12.2px;padding-top:7px;border-top:1px dashed var(--border-strong);" class="dn">⚠️ 주의: ${{escapeHtml(a.caution)}}</div>` : ''}}
      </div>
    `;
  }} catch (e) {{
    out.innerHTML = `<div class="subcard" style="padding:10px 12px;border-color:var(--down-bd);"><span class="dn">⚠️ AI 심층 처방 실패: ${{escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}}</span></div>`;
  }} finally {{
    if (btn) {{ btn.disabled = false; btn.textContent = '✨ 내 투자방식 반영 AI 심층 처방'; }}
  }}
}}

// --- 8C. PATCH v3.2.4 AI OPTIMAL TIMEFRAME + 1:2 RISK-REWARD POPUP ---
let rrChart = null, rrCandleSeries = null, rrBoundSeries = null;
const rrCache = new Map();
let rrCurrent = null;
let rrHoverTimer = null, rrCloseTimer = null, rrPinned = false, rrRafId = null;

function formatRrPrice(p, isKR) {{
  if (p == null || !isFinite(p)) return '-';
  if (isKR) return Math.round(p).toLocaleString('ko-KR') + '원';
  return '$' + Number(p).toLocaleString('en-US', {{ minimumFractionDigits: Math.abs(p) < 2 ? 4 : 2, maximumFractionDigits: Math.abs(p) < 2 ? 4 : 2 }});
}}

function chooseOptimalRrTimeframe(it, style) {{
  if (style === 'swing' || (it && (it.rsi14 >= 70 || it.rsi14 <= 33))) {{
    return {{ tf: '1d', lbl: '일봉', reason: '단기 과열·과매도 또는 스윙 전략이라 일봉 기준 타점이 가장 정확합니다.' }};
  }}
  if (style === 'cash' || style === 'conservative' || (it && it.pnlPct <= -50)) {{
    return {{ tf: '1mo', lbl: '월봉', reason: '장기 투자 방식 또는 깊은 조정 구간이라 월봉으로 큰 추세와 지지선을 보는 게 유리합니다.' }};
  }}
  return {{ tf: '1wk', lbl: '주봉', reason: '중기 추세와 지지·저항을 노이즈 없이 판단하기 좋은 주봉을 선택했습니다.' }};
}}

function computeRrLevels(candles, nowP) {{
  let atrSum = 0, atrCnt = 0;
  const startAtr = Math.max(1, candles.length - 14);
  for (let i = startAtr; i < candles.length; i++) {{
    const c = candles[i], p = candles[i - 1];
    const tr = Math.max(c.high - c.low, Math.abs(c.high - p.close), Math.abs(c.low - p.close));
    if (Number.isFinite(tr)) {{ atrSum += tr; atrCnt++; }}
  }}
  const atr = atrCnt > 0 ? atrSum / atrCnt : nowP * 0.05;
  const recent = candles.slice(-Math.min(20, candles.length));
  const swingLow20 = recent.reduce((m, c) => Math.min(m, c.low), nowP);
  const rawRisk = (nowP - swingLow20) > 0 ? (nowP - swingLow20) : atr * 1.4;
  const riskDist = Math.max(nowP * 0.025, Math.min(nowP * 0.30, Math.max(atr * 0.85, Math.min(atr * 2.2, rawRisk))));
  const stopPrice = Math.max(nowP * 0.05, nowP - riskDist);
  const targetPrice = nowP + riskDist * 2.0;
  return {{
    stopPrice,
    targetPrice,
    riskPct: ((stopPrice / nowP) - 1) * 100,
    rewardPct: ((targetPrice / nowP) - 1) * 100,
  }};
}}

function scheduleRrPopup(symbol) {{
  if (window.matchMedia && !window.matchMedia('(hover: hover)').matches) return;
  clearTimeout(rrCloseTimer);
  clearTimeout(rrHoverTimer);
  rrHoverTimer = setTimeout(() => openRrPopup(symbol, false), 350);
}}

function cancelRrHoverTimer() {{
  clearTimeout(rrHoverTimer);
}}

function clearRrCloseTimer() {{
  clearTimeout(rrCloseTimer);
}}

function scheduleRrCloseIfHover() {{
  if (rrPinned) return;
  clearTimeout(rrCloseTimer);
  rrCloseTimer = setTimeout(() => closeRrPopup(), 260);
}}

function closeRrPopup() {{
  clearTimeout(rrHoverTimer);
  clearTimeout(rrCloseTimer);
  rrPinned = false;
  const m = document.getElementById('rrModal');
  if (m) m.classList.remove('open');
}}

function requestRrOverlay() {{
  if (rrRafId) return;
  rrRafId = requestAnimationFrame(() => {{
    rrRafId = null;
    renderRrOverlay();
  }});
}}

function renderRrOverlay() {{
  const cv = document.getElementById('rrCanvas');
  const box = document.getElementById('rrChartBox');
  if (!cv || !box || !rrChart || !rrCandleSeries || !rrCurrent) return;
  const w = box.clientWidth, h = box.clientHeight;
  if (w <= 0 || h <= 0) return;
  const dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {{
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    cv.style.width = w + 'px';
    cv.style.height = h + 'px';
  }}
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const plotW = Math.max(20, w - 72);
  const plotH = Math.max(20, h - 24);
  const yNow = rrCandleSeries.priceToCoordinate(rrCurrent.nowP);
  const yStop = rrCandleSeries.priceToCoordinate(rrCurrent.stopPrice);
  const yTgt = rrCandleSeries.priceToCoordinate(rrCurrent.targetPrice);
  if (yNow == null || yStop == null || yTgt == null) return;

  const n = rrCurrent.candles.length;
  const lastX = rrChart.timeScale().logicalToCoordinate(n - 1);
  const xStart = lastX != null ? Math.max(plotW * 0.42, Math.min(plotW - 110, lastX - 18)) : plotW * 0.58;
  const xEnd = plotW;

  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, plotW, plotH);
  ctx.clip();

  // Reward Zone (+2R green)
  const topY = Math.min(yTgt, yNow), rewH = Math.abs(yNow - yTgt);
  ctx.fillStyle = 'rgba(8, 153, 129, 0.22)';
  ctx.fillRect(xStart, topY, xEnd - xStart, rewH);
  ctx.strokeStyle = '#089981';
  ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.moveTo(xStart, yTgt); ctx.lineTo(xEnd, yTgt); ctx.stroke();

  // Risk Zone (-1R red)
  const botTop = Math.min(yNow, yStop), riskH = Math.abs(yStop - yNow);
  ctx.fillStyle = 'rgba(242, 54, 69, 0.22)';
  ctx.fillRect(xStart, botTop, xEnd - xStart, riskH);
  ctx.strokeStyle = '#f23645';
  ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.moveTo(xStart, yStop); ctx.lineTo(xEnd, yStop); ctx.stroke();

  // Entry / Current price dashed baseline
  ctx.strokeStyle = 'rgba(245, 247, 250, 0.85)';
  ctx.lineWidth = 1.2;
  ctx.setLineDash([4, 3]);
  ctx.beginPath(); ctx.moveTo(0, yNow); ctx.lineTo(xEnd, yNow); ctx.stroke();
  ctx.setLineDash([]);

  // Clean 1:2 labels
  ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#089981';
  ctx.fillText(`목표 +${{rrCurrent.rewardPct.toFixed(1)}}% (2R)`, xStart + 6, Math.max(10, Math.min(plotH - 10, yTgt + 11)));
  ctx.fillStyle = '#f23645';
  ctx.fillText(`지지 ${{rrCurrent.riskPct.toFixed(1)}}% (1R)`, xStart + 6, Math.max(10, Math.min(plotH - 10, yStop - 11)));
  ctx.fillStyle = '#f5f7fa';
  ctx.fillText('1 : 2.0', xStart + 6, Math.max(12, Math.min(plotH - 12, yNow - 10)));
  ctx.restore();

  // Right-axis price pills
  const drawPill = (y, txt, bg) => {{
    const py = Math.max(9, Math.min(plotH - 9, y));
    ctx.fillStyle = bg;
    ctx.fillRect(plotW + 1, py - 9, 70, 18);
    ctx.fillStyle = '#f5f7fa';
    ctx.font = 'bold 10px "JetBrains Mono", monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(txt, plotW + 36, py);
  }};
  const shortPx = p => rrCurrent.isKR ? Math.round(p).toLocaleString('ko-KR') : p.toFixed(Math.abs(p) < 2 ? 4 : 2);
  drawPill(yTgt, shortPx(rrCurrent.targetPrice), '#089981');
  drawPill(yStop, shortPx(rrCurrent.stopPrice), '#f23645');
}}

async function openRrPopup(symbol, pinned = true, forcedTf = null) {{
  const modal = document.getElementById('rrModal');
  if (!modal) return;
  rrPinned = pinned || rrPinned;
  modal.classList.add('open');

  const it = pfLastAnalyzed.find(x => (x.resolved === symbol || x.ticker === symbol));
  const cleanTk = String(symbol || '').replace(/\\.(KS|KQ)$/, '');
  const rawName = (it && it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk)
    ? it.name_kr
    : (TICKER_LABELS[symbol] || (it && it.yhName) || cleanTk);
  const name = String(rawName || cleanTk).replace(/\\s*\\([^)]+\\)$/, '').trim() || cleanTk;
  const isKR = String(symbol || '').endsWith('.KS') || String(symbol || '').endsWith('.KQ');
  const aiPick = chooseOptimalRrTimeframe(it, pfState.hedge_style || 'split');
  const tf = forcedTf || aiPick.tf;
  const tfNames = {{ '1d': '일봉', '1wk': '주봉', '1mo': '월봉' }};

  document.getElementById('rrTitle').textContent = `${{name}} · 1:2 손익비 작도`;
  document.getElementById('rrAiBadge').textContent = `🤖 AI 추천: ${{aiPick.lbl}}`;
  const baseReason = forcedTf && forcedTf !== aiPick.tf
    ? `직접 선택: ${{tfNames[tf]}} (AI 기본 추천은 ${{aiPick.lbl}} — ${{aiPick.reason}})`
    : aiPick.reason;
  document.getElementById('rrReason').textContent = `${{baseReason}} · 🧠 거시: ${{BRAIN_CTX.macro_regime}} (경고 ${{BRAIN_CTX.cb_count}}개 · AI리그 5일상승 ${{BRAIN_CTX.ace_5d_prob}}%)`;
  document.querySelectorAll('#rrTfBtns .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.tf === tf));
  document.getElementById('rrStats').innerHTML = '<div class="muted" style="grid-column:1/-1;text-align:center;">⏳ 차트 불러오는 중...</div>';

  const tfMeta = {{
    '1d': {{ range: '1y', interval: '1d' }},
    '1wk': {{ range: '5y', interval: '1wk' }},
    '1mo': {{ range: 'max', interval: '1mo' }},
  }}[tf] || {{ range: '5y', interval: '1wk' }};

  const cacheKey = `${{symbol}}__${{tf}}`;
  let candles = rrCache.get(cacheKey);
  if (!candles) {{
    try {{
      let d = null;
      if (IS_VERCEL || LIVE_RELAY_BASE) {{
        const live = await fetchLiveYahooChart(symbol, tfMeta.range, tfMeta.interval);
        if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
      }}
      if (!d && IS_LOCAL_SERVER) {{
        const r = await fetch(`${{API_BASE}}/api/ohlcv?ticker=${{encodeURIComponent(symbol)}}`);
        if (r.ok) d = await r.json();
      }}
      if (!d) {{
        const r = await fetch(`static_api/ohlcv_${{encodeURIComponent(symbol)}}.json`);
        if (r.ok) d = await r.json();
      }}
      if (d && Array.isArray(d.candles) && d.candles.length > 5) {{
        candles = d.candles;
        if (tf !== '1d' && candles.length > 60) {{
          const dayGap = (new Date(candles[1].time) - new Date(candles[0].time)) / 86400000;
          if (dayGap <= 4) candles = aggregateCandles(candles, d.volumes || [], tf).candles;
        }}
        rrCache.set(cacheKey, candles);
      }}
    }} catch (e) {{}}
  }}
  if (!candles || candles.length < 5) {{
    document.getElementById('rrStats').innerHTML = '<div class="dn" style="grid-column:1/-1;text-align:center;">차트 데이터를 불러오지 못했습니다.</div>';
    return;
  }}

  const displayCandles = candles.slice(-Math.min(90, candles.length));
  const nowP = (it && Number.isFinite(it.nowP)) ? it.nowP : displayCandles[displayCandles.length - 1].close;
  const lv = computeRrLevels(displayCandles, nowP);
  rrCurrent = {{ symbol, name, tf, aiTf: aiPick.tf, candles: displayCandles, nowP, ...lv, isKR }};

  const box = document.getElementById('rrChartBox');
  if (!rrChart && typeof LightweightCharts !== 'undefined') {{
    const ct = getChartThemeOpts();
    rrChart = LightweightCharts.createChart(box, {{
      ...ct,
      width: box.clientWidth || 600,
      height: box.clientHeight || 295,
      rightPriceScale: {{ borderColor: ct.rightPriceScale.borderColor, minimumWidth: 72, scaleMargins: {{ top: 0.1, bottom: 0.1 }} }},
      timeScale: {{ borderColor: ct.timeScale.borderColor, rightOffset: 16, barSpacing: 7 }},
    }});
    const isKr = document.body.classList.contains('kr-colors');
    rrCandleSeries = rrChart.addCandlestickSeries({{
      upColor: isKr ? '#f04452' : '#089981',
      downColor: isKr ? '#3182f6' : '#f23645',
      borderVisible: false,
      wickUpColor: isKr ? '#f04452' : '#089981',
      wickDownColor: isKr ? '#3182f6' : '#f23645',
    }});
    rrBoundSeries = rrChart.addLineSeries({{
      color: 'rgba(0,0,0,0)',
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    }});
    rrChart.timeScale().subscribeVisibleLogicalRangeChange(() => requestRrOverlay());
  }} else if (rrChart) {{
    rrChart.applyOptions({{ ...getChartThemeOpts(), width: box.clientWidth || 600, height: box.clientHeight || 295 }});
    const isKr = document.body.classList.contains('kr-colors');
    rrCandleSeries.applyOptions({{
      upColor: isKr ? '#f04452' : '#089981',
      downColor: isKr ? '#3182f6' : '#f23645',
      wickUpColor: isKr ? '#f04452' : '#089981',
      wickDownColor: isKr ? '#3182f6' : '#f23645',
    }});
  }}
  if (rrCandleSeries) {{
    rrCandleSeries.setData(displayCandles);
    const tPrev = displayCandles[Math.max(0, displayCandles.length - 2)].time;
    const tLast = displayCandles[displayCandles.length - 1].time;
    rrBoundSeries.setData([{{ time: tPrev, value: lv.stopPrice }}, {{ time: tLast, value: lv.targetPrice }}]);
    rrChart.timeScale().fitContent();
  }}
  document.getElementById('rrStats').innerHTML = `
    <div class="rr-stat" style="border-color:rgba(8,153,129,0.4);">
      <div class="muted" style="font-size:11px;">🟢 목표가 (2R)</div>
      <div class="up" style="font-size:14px;font-weight:800;">${{formatRrPrice(lv.targetPrice, isKR)}}</div>
      <div class="up" style="font-size:11px;">+${{lv.rewardPct.toFixed(1)}}%</div>
    </div>
    <div class="rr-stat">
      <div class="muted" style="font-size:11px;">⚪ 현재가 (기준)</div>
      <div style="font-size:14px;font-weight:800;color:var(--text);">${{formatRrPrice(nowP, isKR)}}</div>
      <div class="muted" style="font-size:11px;">손익비 <b>1 : 2.0</b></div>
    </div>
    <div class="rr-stat" style="border-color:rgba(242,54,69,0.4);">
      <div class="muted" style="font-size:11px;">🔴 손절·지지 (1R)</div>
      <div class="dn" style="font-size:14px;font-weight:800;">${{formatRrPrice(lv.stopPrice, isKR)}}</div>
      <div class="dn" style="font-size:11px;">${{lv.riskPct.toFixed(1)}}%</div>
    </div>
  `;
  setTimeout(requestRrOverlay, 50);
}}

function switchRrTimeframe(tf) {{
  if (!rrCurrent) return;
  openRrPopup(rrCurrent.symbol, true, tf);
}}

function transferRrToMainChart() {{
  if (!rrCurrent) return;
  const sym = rrCurrent.symbol;
  const tf = rrCurrent.tf;
  const key = getDrawKey(sym, tf);
  const lastBar = rrCurrent.candles[rrCurrent.candles.length - 1];
  const basePt = {{ time: lastBar.time, futureBars: 0, price: rrCurrent.targetPrice }};
  const setupId = 'rr_' + Date.now();
  const rrMeta = {{
    setupId,
    symbol: sym,
    name: rrCurrent.name || sym,
    tf,
    entryPrice: Number(rrCurrent.nowP),
    targetPrice: Number(rrCurrent.targetPrice),
    stopPrice: Number(rrCurrent.stopPrice),
    createdAt: new Date().toISOString().slice(0, 10),
    isKR: Boolean(rrCurrent.isKR),
  }};
  const list = getDrawingsForKey(key);
  pushUndoSnapshot(key);
  list.push({{ id: setupId + '_tgt', type: 'hline', color: '#089981', p1: basePt, rrMeta }});
  list.push({{ id: setupId + '_stp', type: 'hline', color: '#f23645', p1: {{ time: lastBar.time, futureBars: 0, price: rrCurrent.stopPrice }}, rrPairId: setupId }});
  saveDrawingsForKey(key);
  renderRrReviewBoard(false);
  closeRrPopup();
  currentTimeframe = tf;
  document.querySelectorAll('#tfBtns .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.tf === tf));
  switchTab('part3');
  loadChart(sym, null, true);
}}

// --- 8D. PATCH v3.5 MY 1:2 RISK-REWARD DRAWING AUTO-REVIEW ---
let rrReviewLoading = false;
const rrLiveEvalCache = new Map();

function collectRrSetups() {{
  const seen = new Set();
  const out = [];
  Object.entries(allDrawingsMap || {{}}).forEach(([key, arr]) => {{
    if (!Array.isArray(arr)) return;
    arr.forEach(d => {{
      if (d && d.rrMeta && d.rrMeta.setupId && !seen.has(d.rrMeta.setupId)) {{
        seen.add(d.rrMeta.setupId);
        out.push({{ key, ...d.rrMeta }});
      }}
    }});
  }});
  out.sort((a, b) => String(b.setupId || '').localeCompare(String(a.setupId || '')));
  return out;
}}

function deleteRrSetup(key, setupId) {{
  if (!key || !Array.isArray(allDrawingsMap[key])) return;
  pushUndoSnapshot(key);
  allDrawingsMap[key] = allDrawingsMap[key].filter(d => {{
    if (!d) return false;
    if (d.rrMeta && d.rrMeta.setupId === setupId) return false;
    if (d.rrPairId === setupId) return false;
    return true;
  }});
  saveDrawingsForKey(key);
  requestDrawRender();
  renderRrReviewBoard(false);
}}

function jumpToRrSetupChart(symbol, tf) {{
  currentTimeframe = tf || '1d';
  document.querySelectorAll('#tfBtns .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.tf === currentTimeframe));
  switchTab('part3');
  loadChart(symbol, null, true);
}}

function gradeRrSetupData(s, livePrice, postBars) {{
  const entry = Number(s.entryPrice);
  const tgt = Number(s.targetPrice);
  const stp = Number(s.stopPrice);
  if (!(entry > 0 && tgt > entry && stp > 0 && stp < entry)) {{
    return {{ status: 'open', badge: '⏳ 확인 불가', cls: 'tag-neu', retPct: 0, progPct: 50, curPrice: livePrice || entry, hitDate: '' }};
  }}
  let hit = null;
  let hitDate = '';
  if (Array.isArray(postBars) && postBars.length > 0) {{
    for (const b of postBars) {{
      if (b.high >= tgt) {{ hit = 'win'; hitDate = b.time || ''; break; }}
      if (b.low <= stp) {{ hit = 'loss'; hitDate = b.time || ''; break; }}
    }}
  }}
  const curP = (livePrice != null && Number.isFinite(Number(livePrice)) && Number(livePrice) > 0) ? Number(livePrice) : entry;
  if (!hit) {{
    if (curP >= tgt) {{ hit = 'win'; hitDate = new Date().toISOString().slice(0, 10); }}
    else if (curP <= stp) {{ hit = 'loss'; hitDate = new Date().toISOString().slice(0, 10); }}
  }}
  const retPct = ((curP / entry) - 1) * 100;
  const rSpan = tgt - stp;
  const progPct = rSpan > 0 ? Math.max(0, Math.min(100, ((curP - stp) / rSpan) * 100)) : 50;
  if (hit === 'win') {{
    const tPct = ((tgt / entry) - 1) * 100;
    return {{ status: 'win', badge: `🎯 2R 목표 달성 (+${{tPct.toFixed(1)}}%)`, cls: 'tag-up', retPct, progPct: 100, curPrice: curP, hitDate }};
  }}
  if (hit === 'loss') {{
    const sPct = ((stp / entry) - 1) * 100;
    return {{ status: 'loss', badge: `🛑 1R 지지 이탈 (${{sPct.toFixed(1)}}%)`, cls: 'tag-dn', retPct, progPct: 0, curPrice: curP, hitDate }};
  }}
  const toTgtPct = ((tgt / curP) - 1) * 100;
  return {{ status: 'open', badge: `⏳ 진행 중 (${{retPct >= 0 ? '+' : ''}}${{retPct.toFixed(1)}}% · 목표까지 +${{Math.max(0, toTgtPct).toFixed(1)}}%)`, cls: retPct >= 0 ? 'tag-up' : 'tag-neu', retPct, progPct, curPrice: curP, hitDate: '' }};
}}

async function renderRrReviewBoard(forceFetch = false) {{
  const body = document.getElementById('rrReviewBody');
  const sumEl = document.getElementById('rrReviewSummary');
  if (!body || !sumEl) return;
  const setups = collectRrSetups();
  if (!setups.length) {{
    sumEl.textContent = '저장된 타점 없음';
    body.innerHTML = `<span class="muted">내 계좌 종합 처방에서 종목 이름을 눌러 <b>[메인 차트에 이 1:2 작도선 옮기기]</b>를 실행하면 자동으로 복기 리스트에 등록됩니다.</span>`;
    return;
  }}
  if (rrReviewLoading && !forceFetch) return;
  rrReviewLoading = true;
  const tfLabels = {{ '1d': '일봉', '1wk': '주봉', '1mo': '월봉' }};
  try {{
    const rowsData = await Promise.all(setups.map(async s => {{
      const pfHit = pfLastAnalyzed.find(x => !x.error && (x.resolved === s.symbol || x.ticker === s.symbol));
      let livePrice = pfHit && Number.isFinite(pfHit.nowP) ? pfHit.nowP : null;
      let postBars = [];
      const cacheKey = `${{s.symbol}}__${{s.createdAt}}`;
      if (!forceFetch && rrLiveEvalCache.has(cacheKey)) {{
        const c = rrLiveEvalCache.get(cacheKey);
        if (livePrice == null) livePrice = c.livePrice;
        postBars = c.postBars || [];
      }} else if (IS_VERCEL || LIVE_RELAY_BASE || forceFetch) {{
        try {{
          const live = await fetchLiveYahooChart(s.symbol, '3mo', '1d');
          if (live) {{
            const parsed = parseYahooToChartData(live.res, live.resolvedTicker);
            const cs = (parsed && Array.isArray(parsed.candles)) ? parsed.candles : [];
            if (cs.length) {{
              livePrice = cs[cs.length - 1].close;
              postBars = cs.filter(c => c.time && s.createdAt && c.time > s.createdAt);
              rrLiveEvalCache.set(cacheKey, {{ livePrice, postBars }});
            }}
          }}
        }} catch (e) {{}}
      }}
      const g = gradeRrSetupData(s, livePrice, postBars);
      return {{ ...s, ...g }};
    }}));

    const wins = rowsData.filter(x => x.status === 'win').length;
    const losses = rowsData.filter(x => x.status === 'loss').length;
    const opens = rowsData.filter(x => x.status === 'open').length;
    const closed = wins + losses;
    const winRateTxt = closed > 0 ? ` · 승률 ${{Math.round((wins / closed) * 100)}}% (손익분기 33.3%)` : ' · 손익분기 승률 33.3%';
    sumEl.innerHTML = `총 <b>${{rowsData.length}}</b>건 · <span class="up">달성 ${{wins}}</span> / <span class="dn">이탈 ${{losses}}</span> / 진행 ${{opens}}${{winRateTxt}}`;

    const trHtml = rowsData.map(r => {{
      const isKR = Boolean(r.isKR || String(r.symbol || '').endsWith('.KS') || String(r.symbol || '').endsWith('.KQ'));
      const safeKey = String(r.key || '').replace(/'/g, '');
      const safeId = String(r.setupId || '').replace(/'/g, '');
      const safeSym = String(r.symbol || '').replace(/'/g, '');
      const safeTf = String(r.tf || '1d').replace(/'/g, '');
      return `
        <tr>
          <td style="cursor:pointer;" onclick="jumpToRrSetupChart('${{safeSym}}', '${{safeTf}}')">
            <b style="color:var(--primary);text-decoration:underline;">${{escapeHtml(r.name || r.symbol)}}</b>
            <span class="pill" style="font-size:10px;padding:1px 5px;margin-left:3px;">${{tfLabels[r.tf] || r.tf}}</span>
            <div class="muted" style="font-size:10.8px;">등록 ${{escapeHtml(r.createdAt || '')}}${{r.hitDate ? ` → 판정 ${{escapeHtml(r.hitDate)}}` : ''}}</div>
          </td>
          <td class="nw">${{formatRrPrice(r.entryPrice, isKR)}}</td>
          <td class="nw"><span class="up">${{formatRrPrice(r.targetPrice, isKR)}}</span><div class="dn" style="font-size:10.8px;">손절 ${{formatRrPrice(r.stopPrice, isKR)}}</div></td>
          <td class="nw"><b>${{formatRrPrice(r.curPrice, isKR)}}</b></td>
          <td style="min-width:155px;">
            <span class="${{r.cls}}" style="font-size:11px;">${{r.badge}}</span>
            <div style="height:5px;border-radius:99px;background:rgba(148,163,184,0.16);margin-top:5px;overflow:hidden;">
              <div style="height:100%;width:${{r.progPct.toFixed(0)}}%;background:${{r.status === 'win' ? 'var(--up)' : (r.status === 'loss' ? 'var(--down)' : 'var(--primary)')}};"></div>
            </div>
          </td>
          <td><button type="button" class="btn dark" style="padding:3px 7px;font-size:11px;" onclick="deleteRrSetup('${{safeKey}}', '${{safeId}}')" title="타점 및 차트 작도선 삭제">✕</button></td>
        </tr>`;
    }}).join('');
    body.innerHTML = `<div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div><div class="tbl-wrap"><table style="font-size:12.5px;"><thead><tr><th>종목 · 봉</th><th>기준가</th><th>2R 목표 / 1R 지지</th><th>현재가</th><th>자동 채점</th><th>삭제</th></tr></thead><tbody>${{trHtml}}</tbody></table></div>`;
  }} finally {{
    rrReviewLoading = false;
  }}
}}

function getChartThemeOpts() {{
  const isDark = document.body.classList.contains('dark-theme');
  return {{
    layout: {{
      background: {{ color: isDark ? '#000000' : '#f4f6fa' }},
      textColor: isDark ? '#9dadbc' : '#475660',
      attributionLogo: false,
    }},
    grid: {{
      vertLines: {{ color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(15,23,42,0.05)' }},
      horzLines: {{ color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(15,23,42,0.05)' }},
    }},
    rightPriceScale: {{ borderColor: isDark ? 'rgba(255,255,255,0.10)' : 'rgba(15,23,42,0.10)' }},
    timeScale: {{ borderColor: isDark ? 'rgba(255,255,255,0.10)' : 'rgba(15,23,42,0.10)' }},
  }};
}}

function applyThemeMode(mode) {{
  const isDark = (mode === 'dark');
  document.body.classList.toggle('dark-theme', isDark);
  const lbl = document.getElementById('themeLbl');
  const mob = document.getElementById('themeToggleMobile');
  const ico = document.getElementById('themeIco');
  if (lbl) lbl.textContent = isDark ? '라이트' : '다크';
  if (mob) mob.textContent = isDark ? '☀️' : '🌙';
  if (ico) ico.innerHTML = isDark
    ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>'
    : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
  const opts = getChartThemeOpts();
  if (chart) chart.applyOptions(opts);
  if (rsiChart) rsiChart.applyOptions(opts);
  if (macdChart) macdChart.applyOptions(opts);
  requestDrawRender();
}}

function toggleThemeMode() {{
  const next = document.body.classList.contains('dark-theme') ? 'light' : 'dark';
  try {{ localStorage.setItem('qcc_theme_mode_v2', next); }} catch (e) {{}}
  applyThemeMode(next);
}}

function runGlobalTickerSearch() {{
  const inp = document.getElementById('globalSearchInp');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  const norm = normalizeTicker(raw);
  if (inp) inp.value = '';
  switchTab('part3');
  loadChart(norm);
}}

// --- 9. PATCH v3.4 KR & US THEME MONEY FLOW / SUPPLY-DEMAND BOARD ---
let themeFlowData = null;
let themeMarketFilter = 'all';
let themeKrPeriod = '5d';
let themeLoading = false;

function fmtEok(v) {{
  if (v == null || !Number.isFinite(Number(v))) return '-';
  const n = Math.round(Number(v));
  const cls = n > 0 ? 'up' : (n < 0 ? 'dn' : 'neu');
  const sgn = n > 0 ? '+' : '';
  return `<span class="${{cls}}">${{sgn}}${{n.toLocaleString('ko-KR')}}억</span>`;
}}

function setThemeMarketFilter(mkt) {{
  themeMarketFilter = mkt;
  document.querySelectorAll('#themeMktToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.mkt === mkt));
  const krS = document.getElementById('krThemesSection');
  const usS = document.getElementById('usThemesSection');
  if (krS) krS.style.display = (mkt === 'all' || mkt === 'kr') ? 'block' : 'none';
  if (usS) usS.style.display = (mkt === 'all' || mkt === 'us') ? 'block' : 'none';
}}

function setThemeKrPeriod(p) {{
  themeKrPeriod = p === '1d' ? '1d' : '5d';
  document.querySelectorAll('#themeKrPeriod .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.p === themeKrPeriod));
  if (themeFlowData) renderThemeMoneyFlow(themeFlowData);
}}

function openThemeStockChart(ticker) {{
  switchTab('part3');
  loadChart(ticker, null, true);
}}

async function loadThemeMoneyFlow(force = false) {{
  if (themeLoading) return;
  if (themeFlowData && !force) {{
    renderThemeMoneyFlow(themeFlowData);
    return;
  }}
  themeLoading = true;
  const ftr = document.getElementById('themeSrcFooter');
  if (ftr) ftr.textContent = '⏳ 한·미 실시간 테마 수급을 불러오는 중입니다...';
  try {{
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${{base}}/api/themes`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const d = await r.json();
    if (!d || d.status !== 'OK') throw new Error('응답 오류');
    themeFlowData = d;
    renderThemeMoneyFlow(d);
  }} catch (err) {{
    if (ftr) ftr.innerHTML = `<span class="dn">⚠️ 실시간 테마 수급 조회 실패 (${{escapeHtml(err.message || '지연')}}) — 잠시 후 새로고침해 주세요.</span>`;
  }} finally {{
    themeLoading = false;
  }}
}}

function renderThemeMoneyFlow(d) {{
  // KR Market KOSPI / KOSDAQ Investor Cards
  const mBox = document.getElementById('krMarketFlowBox');
  if (mBox && d.kr_market) {{
    const renderMktCard = (title, obj) => {{
      if (!obj || obj.status !== 'OK') return `<div class="subcard"><b style="color:var(--text);">${{title}}</b> <span class="dn">수급 조회 실패</span></div>`;
      return `
        <div class="subcard" style="padding:12px 14px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <b style="font-size:13.5px;color:var(--text);">${{title}}</b>
            <span class="muted" style="font-size:11px;">${{escapeHtml(obj.bizdate || '')}} 기준</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:12.5px;">
            <span>외국인 ${{fmtEok(obj.foreign)}}</span>
            <span>기관 ${{fmtEok(obj.inst)}}</span>
            <span>개인 ${{fmtEok(obj.retail)}}</span>
          </div>
        </div>`;
    }};
    mBox.innerHTML = renderMktCard('코스피 (KOSPI)', d.kr_market.kospi) + renderMktCard('코스닥 (KOSDAQ)', d.kr_market.kosdaq);
  }}

  // KR 8 Themes Grid
  const krGrid = document.getElementById('krThemesGrid');
  if (krGrid && Array.isArray(d.kr_themes)) {{
    const is1d = themeKrPeriod === '1d';
    const sortedKr = [...d.kr_themes].sort((a, b) => ((is1d ? b.smart_1d : b.smart_5d) ?? -1e9) - ((is1d ? a.smart_1d : a.smart_5d) ?? -1e9));
    krGrid.innerHTML = sortedKr.map(t => {{
      if (t.status !== 'OK') return `<div class="theme-card"><b>${{t.icon}} ${{escapeHtml(t.name)}}</b><div class="dn" style="font-size:12px;margin-top:6px;">수급 조회 실패</div></div>`;
      const f = is1d ? t.foreign_1d : t.foreign_5d;
      const inst = is1d ? t.inst_1d : t.inst_5d;
      const r = is1d ? t.retail_1d : t.retail_5d;
      const ret = is1d ? t.ret_1d_pct : t.ret_5d_pct;
      const verd = is1d ? t.verdict_1d : t.verdict_5d;
      const maxAbs = Math.max(10, Math.abs(f), Math.abs(inst), Math.abs(r));
      const barRow = (lbl, val) => {{
        const w = Math.min(100, Math.round((Math.abs(val) / maxAbs) * 100));
        const bg = val >= 0 ? 'var(--up)' : 'var(--down)';
        return `<div class="flow-bar-row"><span class="muted">${{lbl}}</span><div class="flow-bar-track"><div class="flow-bar-fill" style="width:${{w}}%;background:${{bg}};"></div></div><div style="text-align:right;">${{fmtEok(val)}}</div></div>`;
      }};
      const chips = (t.stocks || []).map(s => {{
        const sr = is1d ? s.ret_1d_pct : s.ret_5d_pct;
        const rHtml = (sr != null && !s.error) ? `<span class="${{sr >= 0 ? 'up' : 'dn'}}" style="font-size:11px;">${{sr >= 0 ? '+' : ''}}${{sr.toFixed(1)}}%</span>` : '';
        return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${{s.ticker}}')">${{escapeHtml(s.name)}} ${{rHtml}}</button>`;
      }}).join('');
      const retCls = ret >= 0 ? 'up' : 'dn';
      return `
        <div class="theme-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <b style="font-size:14px;color:var(--text);">${{t.icon}} ${{escapeHtml(t.name)}} <span class="${{retCls}}" style="font-size:12px;">${{ret >= 0 ? '▲ +' : '▼ '}}${{ret.toFixed(2)}}%</span></b>
            <span class="${{verd.cls}}" style="font-size:11px;">${{verd.label}}</span>
          </div>
          ${{barRow('외국인', f)}}
          ${{barRow('기관', inst)}}
          ${{barRow('개인', r)}}
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:9px;padding-top:8px;border-top:1px dashed var(--border);">${{chips}}</div>
        </div>`;
    }}).join('');
  }}

  // Naver Live Surging Themes TOP 8 (clickable constituent stocks drawer)
  const hotEl = document.getElementById('krHotStrip');
  if (hotEl) {{
    if (Array.isArray(d.kr_hot_themes) && d.kr_hot_themes.length) {{
      hotEl.innerHTML = d.kr_hot_themes.map((g, idx) => {{
        const cCls = g.change_rate >= 0 ? 'up' : 'dn';
        const safeName = escapeHtml(g.name).replace(/'/g, '');
        const noVal = Number(g.no) || 0;
        return `<button type="button" class="theme-chip" data-themeno="${{noVal}}" onclick="openHotThemeStocks(${{noVal}}, '${{safeName}}')"><b>${{idx + 1}}.</b> ${{escapeHtml(g.name)}} <span class="${{cCls}}">${{g.change_rate >= 0 ? '+' : ''}}${{g.change_rate.toFixed(2)}}%</span> <span class="muted" style="font-size:10.5px;">(상승 ${{g.rise_count}}/${{g.total_count}})</span></button>`;
      }}).join('');
    }} else {{
      hotEl.innerHTML = '<span class="muted" style="font-size:12px;">실시간 급등 테마 일시 지연</span>';
    }}
  }}

  // US 8 Themes Money Flow Grid
  const spyRef = document.getElementById('usSpyRefTxt');
  if (spyRef && d.spy_5d_pct != null) {{
    const sCls = d.spy_5d_pct >= 0 ? 'up' : 'dn';
    spyRef.innerHTML = `기준 S&amp;P500(SPY) 5일 <span class="${{sCls}}">${{d.spy_5d_pct >= 0 ? '+' : ''}}${{d.spy_5d_pct}}%</span> 대비 상대강도 + 거래량 급증률`;
  }}
  const usGrid = document.getElementById('usThemesGrid');
  if (usGrid && Array.isArray(d.us_themes)) {{
    usGrid.innerHTML = d.us_themes.map(t => {{
      if (t.status !== 'OK') return `<div class="theme-card"><b>${{t.icon}} ${{escapeHtml(t.name)}} (${{t.etf}})</b><div class="dn" style="font-size:12px;margin-top:6px;">조회 실패</div></div>`;
      const fCol = t.flow_score >= 60 ? 'var(--up)' : (t.flow_score <= 42 ? 'var(--down)' : 'var(--warn)');
      const chips = (t.stocks || []).map(s => `<button type="button" class="theme-chip" onclick="openThemeStockChart('${{s.ticker}}')">${{escapeHtml(s.name)}} <span class="muted" style="font-size:10.5px;">${{s.ticker}}</span></button>`).join('');
      const r5Cls = t.ret_5d_pct >= 0 ? 'up' : 'dn';
      const r20Cls = t.ret_20d_pct >= 0 ? 'up' : 'dn';
      const rsCls = t.rs_vs_spy_5d >= 0 ? 'up' : 'dn';
      return `
        <div class="theme-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
            <b style="font-size:14px;color:var(--text);">${{t.icon}} ${{escapeHtml(t.name)}} <span class="muted" style="font-size:11px;">(${{t.etf}})</span></b>
            <span class="${{t.verdict.cls}}" style="font-size:11px;">${{t.verdict.label}}</span>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:12px;margin-bottom:4px;">
            <span class="muted">자금 유입 강도</span>
            <b style="font-family:'JetBrains Mono',monospace;color:${{fCol}};">${{t.flow_score}} / 100</b>
          </div>
          <div class="flow-bar-track" style="height:8px;margin-bottom:8px;"><div class="flow-bar-fill" style="width:${{t.flow_score}}%;background:${{fCol}};"></div></div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;font-size:11.6px;margin-bottom:8px;">
            <span>5일 <span class="${{r5Cls}}">${{t.ret_5d_pct >= 0 ? '+' : ''}}${{t.ret_5d_pct}}%</span></span>
            <span>20일 <span class="${{r20Cls}}">${{t.ret_20d_pct >= 0 ? '+' : ''}}${{t.ret_20d_pct}}%</span></span>
            <span>상대강도 <span class="${{rsCls}}">${{t.rs_vs_spy_5d >= 0 ? '+' : ''}}${{t.rs_vs_spy_5d}}%p</span></span>
            <span>거래량 <b>${{t.vol_ratio_20d}}x</b></span>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;padding-top:8px;border-top:1px dashed var(--border);">
            <button type="button" class="theme-chip" style="border-color:var(--primary);color:var(--primary);" onclick="openThemeStockChart('${{t.etf}}')">📊 ${{t.etf}}</button>
            ${{chips}}
          </div>
        </div>`;
    }}).join('');
  }}

  const ftr = document.getElementById('themeSrcFooter');
  if (ftr) {{
    ftr.innerHTML = `📡 출처: ${{escapeHtml((d.sources && d.sources.kr) || '네이버 금융')}} &amp; ${{escapeHtml((d.sources && d.sources.us) || 'Yahoo Finance')}} &nbsp;|&nbsp; 🕒 조회시각: ${{escapeHtml(d.fetched_at || '')}}`;
  }}
}}

const hotThemeStockCache = new Map();
async function openHotThemeStocks(themeNo, themeName) {{
  const drawer = document.getElementById('krHotStocksDrawer');
  if (!drawer) return;
  document.querySelectorAll('#krHotStrip .theme-chip').forEach(b => b.style.borderColor = (Number(b.dataset.themeno) === Number(themeNo) && themeNo > 0) ? 'var(--primary)' : '');
  drawer.style.display = 'block';
  if (!themeNo) {{
    drawer.innerHTML = `<div class="muted" style="font-size:12px;">이 테마의 구성 종목 코드를 찾지 못했습니다.</div>`;
    return;
  }}
  const renderList = (stocks) => {{
    const chips = (stocks || []).map(s => {{
      const cCls = s.change_rate >= 0 ? 'up' : 'dn';
      const pxTxt = s.close > 0 ? `${{Number(s.close).toLocaleString('ko-KR')}}원` : '';
      return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${{s.ticker}}')">${{escapeHtml(s.name)}} <span class="muted" style="font-size:10.5px;">${{pxTxt}}</span> <span class="${{cCls}}" style="font-size:11px;">${{s.change_rate >= 0 ? '+' : ''}}${{Number(s.change_rate).toFixed(2)}}%</span></button>`;
    }}).join('');
    drawer.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">
        <b style="font-size:12.5px;color:var(--text);">🔥 ${{escapeHtml(themeName)}} 구성 종목 (클릭 시 차트 이동)</b>
        <button type="button" class="tv-icon-btn" style="height:22px;padding:0 7px;font-size:11px;" onclick="document.getElementById('krHotStocksDrawer').style.display='none'">✕</button>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px;">${{chips || '<span class="muted" style="font-size:12px;">표시할 종목이 없습니다.</span>'}}</div>
    `;
  }};
  if (hotThemeStockCache.has(themeNo)) {{
    renderList(hotThemeStockCache.get(themeNo));
    return;
  }}
  drawer.innerHTML = `<span class="muted" style="font-size:12px;">⏳ <b>${{escapeHtml(themeName)}}</b> 구성 종목 불러오는 중...</span>`;
  try {{
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${{base}}/api/themes?themeNo=${{encodeURIComponent(themeNo)}}`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    if (!j || j.status !== 'OK') throw new Error('응답 오류');
    hotThemeStockCache.set(themeNo, j.stocks || []);
    renderList(j.stocks || []);
  }} catch (e) {{
    drawer.innerHTML = `<span class="dn" style="font-size:12px;">⚠️ 구성 종목 조회 실패 (${{escapeHtml(e.message || '지연')}})</span>`;
  }}
}}

applyThemeMode(localStorage.getItem('qcc_theme_mode_v2') || 'dark');
applyColorScheme(localStorage.getItem('qcc_color_mode') || 'us');
initTickerMarquee();
loadLocalPortfolio();
document.querySelectorAll('#pfCurToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.cur === pfDisplayCurrency));
initSupabaseAuth();
refreshPortfolioSandbox();
renderRrReviewBoard(false);
loadSaved();
calcAction();
loadHedgeSaved();
loadVisitCounter();
loadLiveBreakingNews();
switchTab(sessionStorage.getItem('qcc_active_tab') || 'part1');
loadChart('QQQ');
refreshWatchlist();
refreshLiveMacroAndPoly(false);
// Auto-refresh every 5 minutes ONLY while user is actively viewing the tab!
setInterval(() => {{
  if (document.visibilityState === 'visible') {{
    refreshLiveMacroAndPoly(false);
    loadLiveBreakingNews();
  }}
}}, 300000);
</script>
  <nav class="mobile-dock" aria-label="모바일 빠른 이동">
    <button class="dock-item tab-btn" data-tab="part1" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part1')"><span class="ico">🚦</span><span>브리핑</span></button>
    <button class="dock-item tab-btn" data-tab="part6" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part6')"><span class="ico">🔥</span><span>테마</span></button>
    <button class="dock-item tab-btn" data-tab="part3" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part3')"><span class="ico">📈</span><span>차트</span></button>
    <button class="dock-item tab-btn" data-tab="part5" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part5')"><span class="ico">🩹</span><span>계좌</span></button>
    <button class="dock-item tab-btn" data-tab="part2" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part2')"><span class="ico">🌍</span><span>거시·툴</span></button>
    <button class="dock-item tab-btn" data-tab="part4" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part4')"><span class="ico">🤖</span><span>AI리그</span></button>
  </nav>
</body>
</html>
"""
    # Convert all permanent .explain boxes into clean collapsible "설명 보기" toggles
    html = re.sub(
        r'<div class="explain">(.*?)</div>',
        r'<details class="help-toggle"><summary>ℹ️ 설명 보기 ▾</summary><div class="explain">\1</div></details>',
        html,
        flags=re.DOTALL,
    )
    out_path = OUTPUT_DIR / "quant_command_center.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[SAVED] Hybrid Quant Terminal -> {out_path}", flush=True)
    return out_path


if __name__ == "__main__":
    build_command_center()
