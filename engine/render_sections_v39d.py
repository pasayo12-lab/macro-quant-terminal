"""
Patch v3.9.3 (v3.9-D) — Modular HTML Card Renderers
Extracted from engine/build_quant_command_center.py to keep the main builder lean.
- render_macro_v39d_cards():
    1) #macro4AxisCard (4A): US 4-Axis Macro 2x2 Snapshot (성장·물가·고용·유동성, #14~15)
    2) #spxEpsCard (PE): S&P 500 vs EPS long-term log SVG comparison & AI heat check (#40)
    3) #yenCarryCard (YC): Quantitative Yen-Carry Unwind Proxy (#41)
- render_by_finger_card():
    4) #byFingerCard (BF): By finger module attribution table (#34, #72) & critical edge-case regression gate
Note: Never nest </div> inside <div class="explain">...</div> (builder converts .explain via non-greedy regex).
"""

from __future__ import annotations

import html as _html
import math

from reality_verifier import FRICTION_ASSUMPTIONS, estimate_net_pnl_from_summary


def _e(val) -> str:
    return _html.escape(str(val if val is not None else ""))


def _tone_cls(tone: str) -> str:
    if tone == "up":
        return "tag-up"
    if tone == "dn":
        return "tag-dn"
    return "tag-neu"


def _build_spx_eps_svg(points: list[dict]) -> str:
    if not points or len(points) < 4:
        return '<div class="muted" style="font-size:12px;padding:12px 0;">장기 EPS 시계열 데이터 대기 중입니다.</div>'

    w, h = 600, 190
    pad_l, pad_r, pad_t, pad_b = 42, 16, 16, 26
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b

    sp_logs = [math.log10(max(1.0, float(p["sp_idx"]))) for p in points]
    ep_logs = [math.log10(max(1.0, float(p["eps_idx"]))) for p in points]
    lo = min(min(sp_logs), min(ep_logs)) - 0.06
    hi = max(max(sp_logs), max(ep_logs)) + 0.06
    span = max(0.1, hi - lo)

    def _xy(idx: int, lv: float) -> tuple[float, float]:
        x = pad_l + (idx / max(1, len(points) - 1)) * pw
        y = pad_t + ph - ((lv - lo) / span) * ph
        return round(x, 1), round(y, 1)

    sp_pts = " ".join(f"{x},{y}" for x, y in (_xy(i, lv) for i, lv in enumerate(sp_logs)))
    ep_pts = " ".join(f"{x},{y}" for x, y in (_xy(i, lv) for i, lv in enumerate(ep_logs)))

    # Grid lines at index values 50, 100, 200, 400, 600 (within visible log range)
    grid_parts = []
    for gv in (50, 100, 200, 400, 600):
        lg = math.log10(gv)
        if lo <= lg <= hi:
            gy = round(pad_t + ph - ((lg - lo) / span) * ph, 1)
            dash = "3 3" if gv != 100 else "none"
            op = "0.22" if gv != 100 else "0.42"
            grid_parts.append(
                f'<line x1="{pad_l}" y1="{gy}" x2="{w - pad_r}" y2="{gy}" stroke="rgba(148,163,184,{op})" stroke-width="1" stroke-dasharray="{dash}"/>'
                f'<text x="{pad_l - 6}" y="{gy + 3.5}" text-anchor="end" fill="var(--text-3)" font-size="9.5">{gv}</text>'
            )

    # Year ticks (first, ~25%, ~50%, ~75%, last)
    n = len(points)
    tick_idxs = sorted({0, n // 4, n // 2, (3 * n) // 4, n - 1})
    x_ticks = []
    for ti in tick_idxs:
        tx, _ = _xy(ti, lo)
        lbl = str(points[ti].get("date") or "")[:4]
        x_ticks.append(f'<text x="{tx}" y="{h - 7}" text-anchor="middle" fill="var(--text-3)" font-size="9.5">{_e(lbl)}</text>')

    lx_s, ly_s = _xy(n - 1, sp_logs[-1])
    lx_e, ly_e = _xy(n - 1, ep_logs[-1])

    return (
        f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;display:block;" role="img" aria-label="S&P 500 vs EPS 장기 로그 비교">'
        f'{"".join(grid_parts)}'
        f'{"".join(x_ticks)}'
        f'<polyline fill="none" stroke="#38bdf8" stroke-width="2.1" stroke-linejoin="round" points="{sp_pts}"/>'
        f'<polyline fill="none" stroke="#10b981" stroke-width="2.1" stroke-linejoin="round" stroke-dasharray="5 3" points="{ep_pts}"/>'
        f'<circle cx="{lx_s}" cy="{ly_s}" r="3.4" fill="#38bdf8"/>'
        f'<circle cx="{lx_e}" cy="{ly_e}" r="3.4" fill="#10b981"/>'
        f'<rect x="{pad_l + 6}" y="4" width="10" height="3" fill="#38bdf8" rx="1"/>'
        f'<text x="{pad_l + 20}" y="9" fill="var(--text-2)" font-size="10">S&amp;P 500 ({points[-1]["sp_idx"]:.0f})</text>'
        f'<rect x="{pad_l + 124}" y="4" width="10" height="3" fill="#10b981" rx="1"/>'
        f'<text x="{pad_l + 138}" y="9" fill="var(--text-2)" font-size="10">Shiller EPS ({points[-1]["eps_idx"]:.0f})</text>'
        f'</svg>'
    )


def render_macro_v39d_cards(deep_snap: dict, gen_ts: str) -> str:
    if not deep_snap or deep_snap.get("status") != "OK":
        return (
            '<div class="card" id="macro4AxisCard">'
            '<h2><span class="sec-num">4축</span>미국 거시 4대 축 2×2 스냅샷</h2>'
            '<div class="muted" style="font-size:12.5px;">⏳ 공식 거시 스냅샷(BEA·BLS·NY Fed) 수집 대기 중입니다.</div>'
            '</div>'
        )

    snap_ts = deep_snap.get("generated_at_kst") or gen_ts
    axes = deep_snap.get("axes_2x2") or {}
    axis_cards = []
    for key in ("growth", "inflation", "employment", "liquidity"):
        ax = axes.get(key) or {}
        if not ax:
            continue
        m_rows = "".join(
            f'<div class="macro4-metric">'
            f'<span class="muted" style="font-size:11.3px;">{_e(m.get("label"))}</span>'
            f'<div style="text-align:right;">'
            f'<b style="font-size:13.2px;font-family:\'JetBrains Mono\',monospace;color:var(--text);">{_e(m.get("value"))}</b>'
            f'<div class="muted" style="font-size:10.2px;">{_e(m.get("sub"))}</div>'
            f'</div></div>'
            for m in (ax.get("metrics") or [])
        )
        axis_cards.append(
            f'<div class="subcard macro4-box">'
            f'<div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:6px;">'
            f'<b style="font-size:13.5px;color:var(--text);">{_e(ax.get("title"))}</b>'
            f'<span class="{_tone_cls(ax.get("tone", "neu"))}" style="font-size:10.8px;">{_e(ax.get("status"))}</span>'
            f'</div>'
            f'<div class="macro4-metrics">{m_rows}</div>'
            f'<div class="muted" style="font-size:11.6px;line-height:1.45;margin-top:6px;">{_e(ax.get("note"))}</div>'
            f'<div class="src-tag" style="margin-top:6px;">📡 {_e(ax.get("source"))}</div>'
            f'</div>'
        )

    card_4a = (
        f'<div class="card" id="macro4AxisCard">'
        f'<div class="card-hdr">'
        f'<h2><span class="sec-num">4축</span>미국 거시 4대 축 2×2 스냅샷 (성장 · 물가 · 고용 · 유동성)</h2>'
        f'<span class="ng-badge ng-official">🟢 공식 원천 전용</span>'
        f'</div>'
        f'<div class="explain">👉 <b>이 카드 읽는 법:</b> 미국 연준(NY Fed)·노동부(BLS)·상무부(BEA) <b>공식 숫자만</b> 모아 4대 거시 축의 현재 날씨를 2×2로 한눈에 확인합니다. 대용 추정치는 절대 섞지 않으며, 미수신 항목은 정직하게 미수신으로 표기합니다.</div>'
        f'<div class="macro4-grid">{"".join(axis_cards)}</div>'
        f'<div class="sec-src">📡 BEA · BLS · NY Fed 공식 공개 API &nbsp;|&nbsp; 🕒 {_e(snap_ts)}</div>'
        f'</div>'
    )

    # --- S&P 500 vs EPS Long-Term Log Comparison (#40) ---
    spx = deep_snap.get("spx_vs_eps") or {}
    svg_spx = _build_spx_eps_svg(spx.get("points") or [])
    cape_txt = f"{spx['cape_latest']:.1f}" if spx.get("cape_latest") is not None else "미수신"
    tpe_txt = f"{spx['trailing_pe']:.1f}배" if spx.get("trailing_pe") is not None else "미수신"
    prof_txt = f"{spx['bea_corp_profits_yoy_pct']:+.1f}%" if spx.get("bea_corp_profits_yoy_pct") is not None else "미수신"
    gap_txt = f"{spx['gap_5y_pp']:+.1f}%p" if spx.get("gap_5y_pp") is not None else "미수신"
    px5_sub = f"5년 주가 {spx['px_5y_pct']:+.1f}% vs EPS {spx['eps_5y_pct']:+.1f}%" if (spx.get("px_5y_pct") is not None and spx.get("eps_5y_pct") is not None) else "Shiller 장기 기준"

    card_spx = (
        f'<div class="card" id="spxEpsCard">'
        f'<div class="card-hdr">'
        f'<h2><span class="sec-num">밸류</span>S&amp;P 500 vs EPS 장기 로그 비교 &amp; 이익과열 진단</h2>'
        f'<span class="{_tone_cls(spx.get("heat_tone", "neu"))}" style="font-size:11px;">{_e(spx.get("heat_badge", "미수신"))}</span>'
        f'</div>'
        f'<div class="explain">👉 <b>이 카드 읽는 법:</b> 2000년=100 기준으로 <b>S&amp;P 500 지수(실선)</b>와 <b>실제 이익(EPS, 점선)</b>을 로그 눈금으로 포갰습니다. 실선이 점선보다 훨씬 가파르면 AI·성장 기대감(멀티플)이 이익보다 앞서간 구간입니다.</div>'
        f'<div class="pgrid" style="grid-template-columns:repeat(auto-fit,minmax(145px,1fr));margin-bottom:10px;gap:8px;">'
        f'<div class="subcard" style="padding:9px 11px;"><div class="muted" style="font-size:11px;">CAPE (실러 P/E)</div><div style="font-size:18px;font-weight:800;font-family:\'JetBrains Mono\',monospace;">{_e(cape_txt)}</div><div class="muted" style="font-size:10.5px;">기준 {_e(spx.get("latest_price_date") or "-")}</div></div>'
        f'<div class="subcard" style="padding:9px 11px;"><div class="muted" style="font-size:11px;">후행 P/E (Trailing)</div><div style="font-size:18px;font-weight:800;font-family:\'JetBrains Mono\',monospace;">{_e(tpe_txt)}</div><div class="muted" style="font-size:10.5px;">EPS 기준 {_e(spx.get("latest_eps_date") or "-")}</div></div>'
        f'<div class="subcard" style="padding:9px 11px;"><div class="muted" style="font-size:11px;">미국 법인 이익(YoY)</div><div style="font-size:18px;font-weight:800;font-family:\'JetBrains Mono\',monospace;" class="{"up" if (spx.get("bea_corp_profits_yoy_pct") or 0) > 0 else "dn"}">{_e(prof_txt)}</div><div class="muted" style="font-size:10.5px;">BEA 공식 분기치</div></div>'
        f'<div class="subcard" style="padding:9px 11px;"><div class="muted" style="font-size:11px;">5년 주가−EPS 괴리</div><div style="font-size:18px;font-weight:800;font-family:\'JetBrains Mono\',monospace;">{_e(gap_txt)}</div><div class="muted" style="font-size:10.5px;">{_e(px5_sub)}</div></div>'
        f'</div>'
        f'<div class="subcard" style="padding:10px 12px;">{svg_spx}</div>'
        f'<div style="font-size:12.4px;color:var(--text-2);margin-top:8px;line-height:1.5;">{_e(spx.get("heat_note"))}</div>'
        f'<div class="sec-src">📡 출처: Robert Shiller S&amp;P 500 공식 장기 데이터셋 (2000~현재, 로그 스케일 2000-01=100) · BEA NIPA 법인이익 &nbsp;|&nbsp; 🕒 {_e(snap_ts)}</div>'
        f'</div>'
    )

    # --- Quantitative Yen-Carry Unwind Proxy (#41) ---
    yc = deep_snap.get("yen_carry") or {}
    yj = yc.get("usd_jpy") or {}
    u10 = yc.get("us_10y") or {}
    j10 = yc.get("jp_10y") or {}
    vx = yc.get("vix") or {}
    sc = int(yc.get("risk_score") or 0)
    sc_col = "#ef4444" if sc >= 65 else ("#eab308" if sc >= 40 else "#10b981")

    jpy_txt = f"{yj['now']:.2f}" if yj.get("now") is not None else "미수신"
    jpy_sub = f"5일 {yj['chg_5d_pct']:+.2f}% · 20일 {yj['chg_20d_pct']:+.2f}%" if (yj.get("chg_5d_pct") is not None and yj.get("chg_20d_pct") is not None) else "Yahoo JPY=X"
    spr_txt = f"{yc['us_jp_spread_10y']:.2f}%p" if yc.get("us_jp_spread_10y") is not None else "미수신"
    spr_sub = f"미 {u10.get('now', '-')}% − 일 {j10.get('val', '-')}% ({j10.get('date') or '-'})"
    vix_txt = f"{vx['now']:.2f}" if vx.get("now") is not None else "미수신"
    vix_sub = f"5일 변화 {vx['chg_5d_pct']:+.2f}%" if vx.get("chg_5d_pct") is not None else "Yahoo ^VIX"

    card_yc = (
        f'<div class="card" id="yenCarryCard">'
        f'<div class="card-hdr">'
        f'<h2><span class="sec-num">엔캐리</span>엔캐리 청산 정량 경보 (USD/JPY · 미-일 금리차 · VIX)</h2>'
        f'<span class="{_tone_cls(yc.get("tone", "neu"))}" style="font-size:11px;">{_e(yc.get("badge", "미수신"))} · {sc}/100점</span>'
        f'</div>'
        f'<div class="explain">👉 <b>이 카드 읽는 법:</b> SNS의 자극적인 엔캐리 루머와 분리해 <b>① 달러/엔 급락(엔고) ② 미-일 10년물 금리차 축소 ③ VIX 급등</b> 3가지 공식 숫자만으로 청산 압력을 점수화합니다.</div>'
        f'<div class="grid3" style="gap:10px;margin-bottom:10px;">'
        f'<div class="subcard" style="padding:10px 12px;"><div class="muted" style="font-size:11.2px;">USD/JPY 환율</div><div style="font-size:19px;font-weight:800;font-family:\'JetBrains Mono\',monospace;">{_e(jpy_txt)}</div><div class="muted" style="font-size:11px;">{_e(jpy_sub)}</div></div>'
        f'<div class="subcard" style="padding:10px 12px;"><div class="muted" style="font-size:11.2px;">미-일 10년 금리차</div><div style="font-size:19px;font-weight:800;font-family:\'JetBrains Mono\',monospace;">{_e(spr_txt)}</div><div class="muted" style="font-size:11px;">{_e(spr_sub)}</div></div>'
        f'<div class="subcard" style="padding:10px 12px;"><div class="muted" style="font-size:11.2px;">VIX 공포지수</div><div style="font-size:19px;font-weight:800;font-family:\'JetBrains Mono\',monospace;">{_e(vix_txt)}</div><div class="muted" style="font-size:11px;">{_e(vix_sub)}</div></div>'
        f'</div>'
        f'<div class="yc-gauge"><div class="yc-gauge-fill" style="width:{min(100, max(3, sc))}%;background:{sc_col};"></div></div>'
        f'<div style="display:flex;justify-content:space-between;font-size:10.5px;" class="muted"><span>0 안정</span><span>40 경계</span><span>65+ 청산 압력 경고</span><span>100</span></div>'
        f'<div style="font-size:12.4px;color:var(--text-2);margin-top:8px;line-height:1.5;">{_e(yc.get("note"))}</div>'
        f'<div class="sec-src">📡 출처: {_e(yc.get("source"))} &nbsp;|&nbsp; 🕒 {_e(snap_ts)}</div>'
        f'</div>'
    )

    return card_4a + "\n" + card_spx + "\n" + card_yc


def render_macro_v39d_split(snap: dict, gen_ts: str) -> tuple[str, str]:
    """Return (4-Axis 2x2 HTML, SPX-vs-EPS + Yen-Carry HTML) for PART 2 sub-tab grouping."""
    full = render_macro_v39d_cards(snap, gen_ts)
    marker = '<div class="card" id="spxEpsCard">'
    idx = full.find(marker)
    if idx == -1:
        return full, ""
    return full[:idx].strip(), full[idx:].strip()


def render_by_finger_card(eng5_league: dict, eng6_evo: dict, eng12_fj: dict, gen_ts: str, eng16_rdlab: dict = None) -> str:
    lb = (eng5_league or {}).get("leaderboard") or []
    reg_gate = (eng6_evo or {}).get("critical_regression_gate") or {}
    fj_cnt = len((eng12_fj or {}).get("entries") or [])
    rv_meta = (eng5_league or {}).get("reality_verifier") or {}
    fa = rv_meta.get("assumptions") or FRICTION_ASSUMPTIONS

    has_battle = any("배틀" in str(r.get("tag") or "") for r in lb)
    rows = []
    net_pos_cnt = 0
    flip_cnt = 0
    audited_cnt = 0
    drag_vals = []

    rows = []
    warmup_rows = []
    main_rank = 0
    for r in lb:
        tag = str(r.get("tag") or "")
        bf_cls = "bf-battle" if "배틀" in tag else ("bf-evo" if "진화" in tag else "bf-base")
        hit1y = f"{r['hit_5d_1y_pct']}%" if r.get("hit_5d_1y_pct") is not None else "신규"
        tr_cnt = r.get("trades_5d")
        pnl = r.get("closed_pnl_pct")
        net_pnl = r.get("net_closed_pnl_pct")
        drag_pp = r.get("friction_drag_pct")
        r_status = r.get("reality_status")
        win5 = r.get("win_rate_5d_pct")
        best = r.get("best_trade_pct")
        worst = r.get("worst_trade_pct")

        if pnl is not None and tr_cnt is not None and int(tr_cnt) > 0:
            if net_pnl is None or drag_pp is None or not r_status:
                net_pnl, drag_pp, r_status = estimate_net_pnl_from_summary(pnl, tr_cnt)
            audited_cnt += 1
            if net_pnl is not None and float(net_pnl) > 0:
                net_pos_cnt += 1
            elif float(pnl) > 0 and net_pnl is not None and float(net_pnl) <= 0:
                flip_cnt += 1
            if drag_pp is not None:
                drag_vals.append(float(drag_pp))

            tr_txt = f"{tr_cnt}회"
            win_txt = f"{win5:.1f}%" if win5 is not None else "-"
            p_cls = "up" if float(net_pnl) > 0 else ("dn" if float(net_pnl) < 0 else "neu")
            pnl_txt = (
                f'<span class="{p_cls}"><b>{float(net_pnl):+.1f}%</b></span>'
                f'<div class="muted" style="font-size:10.5px;">이론 {float(pnl):+.1f}% · 마찰 -{abs(float(drag_pp)):.1f}%p</div>'
            )
            bw_txt = f'<span class="up">{float(best):+.1f}%</span> / <span class="dn">{float(worst):+.1f}%</span>' if (best is not None and worst is not None) else "-"
            st_txt = _e(r_status)
        elif pnl is not None and tr_cnt is not None:
            tr_txt = "0회"
            win_txt = "-"
            pnl_txt = '<span class="muted">0.0%</span>'
            bw_txt = "-"
            st_txt = '<span class="muted">대기</span>'
        else:
            tr_txt = "집계 대기"
            win_txt = "-"
            bss = r.get("brier_skill_5d")
            pnl_txt = f'<span class="muted">BSS {bss:+.2f}</span>' if bss is not None else '<span class="muted">-</span>'
            bw_txt = '<span class="muted">다음 자동 실행</span>'
            st_txt = '<span class="muted">대기</span>'

        scored_d = int(r.get("scored_days") or 0)
        is_warmup = scored_d < 20 or r.get("hit_5d_1y_pct") is None
        if is_warmup:
            warmup_rows.append(
                f'<tr style="opacity:0.85;">'
                f'<td class="nw"><span class="muted">워밍업</span></td>'
                f'<td><b>{_e(r.get("name_kr"))}</b> <span class="bf-badge {bf_cls}">{_e(tag)}</span> <span class="pill" style="font-size:10px;padding:1px 5px;">표본 {scored_d}일</span></td>'
                f'<td class="nw">{hit1y}</td>'
                f'<td class="nw">{tr_txt}</td>'
                f'<td class="nw">{win_txt}</td>'
                f'<td class="nw">{pnl_txt}</td>'
                f'<td class="nw">{st_txt}</td>'
                f'<td class="nw">{bw_txt}</td>'
                f'<td class="nw"><b>{r.get("weight_pct", 0)}%</b> <span class="muted">(참고)</span></td>'
                f'</tr>'
            )
        else:
            main_rank += 1
            rows.append(
                f'<tr>'
                f'<td class="nw"><b>#{main_rank}</b></td>'
                f'<td><b>{_e(r.get("name_kr"))}</b> <span class="bf-badge {bf_cls}">{_e(tag)}</span></td>'
                f'<td class="nw">{hit1y}</td>'
                f'<td class="nw">{tr_txt}</td>'
                f'<td class="nw">{win_txt}</td>'
                f'<td class="nw">{pnl_txt}</td>'
                f'<td class="nw">{st_txt}</td>'
                f'<td class="nw">{bw_txt}</td>'
                f'<td class="nw"><b>{r.get("weight_pct", 0)}%</b></td>'
                f'</tr>'
            )
    if warmup_rows:
        rows.append('<tr><td colspan="9" style="background:var(--bg);font-size:11.5px;color:var(--text-2);font-weight:600;padding:7px 10px;">워밍업 중인 신규 모델 (표본 20거래일 미만 — 정식 순위 별도 표시)</td></tr>')
        rows.extend(warmup_rows)

    pending_note = (
        ""
        if has_battle
        else ' <span class="muted">(신규 배틀편입 3종과 5일 모의 거래 귀속치는 다음 GitHub Actions 정기 실행부터 자동 반영됩니다.)</span>'
    )

    avg_drag = round(sum(drag_vals) / len(drag_vals), 1) if drag_vals else 0.0
    flip_part = (
        f' · <span class="dn">마찰로 적자 반전 <b>{flip_cnt}개</b></span>'
        if flip_cnt > 0
        else ' · 마찰 적자 반전 0개'
    )
    rv_line = (
        f'<b>🛡️ 현실 마찰 비용 검증기 (v4.0 Market Reality Verifier)</b><br>'
        f'검증 대상 <b>{audited_cnt}개</b> 모델 중 실전 마찰 차감 후 흑자 유지 <b>{net_pos_cnt}개</b>'
        f'{flip_part} · 평균 마찰 잠식 <b>-{avg_drag:.1f}%p</b><br>'
        f'<span class="muted" style="font-size:11px;">가정치(SIMULATION): 편도 수수료 {fa["commission_one_way_pct"]}% + 슬리피지 {fa["slippage_1x_one_way_pct"]}% = QQQ 1회 왕복 <b>{fa["round_trip_1x_pct"]}%</b> 강제 차감 · '
        f'<a href="40yr_strategy_battle.html" target="_blank" style="color:var(--accent);text-decoration:underline;">40년 배틀 마찰 감사 보기 ↗</a></span>'
    )

    if reg_gate:
        g_passed = bool(reg_gate.get("passed"))
        gate_txt = (
            f'{"통과" if g_passed else "승격 차단"} · '
            f'치명적 스트레스 구간 <b>{reg_gate.get("edge_days", 0)}일</b> '
            f'(도전자 BSS {reg_gate.get("best_edge_bss", "-")} vs 챔피언 {reg_gate.get("champ_edge_bss", "-")})'
        )
    else:
        gate_txt = '규칙 대기 중: 과거 치명적 스트레스·함정 구간에서 챔피언 대비 BSS -0.5pt 이상 방어 시에만 진화 승격 통과'

    ov = (eng6_evo or {}).get("overfit_shield_v43") or {}
    if ov:
        b_cp = ov.get("best_cpcv") or {}
        rt_mod = ov.get("today_routed_model") or {}
        ov_txt = (
            f'CPCV <b>{ov.get("cpcv_folds", 15)}폴드</b> 과적합 확률(PBO) <b>{b_cp.get("pbo_pct", "-")}%</b> '
            f'(평균 BSS {b_cp.get("mean_bss", "-")}, 최저 {b_cp.get("min_bss", "-")}) · '
            f'보상해킹 적발 <b>{ov.get("reward_hack_flagged_count", 0)}개</b> · '
            f'국면 라우터 [{_e(ov.get("today_regime_4", "-"))}] → <b>{_e(rt_mod.get("label", "-"))}</b>'
        )
    else:
        ov_txt = 'CPCV 15폴드(정제 6일·엠바고 6일 · PBO 45% 이하 통과) · 한방향 편향/과신/마찰 적자반전 감점 · 4대 국면 자동 라우터 장착 완료 (다음 주간 진화 실행 시 자동 반영)'

    rd_hyps = (eng16_rdlab or {}).get("hypotheses") or []
    if rd_hyps:
        rd_rows = "".join(
            f"<tr><td><b>{_e(h.get('name'))}</b></td>"
            f"<td class='nw'>{h.get('pbo_pct',100)}%</td>"
            f"<td class='nw'>{h.get('mean_bss',0):+.1f}</td>"
            f"<td class='nw'>{h.get('net_pnl_pct',0):+.1f}%</td>"
            f"<td class='nw'><span class='{'tag-up' if h.get('passed') else 'tag-dn'}'>{'통과' if h.get('passed') else '기각'}</span> <span class='muted' style='font-size:10.5px;'>{_e(h.get('reason',''))}</span></td></tr>"
            for h in rd_hyps[:6]
        )
        _sg = (eng16_rdlab or {}).get("shadow_gate") or {}
        _sg_bar = (
            f'<div style="font-size:11px;margin-bottom:6px;padding:5px 8px;border-radius:6px;'
            f'background:var(--surface);border:1px solid var(--border);line-height:1.5;">'
            f'<b>🔒 섀도 원장 &amp; 사람 승인 게이트:</b> 자동 편입 금지 · '
            f'섀도 추적 <b>{_sg.get("tracking_count", 0)}건</b> · '
            f'사람 승인 대기 <b>{_sg.get("awaiting_approval_count", 0)}건</b> · '
            f'승인 완료 <b>{_sg.get("approved_count", 0)}건</b> '
            f'<span class="muted">(검증 창 {_e(_sg.get("shadow_window_days", "20~60거래일"))})</span></div>'
        )
        rd_html = (
            f'<details class="mini-help" style="margin-top:8px;">'
            f'<summary>RD-Agent 독립 가설 실험실 (테스트 {len(rd_hyps)}종 · 통과 {eng16_rdlab.get("passed_count",0)} · 기각 {eng16_rdlab.get("rejected_count",0)} · 승인 대기 {_sg.get("awaiting_approval_count",0)}) ▾</summary>'
            f'<div class="mini-help-body">'
            f'<div class="muted" style="font-size:11px;margin-bottom:6px;">기준: {_e(eng16_rdlab.get("gate_rule",""))}</div>'
            f'{_sg_bar}'
            f'<div class="tbl-wrap"><table style="font-size:11.5px;">'
            f'<tr><th>가설</th><th class="nw">PBO</th><th class="nw">CPCV BSS</th><th class="nw">실전 PnL</th><th>판정</th></tr>'
            f'{rd_rows}</table></div></div></details>'
        )
    else:
        rd_html = '<div class="muted" style="font-size:11.2px;margin-top:6px;">RD-Agent 독립 가설 실험실: 주간 자동 검증 대기 중 (CPCV 15폴드 + 마찰 검증 통과 가설만 승격 후보)</div>'

    _fpa = ((eng5_league or {}).get("reality_verifier") or {}).get("friction_penalty_audit") or {}
    if _fpa:
        _pms = _fpa.get("penalized_models") or []
        _pm_txt = " · ".join(f"{_e(m.get('name_kr',''))} {m.get('before_weight_pct','-')}%→{m.get('after_weight_pct','-')}%" for m in _pms[:2])
        _fp_line = (
            f'<div style="font-size:11.2px;margin-top:4px;color:var(--text-2);">'
            f'<b>마찰 페널티 적용 (0.85x · 상한 6%):</b> 적자 모델 <b>{_fpa.get("penalized_count", 0)}개</b> 부드러운 상한 → '
            f'5D 상승확률 <b>{_fpa.get("before_5d_up_prob_pct", "-")}% → {_fpa.get("after_5d_up_prob_pct", "-")}%</b>'
            f'{(f" ({_pm_txt})" if _pm_txt else "")}</div>'
        )
    else:
        _q_lb = [x for x in lb if x.get("id") != "E9_PolymarketGambler"]
        _poly_lb = [x for x in lb if x.get("id") == "E9_PolymarketGambler"]
        _poly_w = (float(_poly_lb[0].get("weight_pct") or 0.0) / 100.0) if _poly_lb else 0.0
        _q_scale = max(0.5, 1.0 - _poly_w)
        _bw_sum = sum(float(x.get("weight_pct") or 0.0) for x in _q_lb) or 1.0
        _bw = [float(x.get("weight_pct") or 0.0) / _bw_sum for x in _q_lb]
        _cap = 0.06 / _q_scale
        _aw = []
        _pen_n = 0
        for _i, _x in enumerate(_q_lb):
            if int(_x.get("trades_5d") or 0) >= 5 and _x.get("net_closed_pnl_pct") is not None and float(_x["net_closed_pnl_pct"]) <= 0.0:
                _aw.append(min(_bw[_i] * 0.85, _cap))
                _pen_n += 1
            else:
                _aw.append(_bw[_i])
        _aw_sum = sum(_aw) or 1.0
        _aw = [v / _aw_sum for v in _aw]
        _pairs = [
            (_x.get("name_kr", ""), round(_bw[_i] * _q_scale * 100.0, 1), round(_aw[_i] * _q_scale * 100.0, 1))
            for _i, _x in enumerate(_q_lb)
        ]
        _top_up = max(_pairs, key=lambda p: p[2] - p[1]) if _pairs else None
        _top_dn = min(_pairs, key=lambda p: p[2] - p[1]) if _pairs else None
        _chg_bits = []
        if _top_up and _top_up[2] > _top_up[1]:
            _chg_bits.append(f"{_e(_top_up[0])} {_top_up[1]}%→<b>{_top_up[2]}%</b>")
        if _top_dn and _top_dn[2] < _top_dn[1]:
            _chg_bits.append(f"{_e(_top_dn[0])} {_top_dn[1]}%→<b>{_top_dn[2]}%</b>")
        _fp_line = (
            f'<div style="font-size:11.2px;margin-top:4px;color:var(--text-2);">'
            f'<b>마찰 페널티 (0.85x · 상한 6% 시뮬레이션):</b> 적자 <b>{_pen_n}/{len(_q_lb)}개</b> 상한 적용 시 '
            f'{" · ".join(_chg_bits)} (다음 정기 수집부터 실전 자동 반영)</div>'
        )

    return (
        f'<div class="card" id="byFingerCard">'
        f'<div class="card-hdr">'
        f'<h2><span class="sec-num">귀속</span>By finger — 모델별 실전 손익(마찰 차감) &amp; 과적합 방어막</h2>'
        f'<span class="tag-neu" style="font-size:10.5px;">SIMULATION · 실전 마찰 차감</span>'
        f'</div>'
        f'<div class="explain">👉 <b>이 카드 읽는 법:</b> 이론상 수익률에 속지 않도록 <b>왕복 수수료·슬리피지(0.20%)를 매 거래마다 강제 차감한 실전 손익(Net PnL)</b>과 마찰 잠식폭을 분리 검증합니다. 아래 과적합 방어막(CPCV 15폴드 · 보상해킹 방지 · 4대 국면 라우터 · RD-Agent 독립 실험실)은 과거 시험지만 외운 모델의 승격을 원천 차단합니다.</div>'
        f'<div class="subcard" style="margin-bottom:10px;padding:10px 12px;font-size:12px;line-height:1.6;border-left:3px solid var(--accent);">'
        f'{rv_line}{_fp_line}<br>'
        f'<span class="muted" style="font-size:11.2px;">순위 산식: 최근 1년 종합 점수(실전 마찰 -0.20% 차감 누적 손익 + 확률 보정 점수) 기준 · 단순 방향 적중률(%)이 높아도 손익비·마찰 차이로 순위가 달라질 수 있습니다.</span>'
        f'</div>'
        f'<div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div>'
        f'<div class="tbl-wrap">'
        f'<table style="font-size:12px;">'
        f'<tr><th class="nw">#</th><th>모델 / 전략</th><th class="nw">1년 적중</th><th class="nw">모의 거래</th><th class="nw">승률</th><th class="nw">실전 PnL (이론·마찰)</th><th class="nw">실전 판정</th><th class="nw">Best / Worst</th><th class="nw">발언권</th></tr>'
        f'{"".join(rows)}'
        f'</table>'
        f'</div>'
        f'<div class="subcard" style="margin-top:10px;padding:10px 12px;font-size:12px;line-height:1.55;">'
        f'<b>과적합 방어막 (v4.3~4.7 CPCV · 보상해킹 방지 · 4대 국면 라우터 · RD-Agent 실험실)</b><br>'
        f'{ov_txt}<br>'
        f'<span class="muted" style="font-size:11.2px;">오답 회귀 게이트: {gate_txt} · 활성 기각 패턴 <b>{fj_cnt}건</b>{pending_note}</span>'
        f'{rd_html}'
        f'</div>'
        f'<div class="sec-src">출처: AI 리그 자가채점 DB · 과적합 방어막(CPCV 15폴드) · 현실 마찰 검증기 &nbsp;|&nbsp; 기준: {_e(gen_ts)}</div>'
        f'</div>'
    )
