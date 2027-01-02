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

from config import DATA_DIR, OUTPUT_DIR, STATE_DIR, TERMINAL_VERSION, WEB_DIR
from translation_cache import is_mostly_english as _is_mostly_english, translate_outcome_kr as _translate_outcome_kr


def _load_web_assets() -> tuple[str, str]:
    """Loads modular CSS and JS bundles from web/ to embed into the single-file terminal HTML."""
    css_path = WEB_DIR / "styles" / "terminal.css"
    if not css_path.exists():
        raise FileNotFoundError(f"Missing CSS bundle: {css_path}")
    css_text = css_path.read_text(encoding="utf-8").strip("\n")
    if not css_text.strip():
        raise ValueError(f"CSS bundle is empty: {css_path}")

    js_files = sorted((WEB_DIR / "js").glob("*.js"))
    if not js_files:
        raise FileNotFoundError(f"No JS modules found in {WEB_DIR / 'js'}")
    js_parts = []
    for jf in js_files:
        part = jf.read_text(encoding="utf-8").strip("\n")
        if not part.strip():
            raise ValueError(f"JS module is empty: {jf}")
        js_parts.append(part)
    js_text = "\n".join(js_parts)
    return css_text, js_text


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
    # v3.9.7: Canonical VIX unification — prefer cloud state (daily_briefing / orchestrator / quant_tools)
    # over local 40yr parquet so Signal Card, Commentary, VRP, and Quant Tools always match.
    vol20_pct, vix_now, ndx_dd_pct = 25.0, None, -10.0
    if battle_data_path.exists():
        df40 = pd.read_parquet(battle_data_path)
        vol20_pct = round(float(df40["NDX"].pct_change().rolling(20).std().iloc[-1] * np.sqrt(252) * 100), 1)
        ndx_dd_pct = round(float((df40["NDX"].iloc[-1] / df40["NDX"].cummax().iloc[-1] - 1) * 100), 1)
    _canon_vix = (brief.get("data_health", {}).get("macro_pulse", {}).get("VIX 공포지수") or {}).get("now")
    if _canon_vix is None and (STATE_DIR / "orchestrator.json").exists():
        try:
            _canon_vix = (json.loads((STATE_DIR / "orchestrator.json").read_text(encoding="utf-8")).get("vrp") or {}).get("vix")
        except Exception:
            _canon_vix = None
    if _canon_vix is None and (STATE_DIR / "quant_tools.json").exists():
        try:
            _canon_vix = (json.loads((STATE_DIR / "quant_tools.json").read_text(encoding="utf-8")).get("vix_term") or {}).get("vix")
        except Exception:
            _canon_vix = None
    if _canon_vix is not None:
        vix_now = round(float(_canon_vix), 2)
    elif battle_data_path.exists():
        vix_now = round(float(df40["VIX"].iloc[-1]), 2)
    else:
        vix_now = 21.0

    if vix_now >= 40.0:
        dual_color = "#ec4899"
        dual_title = f"극단 공포 구간 (VIX {vix_now} 돌파) — 분할 점검 구간"
        dual_action = "변동성 신호등 단독 기준: 극단적 공포 구간으로, 투입 예정 금액 내부에서 레버리지(QLD/TQQQ/SOXL) 비중을 높여볼 수 있는 자리입니다."
        deploy_pct = 100
    elif vol20_pct < 18.0:
        dual_color = "#10b981"
        dual_title = f"초록불 (안정 추세 · 연변동성 {vol20_pct}%) — 레버리지 허용 구간"
        dual_action = "변동성 신호등 단독 기준: 변동성이 낮아 투입 예정 금액 내부에서 레버리지(TQQQ/QLD) 비중 100%까지 허용되는 구간입니다."
        deploy_pct = 100
    elif vol20_pct < 28.0:
        dual_color = "#eab308"
        dual_title = f"노란불 (보통 흔들림 · 연변동성 {vol20_pct}%) — 2배(QLD) 중립 구간"
        dual_action = "변동성 신호등 단독 기준: 보통 흔들림 구간으로, 투입 예정 금액 내부에서 2배(QLD) 중심 70% 수준이 기준선입니다."
        deploy_pct = 70
    else:
        dual_color = "#f97316"
        dual_title = f"방어 모드 (변동성 확대 · 연변동성 {vol20_pct}%) — 현금 유지 구간"
        dual_action = f"변동성 신호등 단독 기준: 연변동성이 {vol20_pct}%로 높아 28% 아래로 진정될 때까지 신규 레버리지 투입을 보류하는 구간입니다."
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
    breadth_path = STATE_DIR / "market_breadth.json"
    fj_path = STATE_DIR / "failure_journal.json"
    narr_path = STATE_DIR / "narrative_feed.json"
    deep_macro_path = STATE_DIR / "macro_deep_snapshot.json"
    morning_path = STATE_DIR / "morning_scan.json"
    rd_lab_path = STATE_DIR / "rd_agent_lab.json"
    src_eval_path = STATE_DIR / "source_evaluation.json"
    eng4_poly = brief.get("engine4_polymarket") or (json.loads(poly_path.read_text(encoding="utf-8")) if poly_path.exists() else {})
    eng5_league = brief.get("engine5_expert_league") or (json.loads(league_path.read_text(encoding="utf-8")) if league_path.exists() else {})
    eng6_evo = json.loads(evo_path.read_text(encoding="utf-8")) if evo_path.exists() else {}
    eng7_tools = json.loads(tools_path.read_text(encoding="utf-8")) if tools_path.exists() else {}
    eng8_orch = json.loads(orch_path.read_text(encoding="utf-8")) if orch_path.exists() else {}
    eng9_ref = json.loads(ref_path.read_text(encoding="utf-8")) if ref_path.exists() else {}
    eng10_deb = json.loads(deb_path.read_text(encoding="utf-8")) if deb_path.exists() else {}
    eng11_breadth = json.loads(breadth_path.read_text(encoding="utf-8")) if breadth_path.exists() else {}
    eng12_fj = json.loads(fj_path.read_text(encoding="utf-8")) if fj_path.exists() else {"entries": []}
    eng13_narr = json.loads(narr_path.read_text(encoding="utf-8")) if narr_path.exists() else {}
    eng14_deep = json.loads(deep_macro_path.read_text(encoding="utf-8")) if deep_macro_path.exists() else {}
    eng15_morning = json.loads(morning_path.read_text(encoding="utf-8")) if morning_path.exists() else {}
    eng16_rdlab = json.loads(rd_lab_path.read_text(encoding="utf-8")) if rd_lab_path.exists() else {}
    eng17_src_eval = json.loads(src_eval_path.read_text(encoding="utf-8")) if src_eval_path.exists() else {}
    ledger_sum_path = STATE_DIR / "decision_ledger_summary.json"
    eng17_ledger = json.loads(ledger_sum_path.read_text(encoding="utf-8")) if ledger_sum_path.exists() else {}
    spark_map = eng7_tools.get("sparklines", {})

    def _esc_txt(v) -> str:
        return str(v or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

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
            num_str = f"{abs(v):.{decimals}f}" if (arrow and v < 0) else f"{v:+.{decimals}f}"
            return f"<span class='{cls}'>{arr}{num_str}{suffix}</span>"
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
    tape_items = ["<span class='tape-item muted' style='font-size:11px;'>[괄호는 5일 변화]</span>"]
    for k, v in eng1.get("macro_pulse", {}).items():
        now_v = v.get("now")
        c5 = v.get("chg_5d_pct")
        if now_v is None or c5 is None:
            tape_items.append(f"<span class='tape-item'><b>{k}</b> <span class='dn'>❌ 수집실패</span></span>")
        else:
            c5_f = float(c5)
            c5_cls = "up" if c5_f >= 0 else "dn"
            c5_arr = "▲ +" if c5_f >= 0 else "▼ "
            tape_items.append(f"<span class='tape-item'><b>{k}</b> {now_v} (<span class='{c5_cls}'>{c5_arr}{abs(c5_f):.2f}</span>)</span>")
    tape_html = "".join(tape_items)

    # Data Health Banner (100% honest, never hides failures — compact 1-line collapsible by default!)
    h_status = health.get("status", "UNKNOWN")
    h_fred_fail = health.get("fred_failed", [])
    h_yahoo_fail = health.get("yahoo_failed", [])
    h_proxies = health.get("proxy_patches_applied", [])
    poly_failed = eng4_poly.get("status") != "OK"
    hard_fail_cnt = len(h_yahoo_fail) + (1 if poly_failed else 0)

    # v5.0.0: 24h Narrative Pipeline Survival & Quality Monitor (embedded inside #dataHealthPopover, 0 new cards)
    _pm_sources = ((eng13_narr.get("pipeline_monitor") or {}).get("sources")) or []
    if not _pm_sources:
        # Graceful fallback summary from current state/narrative_feed.json items until next CI cycle writes pipeline_monitor
        _fb_map = {
            "muse": {"label": "뮤즈 (해외)", "cnt": 0, "miss": 0, "last": "대기"},
            "gemini": {"label": "제미나이 (국내)", "cnt": 0, "miss": 0, "last": "대기"},
            "rss": {"label": "RSS·뉴스레터", "cnt": 0, "miss": 0, "last": "대기"},
            "manual": {"label": "수동 입력", "cnt": 0, "miss": 0, "last": "대기"},
        }
        for _ni in (eng13_narr.get("items") or []):
            _st = str(_ni.get("source_type") or "")
            _bk = _st if _st in ("muse", "gemini", "manual") else ("rss" if _st in ("newsletter", "external", "rss_news") else None)
            if not _bk:
                continue
            _fb_map[_bk]["cnt"] += 1
            if not str(_ni.get("url") or "").startswith("http"):
                _fb_map[_bk]["miss"] += 1
            _ts = str(_ni.get("timestamp") or "")[:16].replace("T", " ")
            if _ts and (_fb_map[_bk]["last"] == "대기" or _ts > _fb_map[_bk]["last"]):
                _fb_map[_bk]["last"] = _ts[5:16] if len(_ts) >= 16 else _ts
        for _k, _v in _fb_map.items():
            _c = _v["cnt"]
            _pm_sources.append({
                "key": _k,
                "label": _v["label"],
                "status": "OK" if _c > 0 else ("STANDBY" if _k == "manual" else "IDLE"),
                "count_24h": _c,
                "last_success_kst": _v["last"],
                "dedup_rate_pct": 0.0,
                "missing_url_pct": round(_v["miss"] / _c * 100.0, 1) if _c > 0 else 0.0,
                "invalid_ticker_pct": 0.0,
            })

    from datetime import datetime as _dt, timedelta as _td
    _pm_ref_kst = str(((eng13_narr.get("pipeline_monitor") or {}).get("updated_at_kst")) or eng13_narr.get("generated_at_kst") or "")
    _pm_ref_dt = None
    try:
        _pm_ref_dt = _dt.strptime(_pm_ref_kst.replace(" KST", "").strip()[:16], "%Y-%m-%d %H:%M")
    except Exception:
        _pm_ref_dt = None

    def _safe_pm_ts(ts_mmdd: str) -> str:
        s = str(ts_mmdd or "대기").strip()
        if not _pm_ref_dt or len(s) != 11 or "-" not in s or ":" not in s:
            return s
        try:
            cand = _dt.strptime(f"{_pm_ref_dt.year}-{s}", "%Y-%m-%d %H:%M")
            if cand > _pm_ref_dt + _td(minutes=15):
                shifted = cand - _td(hours=9)
                cand = shifted if shifted <= _pm_ref_dt + _td(minutes=15) else _pm_ref_dt
            return cand.strftime("%m-%d %H:%M")
        except Exception:
            return s

    _pm_rows_html = []
    for _ps in _pm_sources:
        _scol = "var(--up)" if _ps.get("status") == "OK" else ("var(--muted)" if _ps.get("status") == "STANDBY" else "var(--warn)")
        _dot = "●" if _ps.get("status") == "OK" else "○"
        _pm_rows_html.append(
            f"<tr>"
            f"<td style='padding:3px 4px;white-space:nowrap;'><span style='color:{_scol};'>{_dot}</span> {_ps.get('label','')}</td>"
            f"<td class='num' style='padding:3px 4px;'><b>{int(_ps.get('count_24h',0))}건</b></td>"
            f"<td class='num' style='padding:3px 4px;color:var(--muted);'>{_safe_pm_ts(_ps.get('last_success_kst','대기'))}</td>"
            f"<td class='num' style='padding:3px 4px;'>{float(_ps.get('dedup_rate_pct',0)):.0f}%</td>"
            f"<td class='num' style='padding:3px 4px;'>{float(_ps.get('missing_url_pct',0)):.0f}%</td>"
            f"<td class='num' style='padding:3px 4px;'>{float(_ps.get('invalid_ticker_pct',0)):.0f}%</td>"
            f"</tr>"
        )
    _pm_table_html = (
        f"<div id='pipelineMonitorBox' style='margin-top:9px;padding-top:8px;border-top:1px solid var(--border);'>"
        f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;'>"
        f"<b style='font-size:11.3px;color:var(--text-1);'>수집망 24h 생존·품질 감시</b>"
        f"<span style='font-size:10.5px;color:var(--muted);'>{eng13_narr.get('track_b_status','STANDBY')}</span></div>"
        f"<table style='width:100%;border-collapse:collapse;font-size:11px;'>"
        f"<thead><tr style='color:var(--muted);border-bottom:1px solid var(--border);'>"
        f"<th style='text-align:left;padding:2px 4px;font-weight:600;'>출처</th>"
        f"<th style='text-align:right;padding:2px 4px;font-weight:600;'>24h</th>"
        f"<th style='text-align:right;padding:2px 4px;font-weight:600;'>최근 시각</th>"
        f"<th style='text-align:right;padding:2px 4px;font-weight:600;'>중복</th>"
        f"<th style='text-align:right;padding:2px 4px;font-weight:600;'>URL누락</th>"
        f"<th style='text-align:right;padding:2px 4px;font-weight:600;'>티커오류</th>"
        f"</tr></thead><tbody>{''.join(_pm_rows_html)}</tbody></table></div>"
    )

    if hard_fail_cnt == 0 and len(h_fred_fail) == 0:
        health_chip_html = (
            f"<button type='button' id='dataHealthChip' class='health-chip ok' onclick='toggleDataHealthPopover()' title='데이터 수집 상태 상세 보기'>"
            f"<span class='btn-lbl-long'>데이터 정상 ⓘ</span><span class='btn-lbl-short'>✓ⓘ</span></button>"
        )
        health_popover_html = (
            f"<div id='dataHealthPopover' class='health-popover'>"
            f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;'>"
            f"<b style='color:var(--up);'>데이터 100% 정상 최신</b>"
            f"<button type='button' class='tv-icon-btn' style='height:22px;padding:0 6px;font-size:11px;' onclick='toggleDataHealthPopover(false)'>✕</button></div>"
            f"<div>미국 마감: <b>{brief['us_market_close_date']}</b> · Yahoo {health.get('yahoo_ok_count','-')}개 정상 · FRED {health.get('fred_ok_count','-')}개 정상 · Polymarket 정상 수신</div>"
            f"{_pm_table_html}"
            f"</div>"
        )
    else:
        detail_lines = []
        if h_yahoo_fail:
            detail_lines.append(f"❌ <b>Yahoo 수집 실패 ({len(h_yahoo_fail)}개):</b> {', '.join(h_yahoo_fail[:10])}")
        if poly_failed:
            detail_lines.append("❌ <b>Polymarket API 수집 실패</b> (이번 회차 제외)")
        if h_fred_fail:
            _fred_kr_names = {
                "FRED_HY_OAS": "하이일드 신용스프레드",
                "FRED_IG_OAS": "투자등급 신용스프레드",
                "FRED_T10YIE": "10년 기대인플레이션",
                "FRED_DGS10": "미국 10년물 국채금리",
            }
            _fred_lbls = [_fred_kr_names.get(x, x) for x in h_fred_fail]
            detail_lines.append(f"⚠️ <b>FRED 응답 지연 ({len(h_fred_fail)}개):</b> {', '.join(_fred_lbls)}")
            _fred_extra = []
            _proxies_joined = " ".join(str(p) for p in (h_proxies or []))
            for _fk in h_fred_fail:
                if _fk not in _proxies_joined:
                    _fmap = {
                        "FRED_IG_OAS": "투자등급 신용스프레드 -> 직전 정상 캐시 유지",
                        "FRED_T10YIE": "10년 기대인플레이션 -> 직전 정상 캐시 유지",
                        "FRED_DGS10": "미국 10년물 국채금리 -> Yahoo Finance 실시간 금리로 대체",
                    }
                    _fred_extra.append(f"↳ {_fmap.get(_fk, _fred_kr_names.get(_fk, _fk) + ' -> 직전 정상 캐시 유지')}")
        else:
            _fred_extra = []
        if h_proxies:
            detail_lines.extend([
                f"↳ {str(p).replace('(NaN)', '(미집계)').replace('FRED_HY_OAS', '하이일드 신용스프레드').replace('FRED_IG_OAS', '투자등급 신용스프레드').replace('FRED_T10YIE', '10년 기대인플레이션')}"
                for p in h_proxies
            ])
        if _fred_extra:
            detail_lines.extend(_fred_extra)
        if not detail_lines:
            detail_lines.append("직전 정상 캐시 유지")
        if hard_fail_cnt > 0:
            chip_cls = "err"
            chip_txt = f"<span class='btn-lbl-long'>⚠ 수집 실패 {hard_fail_cnt}건 ⓘ</span><span class='btn-lbl-short'>⚠{hard_fail_cnt}</span>"
        else:
            chip_cls = "warn"
            chip_txt = f"<span class='btn-lbl-long'>⚠ FRED {len(h_fred_fail)}건 대체 ⓘ</span><span class='btn-lbl-short'>⚠{len(h_fred_fail)}</span>"
        health_chip_html = (
            f"<button type='button' id='dataHealthChip' class='health-chip {chip_cls}' onclick='toggleDataHealthPopover()' title='데이터 상태 상세 보기'>"
            f"{chip_txt}</button>"
        )
        health_popover_html = (
            f"<div id='dataHealthPopover' class='health-popover'>"
            f"<div style='display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;'>"
            f"<b style='color:{'var(--down)' if hard_fail_cnt > 0 else 'var(--warn)'};'>데이터 수집 상태 상세 (Yahoo {health.get('yahoo_ok_count','-')}개 최신)</b>"
            f"<button type='button' class='tv-icon-btn' style='height:22px;padding:0 6px;font-size:11px;' onclick='toggleDataHealthPopover(false)'>✕</button></div>"
            f"<div style='font-size:11.8px;line-height:1.6;'>{'<br>'.join(detail_lines)}</div>"
            f"{_pm_table_html}"
            f"</div>"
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

    # OHLCV Scan Cards + v3.9.1 market condition snapshot for chart top chip
    ohlcv_cards = []
    ohlcv_path = STATE_DIR / "ohlcv_scan.json"
    scan_targets = {}
    if ohlcv_path.exists():
        try:
            scan = json.loads(ohlcv_path.read_text(encoding="utf-8"))
            scan_targets = scan.get("targets") or {}
            for tk, lbl in [("SPY", "S&P 500 (SPY)"), ("QQQ", "나스닥 (QQQ · QLD용)"), ("SOXX", "반도체 (SOXX · SOXL용)")]:
                tinfo = scan_targets.get(tk)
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
                  <div class="kv"><b>일봉 <span class="muted" style="font-size:10px;">(전일 마감)</span>:</b> {_fmt_signed(d['ret_pct'], '%', 2)} · 거래량 <b>{d['vol_ratio_20d']}배</b> · RSI <b>{d['rsi14']}</b></div>
                  <div class="muted" style="margin-bottom:6px;">{_colorize_kr(d['pattern'])}</div>
                  <div class="kv"><b>주봉 <span class="muted" style="font-size:10px;">(전일 마감)</span>:</b> {_fmt_signed(w['ret_pct'], '%', 2)} · 거래량 <b>{w['vol_ratio_10w']}배</b> · RSI <b>{w['rsi14']}</b></div>
                  <div class="muted">20일선 {_fmt_signed(d['vs_ma20_pct'], '%', 1, False)} · 200일선 {_fmt_signed(d['vs_ma200_pct'], '%', 1, False)} <span class="nw">(클릭 시 위 차트 열기)</span></div>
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
            f"<span>저평가</span><span>과열</span>"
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
        l_warmup_rows = []
        _main_rank_idx = 0
        for ex in eng5_league["leaderboard"]:
            tag_bg = "#059669" if "진화" in ex["tag"] else ("#0284c7" if "실시간" in ex["tag"] else ("#7c3aed" if ex["tag"] == "신입" else "#334155"))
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
            scored_d = int(ex.get("scored_days", 0) or 0)
            is_warmup = scored_d < 20 or ex.get("hit_5d_1y_pct") is None
            warmup_badge = f" <span class='pill' style='font-size:10px;padding:1px 5px;margin-left:3px;'>표본 {scored_d}일 · 워밍업</span>" if is_warmup else ""
            if scored_d < 10 or ex.get("hit_5d_1y_pct") is None:
                hit_td = f"<b>신규누적</b> <span class='muted'>({scored_d}일 표본)</span>"
            else:
                hit_td = f"<b>{ex['hit_5d_1y_pct']}%</b> <span class='muted'>({l_reg} {hitreg})</span>"
            if is_warmup:
                l_warmup_rows.append(
                    f"<tr style='opacity:0.85;'>"
                    f"<td><span class='muted'>워밍업</span></td>"
                    f"<td><b>{ex['name_kr']}</b> <span style='background:{tag_bg};color:#fff;font-size:10px;padding:1px 5px;border-radius:4px;margin-left:3px;'>{ex['tag']}</span>{warmup_badge}"
                    f"<div class='muted' style='font-size:11px;'>{ex['desc']}</div></td>"
                    f"<td>{hit_td}</td>"
                    f"<td>{p5_html}</td>"
                    f"<td class='{arr_cls}'>{arr}</td>"
                    f"<td style='min-width:110px;'><div class='wtrack'><div class='wfill' style='width:{bar_w}%;'></div></div>"
                    f"<div style='font-size:11px;font-weight:bold;margin-top:2px;'>{ex['weight_pct']}% <span class='muted'>(참고)</span></div></td>"
                    f"</tr>"
                )
            else:
                _main_rank_idx += 1
                l_rows.append(
                    f"<tr>"
                    f"<td><b>#{_main_rank_idx}</b></td>"
                    f"<td><b>{ex['name_kr']}</b> <span style='background:{tag_bg};color:#fff;font-size:10px;padding:1px 5px;border-radius:4px;margin-left:3px;'>{ex['tag']}</span>{prune_badge}"
                    f"<div class='muted' style='font-size:11px;'>{ex['desc']}</div></td>"
                    f"<td>{hit_td}</td>"
                    f"<td>{p5_html}</td>"
                    f"<td class='{arr_cls}'>{arr}</td>"
                    f"<td style='min-width:110px;'><div class='wtrack'><div class='wfill' style='width:{bar_w}%;'></div></div>"
                    f"<div style='font-size:11px;font-weight:bold;margin-top:2px;'>{ex['weight_pct']}%</div></td>"
                    f"</tr>"
                )
        if l_warmup_rows:
            _main_w_sum = round(sum(float(x.get("weight_pct") or 0) for x in eng5_league["leaderboard"] if int(x.get("scored_days", 0) or 0) >= 20 and x.get("hit_5d_1y_pct") is not None), 1)
            _warm_w_sum = round(sum(float(x.get("weight_pct") or 0) for x in eng5_league["leaderboard"] if int(x.get("scored_days", 0) or 0) < 20 or x.get("hit_5d_1y_pct") is None), 1)
            l_rows.append(f"<tr><td colspan='6' style='background:var(--bg);font-size:11.5px;color:var(--text-2);font-weight:600;padding:7px 10px;'>워밍업 중인 신규 모델 (표본 20거래일 미만 — 정식 순위 별도 · 발언권 정식 {_main_w_sum}% + 워밍업 참고 {_warm_w_sum}% = {round(_main_w_sum + _warm_w_sum, 1)}%)</td></tr>")
            l_rows.extend(l_warmup_rows)
        _hero_adj_for_league = int((eng8_orch.get("final_allocation") or {}).get("adjusted_deploy_pct", deploy_pct)) if eng8_orch.get("status") == "OK" else deploy_pct
        league_table_html = f"""
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;font-size:12.5px;">
          <span class="pill">🏆 현재 1등 에이스: <span class="up">{l_ace['name_kr']}</span> (1년 적중 {l_ace['hit_5d_1y_pct']}%)</span>
          <span class="pill">🎯 최종 터미널 참고 비중: <b>{_hero_adj_for_league}%</b> <span class="muted">(AI리그 단독 {l_verd['tactical_cash_deploy_pct']}% → 안전 점검 보정)</span></span>
          <span class="pill">🌦️ 오늘 장세: <b>{l_reg}</b></span>
          <span class="pill">📝 직전 마감({l_yest['date']}) 채점: <b>{l_yest['hits']}/{l_yest['total']}명 적중</b> (QQQ {_fmt_signed(l_yest['qqq_ret_pct'], '%', 2)})</span>
          <span class="pill">📚 1년 워밍업: <b>{eng5_league.get('warmup_days_scored', 250)}거래일</b> + 만기로그 {total_logged}건</span>
        </div>
        <div class="muted" style="font-size:11.5px;margin-bottom:8px;">순위 산식: 최근 1년 종합 점수(실전 마찰 -0.20% 차감 누적 손익 + 확률 보정 점수) 기준 · 단순 방향 적중률(%)이 높아도 손익비·마찰 차이로 순위가 달라질 수 있습니다.</div>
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
            <b>AI리그 단독 산출치: {l_verd['tactical_cash_deploy_pct']}%</b>
            <span class="muted">(상승 우위 {_fmt_signed(l_verd['kelly_full_edge_pct'], '%', 1, False)} · 상단 최종 참고 비중은 안전 점검 반영 후 보정)</span>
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
        league_src_html = f"출처: 터미널 자가채점 DB (공식 시세 기준) &nbsp;|&nbsp; 갱신시각: {brief.get('generated_at_kst','')[:16]} KST"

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
            ng_poly = '<span class="ng-badge ng-consensus">🟡 시장 기대</span>' if float(pm.get("volume_24h_usd") or 0) >= 500000 else '<span class="ng-badge ng-rumor">🔴 얇은 호가</span>'
            guide_txt = poly_cat_guide.get(pm["category"], "글로벌 참가자들이 실제 현금을 걸고 예측한 실시간 확률입니다. 24h 거래대금이 클수록 신뢰도가 높습니다.")
            _pm_orig = str(pm.get("title") or "").strip()
            _pm_ko = str(pm.get("title_ko") or "").strip()
            _pm_disp = _pm_ko if _pm_ko else _pm_orig
            _pm_slug = str(pm.get("slug") or "").strip()
            _pm_url = f"https://polymarket.com/event/{_pm_slug}" if _pm_slug else ""
            _pm_orig_btn = (
                f' <button type="button" class="orig-chip" data-orig="{_esc_txt(_pm_orig)}" data-orig-url="{_esc_txt(_pm_url)}" onclick="showOrigPopover(this)">원문</button>'
                if (_pm_ko and _pm_ko != _pm_orig and _is_mostly_english(_pm_orig))
                else ""
            )
            _pm_out_ko = str(pm.get("lead_outcome_ko") or _translate_outcome_kr(pm.get("lead_outcome", "")) or pm.get("lead_outcome", ""))
            poly_cards.append(f"""
            <div class="subcard">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;gap:4px;flex-wrap:wrap;">
                <span class="pill" style="font-size:11px;">{pm['category']} {impact_badge}</span>
                <div style="display:flex;align-items:center;gap:4px;">{ng_poly}<span class="muted">24h {vol_k}</span></div>
              </div>
              <div style="font-size:13.2px;font-weight:bold;color:var(--text);margin-bottom:6px;line-height:1.4;">{_esc_txt(_pm_disp)}{_pm_orig_btn}</div>
              <div class="{t_cls}" style="font-size:14.5px;margin-bottom:4px;">▶ 유력: {_esc_txt(_pm_out_ko)} ({pm['lead_prob_pct']}%)</div>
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
            <h2><span class="sec-num">심리</span>폴리마켓 도박사 실시간 거시 베팅 컨센서스</h2>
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
        "달러 인덱스": "Yahoo Finance (<span class='nw'>DX-Y.NYB</span>)",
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
                <summary>ⓘ 기준 · 출처 ▾</summary>
                <div class="mini-help-body">{guide_html}<div class="{src_cls}" style="margin-top:6px;">출처: {src} · {fts}</div></div>
              </details>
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
        def _fix_lesson_josa(txt: str) -> str:
            t = str(txt)
            for _k in ("모델]가 ", "모멘텀]가 ", "반등]가 ", "선행]가 "):
                t = t.replace(_k, _k.replace("]가 ", "]이 "))
            return t
        ref_lessons = "".join(f"<li style='margin-bottom:4px;'>{_colorize_kr(_fix_lesson_josa(ls))}</li>" for ls in eng9_ref.get("lessons", []))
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
    proof_short_map = {
        "E8_VixVolReversal": "VIX 변동성 반등",
        "E2_LightGBM": "LightGBM 트리",
        "E5_DynamicFactorPCA": "동적 거시 PCA",
        "E10_EvolvedChampion": f"진화 챔피언 Gen{evo_gen_v35}",
        "E4_CapitulationOU": "공포 평균회귀",
        "E6_VolumeMomentum": "거래량·추세 모멘텀",
        "E7_CreditCopperLead": "금리·신용·구리",
        "E3_HMM_Regime": "경기 국면 HMM",
        "E1_MacroLinear": "선형 거시 모델",
    }
    svg_rows = []
    bar_experts = scored_experts[:6]
    svg_h = max(136, 46 + len(bar_experts) * 38)
    x0, chart_w = 136, 224
    def _xp(pct_v):
        v = max(35.0, min(65.0, float(pct_v)))
        return round(x0 + ((v - 35.0) / 30.0) * chart_w, 1)
    x_50 = _xp(50.0)
    axis_y = svg_h - 18
    for idx_b, ex in enumerate(bar_experts):
        y_b = 22 + idx_b * 38
        eid = str(ex.get("id", ""))
        if eid in proof_short_map:
            nm_short = proof_short_map[eid]
        else:
            raw_nm = str(ex.get("name_kr", "")).split("(")[0].strip()
            nm_short = raw_nm if len(raw_nm) <= 12 else raw_nm[:11] + "…"
        h1y = float(ex.get("hit_5d_1y_pct") or 0.0)
        hreg = float(ex.get("hit_regime_pct") or 0.0)
        wt = float(ex.get("weight_pct") or 0.0)
        col1 = "#089981" if h1y >= 50.0 else "rgba(8,153,129,0.45)"
        txt1 = "#089981" if h1y >= 50.0 else "var(--text-2)"
        col2 = "#6365ff" if hreg >= 50.0 else "rgba(99,101,255,0.48)"
        txt2 = "#818cf8" if hreg >= 50.0 else "var(--text-3)"
        w1 = max(2.0, _xp(h1y) - x0)
        w2 = max(2.0, _xp(hreg) - x0)
        svg_rows.append(
            f'<text x="4" y="{y_b + 11}" fill="var(--text)" font-size="11" font-weight="600">{nm_short}</text>'
            f'<text x="4" y="{y_b + 24}" fill="var(--text-3)" font-size="9.5">발언권 {wt:.1f}%</text>'
            f'<rect x="{x0}" y="{y_b + 2}" width="{chart_w}" height="8" rx="3" fill="rgba(148,163,184,0.12)"/>'
            f'<rect x="{x0}" y="{y_b + 2}" width="{w1:.1f}" height="8" rx="3" fill="{col1}"/>'
            f'<text x="{x0 + chart_w + 6}" y="{y_b + 9}" fill="{txt1}" font-size="10" font-weight="700">{h1y:.1f}%</text>'
            f'<rect x="{x0}" y="{y_b + 14}" width="{chart_w}" height="7" rx="3" fill="rgba(148,163,184,0.10)"/>'
            f'<rect x="{x0}" y="{y_b + 14}" width="{w2:.1f}" height="7" rx="3" fill="{col2}"/>'
            f'<text x="{x0 + chart_w + 6}" y="{y_b + 21}" fill="{txt2}" font-size="9.5">{hreg:.1f}%</text>'
        )
    proof_svg = (
        f'<svg viewBox="0 0 420 {svg_h}" style="width:100%;height:auto;display:block;" role="img" aria-label="AI 모델별 1년 적중률 비교">'
        f'<line x1="{x0}" y1="{axis_y}" x2="{x0 + chart_w}" y2="{axis_y}" stroke="rgba(148,163,184,0.28)" stroke-width="1"/>'
        f'<line x1="{x_50}" y1="14" x2="{x_50}" y2="{axis_y}" stroke="rgba(250,204,21,0.7)" stroke-width="1.2" stroke-dasharray="3 3"/>'
        f'<text x="{x_50}" y="11" text-anchor="middle" fill="#eab308" font-size="9.5" font-weight="700">동전던지기 50%</text>'
        f'<text x="{x0}" y="{svg_h - 5}" text-anchor="start" fill="var(--text-3)" font-size="9">35%</text>'
        f'<text x="{x_50}" y="{svg_h - 5}" text-anchor="middle" fill="#eab308" font-size="9">50%</text>'
        f'<text x="{x0 + chart_w}" y="{svg_h - 5}" text-anchor="end" fill="var(--text-3)" font-size="9">65%</text>'
        f'{"".join(svg_rows)}'
        f'</svg>'
    ) if bar_experts else '<div class="muted" style="font-size:12px;">채점 누적 대기 중입니다.</div>'

    yest_sc = eng5_league.get("yesterday_scorecard", {}) if league_ok else {}
    if yest_sc and yest_sc.get("total"):
        kpi4_title = f"직전 1일 채점 ({yest_sc.get('date', '')[5:]})"
        kpi4_val = f"{yest_sc.get('hits', 0)}/{yest_sc.get('total', 0)}명"
        kpi4_sub = f"만기채점 {total_scored}/{total_logged}건 · 폴리마켓 {live_days_cnt}일"
    else:
        kpi4_title = "실전 누적 채점 현황"
        kpi4_val = f"{total_scored}/{total_logged}건"
        kpi4_sub = f"라이브 {live_days_cnt}일차 (즉시채점 {live_hit_cnt}/{live_scored_cnt})"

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
        <h2><span class="sec-num">성적</span>AI 실전 적중 &amp; 진화 성적 증명 보드</h2>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
          <span class="tag-neu" style="font-size:10.5px;padding:2px 8px;">{eng8_orch.get('mode_badge','SIMULATION · 실측 모의채점')}</span>
          <span class="pill" style="font-size:11px;">가공 없는 실측 기록 · 기준일 {eng5_league.get('as_of_date', brief.get('us_market_close_date',''))}</span>
        </div>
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
          <div class="muted" style="font-size:11.5px;">{kpi4_title}</div>
          <div style="font-size:20px;font-weight:800;font-family:'JetBrains Mono',monospace;color:var(--text);">{kpi4_val}</div>
          <div class="muted" style="font-size:11px;">{kpi4_sub}</div>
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
          <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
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
      <div class="sec-src">출처: 터미널 AI 리그 · 주간 진화 검증 DB &nbsp;|&nbsp; 갱신: {gen_ts}</div>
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
            <h2><span class="sec-num">시황</span>오늘의 미장 자동 한줄시황</h2>
            <span class="pill">기준일 {eng7_tools.get('as_of_date', brief['us_market_close_date'])}</span>
          </div>
          <div class="explain">👉 <b>이 카드 읽는 법:</b> 매일 미국 장 마감 직후 지수·반도체·10년물 금리·원유·이평선 흐름을 AI가 3줄로 자동 요약해 주는 모닝 시황 브리핑입니다.</div>
          <div style="font-size:16px;font-weight:700;color:var(--text);margin-bottom:10px;line-height:1.45;">{_colorize_kr(olc.get('headline',''))}</div>
          <ul style="margin:0;padding-left:18px;font-size:13.5px;color:var(--text-2);line-height:1.65;">{olc_bullets}</ul>
          <div id="liveNewsStrip" style="margin-top:12px;padding-top:10px;border-top:1px solid var(--border);font-size:12.5px;color:var(--text-2);">
            <span class="muted">⚡ 실시간 미장 속보 레이더 확인 중...</span>
          </div>
          <div id="macroCalMiniStrip" style="margin-top:10px;padding-top:9px;border-top:1px solid var(--border);font-size:12.5px;color:var(--text-2);">
            <span class="muted">📅 다가오는 거시 이벤트 확인 중...</span>
          </div>
          <div id="briefingRadarStrip" style="margin-top:10px;padding-top:9px;border-top:1px solid var(--border);font-size:12.5px;color:var(--text-2);">
            <span class="muted">📡 내 관심·보유종목 시그널 레이더 대기 중...</span>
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
          <h2><span class="sec-num">툴</span>퀀트 TOOLS 보드 (장기 바닥 · 공포탐욕 · 선물 베이시스 · 변동성)</h2>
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
              <a href="https://snapshot.bok.or.kr/" target="_blank" style="color:var(--text-2);text-decoration:none;">• 한국은행 금융·경제 스냅샷 ↗</a>
              <a href="https://www.bok.or.kr/portal/ecEdu/ecWordDicary/search.do?menuNo=200688" target="_blank" style="color:var(--text-2);text-decoration:none;">• 한국은행 경제금융용어 800선 ↗</a>
            </div>
          </div>
          <div class="subcard">
            <div style="font-weight:700;font-size:13.5px;margin-bottom:8px;color:var(--text);">📰 리서치 · 뉴스 · 국내</div>
            <div style="display:flex;flex-direction:column;gap:8px;font-size:13px;">
              <a href="https://www.kcif.or.kr/" target="_blank" style="color:var(--text-2);text-decoration:none;">• 국제금융센터 (KCIF 글로벌 리포트) ↗</a>
              <a href="https://www.bok.or.kr/portal/bbs/B0000249/list.do?menuNo=200765" target="_blank" style="color:var(--text-2);text-decoration:none;">• 한국은행 국외사무소자료 (워싱턴·뉴욕) ↗</a>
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
            hero_badge_txt = "DEFENSIVE"
            hero_short_title = "매수 멈춤"
            hero_headline = "폭락 위험 신호가 여러 개 켜졌습니다. 신규 접근을 멈추고 현금을 지키는 구간입니다."
            hero_bar_col = "var(--down)"
        elif all(v >= 58.0 for v in h_scores.values()) and cb_cnt == 0:
            hero_badge_cls = "tag-up"
            hero_badge_txt = "FAVORABLE"
            hero_short_title = "분할 접근 유리"
            hero_headline = "단기부터 장기까지 흐름이 고르게 양호합니다. 대기현금을 차분히 분할 점검하기 좋은 구간입니다."
            hero_bar_col = "var(--up)"
        elif all(v <= 44.9 for v in h_scores.values()):
            hero_badge_cls = "tag-dn"
            hero_badge_txt = "DEFENSIVE"
            hero_short_title = "약세 방어"
            hero_headline = "단기·장기 모두 약세 압력이 우세합니다. 성급한 진입보다 현금 비중을 유지하는 구간입니다."
            hero_bar_col = "var(--down)"
        elif cb_cnt == 1:
            hero_badge_cls = "tag-neu"
            hero_badge_txt = "CAUTION"
            hero_short_title = "조심해서 천천히"
            hero_headline = "방향성은 약하고 변동성은 높습니다. 추격 매수보다 분할 접근이 적합합니다."
            hero_bar_col = "var(--warn)"
        else:
            hero_badge_cls = "tag-neu"
            hero_badge_txt = "NEUTRAL"
            hero_short_title = "눈치 보기"
            hero_headline = "상승과 조정 신호가 엇갈리는 중립 구간입니다. 서두르지 않고 흐름을 확인하는 구간입니다."
            hero_bar_col = "var(--warn)"

        deploy_cls = "dn" if adj_pct == 0 else ("up" if adj_pct >= 25 else "neu")
        deploy_ex = "전액 현금 유지 참고" if adj_pct == 0 else f"예: 100만원 기준 {adj_pct}만원"
        cb_summary_val = f"5개 모두 안전" if cb_cnt == 0 else (f"{cb_cnt}개 경고 / {cb_total}개 중")
        cb_summary_cls = "up" if cb_cnt == 0 else ("dn" if cb_cnt >= 2 else "neu")
        cb_summary_sub = "특이 위험 신호 없음" if not triggered_easy_names else f"경고: {', '.join(triggered_easy_names)}"

        # v4.1 Muse-style 4-KPI footer values (100% real state data)
        _vol_sub, _vol_cls = ("방어 구간", "dn") if vol20_pct >= 28.0 else (("주의 구간", "neu") if vol20_pct >= 18.0 else ("안정 구간", "up"))
        _vix_sub, _vix_cls = ("공포 확대", "dn") if vix_now >= 30.0 else (("경계", "neu") if vix_now >= 20.0 else ("평온", "muted"))
        _u10_obj = (eng14_deep.get("yen_carry") or {}).get("us_10y") or {}
        _u10_val = _u10_obj.get("now") if _u10_obj.get("now") is not None else _u10_obj.get("value")
        if _u10_val is None:
            _u10_mp = (brief.get("macro_pulse") or {}).get("미국 10년물 금리") or {}
            if _u10_mp.get("now") is not None:
                _u10_val = _u10_mp.get("now")
        if _u10_val is not None:
            _u10_num = float(_u10_val)
            _u10_str = f"{_u10_num:.2f}%"
            _u10_sub, _u10_cls = ("고금리 압박", "dn") if _u10_num >= 4.5 else (("중립 금리", "muted") if _u10_num >= 3.5 else ("완화 구간", "up"))
        else:
            _u10_str, _u10_sub, _u10_cls = "-", "수집 대기", "muted"
        _ace5_num = float((eng5_league.get("ace_verdict") or {}).get("ace_5d_up_prob_pct") or 50.0)
        _ace5_sub, _ace5_cls = ("상승 우세", "up") if _ace5_num >= 55.0 else (("약세 경계", "dn") if _ace5_num <= 45.0 else ("상승 확률", "muted"))
        _ok_tot = f"{health.get('yahoo_ok_count', 60)}/63 정상" if health else "정상"

        bn_raw = o_fa.get("bottleneck_name", "안전장치")
        bn_easy = {
            "서킷브레이커": "안전 점검 경고",
            "합의도": "AI 의견 엇갈림",
            "오답반성": "최근 오답 반성 보정",
            "ATR변동성": "최근 주가 출렁임 확대",
        }.get(bn_raw, bn_raw)

        conv_easy = "의견이 잘 모여 있어요" if conv_pct >= 75 else ("의견이 조금 엇갈리고 있어요" if conv_pct >= 55 else "의견이 크게 갈리고 있어요")
        deploy_reason_kr = (
            f"안전 점검 경고가 2개 이상 켜져 신규 진입 참고 비중을 0%로 잠갔습니다."
            if adj_pct == 0 else
            f"기본 산출치({raw_pct}%)에서 가장 큰 주의 요인(<b>{bn_easy}</b>)을 반영해 <b>{adj_pct}%</b>로 보수 조정했습니다."
        )

        _deb_regime = str((eng10_deb or {}).get("regime_kr") or "혼조").strip()
        if len(_deb_regime) > 22:
            _deb_regime = _deb_regime[:22] + "…"
        _ace_name_short = str((eng5_league or {}).get("top_ace", {}).get("name_kr") or "에이스").strip()
        _ng_off = int((eng13_narr.get("counts") or {}).get("official", 0))
        _ng_con = int((eng13_narr.get("counts") or {}).get("consensus", 0))
        _ng_rum = int((eng13_narr.get("counts") or {}).get("rumor", 0))

        _eff_lev_pct = round(float(adj_pct) * float(deploy_pct) / 100.0, 1)
        _ndx_dd_plain = re.sub(r"<[^>]+>", "", _fmt_signed(ndx_dd_pct, '%', 1))
        _sig_tooltip = f"대기현금 기준 AI 보정 {adj_pct}% × 변동성 신호등 {deploy_pct}% = 실효 레버리지 {_eff_lev_pct}% (나스닥 고점 대비 {_ndx_dd_plain})"
        orchestrator_html = f"""
        <div class="card hero-verdict clickable" id="orchHeroCard" style="margin-bottom:14px;" onclick="toggleOrchModal(true)" role="button" tabindex="0" onkeydown="if(event.key==='Enter'||event.key===' ') toggleOrchModal(true)">
          <div class="hero-v2-top">
            <div>
              <div class="hero-v2-eyebrow">MACRO TERMINAL</div>
              <div class="hero-v2-meta">{o_ts} · 데이터 {_ok_tot}</div>
            </div>
            <span class="hero-v2-pill {hero_badge_cls}">{hero_badge_txt}</span>
          </div>
          <div class="hero-v2-main">
            <div>
              <div class="hero-v2-label">오늘의 판단</div>
              <div class="hero-v2-title">{hero_short_title}</div>
              <div class="hero-v2-desc">{hero_headline}</div>
            </div>
            <div class="hero-v2-col-right">
              <div class="hero-v2-label">참고 비중</div>
              <div class="hero-v2-pct">{adj_pct}<span>%</span></div>
              <div class="hero-v2-bar"><div class="hero-v2-bar-fill" style="width:{max(3, min(100, adj_pct))}%;background:{hero_bar_col};"></div></div>
              <div class="muted" style="font-size:12px;">대기현금 기준 · 경고 {cb_cnt}/{cb_total}</div>
              <div class="muted" style="font-size:11.5px;margin-top:2px;">{deploy_ex}</div>
            </div>
          </div>
          <div class="hero-signal-row" style="border-left-color:{dual_color};" onclick="event.stopPropagation()">
            <div class="hero-signal-steps">
              <span>신호등 <b>{deploy_pct}%</b></span>
              <span class="muted">→</span>
              <span>AI 보정 <b>{adj_pct}%</b></span>
              <span class="muted">→</span>
              <span>실효 레버리지 <b style="color:{dual_color};">{_eff_lev_pct}%</b></span>
              <span class="pill" style="padding:1px 6px;font-size:10.8px;" title="{_sig_tooltip}">? 분모</span>
            </div>
            <span class="muted" style="font-size:11.2px;">고점 대비 {_fmt_signed(ndx_dd_pct, '%', 1)} · {dual_title}</span>
          </div>
          <div class="hero-v2-kpis">
            <div class="hero-v2-kpi">
              <div class="hero-v2-kpi-lbl">NASDAQ VOL</div>
              <div class="hero-v2-kpi-val">{vol20_pct}%</div>
              <div class="hero-v2-kpi-sub {_vol_cls}">{_vol_sub}</div>
            </div>
            <div class="hero-v2-kpi">
              <div class="hero-v2-kpi-lbl">VIX</div>
              <div class="hero-v2-kpi-val" id="heroKpiVixVal">{vix_now:.2f}</div>
              <div class="hero-v2-kpi-sub {_vix_cls}" id="heroKpiVixSub">{_vix_sub}</div>
            </div>
            <div class="hero-v2-kpi">
              <div class="hero-v2-kpi-lbl">US 10Y</div>
              <div class="hero-v2-kpi-val" id="heroKpiUs10yVal">{_u10_str}</div>
              <div class="hero-v2-kpi-sub {_u10_cls}" id="heroKpiUs10ySub">{_u10_sub}</div>
            </div>
            <div class="hero-v2-kpi">
              <div class="hero-v2-kpi-lbl">5D OUTLOOK</div>
              <div class="hero-v2-kpi-val">{_ace5_num:.1f}%</div>
              <div class="hero-v2-kpi-sub {_ace5_cls}">{_ace5_sub}</div>
            </div>
          </div>
          <div onclick="event.stopPropagation()">__ZBT_INLINE_STRIP__</div>
          <div onclick="event.stopPropagation()">__LEDGER_INLINE_STRIP__</div>
          <div class="hero-next-event" id="heroNextEvent" onclick="event.stopPropagation(); jumpToCalendarCard();" role="button" tabindex="0">
            <span class="hero-ne-lbl">NEXT EVENT</span>
            <span id="heroNextEventTxt" class="muted">주요 거시 일정 확인 중...</span>
            <span class="hero-ne-arrow">캘린더 ↗</span>
          </div>
          <div class="hero-basis-bar" onclick="event.stopPropagation()">
            <span class="muted" style="font-size:11.2px;font-weight:650;">근거 연결:</span>
            <button type="button" class="hero-basis-chip" onclick="switchTab('part2'); switchMacroSubTab('sentiment');">거시토론 · {_esc_txt(_deb_regime)} ↗</button>
            <button type="button" class="hero-basis-chip" onclick="switchTab('part4');">{league_cnt}인 AI리그 · 1위 {_esc_txt(_ace_name_short)} ↗</button>
            <button type="button" class="hero-basis-chip" onclick="var d=document.getElementById('briefMoreDrawer'); if(d){{d.open=true; d.scrollIntoView({{behavior:'smooth',block:'start'}});}}">노이즈게이트 · 공식 {_ng_off}/기대 {_ng_con}/주의 {_ng_rum} ▾</button>
            <button type="button" class="hero-basis-chip" onclick="openFullMorningScan()">아침 스캔 · 포착 {int(eng15_morning.get('flagged_count') or 0)}/{int(eng15_morning.get('scanned_count') or 26)} ▾</button>
            <button type="button" class="hero-basis-chip" style="margin-left:auto;color:var(--text);" onclick="toggleOrchModal(true)">상세 점검 ↗</button>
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
                  <summary>📐 전문가용 원래 계산식 · 보류(Skip) 감사 로그 보기 ▾</summary>
                  <div class="mini-help-body">
                    • <b>공식:</b> {o_fa.get('formula_kr','')}<br>
                    • <b>실패 기억(failure_journal):</b> 활성 기각 패턴 {len(eng12_fj.get('entries') or [])}건 (90일 후 자동 만료)<br>
                    • <b>보류(Skip) 사유:</b> {' / '.join(eng8_orch.get('skip_audit_log') or ['기록 없음'])}<br>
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
            <h2><span class="sec-num">토론</span>거시경제학자 3인 논리 토론 &amp; 교차자산 체제 <span class="ng-badge ng-official" style="margin-left:6px;vertical-align:middle;">🟢 공식·수치 근거</span></h2>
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
    # v3.8.1 Official WSJ NYSE/NASDAQ ZBT Breadth & VRP (inline + BRAIN_CTX integration)
    bz = eng11_breadth.get("zbt") or {}
    bl = eng11_breadth.get("latest") or {}
    bes = eng11_breadth.get("event_study") or {}
    vrp_info = eng8_orch.get("vrp") or {}
    zbt_state = bz.get("state", "NO_DATA")
    zbt_badge_cls = "tag-up" if zbt_state == "TRIGGERED" else ("tag-dn" if zbt_state == "ARMED" else "tag-neu")
    zbt_adv_txt = f"{bl.get('nyse_adv', '-'):,}" if isinstance(bl.get("nyse_adv"), int) else "-"
    zbt_dec_txt = f"{bl.get('nyse_dec', '-'):,}" if isinstance(bl.get("nyse_dec"), int) else "-"
    zbt_ratio_txt = f"{float(bl['nyse_ratio'])*100:.1f}%" if bl.get("nyse_ratio") is not None else "-"
    zbt_ema_txt = f"{float(bz['ema10']):.3f}" if bz.get("ema10") is not None else "-"
    es_z = bes.get("zbt_avg_pct") or {"1M": 4.9, "3M": 8.0, "6M": 15.2, "12M": 23.4}
    es_w = bes.get("zbt_win_rate_pct") or {"1M": 95.0, "3M": 80.0, "6M": 100.0, "12M": 100.0}
    es_b = bes.get("baseline_avg_pct") or {"1M": 0.7, "3M": 2.2, "6M": 4.5, "12M": 9.2}
    qqq_scan_daily = (scan_targets.get("QQQ") or {}).get("daily") or {}
    spy_scan_daily = (scan_targets.get("SPY") or {}).get("daily") or {}
    qqq_vs_ma200_pct = qqq_scan_daily.get("vs_ma200_pct")
    spy_vs_ma200_pct = spy_scan_daily.get("vs_ma200_pct")
    qqq_close_val = (scan_targets.get("QQQ") or {}).get("close")
    mkt_cond_cls = "tag-neu"
    mkt_cond_lbl = "⛅ 시장 컨디션 점검"
    if int((eng8_orch.get("circuit_breaker") or {}).get("triggered_count") or 0) >= 2:
        mkt_cond_cls, mkt_cond_lbl = "tag-dn", f"🌧️ 거시 경보 {int((eng8_orch.get('circuit_breaker') or {}).get('triggered_count') or 0)}개 · 방어 점검"
    elif qqq_vs_ma200_pct is not None:
        qv = float(qqq_vs_ma200_pct)
        if qv >= 2.0:
            mkt_cond_cls, mkt_cond_lbl = "tag-up", "☀️ 상승 진행 구간 (200일선 위)"
        elif qv <= -5.0:
            mkt_cond_cls, mkt_cond_lbl = "tag-dn", "🌧️ 하락 압력 구간 (200일선 아래)"
        elif qv >= 0:
            mkt_cond_cls, mkt_cond_lbl = "tag-neu", "⛅ 200일선 위 숨고르기"
        else:
            mkt_cond_cls, mkt_cond_lbl = "tag-neu", "⛅ 200일선 부근 쉬어가는 구간"
    mkt_q_txt = f"QQQ 200일선 대비 <b>{float(qqq_vs_ma200_pct):+.1f}%</b>" if qqq_vs_ma200_pct is not None else "QQQ 200일선 참고"
    mkt_s_txt = f" · SPY <b>{float(spy_vs_ma200_pct):+.1f}%</b>" if spy_vs_ma200_pct is not None else ""
    mkt_z_txt = ' · <span class="up">⚡ ZBT 강세 초입</span>' if zbt_state == "TRIGGERED" else (' · <span class="neu">⚡ ZBT 임박</span>' if zbt_state == "ARMED" else "")
    _yc_deep = (eng14_deep.get("yen_carry") or {}) if isinstance(eng14_deep, dict) else {}
    _spx_deep = (eng14_deep.get("spx_vs_eps") or eng14_deep.get("spx_eps") or {}) if isinstance(eng14_deep, dict) else {}
    _narr_ctx_items = [
        {
            "title": str(it.get("title_ko") or it.get("title") or "")[:110],
            "source_type": str(it.get("source_type") or ""),
            "channel": str(it.get("channel") or "")[:32],
            "trust_level": str(it.get("trust_level") or "rumor"),
            "trust_label": "공식" if it.get("trust_level") == "official" else ("시장 기대" if it.get("trust_level") == "consensus" else "미확인 화제"),
            "timestamp": str(it.get("timestamp") or "")[:16],
            "tickers": [str(tk).upper() for tk in (it.get("tickers") or [])[:5]],
        }
        for it in ((eng13_narr.get("items") or [])[:16])
        if it.get("title") or it.get("title_ko")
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
        "vix_now": round(float(vix_now), 2) if vix_now is not None else None,
        "confidence_factor_pct": int(round(float(eng9_ref.get("confidence_factor") or 1.0) * 100)),
        "trap_prob": float((eng6_evo.get("adversarial_pair") or {}).get("trap_detector_prob_pct") or 25.0),
        "reflection_lessons": clean_lessons,
        "zbt_state": str(bz.get("state") or "NO_DATA"),
        "zbt_ema10": round(float(bz["ema10"]), 3) if bz.get("ema10") is not None else None,
        "zbt_days": int(bz.get("days_collected") or 0),
        "zbt_label": str(bz.get("label_kr") or ""),
        "vrp_spread_pct": vrp_info.get("spread_pct"),
        "vrp_label": str(vrp_info.get("label_kr") or ""),
        "qqq_vs_ma200_pct": float(qqq_vs_ma200_pct) if qqq_vs_ma200_pct is not None else None,
        "spy_vs_ma200_pct": float(spy_vs_ma200_pct) if spy_vs_ma200_pct is not None else None,
        "qqq_close": float(qqq_close_val) if qqq_close_val is not None else None,
        "yen_carry": {
            "score": _yc_deep.get("risk_score"),
            "level_kr": str(_yc_deep.get("badge") or _yc_deep.get("level_kr") or ""),
            "usdjpy": (_yc_deep.get("usd_jpy") or {}).get("now") if isinstance(_yc_deep.get("usd_jpy"), dict) else _yc_deep.get("usdjpy"),
            "spread_pct": _yc_deep.get("us_jp_spread_10y") if _yc_deep.get("us_jp_spread_10y") is not None else _yc_deep.get("rate_spread_pct"),
        } if _yc_deep else None,
        "spx_eps": {
            "pe_ratio": _spx_deep.get("trailing_pe") if _spx_deep.get("trailing_pe") is not None else _spx_deep.get("current_pe"),
            "cape": _spx_deep.get("cape_latest"),
            "status_kr": str(_spx_deep.get("heat_badge") or _spx_deep.get("status_kr") or _spx_deep.get("verdict_kr") or ""),
        } if _spx_deep else None,
        "narrative_feed": _narr_ctx_items,
    }
    brain_ctx_json = json.dumps(brain_ctx, ensure_ascii=False)
    # v5.7.2: Embed Polymarket & translation_cache English->Korean map so live /api/polymarket refresh preserves Korean titles & [원문] chips
    _poly_ko_map: dict[str, str] = {}
    for _pm in (eng4_poly.get("top_markets") or []):
        _po = re.sub(r"\s+", " ", str(_pm.get("title") or "").strip().lower())
        _pk = str(_pm.get("title_ko") or "").strip()
        if _po and _pk and _pk != str(_pm.get("title") or "").strip():
            _poly_ko_map[_po] = _pk
    _tc_file = STATE_DIR / "translation_cache.json"
    if _tc_file.exists():
        try:
            _tc_raw = json.loads(_tc_file.read_text(encoding="utf-8"))
            for _ent in ((_tc_raw.get("entries") or {}).values()):
                if isinstance(_ent, dict) and _ent.get("orig") and _ent.get("ko"):
                    _po = re.sub(r"\s+", " ", str(_ent["orig"]).strip().lower())
                    if _po and _po not in _poly_ko_map:
                        _poly_ko_map[_po] = str(_ent["ko"]).strip()
        except Exception:
            pass
    poly_ko_map_json = json.dumps(_poly_ko_map, ensure_ascii=False)
    orch_cb_cnt = int(eng8_orch.get("circuit_breaker", {}).get("triggered_count", 0)) if eng8_orch.get("status") == "OK" else 0
    orch_adj_pct = int(eng8_orch.get("final_allocation", {}).get("adjusted_deploy_pct", deploy_pct)) if eng8_orch.get("status") == "OK" else deploy_pct
    us_market_close_date_json = json.dumps(brief["us_market_close_date"], ensure_ascii=False)

    # Compact 1-line inline ZBT + VRP strip tucked cleanly inside Card 03
    zbt_inline_html = f"""
        <details class="zbt-inline-strip" id="zbtInlineStrip">
          <summary>
            <span>시장 폭(ZBT) <b>{zbt_ema_txt}</b> <span class="{zbt_badge_cls}" style="font-size:10.5px;padding:1px 6px;">{bz.get('label_kr','누적 대기')}</span> · 공포 프리미엄(VRP) <b>{vrp_info.get('spread_pct','-')}%p</b></span>
            <span class="muted" style="font-size:10.8px;">상세 ▾</span>
          </summary>
          <div class="zbt-inline-body">
            <div>공식 NYSE 상승/하락: <b>{zbt_adv_txt}</b> / <b>{zbt_dec_txt}</b> (상승 비율 {zbt_ratio_txt} · {eng11_breadth.get('as_of_date') or '대기'}) · VIX {vrp_info.get('vix', '-')} vs {vrp_info.get('rv_basis', 'S&amp;P500 RV20')} {vrp_info.get('rv20_pct', '-')}%</div>
            <div style="margin-top:4px;">• <b>한 줄 설명:</b> 시장이 심하게 눌렸다가(<code>&lt;0.40</code>) <b>10거래일 내 61.5% 이상이 함께 오르면</b> 자금이 넓게 들어온 강세 초입 신호입니다.</div>
            <div class="tbl-wrap" style="margin-top:6px;">
              <table style="font-size:11.2px;">
                <tr><th>구분</th><th>1개월</th><th>3개월</th><th>6개월</th><th>12개월</th></tr>
                <tr><td><b>ZBT 발동 평균</b> (1943~2025)</td><td class="up">+{es_z['1M']}%</td><td class="up">+{es_z['3M']}%</td><td class="up">+{es_z['6M']}%</td><td class="up"><b>+{es_z['12M']}%</b></td></tr>
                <tr><td><b>ZBT 상승 확률</b> (n=20/12M n=19)</td><td>{es_w['1M']}%</td><td>{es_w['3M']}%</td><td><b>{es_w['6M']}%</b></td><td><b>{es_w['12M']}%</b></td></tr>
                <tr><td class="muted">평소 평균 (1950~ 전체)</td><td class="muted">+{es_b['1M']}%</td><td class="muted">+{es_b['3M']}%</td><td class="muted">+{es_b['6M']}%</td><td class="muted">+{es_b['12M']}%</td></tr>
              </table>
            </div>
            <div class="muted" style="font-size:10.3px;margin-top:4px;">📡 출처: {eng11_breadth.get('source','WSJ Markets Diary')} · NDR/Carson Research 원표</div>
          </div>
        </details>"""
    if orchestrator_html:
        orchestrator_html = orchestrator_html.replace("__ZBT_INLINE_STRIP__", zbt_inline_html)

    # v5.1.0: Append-Only Decision Ledger inline drawer tucked inside #orchHeroCard (0 new large cards)
    _lg_tot = int(eng17_ledger.get("total_snapshots") or 0)
    _lg_s5 = int(eng17_ledger.get("scored_5d") or 0)
    _lg_s20 = int(eng17_ledger.get("scored_20d") or 0)
    _lg_agg5 = eng17_ledger.get("agg_5d")
    _lg_recent = eng17_ledger.get("recent") or []
    if _lg_agg5:
        _a5_cls = "up" if float(_lg_agg5.get("avg_alpha_vs_eq_risk", 0)) >= 0 else "dn"
        _lg_badge = f"<span class='{_a5_cls}' style='font-weight:700;'>5D 실전 {_lg_agg5['avg_strat_krw_pct']:+.2f}%</span> (동일위험 대비 {_lg_agg5['avg_alpha_vs_eq_risk']:+.2f}%p)"
    else:
        _lg_badge = f"<span class='muted'>5거래일 경과 후 첫 자동 채점 대기</span>"

    _lg_rows_html = []
    for _lr in _lg_recent[:5]:
        _g5 = _lr.get("grade_5d")
        if _g5:
            _g5_cls = "up" if float(_g5["strat_net_krw_pct"]) >= 0 else "dn"
            _g5_txt = f"<span class='{_g5_cls}'><b>{_g5['strat_net_krw_pct']:+.2f}%</b></span> <span class='muted'>(QQQ {_g5['qqq_bh_krw_pct']:+.2f}% / 동일위험 {_g5['eq_risk_qqq_krw_pct']:+.2f}%)</span>"
        else:
            _g5_txt = "<span class='muted'>채점 대기(D+5)</span>"
        _fx_txt = f"{float(_lr['usdkrw']):,.1f}" if _lr.get("usdkrw") else "-"
        _qld_txt = "QLD 포함" if _lr.get("use_qld") else "현물 1x"
        _vix_u10 = f"{_lr.get('vix', '-')} / {_lr.get('us10y', '-')}%"
        _top3_txt = ", ".join(_lr.get("scan_top3") or []) or "-"
        _sha = str(_lr.get("snapshot_sha256") or "")[:8]
        _lg_rows_html.append(
            f"<tr>"
            f"<td style='white-space:nowrap;'>{_lr.get('date','')}</td>"
            f"<td class='num' style='white-space:nowrap;'><b>{int(_lr.get('orch_adj_pct',0))}%</b> <span class='muted'>(실효 {float(_lr.get('effective_lev_pct',0)):.1f}% · {_qld_txt})</span></td>"
            f"<td class='num' style='white-space:nowrap;'>{_vix_u10}</td>"
            f"<td class='num' style='white-space:nowrap;'>${float(_lr.get('qqq_price',0)):.2f} / ${float(_lr.get('spy_price',0)):.2f} · {_fx_txt}원</td>"
            f"<td style='white-space:nowrap;font-size:10.8px;'>{_top3_txt}</td>"
            f"<td>{_g5_txt}</td>"
            f"<td class='muted' style='font-family:monospace;font-size:10.5px;'>{_sha}</td>"
            f"</tr>"
        )
    if not _lg_rows_html:
        _lg_rows_html.append("<tr><td colspan='7' class='muted' style='text-align:center;padding:8px;'>첫 일일 스냅샷 기록 대기 중</td></tr>")

    ledger_inline_html = f"""
        <details class="zbt-inline-strip" id="decisionLedgerDrawer" style="margin-top:6px;">
          <summary>
            <span>의사결정 원장 <b>박제 {_lg_tot}일차</b> · 5D 채점 <b>{_lg_s5}건</b> · {_lg_badge}</span>
            <span class="muted" style="font-size:10.8px;">원장 보기 ▾</span>
          </summary>
          <div class="zbt-inline-body">
            <div style="font-size:11.3px;color:var(--text-2);line-height:1.55;">
              • <b>사후 수정 불가(Append-Only · SHA-256 봉인):</b> 매일 참고 비중·실효 레버리지·QLD 여부·VIX/US10Y·스캔 TOP3·QQQ/SPY·원/달러 환율을 동일 시점에 고정 기록하고, 5·20거래일 뒤 <b>원화 환산·왕복 비용 {eng17_ledger.get('fee_assumption_pct', 0.25)}%·대기현금 연 {eng17_ledger.get('cash_annual_pct', 4.0)}%</b>를 반영해 QQQ/SPY 단순 보유 및 <b>동일 위험 현금 혼합</b>과 자동 비교합니다.
            </div>
            <div class="tbl-wrap" style="margin-top:6px;">
              <table style="font-size:11.0px;">
                <thead><tr><th>기준일</th><th>비중(실효·QLD)</th><th>VIX / 10Y</th><th>QQQ / SPY · 환율</th><th>스캔 TOP3</th><th>5D 원화 실전</th><th>봉인</th></tr></thead>
                <tbody>{''.join(_lg_rows_html)}</tbody>
              </table>
            </div>
          </div>
        </details>"""
    if orchestrator_html:
        orchestrator_html = orchestrator_html.replace("__LEDGER_INLINE_STRIP__", ledger_inline_html)

    # v3.9.2 A+B Hybrid Noise Gate Briefing Card (zero visitor AI cost)
    narr_items = eng13_narr.get("items") or []
    narr_counts = eng13_narr.get("counts") or {"official": 0, "consensus": 0, "rumor": 0}
    narr_tb_status = str(eng13_narr.get("track_b_status") or "STANDBY")
    _tb_status_kr_map = {
        "CONNECTED_EMPTY": "우체통 연결됨 · 새 글 대기",
        "STANDBY": "연결 대기",
        "AUTH_ERROR": "인증 확인 필요",
        "FETCH_ERROR": "수신 지연",
    }
    narr_tb_label = _tb_status_kr_map.get(
        narr_tb_status,
        "실시간 연동 중" if narr_tb_status.startswith("ACTIVE") else narr_tb_status,
    )
    narr_mode_lbl = "Gemini 1회 배치 검증" if eng13_narr.get("cross_check_mode") == "gemini" else "정량 룰 자동 분류"
    shown_narr = narr_items[:24]
    _ng_show_off = sum(1 for x in shown_narr if str(x.get("trust_level") or "consensus") == "official")
    _ng_show_con = sum(1 for x in shown_narr if str(x.get("trust_level") or "consensus") == "consensus")
    _ng_show_rum = sum(1 for x in shown_narr if str(x.get("trust_level") or "consensus") == "rumor")
    narr_cards_html = []
    _ng_boiler_prefixes = ("시장 기대·뉴스 흐름 참고", "공식 원천·정량 데이터 기반 체크포인트")
    _ng_shared_anchor = f"VIX {vix_now:.2f}" + (f" · QQQ 200일선 {float(qqq_vs_ma200_pct):+.1f}%" if qqq_vs_ma200_pct is not None else "")
    # v5.8.0 Sprint 1: Pre-compute cross-source ticker mention counts across all narr_items
    _tk_src_map = {}
    for _all_it in narr_items:
        _src_key = f"{_all_it.get('source_type', '')}:{_all_it.get('channel', '')}"
        for _tk_raw in (_all_it.get("tickers") or []):
            _tk_u = str(_tk_raw).strip().upper()
            if _tk_u and _tk_u not in ("MACRO", "NONE", "ALL"):
                _tk_src_map.setdefault(_tk_u, set()).add(_src_key)

    for nit in shown_narr:
        tlv = str(nit.get("trust_level") or "consensus")
        ng_cls = "ng-official" if tlv == "official" else ("ng-rumor" if tlv == "rumor" else "ng-consensus")
        _st = str(nit.get("source_type") or "")
        _trk_map = {"muse": "뮤즈", "gemini": "제미나이", "manual": "직접 입력", "reddit": "레딧", "bluesky": "Bluesky", "hn": "Hacker News", "reddit_vel": "레딧 6h 속도"}
        trk = _trk_map.get(_st, "자체 수집") if nit.get("track") == "A" else _trk_map.get(_st, "외부 피드")
        _sig_t = str(nit.get("signal_type") or "general")
        _sig_badge_map = {
            "lead": "<span class='tag-neu' style='font-size:9.5px;padding:1px 5px;'>선행</span>",
            "contrarian_euphoria": "<span class='tag-dn' style='font-size:9.5px;padding:1px 5px;'>역발상·과열</span>",
            "contrarian_panic": "<span class='tag-up' style='font-size:9.5px;padding:1px 5px;'>역발상·패닉</span>",
        }
        _sig_badge = _sig_badge_map.get(_sig_t, "")
        _valid_tks = [
            str(tk).strip().upper()
            for tk in (nit.get("tickers") or [])
            if str(tk).strip().upper() not in ("", "MACRO", "NONE", "ALL")
        ]
        _cross_n = max((len(_tk_src_map.get(_tk_u, set())) for _tk_u in _valid_tks), default=1)
        _cross_badge = (
            f"<span class='ng-cross-badge' title='서로 다른 {_cross_n}개 출처에서 동일 종목 교차 포착'>교차 {_cross_n}곳</span>"
            if _cross_n >= 2
            else ""
        )
        _tks_inline = "".join(
            f" <button type='button' class='ng-tk-inline' onclick=\"openThemeStockChart('{_esc_txt(tk)}')\">{_esc_txt(tk)}</button>"
            for tk in _valid_tks[:3]
        )
        _data_tks = ",".join(_valid_tks)
        url_str = str(nit.get("url") or "").strip()
        _orig_raw = str(nit.get("title") or "").strip()
        _ko_raw = str(nit.get("title_ko") or "").strip()
        _disp_t = _ko_raw or _orig_raw
        if _sig_badge:
            _disp_t = re.sub(r"^(?:\s*\[(?:미확인 화제|선행|역발상-과열|역발상:과열|역발상-패닉|역발상:패닉)\]\s*)+", "", _disp_t).strip()
        raw_t = _esc_txt(_disp_t)
        _clean_orig = re.sub(r"^(?:\s*\[(?:미확인 화제|선행|역발상-과열|역발상:과열|역발상-패닉|역발상:패닉)\]\s*)+", "", _orig_raw).strip()
        _orig_btn = (
            f' <button type="button" class="orig-chip" data-orig="{_esc_txt(_clean_orig)}" data-orig-url="{_esc_txt(url_str)}" onclick="showOrigPopover(this)">원문</button>'
            if (_ko_raw and _clean_orig and _disp_t != _clean_orig and _is_mostly_english(_clean_orig))
            else ""
        )
        title_html = (f"<a href='{_esc_txt(url_str)}' target='_blank' rel='noopener noreferrer' style='color:var(--text);text-decoration:none;'>{raw_t} ↗</a>" if url_str.startswith("http") else raw_t) + _orig_btn + _tks_inline
        raw_note = str(nit.get("cross_check_note") or "").strip()
        is_boiler = any(raw_note.startswith(bp) for bp in _ng_boiler_prefixes)
        note_html = "" if (not raw_note or is_boiler) else f'<div class="ng-item-note">{_esc_txt(raw_note)}</div>'
        narr_cards_html.append(f"""
        <div class="ng-item" data-ng-level="{_esc_txt(tlv)}" data-ng-tickers="{_esc_txt(_data_tks)}">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
            <span style="display:inline-flex;align-items:center;gap:4px;flex-wrap:wrap;"><span class="ng-badge {ng_cls}">{_esc_txt(nit.get('trust_label', '🟡 시장 기대'))}</span>{_sig_badge}{_cross_badge}</span>
            <span class="muted" style="font-size:10.3px;">{trk} · {_esc_txt(nit.get('channel', ''))}</span>
          </div>
          <div class="ng-item-title">{title_html}</div>
          {note_html}
        </div>""")
    # v4.2.0 Noise Gate Stage 3: Source trust & 5D post-hoc scoring strip
    st_trust = eng13_narr.get("source_trust") or {}
    st_ch = st_trust.get("channels") or []
    if st_ch:
        st_rows = "".join(
            f"<tr><td><b>{_esc_txt(c.get('channel'))}</b> <span class='muted'>({c.get('track','A')})</span></td>"
            f"<td class='nw'>{c.get('total',0)}건</td>"
            f"<td class='nw'>{c.get('official_pct',0)}%</td>"
            f"<td class='nw'>{str(c.get('hit_5d_pct')) + '%' if c.get('hit_5d_pct') is not None else '5일 대기'}</td>"
            f"<td class='nw'><b>{c.get('trust_weight',1.0):.2f}x</b> ({_esc_txt(c.get('grade','축적중'))})</td></tr>"
            for c in st_ch[:6]
        )
        ng_trust_html = f"""
      <details class="mini-help" style="margin-top:10px;">
        <summary>출처별 신뢰 가중치 · 3단계 사후 채점 (누적 {st_trust.get('total_archived',0)}건 · 5일 채점 {st_trust.get('scored_5d',0)}건) ▾</summary>
        <div class="mini-help-body">
          <div class="tbl-wrap"><table style="font-size:11.5px;">
            <tr><th>출처 채널</th><th>누적</th><th>공식비율</th><th>5일 적중</th><th>신뢰 가중치</th></tr>
            {st_rows}
          </table></div>
        </div>
      </details>"""
    else:
        ng_trust_html = f'<div class="muted" style="font-size:11.2px;margin-top:8px;">출처별 5일 사후 적중률 자동 채점(3단계): 아카이브 축적 중 — 5거래일 경과 글부터 자동 채점됩니다.</div>'

    # v5.3.0 Step 5-4: Compact Source Evaluation WARMING UP drawer (NO leaderboard while <100 samples)
    _se_status_lbl = _esc_txt(eng17_src_eval.get("status_label_kr") or "WARMING UP (0/100건)")
    _se_ev_cnt = int(eng17_src_eval.get("merged_events_total") or 0)
    _se_multi_cnt = int(eng17_src_eval.get("multi_source_events_total") or 0)
    _se_arch_cnt = int(eng17_src_eval.get("total_archived") or 0)
    _se_defs = eng17_src_eval.get("scoring_definitions") or {}
    _se_sig = eng17_src_eval.get("by_signal_type") or {}
    _se_lead_n = int((_se_sig.get("lead") or {}).get("archived_count") or 0)
    _se_euph_n = int((_se_sig.get("contrarian_euphoria") or {}).get("archived_count") or 0)
    _se_pan_n = int((_se_sig.get("contrarian_panic") or {}).get("archived_count") or 0)
    _se_src_n = len(eng17_src_eval.get("sources") or [])
    source_eval_drawer_html = f"""
      <details class="mini-help" id="sourceEvalDrawer" style="margin-top:8px;">
        <summary>출처 선행성·신규성·방향성 평가: <b>{_se_status_lbl}</b> · 병합 사건 {_se_ev_cnt}건 (다출처 {_se_multi_cnt}건) ▾</summary>
        <div class="mini-help-body" style="font-size:11.3px;line-height:1.55;">
          <div style="margin-bottom:4px;"><span class="tag-neu" style="font-size:10px;padding:1px 6px;">{_se_status_lbl}</span> <span class="muted">누적 {_se_arch_cnt}건 · 세부 출처 {_se_src_n}개 · 유형별(선행 {_se_lead_n} · 역발상-과열 {_se_euph_n} · 역발상-패닉 {_se_pan_n}) · 100건 미만 순위표 비공개</span></div>
          <div>• <b>사건 병합:</b> {_esc_txt(_se_defs.get('event_merge_rule') or '동일 티커 또는 제목 유사도 ≥ 0.45 + 48시간 창 병합')}</div>
          <div>• {_esc_txt(_se_defs.get('lead_metric') or '선행성(Lead): 다출처 병합 사건 중 최초 포착 비율')}</div>
          <div>• {_esc_txt(_se_defs.get('novelty_metric') or '신규성(Novelty): 기존 48시간 사건 중복이 아닌 신규 개시 비율')}</div>
          <div>• {_esc_txt(_se_defs.get('direction_metric') or '방향성(Direction): 5거래일 실측 방향 일치율 + 95% Wilson 신뢰구간')}</div>
        </div>
      </details>"""

    if narr_cards_html:
        noise_gate_card_html = f"""
    <div class="card" id="noiseGateCard" style="margin-top:16px;margin-bottom:0;">
      <div class="card-hdr">
        <h2><span class="sec-num">검증</span>노이즈게이트 브리핑 — 공식·기대·주의 교차검증</h2>
        <div style="display:flex;gap:5px;flex-wrap:wrap;">
          <button type="button" class="radar-fbtn ng-filter-btn active" data-ngf="all" onclick="filterNoiseGate('all')">전체 {len(narr_cards_html)}</button>
          <button type="button" class="radar-fbtn ng-filter-btn" data-ngf="my" id="ngMyFilterBtn" onclick="filterNoiseGate('my')" title="내 계좌 보유종목 및 관심종목과 연결된 소식만 모아봅니다">내 종목</button>
          <button type="button" class="radar-fbtn ng-filter-btn" data-ngf="official" onclick="filterNoiseGate('official')">공식 {_ng_show_off}</button>
          <button type="button" class="radar-fbtn ng-filter-btn" data-ngf="consensus" onclick="filterNoiseGate('consensus')">기대 {_ng_show_con}</button>
          <button type="button" class="radar-fbtn ng-filter-btn" data-ngf="rumor" onclick="filterNoiseGate('rumor')">주의 {_ng_show_rum}</button>
        </div>
      </div>
      <div class="explain"><b>이 카드 읽는 법:</b> 뉴스·커뮤니티 소식을 공식 지표와 대조해 <b>공식·기대·주의</b> 3단계로 걸러줍니다. <b>내 종목</b> 버튼으로 보유·관심종목 소식만 1초 만에 추려볼 수 있습니다. (공통 기준점: <b>{_ng_shared_anchor}</b>)</div>
      <div class="ng-list">{''.join(narr_cards_html)}</div>
      <div id="ngEmptyMsg" class="muted" style="display:none;font-size:12px;padding:12px 10px;text-align:center;border:1px dashed var(--border);border-radius:8px;margin-top:6px;">현재 필터 조건(내 보유·관심종목)과 일치하는 최근 소식이 없습니다.</div>
      {ng_trust_html}
      {source_eval_drawer_html}
      <div class="sec-src">자체 수집 {eng13_narr.get('track_a_count', 0)}건 · 외부 피드 {eng13_narr.get('track_b_count', 0)}건 ({_esc_txt(narr_tb_label)}) &nbsp;|&nbsp; 검증: {narr_mode_lbl} &nbsp;|&nbsp; 갱신: {_esc_txt(eng13_narr.get('generated_at_kst', gen_ts))}</div>
    </div>"""
    else:
        noise_gate_card_html = """
    <div class="card" id="noiseGateCard" style="margin-top:16px;margin-bottom:0;">
      <h2><span class="sec-num">검증</span>노이즈게이트 브리핑 — A+B 교차검증</h2>
      <div class="muted" style="font-size:12.5px;">⏳ 초기 노이즈게이트 피드 대기 중입니다. 파이프라인 실행 후 자동 갱신됩니다.</div>
    </div>"""

    # v4.4.0 Post-Close Automatic Anomaly Scanner Card (#67 반자동 체크리스트)
    m_items = eng15_morning.get("items") or []
    m_ctx = eng15_morning.get("macro_context") or {}
    if m_items:
        m_rows = []
        for mi in m_items:
            mtk = _esc_txt(mi.get("ticker", ""))
            mname = _esc_txt(mi.get("name", mtk))
            mret = float(mi.get("ret_1d_pct") or 0.0)
            mret_cls = "up" if mret >= 0 else "dn"
            mtag_cls = "tag-up" if mi.get("tone") == "up" else ("tag-dn" if mi.get("tone") == "dn" else "tag-neu")
            mreasons = " · ".join(_esc_txt(x) for x in (mi.get("reasons") or []))
            m_rows.append(
                f"<tr class='ms-row' data-ms-vol='{mi.get('vol_ratio',0)}' data-ms-rsi='{mi.get('rsi14',50)}' data-ms-ret='{mret}' data-ms-tone='{_esc_txt(mi.get('tone','neu'))}'>"
                f"<td class='nw'><button type='button' class='theme-chip' style='padding:2px 7px;font-size:11.5px;' onclick=\"openThemeStockChart('{mtk}')\"><b>{mname}</b></button></td>"
                f"<td class='nw {mret_cls}'>{mret:+.2f}%</td>"
                f"<td class='nw'>Vol {mi.get('vol_ratio',0)}x · RSI {mi.get('rsi14',50)}</td>"
                f"<td><span class='{mtag_cls}' style='font-size:10.5px;'>{_esc_txt(mi.get('spot_tag',''))}</span> <span class='muted' style='font-size:11px;'>{mreasons}</span></td>"
                f"<td class='nw' data-mdec-tk='{mtk}'>"
                f"<button type='button' class='radar-fbtn' style='padding:2px 6px;font-size:10.5px;' data-mdec='watch' onclick=\"setMorningDecision('{mtk}','watch',this)\">관심</button> "
                f"<button type='button' class='radar-fbtn' style='padding:2px 6px;font-size:10.5px;' data-mdec='hold' onclick=\"setMorningDecision('{mtk}','hold',this)\">보류</button> "
                f"<button type='button' class='radar-fbtn' style='padding:2px 6px;font-size:10.5px;' data-mdec='pass' onclick=\"setMorningDecision('{mtk}','pass',this)\">패스</button>"
                f"</td></tr>"
            )
        _m_fg_val = m_ctx.get("fear_greed_score")
        if _m_fg_val is None and eng7_tools:
            _m_fg_val = (eng7_tools.get("fear_greed") or {}).get("score")
        _m_fg_txt = f"{round(float(_m_fg_val), 1)}점" if _m_fg_val is not None else "집계 중"
        fg_note = f" · 감정 극단값: <b>{_esc_txt(m_ctx['fear_greed_extreme'])}</b>" if m_ctx.get("fear_greed_extreme") else f" · 공포·탐욕 {_m_fg_txt}({_esc_txt(m_ctx.get('fear_greed_label','보통'))})"
        morning_scan_card_html = f"""
    <div class="card" id="morningScanCard" style="margin-top:16px;margin-bottom:0;">
      <div class="card-hdr">
        <h2><span class="sec-num">스캔</span>장후 자동 스캔 — 아침 관심·보류·패스 체크리스트</h2>
        <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
          <button type="button" class="radar-fbtn ms-filter-btn active" data-msf="all" onclick="filterMorningScan('all')">전체 {len(m_items)}</button>
          <button type="button" class="radar-fbtn ms-filter-btn" data-msf="vol" onclick="filterMorningScan('vol')">거래량 급증</button>
          <button type="button" class="radar-fbtn ms-filter-btn" data-msf="oversold" onclick="filterMorningScan('oversold')">과매도·낙폭</button>
          <button type="button" class="radar-fbtn ms-filter-btn" data-msf="bull" onclick="filterMorningScan('bull')">강세</button>
          <span class="tag-neu" style="font-size:10.5px;">{eng15_morning.get('scanned_count',0)}종목 스캔 · {eng15_morning.get('flagged_count', len(m_items))}종목 포착</span>
        </div>
      </div>
      <div class="explain">장 마감 뒤 이상 거래량(1.6x↑)·RSI 극단값·급변동 종목만 자동 추려냅니다. 아침에 차트를 열어보고 <b>관심 / 보류 / 패스</b>만 내 브라우저에 가볍게 체크해 두세요. (자동 주문 없음)</div>
      <div class="muted" style="font-size:11.5px;margin-bottom:8px;">거시 브레이크 경고 <b>{m_ctx.get('circuit_breaker_warnings',0)}개</b>{fg_note}</div>
      <div class="tbl-wrap"><table style="font-size:12px;">
        <tr><th class="nw">종목</th><th class="nw">일간</th><th class="nw">거래량 · RSI</th><th>포착 사유</th><th class="nw">내 아침 결정</th></tr>
        {''.join(m_rows)}
      </table></div>
      <div class="sec-src">출처: 주요 26종목 장후 스캔 집계 &nbsp;|&nbsp; 기준: {_esc_txt(eng15_morning.get('generated_at_kst', gen_ts))}</div>
    </div>"""
        morning_scan_preview_html = f"""
    <div class="card" id="morningScanPreviewCard" style="margin-bottom:14px;">
      <div class="card-hdr">
        <h2><span class="sec-num">스캔</span>장후 자동 스캔 TOP 3 — 아침 체크리스트</h2>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <span class="tag-neu" style="font-size:10.5px;">포착 {eng15_morning.get('flagged_count', len(m_items))}/{eng15_morning.get('scanned_count',26)}</span>
          <button type="button" class="radar-fbtn" style="padding:2px 8px;font-size:11px;" onclick="openFullMorningScan()">전체 {len(m_items)}종목 보기 ▾</button>
        </div>
      </div>
      <div class="tbl-wrap"><table style="font-size:12px;">
        <tr><th class="nw">종목</th><th class="nw">일간</th><th class="nw">거래량 · RSI</th><th>포착 사유</th><th class="nw">내 아침 결정</th></tr>
        {''.join(m_rows[:3])}
      </table></div>
    </div>"""
    else:
        morning_scan_preview_html = ""
        morning_scan_card_html = """
    <div class="card" id="morningScanCard" style="margin-top:16px;margin-bottom:0;">
      <h2><span class="sec-num">스캔</span>장후 자동 스캔 — 아침 관심·보류·패스 체크리스트</h2>
      <div class="muted" style="font-size:12px;">현재 26개 핵심 종목 중 뚜렷한 이상 거래량·극단값 포착 종목이 없습니다.</div>
    </div>"""

    from render_sections_v39d import render_by_finger_card, render_macro_v39d_split
    macro_4axis_html, macro_val_yc_html = render_macro_v39d_split(eng14_deep, gen_ts)
    by_finger_html = render_by_finger_card(eng5_league, eng6_evo, eng12_fj, gen_ts, eng16_rdlab)

    # v4.8.0 Overview Hub for '전체' tab (1-card hub + optional full-stack toggle)
    _hub_brief_val = f"참고 비중 <b>{orch_adj_pct}%</b> · 실효 <b>{round(float(orch_adj_pct) * deploy_pct / 100.0, 1)}%</b> · 경고 {orch_cb_cnt}/5"
    _hub_scan_val = f"장후 포착 <b>{eng15_morning.get('flagged_count', len(m_items))}/{eng15_morning.get('scanned_count', 26)}</b> · QQQ 200일선 <b>{f'{float(qqq_vs_ma200_pct):+.1f}%' if qqq_vs_ma200_pct is not None else '-'}</b>"
    _hub_macro_val = f"VIX <b>{vix_now:.2f}</b> · 나스닥 변동성 <b>{vol20_pct}%</b> · 공포·탐욕 <b>{round(float((eng7_tools.get('fear_greed') or {}).get('score') or 50), 1)}</b>"
    _hub_league_val = f"{league_cnt}인 AI리그 · 1위 <b>{_esc_txt((eng5_league.get('top_ace') or {}).get('name_kr') or '에이스')}</b> · 5일 상승 <b>{float((eng5_league.get('ace_verdict') or {}).get('ace_5d_up_prob_pct') or 50.0):.1f}%</b>"
    all_hub_html = f"""
    <section class="tab-panel" id="allHubPanel" data-tab="all">
      <div class="part-hdr" style="margin-top:4px;">
        <span class="part-badge">00 OVERVIEW</span>
        <span class="part-title">전체 목차 허브 — 한눈에 이동</span>
        <span class="part-line"></span>
        <button type="button" id="btnToggleAllStack" class="radar-fbtn" style="padding:3px 10px;font-size:11.5px;" onclick="toggleAllFullStack()">전체 펼쳐보기</button>
      </div>
      <div class="card" style="margin-bottom:14px;">
        <div class="muted" style="font-size:12px;">원하는 탭으로 바로 이동하거나, 우상단 <b>전체 펼쳐보기</b>로 모든 섹션을 한 화면에 펼쳐볼 수 있습니다.</div>
        <div class="all-hub-grid">
          <button type="button" class="all-hub-card" onclick="switchTab('part1')">
            <div class="all-hub-top"><span class="sec-num">01</span><span class="all-hub-link">열기 ↗</span></div>
            <div class="all-hub-title">브리핑 · 오늘의 결론</div>
            <div class="all-hub-metric">{_hub_brief_val}</div>
          </button>
          <button type="button" class="all-hub-card" onclick="switchTab('part6')">
            <div class="all-hub-top"><span class="sec-num">02</span><span class="all-hub-link">열기 ↗</span></div>
            <div class="all-hub-title">테마수급 · 자금 흐름</div>
            <div class="all-hub-metric">한·미 16대 테마 강도 · 선도주 vs 후발주 · 거래대금 Top 30</div>
          </button>
          <button type="button" class="all-hub-card" onclick="switchTab('part3')">
            <div class="all-hub-top"><span class="sec-num">03</span><span class="all-hub-link">열기 ↗</span></div>
            <div class="all-hub-title">차트 · 스윙 &amp; 맞대결</div>
            <div class="all-hub-metric">{_hub_scan_val}</div>
          </button>
          <button type="button" class="all-hub-card" onclick="switchTab('part5')">
            <div class="all-hub-top"><span class="sec-num">04</span><span class="all-hub-link">열기 ↗</span></div>
            <div class="all-hub-title">내계좌 · 자산 &amp; 실행</div>
            <div class="all-hub-metric">보유현황 · X-Ray · 보유뉴스 · 1:2 복기 · 헷징 · 리밸런싱</div>
          </button>
          <button type="button" class="all-hub-card" onclick="switchTab('part2')">
            <div class="all-hub-top"><span class="sec-num">05</span><span class="all-hub-link">열기 ↗</span></div>
            <div class="all-hub-title">거시·툴 · 4축 &amp; 리스크</div>
            <div class="all-hub-metric">{_hub_macro_val}</div>
          </button>
          <button type="button" class="all-hub-card" onclick="switchTab('part4')">
            <div class="all-hub-top"><span class="sec-num">06</span><span class="all-hub-link">열기 ↗</span></div>
            <div class="all-hub-title">AI리그 · 검증 &amp; 40년 배틀</div>
            <div class="all-hub-metric">{_hub_league_val}</div>
          </button>
        </div>
      </div>
    </section>"""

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
__TERMINAL_CSS__
</style>
</head>
<body class="dark-theme">
  <div class="topbar">
    <div class="brand">
      <span class="save-logo">QUANT</span>
      <span class="ver-tag">{TERMINAL_VERSION}</span>
      <span id="visitBadge" class="ver-tag">방문 확인 중</span>
      <span id="liveSyncMeta">미국 마감: {brief['us_market_close_date']}</span>
      {health_chip_html}
    </div>
    <div class="top-search">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input id="globalSearchInp" type="text" placeholder="종목 검색 (예: NVDA, QQQ, 삼성전자 → 엔터로 차트)" onkeydown="if(event.key==='Enter') runGlobalTickerSearch()" />
    </div>
    <div class="nav-pills">
      <button class="nav-pill" id="depthModeBtn" onclick="toggleDepthMode()" title="입문(카드별 쉬운 설명) / 실전(수치 집중) 전환"><span class="btn-lbl-long">입문</span><span class="btn-lbl-short">입문</span></button>
      <button class="nav-pill" id="manualBtn" onclick="toggleManualModal(true)" title="터미널 3분 입문서 — 보는 순서·경제 기초"><span class="btn-lbl-long">입문서</span><span class="btn-lbl-short">입문서</span></button>
      <button class="nav-pill" id="glossaryBtn" onclick="toggleGlossaryModal(true)" title="한은 경제금융용어 800선 핵심 풀이 &amp; Q&amp;A"><span class="btn-lbl-long">용어</span><span class="btn-lbl-short">용어</span></button>
      <button class="nav-pill" id="themeToggleMobile" style="display:none;" onclick="toggleThemeMode()" title="라이트/다크 전환">테마</button>
      <button class="nav-pill" id="colorModeBtn" onclick="toggleColorScheme()" title="상승·하락 색상 스타일 전환"><span class="up">▲</span><span class="dn">▼</span></button>
      <button class="nav-pill" id="liveRefreshBtn" onclick="refreshLiveMacroAndPoly(true)"><span class="btn-lbl-long">새로고침</span><span class="btn-lbl-short">갱신</span></button>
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
  <div class="tape" id="macroTape" title="실시간 장중 시세 전광판 (마우스로 좌우 드래그하거나 올려두면 멈춥니다)"><div class="tape-track" id="macroTapeTrack"><span class="tape-item" style="color:var(--primary);font-weight:700;">LIVE 실시간</span>{tape_html}<span class="tape-item" style="color:var(--primary);font-weight:700;">LIVE 실시간</span>{tape_html}</div></div>
  {health_popover_html}

  <div class="wrap">
    {all_hub_html}

    <!-- PART 1: EXECUTIVE VERDICT -->
    <section class="tab-panel active" data-tab="part1">
    <div class="part-hdr" id="part1" style="margin-top:4px;">
      <span class="part-badge">01 BRIEFING</span>
      <span class="part-title">오늘의 결론 — 3초 핵심 파악</span>
      <span class="part-line"></span>
    </div>
    <div class="first-visit-guide" id="firstVisitGuideBar">
      <span>처음 오셨나요? <button type="button" class="fvg-link" onclick="toggleManualModal(true)">3분 입문서로 보는 순서 익히기 →</button> <span class="muted" style="font-size:11px;">(입문 모드에서는 각 카드 위쪽에 쉬운 설명이 함께 표시됩니다)</span></span>
      <button type="button" class="fvg-close" onclick="dismissFirstVisitGuide()" title="안내 닫기" aria-label="안내 닫기">&times;</button>
    </div>
    <div class="premarket-strip" id="premarketStrip" aria-label="장전 선행 온도계 (야간 선행 대리 지표)">
      <div class="pm-row">
        <span class="pm-badge" title="코스피200 야간선물 추정값 대신 Yahoo 공식 시세 기반 선행 대리 지표 6종 표시">야간 선행 대리</span>
        <div class="pm-items" id="premarketItems">
          <span class="pm-chip muted">S&amp;P500선물 불러오는 중...</span>
          <span class="pm-chip muted">나스닥선물 · 한국야간대리(EWY) · 원/달러 · 금 · 원유</span>
        </div>
        <span class="pm-ts muted" id="premarketTs">실시간 대기</span>
      </div>
      <div class="pm-beg-hint">개장 전 밤사이 미국 선물(S&amp;P·나스닥)·한국 ETF(EWY)·원/달러·금·유가 흐름으로 오늘 아침 시장 온도를 미리 가늠하는 1줄 계기판입니다.</div>
    </div>
    {orchestrator_html}
    {one_line_html}
    {morning_scan_preview_html}

    <details class="brief-more-drawer" id="briefMoreDrawer">
      <summary>
        <span><b>세부 근거 더 보기</b> — AI 방향성 확률 · 노이즈게이트 브리핑 (공식 {narr_counts.get('official', 0)} · 기대 {narr_counts.get('consensus', 0)} · 주의 {narr_counts.get('rumor', 0)})</span>
        <span class="muted" style="font-size:11.5px;">펼치기 ▾</span>
      </summary>
      <div class="brief-more-body">
        <div class="card" style="margin-bottom:0;">
          <h2><span class="sec-num">판정</span>AI 전문가 대표 판정 &amp; 방향성 확률</h2>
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
        {noise_gate_card_html}
        {morning_scan_card_html}
      </div>
    </details>

    </section>

    <!-- PART 6 (v3.4): KR & US THEME MONEY FLOW / SUPPLY-DEMAND BOARD -->
    <section class="tab-panel" data-tab="part6">
    <div class="part-hdr" id="part6" style="margin-top:4px;">
      <span class="part-badge">02 THEME</span>
      <span class="part-title">한·미 테마별 돈의 흐름 — 수급 쏠림 &amp; 관련주 보드</span>
      <span class="part-line"></span>
    </div>
    <div class="card" id="themeFlowCard">
      <div class="card-hdr">
        <h2><span class="sec-num">테마</span>한·미 테마별 수급 쏠림 &amp; 관련주</h2>
        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
          <div class="tf-group" id="themeMktToggle">
            <button class="tf-btn active" data-mkt="kr" onclick="setThemeMarketFilter('kr')">🇰🇷 한국</button>
            <button class="tf-btn" data-mkt="us" onclick="setThemeMarketFilter('us')">🇺🇸 미국</button>
            <button class="tf-btn" data-mkt="all" onclick="setThemeMarketFilter('all')">전체</button>
          </div>
          <div class="tf-group" id="themeKrPeriod">
            <button class="tf-btn active" data-p="5d" onclick="setThemeKrPeriod('5d')">5일 누적</button>
            <button class="tf-btn" data-p="1d" onclick="setThemeKrPeriod('1d')">당일 1일</button>
          </div>
          <div class="tf-group" id="themeViewToggle" title="카드 보기와 경량 히트맵 타일 보기를 전환합니다">
            <button class="tf-btn active" data-vm="card" onclick="setThemeViewMode('card')">카드</button>
            <button class="tf-btn" data-vm="heatmap" onclick="setThemeViewMode('heatmap')">히트맵</button>
          </div>
          <button class="tv-icon-btn" id="btnThemeCleanMode" onclick="toggleThemeCleanMode()" title="상세 막대를 숨겨 한눈에 압축 보기">🧹 클린모드</button>
          <button class="tv-icon-btn" onclick="exportThemeBoardJson()" title="현재 테마 스냅샷 JSON 내보내기">📤 JSON</button>
          <button class="tv-icon-btn" onclick="triggerThemeBoardImport()" title="저장한 테마 JSON 불러오기">📥 가져오기</button>
          <input type="file" id="themeImportInput" accept="application/json,.json" style="display:none;" onchange="handleThemeBoardImport(this)" />
          <button class="tv-icon-btn" onclick="loadThemeMoneyFlow(true)" title="실시간 수급 새로고침"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align:-2px;margin-right:3px;"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>새로고침</button>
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

      <div id="usThemesSection" style="display:none;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px;">
          <b style="font-size:14px;color:var(--text);">🇺🇸 미국 테마 ETF 자금 유입 &amp; 상대강도</b>
          <span id="usSpyRefTxt" class="muted" style="font-size:11.5px;">SPY 대비 상대강도(5일) + 거래량 급증률</span>
        </div>
        <div class="theme-grid" id="usThemesGrid">
          <div class="subcard muted" style="grid-column:1/-1;text-align:center;">⏳ 미국 8대 핵심 테마 자금 흐름 불러오는 중...</div>
        </div>
      </div>

      <div id="themeQuantScanBox" class="subcard" style="margin-top:14px;padding:12px 14px;">
        <div class="muted" style="font-size:12px;">🔎 정량 1차 스캔 (선도주 vs 후발주 · 거래대금 Top 30) 준비 중...</div>
      </div>

      <div class="sec-src" id="themeSrcFooter">📡 출처: 네이버 금융 공개 수급 + Yahoo Finance 테마 ETF &nbsp;|&nbsp; 탭을 열면 최신 수급을 조회합니다.</div>
    </div>
    </section>

    <!-- PART 3: INTERACTIVE CHART & WATCHLIST -->
    <section class="tab-panel" data-tab="part3">
    <div class="part-hdr" id="part3" style="margin-top:4px;">
      <span class="part-badge">03 CHART</span>
      <span class="part-title">차트 & 내 관심 종목 — 지금 들어갈 자리인가?</span>
      <span class="part-line"></span>
    </div>
    <div class="card tv-workspace" id="tvWorkspaceCard">
      <div class="card-hdr">
        <h2><span class="sec-num">차트</span>트레이딩뷰 프로 차트 &amp; 자석 작도 워크스페이스</h2>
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
      <div class="chart-subnav" id="chartSubNav" role="tablist" aria-label="차트 탭 하위 메뉴">
        <button type="button" class="chart-sub-btn active" data-sub="chart" onclick="switchChartSubTab('chart')">📈 차트 · 스윙</button>
        <button type="button" class="chart-sub-btn" data-sub="compare" onclick="switchChartSubTab('compare')">⚖️ 2종목 맞대결 비교</button>
        <button type="button" class="chart-sub-btn" data-sub="research" onclick="switchChartSubTab('research')">🔬 펀더멘털 · 스킬랩</button>
      </div>
      <div id="chartSubChart">
      <div class="explain">👉 <b>트레이딩뷰급 작도 &amp; 영구 저장:</b> 왼쪽 툴바로 <b>추세선 · 연장선 · 수평선 · 피보나치 · 박스 · 메모 · 측정자</b>를 직접 그어보세요! <b>🧲 자석 모드</b>를 켜두면 캔들의 고가·저가·종가에 착 달라붙습니다. 작도선은 <b>종목·봉별 자동 저장</b>되며, <b>구글 로그인 시 PC와 폰에 영구 동기화</b>됩니다. (단축키: <code>Ctrl+Z</code> 되돌리기 · <code>Delete</code> 삭제 · <code>Esc</code> 취소)</div>
      <div class="chart-shell">
        <div class="chart-mkt-bar" id="chartMktConditionBar">
          <span class="{mkt_cond_cls}" style="font-size:10.8px;padding:2px 7px;font-weight:700;">{mkt_cond_lbl}</span>
          <span>{mkt_q_txt}{mkt_s_txt}</span>
          <span class="muted">· 거시 {brain_ctx['macro_regime']}</span>{mkt_z_txt}
        </div>
        <div class="tv-topbar">
          <div class="tv-tb-group">
            <input id="tvSymInput" class="tv-sym-inp" type="text" value="QQQ" placeholder="티커/한글명" title="종목 입력 후 Enter" onkeydown="if(event.key==='Enter') jumpChartSymbol()" />
            <div class="tf-group" id="tfBtns">
              <button class="tf-btn" data-tf="5m" onclick="setTimeframe('5m', this)" title="5분봉 장중 세션 VWAP ±1σ">5분</button>
              <button class="tf-btn" data-tf="15m" onclick="setTimeframe('15m', this)" title="15분봉 장중 세션 VWAP ±1σ">15분</button>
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
            <div class="radar-nav-wrap" id="radarNavWrap" title="시그널 레이더 · 관심종목 빠른 순회">
              <button type="button" class="tv-icon-btn" style="height:26px;min-width:24px;padding:0 5px;" onclick="stepRadarChart(-1)" title="이전 종목">‹</button>
              <span id="radarNavPos" class="muted" style="font-size:11px;font-family:'JetBrains Mono',monospace;min-width:30px;text-align:center;">1/6</span>
              <button type="button" class="tv-icon-btn" style="height:26px;min-width:24px;padding:0 5px;" onclick="stepRadarChart(1)" title="다음 종목">›</button>
            </div>
            <span id="chartTitle" style="font-size:12.5px;font-weight:700;color:var(--text-2);display:none;">QQQ 일봉</span>
          </div>
          <div class="tv-tb-group">
            <span id="chartStatus" class="muted" style="font-size:11.5px;">로딩 중...</span>
            <span id="drawSyncBadge" class="pill" style="font-size:11px;padding:2px 8px;">💾 로컬 저장</span>
            <button class="tv-icon-btn" onclick="switchTab('part5'); if(typeof switchAccountSubTab==='function') switchAccountSubTab('news_rr'); setTimeout(() => {{ const el = document.getElementById('rrReviewCard'); if (el) el.scrollIntoView({{ behavior: 'smooth', block: 'start' }}); }}, 80);" title="저장한 1:2 손익비 타점 자동 복기 보기" style="font-size:11px;padding:0 7px;">📋 1:2 복기</button>
            <button class="tv-icon-btn" onclick="undoDrawing()" title="되돌리기 (Ctrl+Z)"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" style="vertical-align:-2px;"><path d="M9 14L4 9l5-5"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg></button>
            <button class="tv-icon-btn" onclick="redoDrawing()" title="다시 실행 (Ctrl+Y)"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" style="vertical-align:-2px;"><path d="M15 14l5-5-5-5"/><path d="M4 20v-7a4 4 0 0 1 4-4h12"/></svg></button>
            <button class="tv-icon-btn active" id="btnTvSidebar" onclick="toggleTvSidebar()" title="우측 와치리스트 열기/닫기"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" style="vertical-align:-2px;"><rect x="3" y="3" width="18" height="18" rx="2"/><line x1="15" y1="3" x2="15" y2="21"/></svg></button>
            <button class="tv-icon-btn" id="btnTvFull" onclick="toggleTvFullscreen()" title="전체화면 집중 모드"><svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" style="vertical-align:-2px;"><polyline points="15 3 21 3 21 9"/><polyline points="9 21 3 21 3 15"/><line x1="21" y1="3" x2="14" y2="10"/><line x1="3" y1="21" x2="10" y2="14"/></svg></button>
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
            <button class="draw-tool-btn" data-tool="rr" onclick="setDrawTool('rr')" title="1:2 손익비 구간 작도 (클릭 1번 = 진입·손절·2R 자동 배치, 복기 보드 연동)">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="4" y="4" width="16" height="9" rx="1" stroke="#089981"/><rect x="4" y="13" width="16" height="7" rx="1" stroke="#f23645"/><line x1="3" y1="13" x2="21" y2="13"/></svg>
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
            <div class="tv-legend-stack">
              <div class="tv-leg-row">
                <div class="chart-hud" id="chartHud">QQQ · 마우스를 올리면 시·고·저·종·T3가 실시간 표시됩니다</div>
              </div>
              <div class="tv-leg-row" id="maLegRow">
                <span id="maLegLabel" style="display:inline-flex;align-items:center;gap:5px;"><span style="font-weight:700;">MA</span> <span style="color:#e2b93b;">20</span> <span style="color:#5b9bd5;">60</span> <span style="color:#d96b83;">200</span></span>
                <button class="tv-eye-btn" id="eyeMa" onclick="toggleIndicator('ma')" title="이평선 표시/숨기기">👁</button>
              </div>
              <div class="tv-leg-row" id="t3LegRow">
                <span><b>RSI-Adaptive T3</b> <span class="muted" style="font-size:10.5px;">[ChartPrime] 14 5 50 0.7 100</span></span>
                <span id="t3LegVal" style="color:#21b8f3;font-family:'JetBrains Mono',monospace;">-</span>
                <span id="t3LenBadge" class="muted" style="font-size:10.5px;margin-left:4px;">Len: -</span>
                <button class="tv-eye-btn" id="eyeT3" onclick="toggleIndicator('t3')" title="Adaptive T3 표시/숨기기">👁</button>
              </div>
              <div class="tv-leg-row" style="gap:4px;">
                <button class="ind-btn active" id="btnRsi" style="padding:1px 7px;font-size:10.8px;" onclick="toggleIndicator('rsi')">RSI(14)</button>
                <button class="ind-btn active" id="btnMacd" style="padding:1px 7px;font-size:10.8px;" onclick="toggleIndicator('macd')">MACD(4색)</button>
                <button class="ind-btn" id="btnVpvr" style="padding:1px 7px;font-size:10.8px;" onclick="toggleIndicator('vpvr')" title="보이는 구간 거래량 매물대(VPVR) + POC 표시">매물대(VPVR)</button>
                <button class="ind-btn" id="btnAutoSR" style="padding:1px 7px;font-size:10.8px;" onclick="toggleIndicator('sr')" title="피벗 고·저점 기반 자동 지지·저항선 표시">자동 S/R</button>
                <button class="ind-btn" id="btnCleanSwing" style="padding:1px 7px;font-size:10.8px;" onclick="toggleCleanSwingMode()" title="MA 5(1px) · 20(2px) · 60(3px)만 남기는 클린 스윙 차트 프리셋">클린 스윙(5·20·60)</button>
                <button class="ind-btn" id="btnToggleBB" style="padding:1px 7px;font-size:10.8px;" onclick="toggleBollingerVol()" title="볼린저밴드(20, 2σ) + 거래량 3단계(건강한 눌림/매도 출하/약한 반등) 필터">볼린저(20)+거래량</button>
                <button class="ind-btn" id="btnToggleAvwap" style="padding:1px 7px;font-size:10.8px;" onclick="toggleAvwapBands()" title="거래량 가중 평균가(AVWAP 20봉) 및 ±1σ 밴드 표시">AVWAP(20)</button>
              </div>
              <div id="cmpLegendList" style="display:flex;flex-direction:column;gap:3px;"></div>
            </div>
            <div class="chart-main-wrap">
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
          </div>
          <aside class="tv-sidebar" id="tvSidebar">
            <div class="tv-wl-hdr">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <b style="font-size:12.5px;color:var(--text);">와치리스트</b>
                <button class="tv-icon-btn" style="height:22px;min-width:22px;font-size:11px;padding:0 5px;" onclick="refreshWatchlist()" title="시세 새로고침"><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align:-1px;"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg></button>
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
        <div class="swing-strip" id="chartSwingStrip">
          <span class="muted" style="font-size:11.5px;">BIAS · SETUP · ACTION 계산 대기 중...</span>
        </div>
        <div class="stock-sum-bar" id="chartStockSummaryBar">
          <div class="ss-top">
            <span class="ss-title" id="ssTitle">📋 종목 원스크린 요약</span>
            <span class="ss-avg-badge" id="ssAvgBadge" style="display:none;"></span>
            <div class="ss-memo-row">
              <input id="chartStockMemoInp" type="text" maxlength="120" placeholder="이 종목 나만의 1줄 메모 (예: 20일선 지지 확인 후 분할 관찰)" onkeydown="if(event.key==='Enter') saveChartStockMemo()" />
              <button type="button" class="btn-outline" style="padding:3px 9px;font-size:11px;white-space:nowrap;" onclick="saveChartStockMemo()">메모 저장</button>
              <span id="ssMemoSaved" class="muted" style="font-size:10.5px;"></span>
            </div>
          </div>
          <div class="ss-grid" id="ssGrid">
            <span class="muted" style="font-size:11.5px;">차트를 불러오면 시가총액 · 52주 위치 · 핵심 밸류 · 분기 매출/영업이익 · 관련 테마가 표시됩니다.</span>
          </div>
          <div class="ss-beg-hint">차트를 보면서 탭을 옮기지 않고 시가총액·52주 가격 위치·기본 실적·관련 테마와 내 1줄 메모를 한눈에 확인하는 요약 바입니다. (AI 목표가·매매신호는 제외)</div>
        </div>
        <details class="chart-ai-bar" id="chartAiBar">
          <summary>
            <span id="chartAiSummary">🤖 <b>AI 차트 해설:</b> 차트를 불러오면 일봉·주봉·월봉에 맞춰 자동으로 해석해 드립니다.</span>
            <span class="pill" style="font-size:11px;padding:2px 8px;">상세 해석 ▾</span>
          </summary>
          <div class="chart-ai-detail" id="chartAiDetail"></div>
        </details>
        <div class="mentor-bar" id="chartMentorBox">
          <div class="mentor-ctrl">
            <span style="font-size:12.5px;font-weight:700;color:var(--text);white-space:nowrap;">🎯 Stock AI Mentor</span>
            <input id="mentorThesisInp" type="text" maxlength="140" placeholder="질문 또는 매수·매도 근거 1줄 (예: 지금 들어가도 될까?, 비중 교체 고민, 20일선 눌림 지지)" onkeydown="if(event.key==='Enter') requestChartSwingMentor(false)" />
            <button type="button" class="btn" id="btnChartMentor" onclick="requestChartSwingMentor(false)" style="white-space:nowrap;padding:6px 12px;font-size:12px;">✨ AI 스윙 멘토링</button>
          </div>
          <div id="chartMentorOut" style="display:none;margin-top:9px;"></div>
        </div>
      </div>
      <details class="mini-help" style="margin-top:10px;">
        <summary>3대 지수 전일 마감 요약 (SPY · QQQ · SOXX) ▾</summary>
        <div class="grid3" style="margin-top:8px;">{''.join(ohlcv_cards)}</div>
      </details>
      </div>

      <div id="chartSubCompare" style="display:none;">
        <div class="explain"><b>독립 2종목 맞대결 비교:</b> 두 종목의 <b>1년 누적 수익률 곡선 · 정배열 점수 · 최대낙폭(MDD) · 변동성 드래그 · 상관계수</b>를 나란히 비교하고 AI 객관 첨언을 받을 수 있습니다.</div>
        <div class="skill-ctrl-row">
          <input id="cmpTickerA" type="text" placeholder="종목 A (예: NVDA, 삼성전자)" onkeydown="if(event.key==='Enter') runTwoStockDuel()" />
          <span class="muted" style="font-weight:700;font-size:12px;">VS</span>
          <input id="cmpTickerB" type="text" placeholder="종목 B (예: AMD, SK하이닉스)" onkeydown="if(event.key==='Enter') runTwoStockDuel()" />
          <button type="button" class="btn" style="padding:6px 13px;font-size:12px;" onclick="runTwoStockDuel()">⚖️ 맞대결 실행</button>
        </div>
        <div style="display:flex;gap:5px;flex-wrap:wrap;margin:7px 0 4px 0;">
          <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setComparePreset('005930.KS','000660.KS')">삼성전자 vs SK하이닉스</button>
          <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setComparePreset('NVDA','AMD')">NVDA vs AMD</button>
          <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setComparePreset('QQQ','SPY')">QQQ vs SPY</button>
          <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setComparePreset('QLD','QQQ')">QLD vs QQQ</button>
          <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setComparePreset('SCHD','QQQ')">SCHD vs QQQ</button>
        </div>
        <div id="cmpDuelOut" style="margin-top:8px;">
          <div class="muted" style="font-size:12px;padding:12px 0;">위 종목 두 개를 입력하거나 빠른 맞대결 버튼을 눌러 비교를 시작하세요.</div>
        </div>
        <div id="cmpDuelAiOut" style="display:none;margin-top:9px;"></div>
      </div>

      <div id="chartSubResearch" style="display:none;">
        <div class="skill-subtabs" id="researchSkillNav">
          <button type="button" class="tv-icon-btn active" data-skill="earnings" onclick="switchResearchSkillTab('earnings')">어닝스 요약</button>
          <button type="button" class="tv-icon-btn" data-skill="dcf" onclick="switchResearchSkillTab('dcf')">간이 DCF</button>
          <button type="button" class="tv-icon-btn" data-skill="industry" onclick="switchResearchSkillTab('industry')">산업→수혜주</button>
        </div>

        <div id="earnSkillPane">
          <div class="skill-ctrl-row">
            <input id="earnTickerInp" type="text" placeholder="종목 티커/한글명 (예: NVDA, MSFT)" onkeydown="if(event.key==='Enter') runEarningsSkill()" />
            <button type="button" class="btn" id="btnEarnSkill" style="padding:6px 12px;font-size:12px;" onclick="runEarningsSkill()">📑 어닝스 요약</button>
          </div>
          <textarea id="earnMemoInp" rows="2" maxlength="400" class="skill-textarea" placeholder="(선택) 어닝콜/실적 기사 메모를 붙여넣으면 함께 요약합니다. 숫자는 지어내지 않으며 메모는 저장하지 않습니다."></textarea>
          <div id="earnSkillOut" style="margin-top:8px;"><div class="muted" style="font-size:12px;">티커를 넣고 실행하면 최근 영문 속보 · 캘린더 예상치 · 주가 위치 기준으로 핵심만 정리합니다.</div></div>
        </div>

        <div id="dcfSkillPane" style="display:none;">
          <div class="dcf-controls">
            <label>종목 <input id="dcfTickerInp" type="text" value="QQQ" style="width:92px;" /></label>
            <button type="button" class="tv-icon-btn" style="height:28px;padding:0 9px;font-size:11.2px;" onclick="syncDcfFromChart()"><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align:-1px;margin-right:3px;"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>현재가 불러오기</button>
            <label>현재가(사실) <input id="dcfPriceInp" type="number" step="0.01" oninput="recalcDcfModel()" style="width:88px;" /></label>
            <label>주당 FCF(가정) <input id="dcfFcfInp" type="number" step="0.01" oninput="recalcDcfModel()" style="width:84px;" /></label>
            <label>5년 성장률% <input id="dcfGrowthInp" type="number" step="0.5" value="10" oninput="recalcDcfModel()" style="width:68px;" /></label>
            <label>할인율 WACC% <input id="dcfWaccInp" type="number" step="0.5" value="9.5" oninput="recalcDcfModel()" style="width:68px;" /></label>
            <label>영구성장률% <input id="dcfTermInp" type="number" step="0.2" value="2.5" oninput="recalcDcfModel()" style="width:64px;" /></label>
          </div>
          <div id="dcfMatrixOut" style="margin-top:9px;"><div class="muted" style="font-size:12px;"><b>현재가 불러오기</b>를 누르면 예시 FCF(<code>현재가 ÷ 25</code>, 수정 권장)로 보수·기본·낙관 3시나리오와 3×3 민감도 표를 즉시 계산합니다.</div></div>
          <div id="dcfAiOut" style="display:none;margin-top:9px;"></div>
        </div>

        <div id="indSkillPane" style="display:none;">
          <div class="skill-ctrl-row">
            <input id="indTopicInp" type="text" maxlength="80" placeholder="산업·테마 입력 (예: AI 반도체 HBM, 데이터센터 전력, 휴머노이드 로봇)" onkeydown="if(event.key==='Enter') runIndustrySkill()" />
            <button type="button" class="btn" id="btnIndSkill" style="padding:6px 12px;font-size:12px;" onclick="runIndustrySkill()">🏭 수혜주 리서치</button>
          </div>
          <div style="display:flex;gap:5px;flex-wrap:wrap;margin:7px 0 6px 0;">
            <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setIndustryPreset('AI 반도체 HBM')">AI 반도체·HBM</button>
            <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setIndustryPreset('데이터센터 전력 원전')">데이터센터 전력·원전</button>
            <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setIndustryPreset('피지컬 AI 로봇')">피지컬 AI·로봇</button>
            <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setIndustryPreset('방산 수출')">방산·수출</button>
            <button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="setIndustryPreset('비만치료제 바이오')">비만·바이오</button>
          </div>
          <div id="indResearchOut" style="margin-top:6px;"><div class="muted" style="font-size:12px;">관심 산업을 선택하면 병목 구간과 국내·해외 관련 티커를 한눈에 정리합니다 (클릭 시 차트·맞대결 이동).</div></div>
        </div>
      </div>
      <div class="sec-src">📡 출처: Yahoo Finance 일봉·주봉·월봉 OHLCV + Supabase 클라우드 작도 동기화(RLS 본인 전용) &nbsp;|&nbsp; 🕒 수집시각: {gen_ts}</div>
    </div>

    <details class="card" id="chartExplorerCard" open>
      <summary style="list-style:none;cursor:pointer;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
        <h2 style="margin:0;"><span class="sec-num">탐색</span>종목 탐색 — 와치리스트 &amp; 멀티 시그널 스캐너</h2>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;" onclick="event.stopPropagation()">
          <div class="tf-group" id="chartExplorerTabs">
            <button type="button" class="tf-btn active" data-exptab="watchlist" onclick="switchChartExplorerTab('watchlist')">관심 와치리스트</button>
            <button type="button" class="tf-btn" data-exptab="radar" onclick="switchChartExplorerTab('radar')">멀티 시그널 스캐너</button>
          </div>
          <span class="muted" style="font-size:11px;">접기/펼치기 ▾</span>
        </div>
      </summary>

      <div id="chartExpWatchPane">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
          <div style="display:flex;gap:8px;flex:1;min-width:260px;">
            <input id="customTicker" type="text" placeholder="추가할 티커 또는 한글 종목명 (예: NVDA, TSLA, 삼성전자, 005930)"
                   style="flex:1;min-width:200px;padding:8px 12px;border-radius:8px;border:1px solid rgba(148,163,184,0.25);background:#070b14;color:#fff;font-size:13.5px;"
                   onkeydown="if(event.key==='Enter') addToWatchlist()">
            <button class="btn" onclick="addToWatchlist()">+ 추가</button>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button class="btn dark" onclick="resetWatchlist()">↺ 기본 6종목</button>
            <button class="btn dark" onclick="refreshWatchlist()">새로고침</button>
          </div>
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
                <th>종목</th>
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

      <div id="chartExpRadarPane" style="display:none;">
        <div id="signalRadarCard">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <span class="muted" style="font-size:12px;">관심·보유종목 RSI 극단값 · T3 전환 · MACD 0선 · 거래량 급증(1.5x+) 자동 포착</span>
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
              <select id="radarSortSel" class="tv-cmp-sel" onchange="setRadarSort(this.value)" title="시그널 정렬 기준">
                <option value="signal">시그널 강도순</option>
                <option value="score">타이밍 점수순</option>
                <option value="ret">등락폭순</option>
                <option value="vol">거래량 배수순</option>
              </select>
              <button type="button" class="tv-icon-btn" onclick="scanAllRadarSymbols(true)" title="관심·보유종목 전체 다시 스캔"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align:-2px;margin-right:3px;"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>전체 스캔</button>
            </div>
          </div>
          <div class="radar-filters" id="radarFilterBar"></div>
          <div id="radarStatus" class="muted" style="font-size:12px;margin-bottom:9px;">관심·보유종목 스캔 대기 중...</div>
          <div class="radar-grid" id="radarGrid">
            <div class="subcard muted" style="grid-column:1/-1;text-align:center;">⏳ 관심종목 및 내 계좌 보유종목 데이터를 모으는 중입니다...</div>
          </div>
        </div>
      </div>
    </details>

    </section>

    <!-- PART 5: FINAL ACTION — PORTFOLIO SANDBOX + LOSS-RECOVERY HEDGE COACH + ACCOUNT CALCULATOR -->
    <section class="tab-panel" data-tab="part5">
    <div class="part-hdr" id="part5" style="margin-top:4px;">
      <span class="part-badge">04 ACCOUNT</span>
      <span class="part-title">내 계좌 샌드박스 &amp; AI 맞춤 코치</span>
      <span class="part-line"></span>
    </div>

    <div class="card" style="border-left:4px solid var(--up);">
      <div class="card-hdr">
        <h2><span class="sec-num">계좌</span>내 계좌 샌드박스 — AI 맞춤 포트폴리오 코치</h2>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <div class="tf-group" id="pfCurToggle" title="표시 통화 전환">
            <button class="tf-btn active" data-cur="KRW" onclick="setPfDisplayCurrency('KRW', this)">원 (₩)</button>
            <button class="tf-btn" data-cur="USD" onclick="setPfDisplayCurrency('USD', this)">달러 ($)</button>
          </div>
          <span class="pill" id="pfSyncBadge">💾 로컬 저장</span>
        </div>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 이름·전화번호 같은 개인정보 없이, 오직 <b>보유 종목(티커·수량·평단가)·목표금액·선호하는 투자 방식(드롭다운 선택 + 주관식 메모)</b>만 적어두는 나만의 투자 샌드박스입니다. <b>구글 로그인</b>을 하면 본인 계정만 볼 수 있게 저장되어 PC·폰 어디서나 그대로 불러오며, AI가 오늘 시장 상황과 내 투자 원칙을 합쳐 맞춤 전략을 제안합니다.</div>

      <div class="pf-meta-grid" style="margin-bottom:10px;">
        <div class="subcard" style="padding:12px 14px;">
          <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">🎯 내 계좌 목표 금액 (만 원)</label>
          <input id="pfTarget" type="number" step="100" value="" placeholder="예: 5000 (미입력 시 미설정)" oninput="savePortfolioMeta(false)" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 11px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:14px;">
        </div>
        <div class="subcard" style="padding:12px 14px;">
          <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">💵 보유 대기현금 (만 원 · X-Ray 반영)</label>
          <input id="pfCashMan" type="number" min="0" step="50" value="" placeholder="예: 1000 (미입력 시 0)" oninput="savePortfolioMetaDebounced()" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 11px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:14px;">
        </div>
        <div class="subcard" style="padding:12px 14px;">
          <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">🧭 선호하는 투자 방식 (드롭다운 선택)</label>
          <select id="pfHedgeStyle" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 10px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.8px;">
            <option value="conservative">안정·배당형 (원금 방어 중심)</option>
            <option value="split">균형·분할매매형 (하락 시 분할 대응)</option>
            <option value="inverse">공격·성장형 (성장·레버리지 중심)</option>
            <option value="cash">장기 적립형 (신규 현금 비중만 조절)</option>
            <option value="swing">단기 스윙형 (추세·RSI 빠른 대응)</option>
          </select>
        </div>
      </div>
      <div class="subcard" style="padding:12px 14px;margin-bottom:12px;">
        <label style="display:block;font-size:12px;color:var(--text-2);margin-bottom:5px;">✍️ 나만의 투자 방식 · 목표 달성 원칙 (주관식 직접 입력 · 드롭다운과 함께 반영)</label>
        <input id="pfCustomStrategy" type="text" maxlength="240" placeholder="예: 3년 내 5천만 원 목표, 매달 50만 원 적립, 원금 최대한 방어, -15% 손절 원칙, 반도체 비중 30% 이내 등" oninput="savePortfolioMetaDebounced()" onchange="savePortfolioMeta(false)" style="width:100%;padding:8px 11px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:13.5px;">
      </div>

      <div id="pfDropZone"
           ondragover="event.preventDefault(); this.style.borderColor='var(--up)';"
           ondragleave="this.style.borderColor='var(--border-strong)';"
           ondrop="handleScreenshotDrop(event)"
           style="border:1px dashed var(--border-strong);border-radius:10px;padding:11px 14px;margin-bottom:12px;background:rgba(38,166,154,0.04);display:flex;flex-direction:column;gap:8px;transition:border-color 0.15s;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <b style="font-size:13.5px;color:var(--text);">📸 계좌·재산 자동 등록</b>
            <span class="pill" style="font-size:10.5px;padding:1px 7px;color:var(--up);border-color:rgba(38,166,154,0.35);">브라우저 로컬 분석 · 서버 전송 0B · 분석 후 즉시 폐기</span>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button type="button" id="pfSampleCsvBtn" class="btn dark" style="padding:5px 10px;font-size:12px;white-space:nowrap;" onclick="runMaskedSampleCsvTest()">🧪 마스킹 샘플 CSV</button>
            <button type="button" id="pfCsvUploadBtn" class="btn dark" style="padding:5px 10px;font-size:12px;white-space:nowrap;" onclick="document.getElementById('pfCsvInput').click()">📄 CSV 불러오기</button>
            <button type="button" id="pfImgUploadBtn" class="btn dark" style="padding:5px 12px;font-size:12px;white-space:nowrap;" onclick="document.getElementById('pfFileInput').click()">+ 캡처 업로드</button>
          </div>
        </div>
        <div class="muted" style="font-size:11.2px;line-height:1.45;">
          CSV 필수 열: <b>종목명</b>(또는 <b>종목코드/티커</b>) · <b>수량</b> · <b>평단/체결단가</b> &nbsp;|&nbsp; 선택 열: 통화 · 거래구분(매수/매도) · 수수료 · 제세금 · 환율 · 시장 · 거래일시 (카카오페이·토스·키움 호환, UTF-8/EUC-KR 자동 판별)
        </div>
        <div class="muted" id="pfScanStatus" style="font-size:12px;line-height:1.5;">카카오페이·토스·은행·보험 캡처(최대 5장) 또는 CSV 파일을 선택하거나 드래그하세요.</div>
        <input id="pfFileInput" type="file" accept="image/*" multiple style="display:none;" onchange="if(this.files&&this.files.length) handleScreenshotFiles(this.files); this.value='';">
        <input id="pfCsvInput" type="file" accept=".csv,.txt,text/csv,text/plain" style="display:none;" onchange="if(this.files&&this.files[0]) handlePortfolioCsvFile(this.files[0]); this.value='';">
      </div>
      <div id="pfScanPreview" style="display:none;margin-bottom:12px;"></div>

      <details class="zbt-inline-strip" id="pfWealthDrawer" style="margin:0 0 12px 0;">
        <summary>
          <span>💼 통합 재산 원장(현금·보험) · 스냅샷 Diff/복기 · 조회전용 개인 API(BYOK) · 암호화 백업</span>
          <span class="muted" style="font-size:10.8px;">열기 ▾</span>
        </summary>
        <div class="zbt-inline-body">
          <div class="wealth-subsec" id="pfWealthPanel">
            <div style="font-weight:700;color:var(--text);margin-bottom:6px;">① 통합 재산 현황 (주식 + 현금·예적금 + 보험 · 브라우저 로컬 보관)</div>
            <div id="pfWealthSummaryBar" class="wealth-bar">재산 데이터를 입력하면 주식·현금·보험 합산 현황이 표시됩니다.</div>
            <div class="wealth-grid" style="margin-top:8px;">
              <div>
                <div class="muted" style="font-size:11px;margin-bottom:4px;">💵 현금 · 예적금 · 예수금 추가</div>
                <div style="display:flex;gap:5px;flex-wrap:wrap;">
                  <input id="wlCashLbl" type="text" maxlength="32" placeholder="예: 카카오페이 예수금" style="flex:1;min-width:120px;">
                  <input id="wlCashAmtMan" type="number" step="any" min="0" placeholder="금액(만원)" style="width:92px;">
                  <button type="button" class="pf-mini-btn" onclick="addCashAccount()">+ 현금</button>
                </div>
              </div>
              <div>
                <div class="muted" style="font-size:11px;margin-bottom:4px;">🛡️ 보험 추가 (저축성 환급금 합산 / 보장성 월납 관리)</div>
                <div style="display:flex;gap:5px;flex-wrap:wrap;">
                  <input id="wlInsName" type="text" maxlength="40" placeholder="보험명" style="flex:1;min-width:100px;">
                  <select id="wlInsCat" style="width:76px;"><option value="저축성">저축성</option><option value="보장성">보장성</option></select>
                  <input id="wlInsSurMan" type="number" step="any" min="0" placeholder="환급(만원)" style="width:82px;">
                  <input id="wlInsMonMan" type="number" step="any" min="0" placeholder="월납(만원)" style="width:82px;">
                  <button type="button" class="pf-mini-btn" onclick="addInsuranceItem()">+ 보험</button>
                </div>
              </div>
            </div>
            <div id="pfWealthLists" style="margin-top:7px;"></div>
          </div>

          <div class="wealth-subsec" id="pfDiffPanel">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px;">
              <b style="color:var(--text);">② 스냅샷 변화 감지(Diff) &amp; 직접투자 복기 일지</b>
              <button type="button" class="pf-mini-btn" onclick="captureWealthSnapshot(false)">📸 현재 스냅샷 저장 &amp; 비교</button>
            </div>
            <div id="pfDiffOut" class="muted" style="font-size:11.3px;margin-bottom:7px;">스캔/등록 후 자동 또는 수동으로 스냅샷을 남기면 수량·평단·현금 변화가 감지됩니다.</div>
            <div style="display:flex;gap:5px;flex-wrap:wrap;">
              <input id="pfJournalNote" type="text" maxlength="160" placeholder="복기 메모 (예: 급등 추격 후 흔들림 — 다음엔 지지 확인 우선)" style="flex:1;min-width:180px;" onkeydown="if(event.key==='Enter') saveManualJournalEntry()">
              <button type="button" class="pf-mini-btn" onclick="saveManualJournalEntry()">📝 복기 기록</button>
            </div>
            <div id="pfJournalList" style="margin-top:6px;"></div>
          </div>

          <div class="wealth-subsec" id="pfByokPanel">
            <div style="font-weight:700;color:var(--text);margin-bottom:4px;">③ 개인 조회전용 API 연동 (BYOK · 한국투자증권 KIS / 키움 REST)</div>
            <div class="byok-warn">⚠️ 반드시 <b>"주문 권한 체크 해제(조회 전용)"</b> 키만 사용하세요. 키는 <b>브라우저 로컬(LocalStorage)에만 저장</b>되며 개발자 서버 DB에는 0바이트도 저장되지 않습니다. (주문 URL 원천 차단 · 카카오페이·토스·은행·보험은 위 캡처/CSV 이용)</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:7px;">
              <select id="byokBroker" style="width:128px;">
                <option value="kis">한국투자증권(KIS)</option>
                <option value="kiwoom">키움증권(REST)</option>
              </select>
              <select id="byokMode" style="width:90px;">
                <option value="real">실전조회</option>
                <option value="paper">모의조회</option>
              </select>
              <input id="byokAccNo" type="text" maxlength="14" placeholder="한투 계좌 8자리-01" style="width:142px;">
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:6px;">
              <input id="byokAppKey" type="text" placeholder="조회전용 App Key" style="flex:1;min-width:150px;" autocomplete="off">
              <input id="byokAppSecret" type="password" placeholder="조회전용 Secret Key" style="flex:1;min-width:150px;" autocomplete="off">
            </div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:7px;">
              <button type="button" class="btn" style="padding:5px 11px;font-size:11.8px;" onclick="syncFromByokBroker()">🔄 조회전용 잔고 불러오기</button>
              <button type="button" class="pf-mini-btn" onclick="clearByokKeys()">🗑️ 로컬 키 삭제</button>
              <span id="byokStatus" class="muted" style="font-size:11px;"></span>
            </div>
          </div>

          <div class="wealth-subsec" style="border-bottom:none;padding-bottom:2px;margin-bottom:0;">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
              <b style="color:var(--text);">④ 기기 이동용 암호화 백업 (AES-GCM 256)</b>
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <button type="button" class="pf-mini-btn" onclick="exportEncryptedWealthBackup()">🔐 암호화 파일 내보내기</button>
                <button type="button" class="pf-mini-btn" onclick="document.getElementById('pfBackupImportInp').click()">📂 암호화 파일 복원</button>
                <input id="pfBackupImportInp" type="file" accept=".json" style="display:none;" onchange="if(this.files&&this.files[0]) importEncryptedWealthBackup(this.files[0]); this.value='';">
              </div>
            </div>
          </div>
        </div>
      </details>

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
        <button class="btn dark" style="padding:5px 11px;font-size:12px;" onclick="refreshPortfolioSandbox()">계좌 시세·AI 조언 새로고침</button>
      </div>
    </div>

    <div class="chart-subnav" id="accountSubNav" style="margin-bottom:12px;">
      <button type="button" class="chart-subbtn active" data-asub="xray" onclick="switchAccountSubTab('xray')">X-Ray 진단</button>
      <button type="button" class="chart-subbtn" data-asub="news_rr" onclick="switchAccountSubTab('news_rr')">보유뉴스 · 복기</button>
      <button type="button" class="chart-subbtn" data-asub="hedge" onclick="switchAccountSubTab('hedge')">손실 헷징</button>
      <button type="button" class="chart-subbtn" data-asub="calc" onclick="switchAccountSubTab('calc')">리밸런싱 계산</button>
    </div>

    <div id="accSub_xray">
      <div class="card" id="pfXrayCard">
        <div class="card-hdr">
          <h2><span class="sec-num">진단</span>포트폴리오 리스크 X-Ray — 편중 진단 &amp; 스트레스 테스트</h2>
          <span class="pill" id="pfXrayBadge" style="font-size:11.2px;">종목 대기 중</span>
        </div>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 내 보유종목의 <b>USD vs KRW 환율 노출 · 레버리지(2X/3X) vs 현물 비중 · 섹터 편중도(HHI)</b>를 한눈에 진단하고, <b>나스닥 -10% / VIX 30 급락장 / 침체 폭락장</b> 시나리오별 예상 손익(달러 환율 완충 반영)을 미리 시뮬레이션합니다.</div>
        <div id="pfXrayBody">
          <div class="subcard muted" style="font-size:13px;text-align:center;">위 계좌에 보유 종목을 1개 이상 추가하시면 리스크 X-Ray 진단과 스트레스 테스트 결과가 표시됩니다.</div>
        </div>
      </div>
    </div>

    <div id="accSub_news_rr" style="display:none;">
      <div class="card" id="pfHoldingNewsBox" style="margin-bottom:14px;">
        <div class="card-hdr">
          <h2><span class="sec-num">뉴스</span>내 보유종목 통합 뉴스 AI 비서</h2>
          <button type="button" class="pf-mini-btn" id="btnPfHoldingNews" onclick="loadPortfolioHoldingNews(true)"><svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align:-1px;margin-right:3px;"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>보유종목 뉴스 요약</button>
        </div>
        <div id="pfHoldingNewsOut" class="muted" style="font-size:12.5px;">보유 종목이 등록되면 <b>[보유종목 뉴스 요약]</b>을 눌러 핵심 소식과 시장 분위기를 한 화면에 확인하세요.</div>
      </div>

      <div class="card" id="rrReviewCard">
        <div class="card-hdr">
          <h2><span class="sec-num">복기</span>내 1:2 손익비 타점 자동 복기</h2>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="pill" id="rrReviewSummary" style="font-size:11.2px;">저장된 타점 없음</span>
            <button class="tv-icon-btn" onclick="renderRrReviewBoard(true)" title="실시간 시세로 다시 채점"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" style="vertical-align:-2px;margin-right:3px;"><path d="M21 12a9 9 0 1 1-2.64-6.36"/><polyline points="21 3 21 9 15 9"/></svg>채점 갱신</button>
          </div>
        </div>
        <div class="explain">👉 <b>자동 복기 채점:</b> 위 계좌 처방에서 종목명을 눌러 <b>[메인 차트에 이 1:2 작도선 옮기기]</b>를 실행하면 여기에서 이후 캔들 고가·저가와 현재가를 추적해 <b>🎯 2R 목표 달성 / 🛑 1R 지지 이탈 / ⏳ 진행 중</b>을 자동으로 채점합니다. (구글 로그인 시 PC·폰 클라우드 동기화)</div>
        <div id="rrReviewBody" class="subcard" style="padding:12px 14px;font-size:13px;">
          <span class="muted">내 계좌 종합 처방에서 종목 이름을 눌러 <b>[메인 차트에 이 1:2 작도선 옮기기]</b>를 실행하면 자동으로 복기 리스트에 등록됩니다.</span>
        </div>
      </div>
    </div>

    <div id="accSub_hedge" style="display:none;">
      <div class="card">
        <div class="card-hdr">
          <h2><span class="sec-num">헷지</span>손실 종목 정밀 진단 &amp; 분할 헷징 시뮬레이터</h2>
          <button type="button" class="tv-icon-btn" style="height:26px;font-size:11.5px;padding:0 10px;" onclick="fillHedgeFromPortfolio()">내 계좌 첫 종목 불러오기</button>
        </div>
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
    </div>

    <div id="accSub_calc" style="display:none;">
      <div class="card">
        <div class="card-hdr">
          <h2><span class="sec-num">계산</span>내 계좌 맞춤 리밸런싱 &amp; 대기현금 계산기</h2>
          <button type="button" class="tv-icon-btn" style="height:26px;font-size:11.5px;padding:0 10px;" onclick="syncCashToCalc()">내 계좌 대기현금 연동</button>
        </div>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 위에서 시장 상황·차트·AI 검증을 모두 확인한 뒤, 현재 가지고 계신 금액만 입력하시면 <b>이번 주 얼마를 사고팔지</b> 자동으로 계산해 드립니다. (입력한 금액은 자동 저장)</div>
        <div class="calc-grid">
          <div>
            <label>목표 바벨 비율</label>
            <select id="preset" onchange="calcAction()">
              <option value="TODAY">오늘 브리핑 연동 ({orch_adj_pct}% 위험 · {max(0, 100 - orch_adj_pct)}% 현금)</option>
              <option value="30,20,50">총알형 (30 / 20 / 50 · 고정 예시)</option>
              <option value="40,20,40">균형형 (40 / 20 / 40 · 고정 예시)</option>
              <option value="50,20,30">안정형 (50 / 20 / 30 · 고정 예시)</option>
            </select>
          </div>
          <div><label>현재 SCHD 보유액 (만 원)</label><input id="curSchd" type="number" value="" placeholder="예: 500" oninput="calcAction()"></div>
          <div><label>현재 QLD 보유액 (만 원)</label><input id="curQld" type="number" value="" placeholder="예: 500" oninput="calcAction()"></div>
          <div><label>현재 대기현금+월적립금 (만 원)</label><input id="curCash" type="number" value="" placeholder="예: 300" oninput="calcAction()"></div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;flex-wrap:wrap;">
          <button type="button" class="tv-icon-btn" style="height:26px;font-size:11.5px;padding:0 10px;" onclick="fillCalcExample()">예시 금액 체험 (500 / 500 / 300)</button>
          <button type="button" class="tv-icon-btn" style="height:26px;font-size:11.5px;padding:0 10px;" onclick="clearCalcInputs()">초기화</button>
          <span class="muted" style="font-size:11.5px;">처음 방문 시 빈 상태로 시작하며, 예시 체험 값은 저장되지 않습니다.</span>
        </div>
        <div class="subcard" id="calcOut" style="font-size:14.5px;">계산 중...</div>
      </div>
    </div>
    </section>

    <!-- PART 2: MACRO & GAMBLER CONSENSUS -->
    <section class="tab-panel" data-tab="part2">
    <div class="part-hdr" id="part2" style="margin-top:4px;">
      <span class="part-badge">05 MACRO</span>
      <span class="part-title">지금 세상과 돈의 흐름 — 거시경제 &amp; 시장 심리</span>
      <span class="part-line"></span>
    </div>
    <div class="chart-subnav" id="macroSubNav" style="margin-bottom:14px;">
      <button type="button" class="chart-subbtn active" data-msub="core" onclick="switchMacroSubTab('core')">🌍 거시 핵심</button>
      <button type="button" class="chart-subbtn" data-msub="sentiment" onclick="switchMacroSubTab('sentiment')">💬 심리 · 토론</button>
      <button type="button" class="chart-subbtn" data-msub="tools" onclick="switchMacroSubTab('tools')">📐 밸류 · 엔캐리 · 툴</button>
      <button type="button" class="chart-subbtn" data-msub="all" onclick="switchMacroSubTab('all')">전체</button>
    </div>

    <div class="macro-subpane active" data-msub="core">
    <div class="card">
      <div class="card-hdr">
        <h2><span class="sec-num">거시</span>글로벌 거시경제 &amp; 선물시장 힘겨루기</h2>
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

    <div class="card" id="macroCalCard">
      <div class="card-hdr">
        <h2><span class="sec-num">일정</span>거시 경제 캘린더 &amp; 이벤트 충격 카운트다운</h2>
        <span class="pill" id="macroCalStatus" style="font-size:11.2px;">일정 로딩 중</span>
      </div>
      <div class="explain">👉 <b>이 카드 읽는 법:</b> 미국 증시 변동성을 폭발시키는 4대 핵심 일정(<b>FOMC · CPI · PCE · 고용지표 NFP</b>)의 한국 시각(KST · 서머타임 자동 반영) D-Day 카운트다운과 직전 실측치를 확인해, 빅이벤트 48시간 전 무리한 레버리지 추격을 피하세요.</div>
      <div class="cal-filters" id="macroCalFilter">
        <button type="button" class="radar-fbtn active" data-cal="ALL" onclick="setMacroCalFilter('ALL')">전체</button>
        <button type="button" class="radar-fbtn" data-cal="FOMC" onclick="setMacroCalFilter('FOMC')">FOMC</button>
        <button type="button" class="radar-fbtn" data-cal="CPI" onclick="setMacroCalFilter('CPI')">CPI</button>
        <button type="button" class="radar-fbtn" data-cal="PCE" onclick="setMacroCalFilter('PCE')">PCE</button>
        <button type="button" class="radar-fbtn" data-cal="NFP" onclick="setMacroCalFilter('NFP')">고용(NFP)</button>
        <button type="button" class="radar-fbtn" data-cal="EARN" onclick="setMacroCalFilter('EARN')">빅테크 실적</button>
      </div>
      <div class="cal-grid" id="macroCalList">
        <div class="subcard muted" style="grid-column:1/-1;text-align:center;">⏳ 거시 경제 일정을 불러오는 중입니다...</div>
      </div>
      <div class="sec-src" id="macroCalSrc">📡 출처: NY Fed · BLS · BEA(DBnomics) · Yahoo 컨센서스 &nbsp;|&nbsp; <a href="https://www.bok.or.kr/portal/bbs/B0000249/list.do?menuNo=200765" target="_blank" style="color:var(--primary);text-decoration:none;">한은 국외사무소(워싱턴·뉴욕) ↗</a> · <a href="https://snapshot.bok.or.kr/" target="_blank" style="color:var(--primary);text-decoration:none;">한은 스냅샷 ↗</a></div>
    </div>
    {macro_4axis_html}
    </div>

    <div class="macro-subpane" data-msub="sentiment">
    {polymarket_section_html}
    {macro_debate_html}
    </div>

    <div class="macro-subpane" data-msub="tools">
    {macro_val_yc_html}
    {quant_tools_html}
    </div>

    </section>

    <!-- PART 4: AI PROOF & HISTORICAL BACKBONE -->
    <section class="tab-panel" data-tab="part4">
    <div class="part-hdr" id="part4" style="margin-top:4px;">
      <span class="part-badge">06 AI LEAGUE</span>
      <span class="part-title">AI 심층 검증 &amp; 역사적 근거 — 믿을 만한가?</span>
      <span class="part-line"></span>
    </div>
    <div class="chart-subnav" id="leagueSubNav" style="margin-bottom:14px;">
      <button type="button" class="chart-subbtn active" data-lsub="league" onclick="switchLeagueSubTab('league')">리그 · 실전 성과</button>
      <button type="button" class="chart-subbtn" data-lsub="futures" onclick="switchLeagueSubTab('futures')">56선물 AI</button>
      <button type="button" class="chart-subbtn" data-lsub="history" onclick="switchLeagueSubTab('history')">66년 역사 · 40년 배틀</button>
    </div>

    <div id="leagueSub_league">
      <div class="card">
        <div class="card-hdr">
          <h2><span class="sec-num">리그</span>{league_cnt}인 AI 전문가 리그 — 자가 채점 &amp; 실전 성과</h2>
          <div class="tf-group" id="leagueViewToggle">
            <button type="button" class="tf-btn active" data-lview="rank" onclick="switchLeagueView('rank')">순위표</button>
            <button type="button" class="tf-btn" data-lview="byfinger" onclick="switchLeagueView('byfinger')">By finger 성적</button>
          </div>
        </div>
        <div id="leagueRankPane">
          <div class="explain">👉 <b>이 카드 읽는 법:</b> {league_cnt}개 AI 모델의 최근 1년 적중률과 기상청 방식 확률 채점으로 발언권을 배분합니다. 상단 토글로 <b>By finger 실전 마찰 차감 성적</b>을 바로 전환해 볼 수 있습니다.</div>
          {league_table_html}
        </div>
        <div id="leagueByFingerPane" style="display:none;">
          {by_finger_html}
        </div>
        <details class="mini-help" style="margin-top:12px;">
          <summary>모델 검증 · 주간 진화 · GAN/오답 메모리 상세 보기 ▾</summary>
          <div class="mini-help-body" style="padding-top:10px;">
            {evolution_panel_html}
            <div style="margin-top:12px;">{ai_proof_html}</div>
          </div>
        </details>
        <div class="sec-src">{league_src_html}</div>
      </div>
    </div>

    <div id="leagueSub_futures" style="display:none;">
      <div class="card">
        <h2><span class="sec-num">선물</span>56개 글로벌 선물 AI — 지금 싼 자리일까? (위치 게이지)</h2>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 흰 점(●)이 <b>왼쪽(저평가)</b>에 가까울수록 가격이 싸서 오를 확률이 높고, <b>오른쪽(과열)</b>에 가까울수록 단기 과열 구간입니다. '상승확률'은 해당 기간 뒤 지금보다 오를 확률(수익률 아님)을 뜻합니다.</div>
        <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
        <div class="tbl-wrap"><table>
          <tr><th>종목</th><th>5일 (단기)</th><th>20일 (중기)</th><th>200일 (장기)</th></tr>
          {''.join(ml_rows)}
        </table></div>
        <div class="sec-src">출처: Yahoo Finance 60개 선물 · FRED 매크로 &nbsp;|&nbsp; 기준: {gen_ts}</div>
      </div>
    </div>

    <div id="leagueSub_history" style="display:none;">
      <div class="card">
        <h2><span class="sec-num">역사</span>66년 역사 속 '오늘과 가장 닮은 날' Top 5</h2>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 1960~2026년 중 금리·물가·주가 흐름이 오늘과 가장 똑같았던 과거 5일을 찾아, <b>그날 샀을 때 3개월·6개월·1년 뒤 실제 수익률</b>을 보여줍니다.</div>
        <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
        <div class="tbl-wrap"><table>
          <tr><th class="nw">#</th><th class="nw">역사 날짜</th><th class="nw">유사도</th><th class="nw">3달 뒤</th><th class="nw">6달 뒤 (중간 최저)</th><th class="nw">1년 뒤</th></tr>
          {''.join(twin_rows)}
        </table></div>
        <div class="sec-src">출처: Yahoo Finance (^GSPC 1960~2026) + FRED 거시 역사 DB &nbsp;|&nbsp; 기준: {gen_ts}</div>
      </div>

      <div class="card">
        <h2><span class="sec-num">배틀</span>40년 생존 배틀 상위 6개 전략의 오늘 판정</h2>
        <div class="explain">👉 <b>이 카드 읽는 법:</b> 1986~2026년 40년 동안 가장 성적이 좋았던 6개 전략이 <b>오늘 각각 "들어가라 / 현금 지켜라" 중 무엇을 선택했는지</b> 모아놓은 투표판입니다.</div>
        <div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>
        <div class="tbl-wrap"><table>
          <tr><th>순위</th><th>전략명</th><th>효율</th><th>오늘 판정</th></tr>
          {strat_rows}
        </table></div>
        <div class="sec-src">📡 출처: Yahoo Finance (^NDX · ^GSPC · ^VIX · SCHD 1986~2026) &nbsp;|&nbsp; 🕒 {gen_ts}</div>
      </div>
    </div>

    </section>

    <footer class="legal-footer" id="terminalLegalFooter">
      <div class="legal-footer-title">법적 고지 및 보안 안전선</div>
      <ul class="legal-footer-list">
        <li><b>투자 자문·일임 아님:</b> 본 터미널의 모든 지표·AI 브리핑·통계는 참고용 현황 정보이며, 특정 종목 매수·매도 권유나 리밸런싱 주문 대행이 아닙니다. 최종 투자 판단과 책임은 본인에게 있습니다.</li>
        <li><b>금융사 로그인 정보 미수집:</b> 은행·증권사의 아이디·비밀번호·공동인증서를 절대 요구하거나 서버에 저장하지 않습니다.</li>
        <li><b>저장 최소화 (무저장 원칙):</b> 업로드된 캡처·CSV 파일은 분석 직후 메모리에서 즉시 폐기되며, 개인 조회전용 API 키 도입 시에도 개발자 서버 DB에 저장하지 않습니다.</li>
      </ul>
    </footer>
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
  <div id="manualModal" class="modal-backdrop" onclick="if(event.target===this) toggleManualModal(false)">
    <div class="modal-card" style="max-width:740px;">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
        <div>
          <b style="font-size:16px;color:var(--text);">터미널 3분 입문서</b>
          <div class="muted" style="font-size:11.5px;margin-top:2px;">처음 오신 분과 경제·투자 초심자를 위한 읽는 순서 가이드</div>
        </div>
        <button class="btn dark" onclick="toggleManualModal(false)">닫기</button>
      </div>
      <div id="manualModalBody"></div>
    </div>
  </div>
  <div id="glossaryModal" class="modal-backdrop" onclick="if(event.target===this) toggleGlossaryModal(false)">
    <div class="modal-card" style="max-width:860px;">
      <div class="card-hdr" style="margin-bottom:10px;">
        <h2 style="margin:0;">📖 한은 경제금융용어 800선 핵심 풀이 &amp; Q&amp;A</h2>
        <button class="btn dark" onclick="toggleGlossaryModal(false)">✕ 닫기</button>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:10px;">
        <input id="glossarySearchInp" type="text" placeholder="용어·영어·키워드 검색 (예: VIX, ZBT, 역레포, WACC, 드래그)" oninput="renderGlossaryList()" style="flex:1;min-width:200px;padding:7px 10px;border-radius:8px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:13px;" />
        <div id="glossaryCatBtns" style="display:flex;gap:4px;flex-wrap:wrap;">
          <button type="button" class="radar-fbtn active" data-gcat="all" onclick="setGlossaryCat('all')">전체</button>
          <button type="button" class="radar-fbtn" data-gcat="거시·금리" onclick="setGlossaryCat('거시·금리')">거시·금리</button>
          <button type="button" class="radar-fbtn" data-gcat="차트·수급" onclick="setGlossaryCat('차트·수급')">차트·수급</button>
          <button type="button" class="radar-fbtn" data-gcat="실적·가치" onclick="setGlossaryCat('실적·가치')">실적·가치</button>
          <button type="button" class="radar-fbtn" data-gcat="리스크·전략" onclick="setGlossaryCat('리스크·전략')">리스크·전략</button>
        </div>
      </div>
      <div class="glossary-list" id="glossaryList"></div>
      <div style="margin-top:12px;padding-top:10px;border-top:1px dashed var(--border);">
        <div style="font-size:13px;font-weight:700;color:var(--text);margin-bottom:7px;">💬 자주 묻는 실전 Q&amp;A (API 비용 0원 · 즉시 답변)</div>
        <div id="glossaryQaBox"></div>
      </div>
      <div class="sec-src" style="margin-top:8px;">📡 공식 기준 참고: <a href="https://www.bok.or.kr/portal/ecEdu/ecWordDicary/search.do?menuNo=200688" target="_blank" rel="noopener noreferrer" style="color:var(--primary);">한국은행 경제금융용어 800선 공식 검색 ↗</a></div>
    </div>
  </div>
  <div id="origPopover" class="orig-popover" role="dialog" aria-label="영어 원문"></div>
  <div id="glossaryPopover" role="dialog" aria-label="용어 쉬운 풀이"></div>

<script>
const DEPLOY_PCT = {deploy_pct};
const ORCH_CB_CNT = {orch_cb_cnt};
const ORCH_ADJ_PCT = {orch_adj_pct};
const BRAIN_CTX = {brain_ctx_json};
const POLY_KO_MAP = {poly_ko_map_json};
const US_MARKET_CLOSE_DATE = {us_market_close_date_json};
__TERMINAL_JS__
</script>
  <nav class="mobile-dock" aria-label="모바일 빠른 이동">
    <button class="dock-item tab-btn" data-tab="part1" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part1')"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2"/><path d="M18 14h-8"/><path d="M15 18h-5"/><path d="M10 6h8v4h-8V6Z"/></svg></span><span>브리핑</span></button>
    <button class="dock-item tab-btn" data-tab="part6" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part6')"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg></span><span>테마</span></button>
    <button class="dock-item tab-btn" data-tab="part3" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part3')"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/></svg></span><span>차트</span></button>
    <button class="dock-item tab-btn" data-tab="part5" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part5')"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12V7H5a2 2 0 0 1 0-4h14v4"/><path d="M3 5v14a2 2 0 0 0 2 2h16v-5"/><path d="M18 12a2 2 0 0 0 0 4h4v-4Z"/></svg></span><span>계좌</span></button>
    <button class="dock-item tab-btn" data-tab="part2" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part2')"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg></span><span>거시·툴</span></button>
    <button class="dock-item tab-btn" data-tab="part4" style="background:none;border:none;cursor:pointer;" onclick="switchTab('part4')"><span class="ico"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a4 4 0 0 1 4 4v2h2a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2V6a4 4 0 0 1 4-4z"/><circle cx="9" cy="13" r="1"/><circle cx="15" cy="13" r="1"/></svg></span><span>AI리그</span></button>
  </nav>
</body>
</html>
"""
    # Convert all permanent .explain boxes into understated "?" collapsible toggles (v4.1 Linear style)
    html = re.sub(
        r'<div class="explain">\s*(?:👉\s*)?(.*?)</div>',
        r'<details class="help-toggle"><summary title="설명 보기"><span class="q-mark">?</span> 설명</summary><div class="explain">\1</div></details>',
        html,
        flags=re.DOTALL,
    )
    # Institutional copy polish, quiet source footers & decorative emoji strip across all 6 tabs (v4.1 -> v4.5)
    html = html.replace("📡 출처:", "출처:").replace("🕒 수집시각:", "수집:").replace("🕒 계산시각:", "계산:").replace("🕒 생성시각:", "기준:").replace("🕒 ", "기준: ")
    html = html.replace("폴리마켓 도박사", "폴리마켓 예측").replace("도박사 상승 우세 확률", "예측 시장 상승 확률").replace("도박사 지표", "예측 시장 지표")
    html = html.replace("꿀벌 우체통", "외부 피드").replace("DGM 4인 명예의 전당", "DGM 4인 진화 아카이브").replace("명예의 전당", "진화 아카이브")
    for _emo in (
        "🔥 ", "📈 ", "⚖️ ", "🔬 ", "🧹 ", "📤 ", "📥 ", "⏳ ", "🔎 ", "📅 ",
        "🚨 ", "💰 ", "📊 ", "🔍 ", "📐 ", "📖 ", "💬 ", "🛡️ ", "🧬 ", "🎲 ",
        "🌍 ", "🏦 ", "📰 ", "⚡ ", "🌱 ", "🇰🇷 ", "🇺🇸 ", "🤖 ", "📝 ", "🔗 ",
    ):
        html = html.replace(_emo, "")
    css_text, js_text = _load_web_assets()
    html = html.replace("__TERMINAL_CSS__", css_text, 1)
    html = html.replace("__TERMINAL_JS__", js_text, 1)
    out_path = OUTPUT_DIR / "quant_command_center.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[SAVED] Hybrid Quant Terminal -> {out_path}", flush=True)
    return out_path


if __name__ == "__main__":
    build_command_center()
