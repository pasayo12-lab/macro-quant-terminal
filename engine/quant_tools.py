"""
Patch v1.6 — Quant TOOLS & Auto Market One-Line Commentary ("한줄시황 + 퀀트 TOOLS + 스파크라인")
- Independent modular engine (zero changes to core ML / 66-yr / 40-yr engines).
- Computes from live Yahoo Finance + local market_data.parquet:
    1) 오늘의 미장 자동 한줄시황 (Headline + Major Indices + 3-bullet Catalyst/Technical Summary)
    2) Coppock Curve (S&P 500 long-term monthly bottom detector: 10M WMA of 14M ROC + 11M ROC)
    3) Fear & Greed Thermometer (0~100 composite: VIX + 125D Momentum + 52W DD + Credit)
    4) S&P 500 Futures Basis (ES=F vs ^GSPC spread)
    5) VIX Term Structure (^VIX / ^VIX3M + ^VXN Nasdaq VIX)
    6) 20-Day Mini Sparkline arrays for the 7 Macro Pulse indicators
- Saves to state/quant_tools.json.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from typing import Dict, List, Optional
import warnings

import numpy as np
import pandas as pd
import yfinance as yf

from config import DATA_DIR, STATE_DIR

warnings.filterwarnings("ignore")

TOOLS_PATH = STATE_DIR / "quant_tools.json"


def _fetch_hist(tk: str, period: str = "1y", interval: str = "1d") -> Optional[pd.Series]:
    try:
        df = yf.Ticker(tk).history(period=period, interval=interval, auto_adjust=True)
        if df is not None and not df.empty and "Close" in df.columns:
            s = df["Close"].dropna()
            if len(s) >= 2:
                return s
    except Exception:
        pass
    return None


def _fetch_fast_price(tk: str) -> Optional[float]:
    try:
        p = yf.Ticker(tk).fast_info.get("lastPrice")
        if p is not None and np.isfinite(float(p)) and float(p) > 0:
            return float(p)
    except Exception:
        pass
    return None


def _compute_coppock_spx(spx_monthly: pd.Series) -> Dict:
    """Classic Edwin Coppock Curve: 10-month WMA of (14-month ROC + 11-month ROC)."""
    if spx_monthly is None or len(spx_monthly) < 28:
        return {"status": "FAILED", "value": None, "signal_kr": "❌ 데이터 부족", "badge": "❌ 실패"}
    roc14 = (spx_monthly / spx_monthly.shift(14) - 1.0) * 100.0
    roc11 = (spx_monthly / spx_monthly.shift(11) - 1.0) * 100.0
    raw = (roc14 + roc11).dropna()
    weights = np.arange(1, 11, dtype=float)
    wma = raw.rolling(10).apply(lambda x: float(np.dot(x, weights) / weights.sum()), raw=True).dropna()
    if len(wma) < 2:
        return {"status": "FAILED", "value": None, "signal_kr": "❌ 데이터 부족", "badge": "❌ 실패"}

    now_v = round(float(wma.iloc[-1]), 2)
    prev_v = round(float(wma.iloc[-2]), 2)
    diff = round(now_v - prev_v, 2)

    if now_v < 0 and diff > 0:
        badge = "🚨 대바닥 반전 신호!"
        sig = f"0선 아래({now_v})에서 상승 반전({diff:+.2f}) — 역사적 장기 대바닥 매수 구간"
    elif now_v >= 0 and diff >= 0:
        badge = "🟢 장기 강세 유지"
        sig = f"0선 위({now_v}) 상승 흐름({diff:+.2f}) — 중장기 상승 추세 건강"
    elif now_v >= 0 and diff < 0:
        badge = "🟡 상승 탄력 둔화"
        sig = f"0선 위({now_v})이나 기울기 둔화({diff:+.2f}) — 고점 숨 고르기 구간"
    else:
        badge = "🔴 장기 조정 진행"
        sig = f"0선 아래({now_v}) 하락 지속({diff:+.2f}) — 바닥 확인까지 분할 대기"

    return {
        "status": "OK",
        "value": now_v,
        "prev_value": prev_v,
        "delta": diff,
        "badge": badge,
        "signal_kr": sig,
        "series_24m": [round(float(x), 2) for x in wma.iloc[-24:].tolist()],
    }


def _compute_fear_greed(spx: pd.Series, vix: pd.Series, hyg: pd.Series, ief: pd.Series) -> Dict:
    """4-Factor Quantitative Fear & Greed Index (0 = Extreme Fear, 100 = Extreme Greed)."""
    scores = []
    # 1. VIX Score (VIX 12 -> 90, VIX 20 -> 50, VIX 35 -> 10)
    if vix is not None and len(vix) >= 5:
        v_now = float(vix.iloc[-1])
        s_vix = float(np.clip(100.0 - (v_now - 10.0) * 3.2, 5.0, 95.0))
        scores.append(s_vix)
    # 2. S&P 500 125-day Momentum
    if spx is not None and len(spx) >= 130:
        ma125 = float(spx.rolling(125).mean().iloc[-1])
        dist = (float(spx.iloc[-1]) / ma125 - 1.0) * 100.0
        s_mom = float(np.clip(50.0 + dist * 4.5, 5.0, 95.0))
        scores.append(s_mom)
    # 3. 52-Week High Drawdown
    if spx is not None and len(spx) >= 60:
        dd = (float(spx.iloc[-1]) / float(spx.max()) - 1.0) * 100.0
        s_dd = float(np.clip(85.0 + dd * 4.0, 5.0, 95.0))
        scores.append(s_dd)
    # 4. Safe-Haven vs Junk Demand (HYG / IEF 20D relative momentum)
    if hyg is not None and ief is not None and len(hyg) >= 25 and len(ief) >= 25:
        rel_hy = (float(hyg.iloc[-1]) / float(hyg.iloc[-21]) - 1.0) * 100.0
        rel_tr = (float(ief.iloc[-1]) / float(ief.iloc[-21]) - 1.0) * 100.0
        s_cred = float(np.clip(50.0 + (rel_hy - rel_tr) * 12.0, 5.0, 95.0))
        scores.append(s_cred)

    if not scores:
        return {"status": "FAILED", "score": None, "badge": "❌ 실패", "signal_kr": "데이터 부족"}

    fgi = round(float(np.mean(scores)), 1)
    if fgi <= 25:
        badge, sig = "🚨 극단적 공포 (세일)", f"{fgi}점 — 대중이 공포에 던지는 구간 (역발상 분할 매수 유리)"
    elif fgi <= 45:
        badge, sig = "🟠 공포 구간", f"{fgi}점 — 투자 심리 위축, 바닥 다지기 탐색 구간"
    elif fgi <= 55:
        badge, sig = "🟡 중립 구간", f"{fgi}점 — 공포와 탐욕이 팽팽한 눈치보기 장세"
    elif fgi <= 75:
        badge, sig = "🟢 탐욕 (강세)", f"{fgi}점 — 매수 심리 우세, 추세 유지 구간"
    else:
        badge, sig = "🔴 극단적 탐욕 (과열)", f"{fgi}점 — 단기 과열 경계, 추격 매수 자제"

    return {"status": "OK", "score": fgi, "badge": badge, "signal_kr": sig}


def build_quant_tools() -> Dict:
    fetched_ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")

    # Fetch needed series in parallel (~2s)
    specs = {
        "DJI": ("^DJI", "3mo", "1d"),
        "IXIC": ("^IXIC", "1y", "1d"),
        "GSPC": ("^GSPC", "1y", "1d"),
        "GSPC_M": ("^GSPC", "5y", "1mo"),
        "ES": ("ES=F", "1mo", "1d"),
        "SOXX": ("SOXX", "3mo", "1d"),
        "TNX": ("^TNX", "1mo", "1d"),
        "DXY": ("DX-Y.NYB", "1mo", "1d"),
        "WTI": ("CL=F", "1mo", "1d"),
        "VIX": ("^VIX", "3mo", "1d"),
        "VIX3M": ("^VIX3M", "3mo", "1d"),
        "VXN": ("^VXN", "3mo", "1d"),
        "HYG": ("HYG", "3mo", "1d"),
        "IEF": ("IEF", "3mo", "1d"),
    }
    hist: Dict[str, Optional[pd.Series]] = {}
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {k: ex.submit(_fetch_hist, tk, p, iv) for k, (tk, p, iv) in specs.items()}
        for k, f in futs.items():
            hist[k] = f.result()

    # Helper for last close & 1D % change
    def _last_chg(key: str):
        s = hist.get(key)
        if s is None or len(s) < 2:
            return None, None
        now_v = float(s.iloc[-1])
        prev_v = float(s.iloc[-2])
        pct = ((now_v / prev_v) - 1.0) * 100.0 if prev_v != 0 else 0.0
        return round(now_v, 2), round(pct, 2)

    dji_v, dji_p = _last_chg("DJI")
    ixic_v, ixic_p = _last_chg("IXIC")
    gspc_v, gspc_p = _last_chg("GSPC")
    soxx_v, soxx_p = _last_chg("SOXX")
    tnx_v, _ = _last_chg("TNX")
    tnx_bp = round((float(hist["TNX"].iloc[-1]) - float(hist["TNX"].iloc[-2])) * 100, 1) if (hist.get("TNX") is not None and len(hist["TNX"]) >= 2) else 0.0
    dxy_v, dxy_p = _last_chg("DXY")
    wti_v, wti_p = _last_chg("WTI")
    vix_v, vix_p = _last_chg("VIX")

    as_of_date = str(hist["GSPC"].index[-1].date()) if hist.get("GSPC") is not None else datetime.now().strftime("%Y-%m-%d")

    # 1) Auto One-Line Market Commentary (한줄시황)
    bullets = []
    # Headline logic
    if gspc_p is not None and ixic_p is not None:
        if soxx_p is not None and soxx_p <= -2.5:
            headline = f"[{as_of_date}] 반도체({soxx_p:+.2f}%) 급락 여파에 나스닥({ixic_p:+.2f}%)·S&P500({gspc_p:+.2f}%) 약세 마감"
        elif soxx_p is not None and soxx_p >= 2.5:
            headline = f"[{as_of_date}] 반도체({soxx_p:+.2f}%) 강세 주도로 나스닥({ixic_p:+.2f}%)·S&P500({gspc_p:+.2f}%) 상승 마감"
        elif gspc_p >= 0.7 and ixic_p >= 0.7:
            headline = f"[{as_of_date}] 위험선호 회복에 미 3대 지수 동반 강세 (S&P500 {gspc_p:+.2f}% · 나스닥 {ixic_p:+.2f}%)"
        elif gspc_p <= -0.7 or ixic_p <= -0.7:
            headline = f"[{as_of_date}] 경계심 확대에 기술주 중심 조정 (나스닥 {ixic_p:+.2f}% · S&P500 {gspc_p:+.2f}%)"
        else:
            headline = f"[{as_of_date}] 뚜렷한 방향성 탐색 속 혼조·숨 고르기 마감 (S&P500 {gspc_p:+.2f}% · 나스닥 {ixic_p:+.2f}%)"
    else:
        headline = f"[{as_of_date}] 미국 증시 마감 요약 (일부 지수 지연)"

    # Bullet 1: Indices & Semis
    if soxx_p is not None and ixic_p is not None:
        bullets.append(
            f"<b>지수·반도체:</b> S&P500 <b>{gspc_v:,.2f} ({gspc_p:+.2f}%)</b>, 나스닥 <b>{ixic_v:,.2f} ({ixic_p:+.2f}%)</b>, 다우 <b>{dji_v:,.2f} ({dji_p:+.2f}%)</b> 마감. 반도체 ETF(SOXX)는 <b>{soxx_p:+.2f}%</b> 기록."
        )
    # Bullet 2: Rates, Oil, Dollar
    if tnx_v is not None and wti_v is not None and dxy_v is not None:
        bp_txt = f"{tnx_bp:+.1f}bp" if abs(tnx_bp) >= 0.5 else "보합"
        bullets.append(
            f"<b>금리·유가·달러:</b> 미국 10년물 국채금리 <b>{tnx_v:.2f}% ({bp_txt})</b>, WTI 원유 <b>${wti_v:.2f} ({wti_p:+.2f}%)</b>, 달러 인덱스 <b>{dxy_v:.2f} ({dxy_p:+.2f}%)</b>."
        )
    # Bullet 3: Technical MA50 / MA200 & VIX
    if hist.get("IXIC") is not None and len(hist["IXIC"]) >= 200 and vix_v is not None:
        ix_s = hist["IXIC"]
        ma50 = float(ix_s.rolling(50).mean().iloc[-1])
        ma200 = float(ix_s.rolling(200).mean().iloc[-1])
        ix_now = float(ix_s.iloc[-1])
        pos50 = "50일선 상회" if ix_now >= ma50 else "50일선 하회(단기 저항)"
        pos200 = "200일선 상회(장기 상승권)" if ix_now >= ma200 else "200일선 하회(장기 침체 주의)"
        bullets.append(
            f"<b>기술적 위치·공포:</b> 나스닥은 <b>{pos50} · {pos200}</b> 상태이며, 공포지수(VIX)는 <b>{vix_v:.2f} ({vix_p:+.2f}%)</b>로 마감."
        )

    # 2) Coppock Curve
    coppock = _compute_coppock_spx(hist.get("GSPC_M"))

    # 3) Fear & Greed Thermometer
    fgi = _compute_fear_greed(hist.get("GSPC"), hist.get("VIX"), hist.get("HYG"), hist.get("IEF"))

    # 4) S&P 500 Futures Basis (ES=F - ^GSPC)
    es_now = _fetch_fast_price("ES=F") or (float(hist["ES"].iloc[-1]) if hist.get("ES") is not None else None)
    spx_now = _fetch_fast_price("^GSPC") or gspc_v
    if es_now is not None and spx_now is not None and spx_now > 0:
        basis_pt = round(es_now - spx_now, 2)
        basis_pct = round((basis_pt / spx_now) * 100.0, 2)
        if basis_pt >= 0:
            b_badge = "🟢 정상 콘탱고"
            b_sig = f"선물이 현물보다 {basis_pt:+.2f}pt({basis_pct:+.2f}%) 높음 — 기관 투매 없는 정상 시장"
        else:
            b_badge = "🔴 백워데이션 경계"
            b_sig = f"선물이 현물보다 {basis_pt:+.2f}pt({basis_pct:+.2f}%) 낮음 — 기관 방어·헤지 매도 압력 주의"
        es_basis = {"status": "OK", "es": round(es_now, 2), "spx": round(spx_now, 2), "basis_pt": basis_pt, "basis_pct": basis_pct, "badge": b_badge, "signal_kr": b_sig}
    else:
        es_basis = {"status": "FAILED", "basis_pt": None, "badge": "❌ 실패", "signal_kr": "선물/현물 수집 실패"}

    # 5) VIX Term Structure (^VIX / ^VIX3M + ^VXN)
    vix3m_v, _ = _last_chg("VIX3M")
    vxn_v, _ = _last_chg("VXN")
    if vix_v is not None and vix3m_v is not None and vix3m_v > 0:
        ratio = round(vix_v / vix3m_v, 3)
        if ratio >= 1.0:
            vt_badge = "🚨 공포 역전 (투매 끝물!)"
            vt_sig = f"VIX/VIX3M = {ratio} (1.0 돌파) — 단기 투매가 극에 달한 역사적 바닥 임박 신호"
        elif ratio >= 0.90:
            vt_badge = "🟡 단기 긴장 상승"
            vt_sig = f"VIX/VIX3M = {ratio} (나스닥 VXN {vxn_v or '-'}) — 변동성 경계 구간"
        else:
            vt_badge = "🟢 평온 (정상 구조)"
            vt_sig = f"VIX/VIX3M = {ratio} (나스닥 VXN {vxn_v or '-'}) — 공포 역전 없는 안정적 시장"
        vix_term = {"status": "OK", "vix": vix_v, "vix3m": vix3m_v, "vxn": vxn_v, "ratio": ratio, "badge": vt_badge, "signal_kr": vt_sig}
    else:
        vix_term = {"status": "FAILED", "ratio": None, "badge": "❌ 실패", "signal_kr": "VIX3M 수집 실패"}

    # 6) 20-Day Mini Sparklines from market_data.parquet
    sparklines: Dict[str, List[float]] = {}
    mkt_path = DATA_DIR / "market_data.parquet"
    if mkt_path.exists():
        try:
            df_m = pd.read_parquet(mkt_path)
            col_map = {
                "VIX 공포지수": "VIX",
                "하이일드 신용스프레드": "FRED_HY_OAS",
                "달러 인덱스": "USD_DXY",
                "미국 10년물 금리": "FRED_DGS10",
                "구리 선물": "COPPER",
                "WTI 원유": "WTI_OIL",
                "금 선물": "GOLD",
            }
            for kr_name, col in col_map.items():
                if col in df_m.columns:
                    vals = df_m[col].dropna().iloc[-20:].tolist()
                    if len(vals) >= 5:
                        sparklines[kr_name] = [round(float(x), 3) for x in vals]
        except Exception:
            pass

    out = {
        "patch_version": "v1.6",
        "status": "OK",
        "fetched_at": fetched_ts,
        "as_of_date": as_of_date,
        "one_line_commentary": {
            "headline": headline,
            "metrics": {
                "dji": dji_v, "dji_pct": dji_p,
                "ixic": ixic_v, "ixic_pct": ixic_p,
                "gspc": gspc_v, "gspc_pct": gspc_p,
                "soxx": soxx_v, "soxx_pct": soxx_p,
                "tnx": tnx_v, "tnx_bp": tnx_bp,
                "dxy": dxy_v, "dxy_pct": dxy_p,
            },
            "bullets": bullets,
        },
        "tools": {
            "coppock_spx": coppock,
            "fear_greed": fgi,
            "es_basis": es_basis,
            "vix_term": vix_term,
        },
        "sparklines": sparklines,
    }
    TOOLS_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[QUANT TOOLS v1.6] {headline}", flush=True)
    print(f"  Coppock={coppock.get('value')} | FGI={fgi.get('score')} | ES_Basis={es_basis.get('basis_pt')} | VIX/3M={vix_term.get('ratio')}", flush=True)
    return out


if __name__ == "__main__":
    build_quant_tools()
