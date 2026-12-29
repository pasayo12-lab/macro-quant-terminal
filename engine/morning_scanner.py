"""
v4.4.0 — Post-Close Automatic Anomaly Scanner (#67 반자동 징검다리 · 웹 아침 체크리스트)
- Scans all 26 core KR/US tickers from docs/static_api/watchlist.json + macro sentiment/noise state
  in <0.1s with zero extra network calls.
- Detects objective anomalies:
    1) Abnormal volume spike (vol_ratio >= 1.6x)
    2) Oversold / deep-drawdown extreme (RSI <= 35 or DD <= -25% & RSI <= 42)
    3) Short-term overbought extreme (RSI >= 72 or vs MA20 >= +12%)
    4) Sharp daily move (|ret| >= 3.5%) or favorable timing zone (score >= 68)
- Strictly Read-Only non-advisory "날씨·자리 브리핑" tone (Principle 4; Telegram push parked in drawer).
- Writes atomically to state/morning_scan.json.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import PROJECT_DIR, STATE_DIR, TERMINAL_VERSION  # noqa: E402
from pipeline_utils import load_json_safe, write_json_atomic  # noqa: E402

KST = timezone(timedelta(hours=9))
OUT_PATH = STATE_DIR / "morning_scan.json"
WATCHLIST_API_PATH = PROJECT_DIR / "docs" / "static_api" / "watchlist.json"

NAME_MAP = {
    "SPY": "S&P 500", "QQQ": "나스닥100", "SOXX": "반도체 ETF", "QLD": "나스닥 2배",
    "TQQQ": "나스닥 3배", "SOXL": "반도체 3배", "SCHD": "슈드 배당", "TLT": "미국 장기채",
    "GLD": "금 ETF", "IBIT": "비트코인 ETF", "JEPI": "JEPI 배당", "JEPQ": "JEPQ 배당",
    "NVDA": "엔비디아", "AAPL": "애플", "MSFT": "마이크로소프트", "GOOGL": "알파벳",
    "AMZN": "아마존", "META": "메타", "TSLA": "테슬라", "AVGO": "브로드컴",
    "AMD": "AMD", "PLTR": "팔란티어", "005930.KS": "삼성전자", "000660.KS": "SK하이닉스",
    "005380.KS": "현대차", "035420.KS": "네이버",
}


def run_morning_scanner() -> dict:
    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    wl = load_json_safe(WATCHLIST_API_PATH, default={})
    qt = load_json_safe(STATE_DIR / "quant_tools.json", default={})
    orch = load_json_safe(STATE_DIR / "orchestrator.json", default={})
    narr = load_json_safe(STATE_DIR / "narrative_feed.json", default={})

    fg = (qt.get("fear_greed") or {}).get("score")
    fg_lbl = (qt.get("fear_greed") or {}).get("label_kr") or "보통"
    fg_extreme = None
    if fg is not None:
        if float(fg) <= 25:
            fg_extreme = f"극단 공포 ({fg}점 · 역발상 관심 구간 점검)"
        elif float(fg) >= 75:
            fg_extreme = f"극단 탐욕 ({fg}점 · 단기 과열·추격 주의)"

    cb_cnt = int(((orch.get("circuit_breaker") or {}).get("triggered_count")) or 0)
    rumor_cnt = int(((narr.get("counts") or {}).get("rumor")) or 0)

    flagged = []
    rows = wl.get("results") or []
    for r in rows:
        tk = str(r.get("ticker") or "").strip()
        if not tk or r.get("error"):
            continue
        d = r.get("daily") or {}
        vol_r = float(d.get("vol_ratio") or 0.0)
        rsi = float(d.get("rsi14") or 50.0)
        ret1 = float(d.get("ret_pct") or 0.0)
        vs20 = float(d.get("vs_ma20_pct") or 0.0)
        vs200 = float(d.get("vs_ma200_pct") or 0.0)
        dd52 = float(r.get("dd52_pct") or 0.0)
        score = int(r.get("timing_score") or 50)

        reasons = []
        priority = 0
        tone = "neu"

        if vol_r >= 1.6:
            reasons.append(f"이상 거래량 {vol_r:.2f}x")
            priority += 3
        if rsi <= 35.0:
            reasons.append(f"RSI 과매도 {rsi:.1f}")
            priority += 3
            tone = "up"
        elif dd52 <= -25.0 and rsi <= 42.0:
            reasons.append(f"고점대비 {dd52:.1f}% · RSI {rsi:.1f}")
            priority += 2
            tone = "up"
        if rsi >= 72.0 or vs20 >= 12.0:
            reasons.append(f"단기 과열 (RSI {rsi:.1f} · 20일 {vs20:+.1f}%)")
            priority += 3
            tone = "dn"
        if abs(ret1) >= 3.5:
            reasons.append(f"일간 급변동 {ret1:+.1f}%")
            priority += 2
            if tone == "neu":
                tone = "up" if ret1 > 0 else "dn"
        if score >= 68:
            reasons.append(f"관심 자리 ({score}점)")
            priority += 2
            if tone == "neu":
                tone = "up"

        if not reasons:
            continue

        spot_tag = (
            "흐름 좋음 · 관심 자리" if tone == "up" and score >= 55
            else ("단기 과열 · 흔들림 주의" if tone == "dn" and (rsi >= 72 or vs20 >= 12)
                  else ("하락 압력 · 방어 점검" if tone == "dn" else "특이 변동 · 지켜보기"))
        )
        flagged.append({
            "ticker": tk,
            "name": NAME_MAP.get(tk, tk),
            "last_date": str(r.get("last_date") or ""),
            "close": r.get("close"),
            "ret_1d_pct": round(ret1, 2),
            "vol_ratio": round(vol_r, 2),
            "rsi14": round(rsi, 1),
            "vs_ma200_pct": round(vs200, 1),
            "timing_score": score,
            "tone": tone,
            "spot_tag": spot_tag,
            "reasons": reasons,
            "priority": priority,
        })

    flagged.sort(key=lambda x: (x["priority"], abs(x["ret_1d_pct"]), x["vol_ratio"]), reverse=True)

    result = {
        "schema_version": "1.0",
        "patch_version": TERMINAL_VERSION,
        "generated_at_kst": now_kst,
        "scanned_count": len(rows),
        "flagged_count": len(flagged),
        "macro_context": {
            "fear_greed_score": fg,
            "fear_greed_label": fg_lbl,
            "fear_greed_extreme": fg_extreme,
            "circuit_breaker_warnings": cb_cnt,
            "noise_rumor_count": rumor_cnt,
        },
        "items": flagged[:10],
    }

    write_json_atomic(OUT_PATH, result)
    print(f"[MORNING SCAN {TERMINAL_VERSION}] Scanned {len(rows)} -> Flagged {len(flagged)} anomalies (showing top {min(len(flagged), 10)})", flush=True)
    return result


if __name__ == "__main__":
    run_morning_scanner()
