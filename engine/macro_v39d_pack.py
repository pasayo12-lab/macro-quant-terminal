"""
Patch v3.9.3 (v3.9-D) — Official Macro Deep Snapshot Engine
- Pure stdlib + pipeline_utils (zero fake proxies, zero fabricated numbers, short timeouts).
- Generates state/macro_deep_snapshot.json with 3 official modules:
    1) axes_2x2 (#14~15): US 4-Axis Macro Snapshot (성장 · 물가 · 고용 · 유동성)
       - Growth: BEA Real GDP QoQ Ann (DBnomics NIPA-T10101) + BEA Corporate Profits (NIPA-T11200)
       - Inflation: BLS CPI / Core CPI YoY + BEA Core PCE YoY (DBnomics NIPA-T20804)
       - Employment: BLS Unemployment Rate + NFP MoM + Official Sahm Rule calculation
       - Liquidity: NY Fed EFFR, SOFR, ON RRP (accepted $B), SOFR-EFFR spread (bps) + HY OAS from cloud state
    2) spx_vs_eps (#40): Long-term S&P 500 vs EPS log comparison (Robert Shiller archive CSV)
       + BEA Corporate Profits YoY + transparent AI earnings heat diagnosis
    3) yen_carry (#41): Quantitative Yen-Carry Unwind Proxy
       - USD/JPY (Yahoo JPY=X) + US 10Y (Yahoo ^TNX) - Japan 10Y (official MOF jgbcme.csv) + VIX (Yahoo ^VIX)
       - Separates quantitative risk score from SNS rumors
"""

from __future__ import annotations

import csv
import io
import json
import math
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Any

from config import STATE_DIR, TERMINAL_VERSION
from pipeline_utils import load_json_safe, write_json_atomic

OUT_PATH = STATE_DIR / "macro_deep_snapshot.json"
UA = {"User-Agent": f"Mozilla/5.0 (compatible; MacroQuantTerminal/{TERMINAL_VERSION.lstrip('v')})"}


def _http_text(url: str, timeout: float = 6.5) -> str | None:
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read().decode("utf-8", errors="ignore")
    except Exception:
        return None


def _http_json(url: str, timeout: float = 6.5) -> dict | None:
    txt = _http_text(url, timeout=timeout)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception:
        return None


def _fetch_bls_monthly(series_id: str) -> list[dict]:
    j = _http_json(f"https://api.bls.gov/publicAPI/v1/timeseries/data/{series_id}", timeout=6.0)
    raw = (((j or {}).get("Results") or {}).get("series") or [{}])[0].get("data") or []
    rows = []
    for d in raw:
        per = str(d.get("period") or "")
        if len(per) == 3 and per.startswith("M") and per[1:].isdigit():
            m = int(per[1:])
            if 1 <= m <= 12:
                try:
                    val = float(d["value"])
                    yr = int(d["year"])
                    rows.append({"date": f"{yr}-{m:02d}", "year": yr, "month": m, "val": val})
                except Exception:
                    continue
    rows.sort(key=lambda r: (r["year"], r["month"]))
    return rows


def _calc_bls_yoy(rows: list[dict]) -> dict | None:
    if not rows:
        return None
    lookup = {(r["year"], r["month"]): r["val"] for r in rows}
    latest = rows[-1]
    prev_yr = lookup.get((latest["year"] - 1, latest["month"]))
    if prev_yr is None or prev_yr == 0:
        return None
    yoy = ((latest["val"] / prev_yr) - 1.0) * 100.0
    prev_mo = rows[-2] if len(rows) >= 2 else None
    prev_yoy = None
    if prev_mo:
        py2 = lookup.get((prev_mo["year"] - 1, prev_mo["month"]))
        if py2 and py2 != 0:
            prev_yoy = round(((prev_mo["val"] / py2) - 1.0) * 100.0, 2)
    return {
        "yoy_pct": round(yoy, 2),
        "prev_yoy_pct": prev_yoy,
        "date": latest["date"],
    }


def _fetch_dbn_series(url: str) -> list[tuple[str, float]]:
    j = _http_json(url, timeout=7.5)
    docs = ((j or {}).get("series") or {}).get("docs") or []
    if not docs:
        return []
    periods = docs[0].get("period") or []
    values = docs[0].get("value") or []
    pts: list[tuple[str, float]] = []
    for p, v in zip(periods, values):
        if p is None or v is None:
            continue
        try:
            fv = float(v)
            if math.isfinite(fv):
                pts.append((str(p), fv))
        except Exception:
            continue
    return pts


def _fetch_yahoo_closes(ticker: str, rng: str = "6mo") -> list[float]:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(ticker)}?range={rng}&interval=1d"
    j = _http_json(url, timeout=6.0)
    res = (((j or {}).get("chart") or {}).get("result") or [None])[0]
    if not res:
        return []
    raw = ((((res.get("indicators") or {}).get("quote") or [{}])[0]).get("close")) or []
    closes = [float(v) for v in raw if v is not None and math.isfinite(float(v))]
    live = (res.get("meta") or {}).get("regularMarketPrice")
    if live is not None and math.isfinite(float(live)) and closes:
        closes[-1] = float(live)
    return closes


def _fetch_mof_jgb_10y() -> dict:
    txt = _http_text("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv", timeout=6.5)
    if not txt:
        return {"val": None, "chg_prev_bp": None, "date": None, "source": "일본 재무성(MOF) 미수신"}
    lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
    hdr_idx = None
    col_10y = None
    for idx, ln in enumerate(lines[:10]):
        if ln.startswith("Date,") and "10Y" in ln:
            parts = [p.strip() for p in ln.split(",")]
            hdr_idx = idx
            col_10y = parts.index("10Y")
            break
    if hdr_idx is None or col_10y is None:
        return {"val": None, "chg_prev_bp": None, "date": None, "source": "일본 재무성(MOF) 형식 변경"}
    vals: list[tuple[str, float]] = []
    for ln in lines[hdr_idx + 1 :]:
        if not ln.startswith("20"):
            continue
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) <= col_10y or not parts[col_10y]:
            continue
        try:
            vals.append((parts[0], float(parts[col_10y])))
        except Exception:
            continue
    if not vals:
        return {"val": None, "chg_prev_bp": None, "date": None, "source": "일본 재무성(MOF) 데이터 없음"}
    last_dt, last_v = vals[-1]
    base_v = vals[0][1] if len(vals) >= 2 else last_v
    return {
        "val": round(last_v, 3),
        "chg_prev_bp": round((last_v - base_v) * 100.0, 1),
        "date": last_dt.replace("/", "-"),
        "source": "일본 재무성 공식 JGB (jgbcme.csv)",
    }


def _fetch_shiller_spx_eps() -> dict:
    txt = _http_text("https://raw.githubusercontent.com/datasets/s-and-p-500/main/data/data.csv", timeout=7.5)
    if not txt:
        return {"status": "FAILED", "points": []}
    reader = csv.DictReader(io.StringIO(txt))
    all_rows = []
    for row in reader:
        dt = str(row.get("Date") or "").strip()
        if not dt or dt < "2000-01-01":
            continue
        sp_s = (row.get("SP500") or "").strip()
        ep_s = (row.get("Earnings") or "").strip()
        cp_s = (row.get("PE10") or "").strip()
        try:
            sp = float(sp_s) if sp_s else None
            ep = float(ep_s) if ep_s else None
            cape = float(cp_s) if cp_s else None
            if sp is not None and math.isfinite(sp):
                all_rows.append({"date": dt[:7], "sp": sp, "eps": ep, "cape": cape})
        except Exception:
            continue

    valid_eps_rows = [r for r in all_rows if r["eps"] is not None and r["eps"] > 0]
    if not valid_eps_rows or not all_rows:
        return {"status": "FAILED", "points": []}

    base = valid_eps_rows[0]
    latest_px = all_rows[-1]
    latest_ep = valid_eps_rows[-1]
    trailing_pe = round(latest_ep["sp"] / latest_ep["eps"], 1) if latest_ep["eps"] > 0 else None

    # 5-year price vs EPS growth check (60 months before latest EPS row)
    gap_5y_pp = None
    px_5y_pct = None
    eps_5y_pct = None
    if len(valid_eps_rows) >= 61:
        ref5 = valid_eps_rows[-61]
        if ref5["sp"] > 0 and ref5["eps"] > 0:
            px_5y_pct = round(((latest_ep["sp"] / ref5["sp"]) - 1.0) * 100.0, 1)
            eps_5y_pct = round(((latest_ep["eps"] / ref5["eps"]) - 1.0) * 100.0, 1)
            gap_5y_pp = round(px_5y_pct - eps_5y_pct, 1)

    # Sample semi-annual points (Jan / Jul) plus exact latest EPS point
    sampled = []
    for r in valid_eps_rows:
        if r["date"].endswith("-01") or r["date"].endswith("-07") or r is latest_ep:
            sampled.append({
                "date": r["date"],
                "sp_idx": round((r["sp"] / base["sp"]) * 100.0, 1),
                "eps_idx": round((r["eps"] / base["eps"]) * 100.0, 1),
                "sp": round(r["sp"], 1),
                "eps": round(r["eps"], 2),
            })

    return {
        "status": "OK",
        "base_date": base["date"],
        "latest_price_date": latest_px["date"],
        "latest_eps_date": latest_ep["date"],
        "sp500_latest": round(latest_px["sp"], 1),
        "eps_latest": round(latest_ep["eps"], 2),
        "trailing_pe": trailing_pe,
        "cape_latest": round(latest_px["cape"], 1) if latest_px["cape"] is not None else None,
        "px_5y_pct": px_5y_pct,
        "eps_5y_pct": eps_5y_pct,
        "gap_5y_pp": gap_5y_pp,
        "points": sampled,
    }


def _build_axes_2x2(brief: dict) -> dict:
    pulse = ((brief.get("engine1_56asset_ml") or {}).get("macro_pulse")) or {}
    copper_20d = ((pulse.get("구리 선물") or {}).get("chg_20d_pct"))
    hy_now = ((pulse.get("하이일드 신용스프레드") or {}).get("now"))

    # Fetch all 10 independent official endpoints concurrently
    with ThreadPoolExecutor(max_workers=6) as ex:
        f_gdp = ex.submit(_fetch_dbn_series, "https://api.db.nomics.world/v22/series/BEA/NIPA-T10101/A191RL-Q?observations=1&limit=1")
        f_prof = ex.submit(_fetch_dbn_series, "https://api.db.nomics.world/v22/series/BEA/NIPA-T11200/A055RC-Q?observations=1&limit=1")
        f_cpi = ex.submit(_fetch_bls_monthly, "CUSR0000SA0")
        f_ccpi = ex.submit(_fetch_bls_monthly, "CUSR0000SA0L1E")
        f_pce = ex.submit(_fetch_dbn_series, "https://api.db.nomics.world/v22/series/BEA/NIPA-T20804/DPCCRG-M?observations=1&limit=1")
        f_ur = ex.submit(_fetch_bls_monthly, "LNS14000000")
        f_pay = ex.submit(_fetch_bls_monthly, "CES0000000001")
        f_effr = ex.submit(_http_json, "https://markets.newyorkfed.org/api/rates/unsecured/effr/last/2.json", 6.0)
        f_sofr = ex.submit(_http_json, "https://markets.newyorkfed.org/api/rates/secured/sofr/last/2.json", 6.0)
        f_rrp = ex.submit(_http_json, "https://markets.newyorkfed.org/api/rp/reverserepo/propositions/search.json?last=5", 6.0)
        gdp_pts = f_gdp.result()
        prof_pts = f_prof.result()
        cpi_rows = f_cpi.result()
        core_cpi_rows = f_ccpi.result()
        pce_pts = f_pce.result()
        ur_rows = f_ur.result()
        pay_rows = f_pay.result()
        effr_j = f_effr.result()
        sofr_j = f_sofr.result()
        rrp_j = f_rrp.result()

    # 1) Growth — BEA Real GDP QoQ Ann + Corporate Profits
    gdp_now = round(gdp_pts[-1][1], 1) if gdp_pts else None
    gdp_prev = round(gdp_pts[-2][1], 1) if len(gdp_pts) >= 2 else None
    gdp_dt = gdp_pts[-1][0] if gdp_pts else None
    prof_yoy = None
    prof_bil = None
    prof_dt = None
    if len(prof_pts) >= 5 and prof_pts[-5][1] != 0:
        prof_bil = round(prof_pts[-1][1] / 1000.0, 0)  # millions -> billions
        prof_yoy = round(((prof_pts[-1][1] / prof_pts[-5][1]) - 1.0) * 100.0, 1)
        prof_dt = prof_pts[-1][0]
    if gdp_now is None:
        g_status, g_tone = "미수신", "neu"
        g_note = "BEA 공식 GDP 응답 대기 중입니다."
    elif gdp_now >= 2.0 and (prof_yoy is None or prof_yoy >= 0):
        g_status, g_tone = "🟢 견조한 확장", "up"
        g_note = "실질 성장과 기업이익이 동시에 버티고 있는 구간입니다."
    elif gdp_now >= 0.5:
        g_status, g_tone = "🟡 완만한 둔화", "neu"
        g_note = "플러스는 유지 중이나 성장 탄력은 식는 구간입니다."
    else:
        g_status, g_tone = "🔴 성장 위축 경계", "dn"
        g_note = "실질 성장률이 크게 낮아져 침체 여부를 점검할 자리입니다."

    # 2) Inflation — BLS CPI/Core CPI + BEA Core PCE
    cpi_yoy = _calc_bls_yoy(cpi_rows)
    core_cpi_yoy = _calc_bls_yoy(core_cpi_rows)
    core_pce_yoy = None
    core_pce_dt = None
    if len(pce_pts) >= 13 and pce_pts[-13][1] != 0:
        core_pce_yoy = round(((pce_pts[-1][1] / pce_pts[-13][1]) - 1.0) * 100.0, 2)
        core_pce_dt = pce_pts[-1][0]
    inf_ref = core_pce_yoy if core_pce_yoy is not None else (cpi_yoy["yoy_pct"] if cpi_yoy else None)
    if inf_ref is None:
        i_status, i_tone = "미수신", "neu"
        i_note = "BLS·BEA 물가 공식 데이터 응답 대기 중입니다."
    elif inf_ref <= 2.5:
        i_status, i_tone = "🟢 목표 근접 안정", "up"
        i_note = "물가가 연준 목표(2%) 부근에 안착해 금리 부담이 덜한 구간입니다."
    elif inf_ref <= 3.3:
        i_status, i_tone = "🟡 끈적한 물가", "neu"
        i_note = "물가 둔화가 느려 금리 인하 기대가 흔들릴 수 있는 자리입니다."
    else:
        i_status, i_tone = "🔴 재자극 경계", "dn"
        i_note = "물가 압력이 높아 고금리 장기화 부담을 점검할 구간입니다."

    # 3) Employment — BLS UNRATE + NFP + Sahm Rule
    ur_now = round(ur_rows[-1]["val"], 1) if ur_rows else None
    ur_dt = ur_rows[-1]["date"] if ur_rows else None
    nfp_mom_k = round(pay_rows[-1]["val"] - pay_rows[-2]["val"]) if len(pay_rows) >= 2 else None
    nfp_dt = pay_rows[-1]["date"] if pay_rows else None
    sahm_val = None
    if len(ur_rows) >= 15:
        ma3 = [
            (ur_rows[i]["val"] + ur_rows[i - 1]["val"] + ur_rows[i - 2]["val"]) / 3.0
            for i in range(2, len(ur_rows))
        ]
        cur_ma3 = ma3[-1]
        min_12m = min(ma3[-13:-1]) if len(ma3) >= 13 else min(ma3[:-1])
        sahm_val = round(cur_ma3 - min_12m, 2)
    if ur_now is None and nfp_mom_k is None:
        e_status, e_tone = "미수신", "neu"
        e_note = "BLS 고용 공식 데이터 응답 대기 중입니다."
    elif (sahm_val is not None and sahm_val >= 0.50):
        e_status, e_tone = "🔴 침체 신호(삼룰 경보)", "dn"
        e_note = "실업률 3개월 평균 상승 폭(삼룰)이 0.50%p 이상으로 방어 점검이 필요한 구간입니다."
    elif (nfp_mom_k is not None and nfp_mom_k < 0) or (sahm_val is not None and sahm_val >= 0.30) or (ur_now is not None and ur_now >= 4.5):
        e_status, e_tone = "🟡 고용 둔화 · 주시", "neu"
        e_note = "삼룰(0.50%p)은 아직 아래이나 월간 고용이나 실업률 흐름이 식고 있어 확인이 필요한 구간입니다."
    else:
        e_status, e_tone = "🟢 골디락스 안정", "up"
        e_note = "고용이 무너지지 않으면서 물가 자극도 제한적인 편입니다."

    # 4) Liquidity — NY Fed EFFR, SOFR, ON RRP + HY OAS
    effr_ref = ((effr_j or {}).get("refRates") or [None])[0]
    sofr_ref = ((sofr_j or {}).get("refRates") or [None])[0]
    effr_now = round(float(effr_ref["percentRate"]), 2) if effr_ref and effr_ref.get("percentRate") is not None else None
    effr_dt = str(effr_ref.get("effectiveDate") or "")[:10] if effr_ref else None
    sofr_now = round(float(sofr_ref["percentRate"]), 2) if sofr_ref and sofr_ref.get("percentRate") is not None else None
    sofr_effr_bp = round((sofr_now - effr_now) * 100.0, 1) if (sofr_now is not None and effr_now is not None) else None

    rrp_ops = [
        op for op in (((rrp_j or {}).get("repo") or {}).get("operations") or [])
        if str(op.get("operationType") or "").lower().startswith("reverse repo")
        and op.get("totalAmtAccepted") is not None
    ]
    rrp_ops.sort(key=lambda x: str(x.get("operationDate") or ""))
    rrp_bil = round(float(rrp_ops[-1]["totalAmtAccepted"]) / 1e9, 2) if rrp_ops else None
    rrp_dt = str(rrp_ops[-1].get("operationDate") or "")[:10] if rrp_ops else None

    if effr_now is None and sofr_now is None:
        l_status, l_tone = "미수신", "neu"
        l_note = "뉴욕 연은 공식 금리·유동성 데이터 응답 대기 중입니다."
    elif (sofr_effr_bp is not None and sofr_effr_bp >= 15) or (hy_now is not None and float(hy_now) >= 5.0):
        l_status, l_tone = "🔴 단기 자금 경색 경계", "dn"
        l_note = "단기자금 금리 스프레드나 신용스프레드가 벌어져 유동성 긴장을 점검해야 합니다."
    elif (sofr_effr_bp is not None and sofr_effr_bp >= 8) or (hy_now is not None and float(hy_now) >= 4.0):
        l_status, l_tone = "🟡 유동성 숨고르기", "neu"
        l_note = "급한 위기는 아니지만 역레포 잔액과 단기금리 튀김을 살필 구간입니다."
    else:
        l_status, l_tone = "🟢 단기자금 안정", "up"
        l_note = "SOFR-EFFR 격차와 신용스프레드가 차분해 유동성 마찰이 낮습니다."

    return {
        "growth": {
            "title": "성장 · 기업이익",
            "status": g_status,
            "tone": g_tone,
            "note": g_note,
            "metrics": [
                {"label": "실질 GDP (전기비 연율)", "value": f"{gdp_now:+.1f}%" if gdp_now is not None else "미수신", "sub": f"직전 {gdp_prev:+.1f}% ({gdp_dt})" if (gdp_prev is not None and gdp_dt) else (gdp_dt or "BEA")},
                {"label": "법인 기업이익 (YoY)", "value": f"{prof_yoy:+.1f}%" if prof_yoy is not None else "미수신", "sub": f"${prof_bil:,.0f}B ({prof_dt})" if (prof_bil is not None and prof_dt) else "BEA NIPA"},
                {"label": "구리 20일 변화", "value": f"{float(copper_20d):+.2f}%" if copper_20d is not None else "미수신", "sub": "실물 경기 교차 확인"},
            ],
            "source": "BEA (DBnomics NIPA-T10101 · T11200) · Yahoo HG=F",
        },
        "inflation": {
            "title": "물가 (인플레이션)",
            "status": i_status,
            "tone": i_tone,
            "note": i_note,
            "metrics": [
                {"label": "CPI (YoY)", "value": f"{cpi_yoy['yoy_pct']:.2f}%" if cpi_yoy else "미수신", "sub": f"근원 {core_cpi_yoy['yoy_pct']:.2f}% ({cpi_yoy['date']})" if (cpi_yoy and core_cpi_yoy) else "BLS"},
                {"label": "근원 PCE (연준 선호)", "value": f"{core_pce_yoy:.2f}%" if core_pce_yoy is not None else "미수신", "sub": core_pce_dt or "BEA NIPA-T20804"},
            ],
            "source": "BLS 공식 API (CPI/Core) · BEA (DBnomics Core PCE)",
        },
        "employment": {
            "title": "고용 · 침체 방아쇠",
            "status": e_status,
            "tone": e_tone,
            "note": e_note,
            "metrics": [
                {"label": "실업률 (UNRATE)", "value": f"{ur_now:.1f}%" if ur_now is not None else "미수신", "sub": ur_dt or "BLS"},
                {"label": "비농업 고용 (MoM)", "value": f"{nfp_mom_k:+,d}K" if nfp_mom_k is not None else "미수신", "sub": nfp_dt or "BLS PAYEMS"},
                {"label": "삼룰 (Sahm Rule)", "value": f"{sahm_val:+.2f}%p" if sahm_val is not None else "미수신", "sub": "0.50%p 이상 침체 경보"},
            ],
            "source": "BLS 공식 API (LNS14000000 · CES0000000001)",
        },
        "liquidity": {
            "title": "유동성 · 자금 압박",
            "status": l_status,
            "tone": l_tone,
            "note": l_note,
            "metrics": [
                {"label": "EFFR / SOFR", "value": f"{effr_now:.2f}% / {sofr_now:.2f}%" if (effr_now is not None and sofr_now is not None) else "미수신", "sub": f"격차 {sofr_effr_bp:+.1f}bp ({effr_dt})" if sofr_effr_bp is not None else "NY Fed"},
                {"label": "역레포 (ON RRP)", "value": f"${rrp_bil:.2f}B" if rrp_bil is not None else "미수신", "sub": rrp_dt or "NY Fed"},
                {"label": "하이일드 스프레드", "value": f"{float(hy_now):.2f}%" if hy_now is not None else "미수신", "sub": "4.0%↑ 경계 · 5.0%↑ 위험"},
            ],
            "source": "NY Fed 공식 API (EFFR · SOFR · ON RRP) · FRED/HY대체",
        },
        "_prof_yoy": prof_yoy,
    }


def _build_yen_carry() -> dict:
    with ThreadPoolExecutor(max_workers=4) as ex:
        f_jpy = ex.submit(_fetch_yahoo_closes, "JPY=X", "6mo")
        f_tnx = ex.submit(_fetch_yahoo_closes, "^TNX", "3mo")
        f_vix = ex.submit(_fetch_yahoo_closes, "^VIX", "3mo")
        f_jp10 = ex.submit(_fetch_mof_jgb_10y)
        jpy = f_jpy.result()
        tnx = f_tnx.result()
        vix = f_vix.result()
        jp10 = f_jp10.result()

    jpy_now = round(jpy[-1], 2) if jpy else None
    jpy_5d = round(((jpy[-1] / jpy[-6]) - 1.0) * 100.0, 2) if len(jpy) >= 6 else None
    jpy_20d = round(((jpy[-1] / jpy[-21]) - 1.0) * 100.0, 2) if len(jpy) >= 21 else None
    jpy_ma20 = (sum(jpy[-20:]) / 20.0) if len(jpy) >= 20 else None
    jpy_dist_ma20 = round(((jpy_now / jpy_ma20) - 1.0) * 100.0, 2) if (jpy_now and jpy_ma20) else None

    us10_now = round(tnx[-1], 2) if tnx else None
    us10_20d_bp = round((tnx[-1] - tnx[-21]) * 100.0, 1) if len(tnx) >= 21 else None
    vix_now = round(vix[-1], 2) if vix else None
    vix_5d = round(((vix[-1] / vix[-6]) - 1.0) * 100.0, 2) if len(vix) >= 6 else None

    jp10_now = jp10.get("val")
    spread = round(us10_now - jp10_now, 2) if (us10_now is not None and jp10_now is not None) else None

    # Quantitative risk score (0~100): yen surge (negative USD/JPY chg) + narrow US-JP spread + elevated VIX
    score = 15.0
    if jpy_5d is not None and jpy_5d < 0:
        score += min(35.0, abs(jpy_5d) * 9.0)
    if jpy_20d is not None and jpy_20d < 0:
        score += min(20.0, abs(jpy_20d) * 3.5)
    if spread is not None:
        if spread < 1.8:
            score += 28.0
        elif spread < 2.3:
            score += 18.0
        elif spread < 2.8:
            score += 8.0
    if vix_now is not None:
        if vix_now >= 28:
            score += 25.0
        elif vix_now >= 22:
            score += 14.0
        elif vix_now >= 18:
            score += 5.0
    score = int(round(max(0.0, min(100.0, score))))

    if score >= 65:
        badge, tone = "🔴 청산 압력 경고", "dn"
        note = "엔화 급강세·금리차 축소·변동성 상승이 겹쳤습니다. SNS 루머와 별개로 공식 수치가 긴장을 가리키는 구간입니다."
    elif score >= 40:
        badge, tone = "🟡 경계 · 점검", "neu"
        note = "미-일 금리차나 엔화 변동성 중 일부가 예민해졌습니다. 급격한 엔고(USD/JPY 하락) 재발 여부를 살필 자리입니다."
    else:
        badge, tone = "🟢 안정 구간", "up"
        note = "엔화 급등이나 급격한 금리차 축소 신호는 낮습니다. SNS의 '엔캐리 폭락설'은 노이즈게이트로 분리해 확인하세요."

    return {
        "status": "OK" if (jpy_now is not None or us10_now is not None) else "FAILED",
        "risk_score": score,
        "badge": badge,
        "tone": tone,
        "note": note,
        "usd_jpy": {"now": jpy_now, "chg_5d_pct": jpy_5d, "chg_20d_pct": jpy_20d, "dist_ma20_pct": jpy_dist_ma20},
        "us_10y": {"now": us10_now, "chg_20d_bp": us10_20d_bp},
        "jp_10y": jp10,
        "us_jp_spread_10y": spread,
        "vix": {"now": vix_now, "chg_5d_pct": vix_5d},
        "source": "Yahoo Finance (JPY=X · ^TNX · ^VIX) · 일본 재무성 공식 JGB",
    }


def run_macro_v39d_pack() -> dict[str, Any]:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    brief = load_json_safe(STATE_DIR / "daily_briefing.json", default={})
    prev = load_json_safe(OUT_PATH, default={}) or {}

    with ThreadPoolExecutor(max_workers=3) as ex:
        f_axes = ex.submit(_build_axes_2x2, brief)
        f_spx = ex.submit(_fetch_shiller_spx_eps)
        f_yen = ex.submit(_build_yen_carry)
        axes = f_axes.result()
        spx = f_spx.result()
        yen = f_yen.result()

    prof_yoy = axes.pop("_prof_yoy", None)

    prev_axes = prev.get("axes_2x2") or {}
    for k in ("growth", "inflation", "employment", "liquidity"):
        if axes.get(k, {}).get("status") == "미수신" and prev_axes.get(k, {}).get("status") not in (None, "미수신"):
            preserved = dict(prev_axes[k])
            preserved["stale_preserved"] = True
            axes[k] = preserved

    if spx.get("status") != "OK" and (prev.get("spx_vs_eps") or {}).get("status") == "OK":
        spx = dict(prev["spx_vs_eps"])
        spx["stale_preserved"] = True
    else:
        spx["bea_corp_profits_yoy_pct"] = prof_yoy
        if spx.get("status") == "OK":
            cape = spx.get("cape_latest")
            gap = spx.get("gap_5y_pp")
            if (cape is not None and cape >= 34.0) or (gap is not None and gap >= 25.0):
                spx["heat_badge"] = "🔴 멀티플 과열 경계"
                spx["heat_tone"] = "dn"
                spx["heat_note"] = "이익도 늘었지만 주가·기대감(CAPE/멀티플)이 더 빠르게 높아진 구간입니다. 실적 가이던스 꺾임에 민감한 자리입니다."
            elif (cape is not None and cape >= 28.0) and (prof_yoy is not None and prof_yoy > 0):
                spx["heat_badge"] = "🟡 이익 동반 · 밸류 부담"
                spx["heat_tone"] = "neu"
                spx["heat_note"] = "기업 이익이 주가를 뒷받침 중이나 과거 평균보다 가격대(밸류)가 높습니다. 이익 성장 속도 유지가 핵심입니다."
            else:
                spx["heat_badge"] = "🟢 이익 기반 정상 구간"
                spx["heat_tone"] = "up"
                spx["heat_note"] = "주가와 기업 이익 곡선이 크게 어긋나지 않는 차분한 구간입니다."
        else:
            spx["heat_badge"] = "미수신"
            spx["heat_tone"] = "neu"
            spx["heat_note"] = "Shiller 공식 S&P500·EPS CSV 응답 대기 중입니다."

    if yen.get("status") != "OK" and (prev.get("yen_carry") or {}).get("status") == "OK":
        yen = dict(prev["yen_carry"])
        yen["stale_preserved"] = True

    out = {
        "schema_version": "1.0",
        "patch_version": TERMINAL_VERSION,
        "status": "OK",
        "generated_at_kst": ts,
        "axes_2x2": axes,
        "spx_vs_eps": spx,
        "yen_carry": yen,
    }
    write_json_atomic(OUT_PATH, out)
    print(
        f"[MACRO {TERMINAL_VERSION}] 4-Axis={axes['growth']['status']}/{axes['inflation']['status']}/{axes['employment']['status']}/{axes['liquidity']['status']} "
        f"| SPX_EPS={spx.get('status')}(CAPE={spx.get('cape_latest')}) "
        f"| YenCarry={yen.get('risk_score')}/100({yen.get('badge')})",
        flush=True,
    )
    return out


if __name__ == "__main__":
    run_macro_v39d_pack()
