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
import bisect
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import PROJECT_DIR, STATE_DIR, TERMINAL_VERSION  # noqa: E402
from pipeline_utils import load_json_safe, write_json_atomic  # noqa: E402

KST = timezone(timedelta(hours=9))
OUT_PATH = STATE_DIR / "morning_scan.json"
SHADOW_LEDGER_PATH = STATE_DIR / "swing_shadow_ledger.jsonl"
SHADOW_SUMMARY_PATH = STATE_DIR / "swing_shadow_summary.json"
WATCHLIST_API_PATH = PROJECT_DIR / "docs" / "static_api" / "watchlist.json"
SHADOW_FEE_PCT = 0.25

NAME_MAP = {
    "SPY": "S&P 500", "QQQ": "나스닥100", "SOXX": "반도체 ETF", "QLD": "나스닥 2배",
    "TQQQ": "나스닥 3배", "SOXL": "반도체 3배", "SCHD": "슈드 배당", "TLT": "미국 장기채",
    "GLD": "금 ETF", "IBIT": "비트코인 ETF", "JEPI": "JEPI 배당", "JEPQ": "JEPQ 배당",
    "NVDA": "엔비디아", "AAPL": "애플", "MSFT": "마이크로소프트", "GOOGL": "알파벳",
    "AMZN": "아마존", "META": "메타", "TSLA": "테슬라", "AVGO": "브로드컴",
    "AMD": "AMD", "PLTR": "팔란티어", "005930.KS": "삼성전자", "000660.KS": "SK하이닉스",
    "005380.KS": "현대차", "035420.KS": "네이버",
}


def _calc_fixed_3axis_consensus(rsi: float, vs20: float, vs200: float, dd52: float, ret1: float, score: int) -> dict:
    """v5.2.0 (Step 5-3): Fixed pre-committed 3-axis consensus (Trend / Price Location / 1:2 RR) — SHADOW mode only."""
    trend_ok = bool(vs200 > 0.0 and vs20 >= -3.0)
    loc_ok = bool(30.0 <= rsi <= 65.0 and -6.0 <= vs20 <= 6.0)
    rr_ok = bool((abs(dd52) >= 8.0 or score >= 60) and rsi >= 30.0 and ret1 > -4.5)
    cnt = int(trend_ok) + int(loc_ok) + int(rr_ok)
    return {
        "count": cnt,
        "label": f"SHADOW {cnt}/3",
        "trend_ok": trend_ok,
        "loc_ok": loc_ok,
        "rr_ok": rr_ok,
    }


def _append_and_grade_shadow_ledger(snapshots: list[dict]) -> dict:
    """Append-only shadow ledger for 3-axis buckets (3/3, 2/3, 1/3, 0/3) + 5D net grading."""
    existing: list[dict] = []
    seen: set[tuple[str, str]] = set()
    if SHADOW_LEDGER_PATH.exists():
        for ln in SHADOW_LEDGER_PATH.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
                existing.append(obj)
                seen.add((str(obj.get("date") or ""), str(obj.get("ticker") or "")))
            except Exception:
                continue

    new_rows: list[dict] = []
    for s in snapshots:
        key = (str(s["date"]), str(s["ticker"]))
        if not s["date"] or key in seen:
            continue
        seen.add(key)
        new_rows.append(s)
        existing.append(s)

    if new_rows:
        SHADOW_LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(SHADOW_LEDGER_PATH, "a", encoding="utf-8", newline="\n") as fp:
            for r in new_rows:
                fp.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Index observed closes per ticker across dates for 5D shadow grading
    by_tk: dict[str, dict[str, float]] = {}
    for r in existing:
        tk = str(r.get("ticker") or "")
        ds = str(r.get("date") or "")[:10]
        cl = r.get("close")
        if tk and ds and cl and float(cl) > 0:
            by_tk.setdefault(tk, {})[ds] = float(cl)
    sorted_dates_by_tk = {tk: sorted(dmap.keys()) for tk, dmap in by_tk.items()}

    buckets: dict[str, dict] = {
        f"{k}/3": {"bucket": f"{k}/3", "total": 0, "scored_5d": 0, "wins_5d": 0, "rets_5d": []}
        for k in (3, 2, 1, 0)
    }
    for r in existing:
        bk = f"{int(r.get('consensus_count', 0))}/3"
        b = buckets.get(bk)
        if not b:
            continue
        b["total"] += 1
        tk = str(r.get("ticker") or "")
        ds = str(r.get("date") or "")[:10]
        dlist = sorted_dates_by_tk.get(tk) or []
        if ds in (by_tk.get(tk) or {}):
            pos = bisect.bisect_left(dlist, ds)
            if pos + 5 < len(dlist):
                p0 = by_tk[tk][ds]
                p5 = by_tk[tk][dlist[pos + 5]]
                net_ret = (p5 / p0 - 1.0) * 100.0 - SHADOW_FEE_PCT
                b["scored_5d"] += 1
                b["rets_5d"].append(net_ret)
                if net_ret >= 0.0:
                    b["wins_5d"] += 1

    bucket_out = []
    total_scored = 0
    for k in (3, 2, 1, 0):
        b = buckets[f"{k}/3"]
        sc = b["scored_5d"]
        total_scored += sc
        bucket_out.append({
            "bucket": b["bucket"],
            "total": b["total"],
            "scored_5d": sc,
            "avg_5d_net_pct": round(sum(b["rets_5d"]) / sc, 2) if sc > 0 else None,
            "win_5d_pct": round(b["wins_5d"] / sc * 100.0, 1) if sc > 0 else None,
        })

    summary = {
        "schema_version": "1.0",
        "mode": "SHADOW_VALIDATION",
        "updated_at_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "fee_assumption_pct": SHADOW_FEE_PCT,
        "total_records": len(existing),
        "appended_today": len(new_rows),
        "total_scored_5d": total_scored,
        "buckets": bucket_out,
    }
    write_json_atomic(SHADOW_SUMMARY_PATH, summary)
    return summary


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
    shadow_snaps = []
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
        cons = _calc_fixed_3axis_consensus(rsi, vs20, vs200, dd52, ret1, score)
        if r.get("last_date") and r.get("close"):
            shadow_snaps.append({
                "date": str(r.get("last_date"))[:10],
                "ticker": tk,
                "close": round(float(r["close"]), 2),
                "consensus_count": cons["count"],
                "trend_ok": cons["trend_ok"],
                "loc_ok": cons["loc_ok"],
                "rr_ok": cons["rr_ok"],
            })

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
            "consensus_3axis": cons["label"],
            "consensus_detail": cons,
            "tone": tone,
            "spot_tag": spot_tag,
            "reasons": reasons,
            "priority": priority,
        })

    flagged.sort(key=lambda x: (x["priority"], abs(x["ret_1d_pct"]), x["vol_ratio"]), reverse=True)
    shadow_summary = _append_and_grade_shadow_ledger(shadow_snaps)

    result = {
        "schema_version": "1.0",
        "patch_version": TERMINAL_VERSION,
        "generated_at_kst": now_kst,
        "scanned_count": len(rows),
        "flagged_count": len(flagged),
        "shadow_consensus": shadow_summary,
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
