"""
Patch v3.8 — Official WSJ NYSE/NASDAQ Market Breadth & Zweig Breadth Thrust (ZBT) Collector
- Zero fabricated proxies (Principle #2: Honesty 51 : Speed 49).
- Pulls official exchange-level Advances/Declines/New Highs/New Lows from WSJ Markets Diary JSON.
- Accumulates up to 260 trading days atomically in state/market_breadth.json.
- Computes exact ZBT = EMA_10(NYSE Adv / (Adv + Dec)) state machine:
    BUILDING_HISTORY (<10 official days accumulated)
    IDLE             (normal)
    ARMED            (dropped < 0.40; counting down 10 trading days toward 0.615)
    TRIGGERED        (crossed >= 0.615 within 10 trading days of arming!)
- Embeds verified NDR/Carson 1943~2025 Event Study (n=20 / 12M n=19) vs 1950~ baseline.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import requests

from config import STATE_DIR
from pipeline_utils import kst_now_str, load_json_safe, write_json_atomic

BREADTH_PATH = STATE_DIR / "market_breadth.json"
WSJ_DIARY_URL = (
    "https://www.wsj.com/market-data/stocks/marketsdiary"
    "?id=%7B%22application%22%3A%22WSJ%22%2C%22marketsDiaryType%22%3A%22diaries%22%7D"
    "&type=mdc_marketsdiary"
)

# Verified NDR / Carson Investment Research 원표 (1943~2025, 20 events; #52/#54)
ZBT_EVENT_STUDY = {
    "period": "1943~2025",
    "sample_count": 20,
    "sample_12m": 19,
    "zbt_avg_pct": {"1M": 4.9, "3M": 8.0, "6M": 15.2, "12M": 23.4},
    "zbt_median_pct": {"1M": 5.1, "3M": 9.1, "6M": 13.4, "12M": 24.8},
    "zbt_win_rate_pct": {"1M": 95.0, "3M": 80.0, "6M": 100.0, "12M": 100.0},
    "baseline_period": "1950~",
    "baseline_avg_pct": {"1M": 0.7, "3M": 2.2, "6M": 4.5, "12M": 9.2},
    "baseline_win_rate_pct": {"1M": 60.7, "3M": 66.0, "6M": 70.1, "12M": 73.8},
    "recent_signals": ["2023-03-31", "2023-11-03", "2025-04-25"],
}


def _parse_int(val: Any) -> int | None:
    if val is None:
        return None
    s = str(val).replace(",", "").strip()
    try:
        return int(float(s))
    except Exception:
        return None


def _parse_wsj_date(ts_str: str) -> str | None:
    s = str(ts_str or "").strip()
    for fmt in ("%A, %B %d, %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except Exception:
            continue
    return None


def _extract_exchange_map(instrument_sets: list[dict], label_key: str) -> dict[str, dict[str, int | None]]:
    for s in instrument_sets or []:
        headers = s.get("headerFields") or []
        if headers and str(headers[0].get("label", "")).upper() == label_key.upper():
            out: dict[str, dict[str, int | None]] = {}
            for inst in s.get("instruments") or []:
                iid = str(inst.get("id") or "").lower().strip()
                if iid:
                    out[iid] = {
                        "latest": _parse_int(inst.get("latestClose")),
                        "prev": _parse_int(inst.get("previousClose")),
                        "week_ago": _parse_int(inst.get("weekAgo")),
                    }
            return out
    return {}


def _compute_zbt_state(history: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute EMA_10(NYSE Adv/(Adv+Dec)) and exact Zweig Breadth Thrust state machine."""
    ratios = [float(r["nyse_ratio"]) for r in history if r.get("nyse_ratio") is not None]
    n = len(ratios)
    if n == 0:
        return {
            "state": "NO_DATA",
            "ema10": None,
            "days_collected": 0,
            "days_left": None,
            "gap_to_0615": None,
            "armed_date": None,
            "triggered_date": None,
            "label_kr": "공식 NYSE 데이터 대기 중",
        }

    alpha = 2.0 / (10.0 + 1.0)
    ema_vals: list[float] = []
    cur = ratios[0]
    for r in ratios:
        cur = alpha * r + (1.0 - alpha) * cur
        ema_vals.append(cur)

    latest_ema = round(ema_vals[-1], 4)
    gap_to_0615 = round(0.615 - latest_ema, 4)

    if n < 10:
        return {
            "state": "BUILDING_HISTORY",
            "ema10": latest_ema,
            "days_collected": n,
            "days_left": None,
            "gap_to_0615": gap_to_0615,
            "armed_date": None,
            "triggered_date": None,
            "label_kr": f"공식 NYSE 일봉 누적 중 ({n}/10일) · 대용 추정 없음",
        }

    armed_idx: int | None = None
    triggered_idx: int | None = None
    for i, e in enumerate(ema_vals):
        if i < 9:
            continue
        if e < 0.40:
            armed_idx = i
            triggered_idx = None
        elif armed_idx is not None and (i - armed_idx) <= 10 and e >= 0.615:
            triggered_idx = i
            armed_idx = None
        elif armed_idx is not None and (i - armed_idx) > 10:
            armed_idx = None

    last_i = n - 1
    if triggered_idx is not None and (last_i - triggered_idx) <= 20:
        t_date = history[triggered_idx]["date"]
        return {
            "state": "TRIGGERED",
            "ema10": latest_ema,
            "days_collected": n,
            "days_left": 0,
            "gap_to_0615": gap_to_0615,
            "armed_date": None,
            "triggered_date": t_date,
            "label_kr": f"🔥 ZBT 발동! ({t_date} 돌파 · 대세 상승 초입 경보)",
        }

    if armed_idx is not None and (last_i - armed_idx) <= 10:
        days_left = max(0, 10 - (last_i - armed_idx))
        a_date = history[armed_idx]["date"]
        return {
            "state": "ARMED",
            "ema10": latest_ema,
            "days_collected": n,
            "days_left": days_left,
            "gap_to_0615": gap_to_0615,
            "armed_date": a_date,
            "triggered_date": None,
            "label_kr": f"⚡ ZBT 임박 감시 ({a_date} 과매도 · 0.615까지 {gap_to_0615:+.3f} · D-{days_left})",
        }

    return {
        "state": "IDLE",
        "ema10": latest_ema,
        "days_collected": n,
        "days_left": None,
        "gap_to_0615": gap_to_0615,
        "armed_date": None,
        "triggered_date": None,
        "label_kr": f"정상 관망 (EMA10 {latest_ema:.3f} · 과매도 기준 <0.40)",
    }


def collect_market_breadth(timeout_s: int = 6) -> dict[str, Any]:
    prev_doc = load_json_safe(BREADTH_PATH, default={})
    history: list[dict[str, Any]] = list(prev_doc.get("history") or []) if isinstance(prev_doc, dict) else []
    fetched_ts = kst_now_str()

    try:
        resp = requests.get(
            WSJ_DIARY_URL,
            timeout=timeout_s,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/json",
            },
        )
        resp.raise_for_status()
        payload = resp.json()
        data = payload.get("data") or {}
        trade_date = _parse_wsj_date(data.get("timestamp", ""))
        sets = data.get("instrumentSets") or []
        nyse = _extract_exchange_map(sets, "NYSE")
        nasdaq = _extract_exchange_map(sets, "NASDAQ")

        adv = (nyse.get("advances") or {}).get("latest")
        dec = (nyse.get("declines") or {}).get("latest")
        if not trade_date or adv is None or dec is None or (adv + dec) <= 0:
            raise ValueError("WSJ NYSE advances/declines missing")

        ratio = round(adv / (adv + dec), 4)
        nq_adv = (nasdaq.get("advances") or {}).get("latest")
        nq_dec = (nasdaq.get("declines") or {}).get("latest")
        row = {
            "date": trade_date,
            "nyse_adv": adv,
            "nyse_dec": dec,
            "nyse_unch": (nyse.get("unchanged") or {}).get("latest"),
            "nyse_ratio": ratio,
            "new_highs": (nyse.get("newhighs") or {}).get("latest"),
            "new_lows": (nyse.get("newlows") or {}).get("latest"),
            "nasdaq_adv": nq_adv,
            "nasdaq_dec": nq_dec,
            "nasdaq_ratio": round(nq_adv / (nq_adv + nq_dec), 4) if (nq_adv is not None and nq_dec is not None and nq_adv + nq_dec > 0) else None,
        }

        by_date = {r["date"]: r for r in history if isinstance(r, dict) and r.get("date")}
        by_date[trade_date] = row
        history = [by_date[k] for k in sorted(by_date.keys())][-260:]

        zbt = _compute_zbt_state(history)
        prev_adv = (nyse.get("advances") or {}).get("prev")
        prev_dec = (nyse.get("declines") or {}).get("prev")
        prev_ratio = round(prev_adv / (prev_adv + prev_dec), 4) if (prev_adv is not None and prev_dec is not None and prev_adv + prev_dec > 0) else None

        doc = {
            "schema_version": "1.0",
            "status": "OK",
            "source": "WSJ Markets Diary (공식 NYSE/NASDAQ 거래소 집계)",
            "fetched_at": fetched_ts,
            "as_of_date": trade_date,
            "latest": row,
            "prev_close_snapshot": {
                "nyse_adv": prev_adv,
                "nyse_dec": prev_dec,
                "nyse_ratio": prev_ratio,
            },
            "zbt": zbt,
            "event_study": ZBT_EVENT_STUDY,
            "history": history,
        }
        write_json_atomic(BREADTH_PATH, doc)
        print(f"[BREADTH] {trade_date} | NYSE {adv}/{dec} ({ratio*100:.1f}%) | ZBT={zbt['state']} ({zbt['ema10']})", flush=True)
        return doc
    except Exception as exc:
        print(f"[WARN] WSJ breadth fetch failed ({exc}); preserving existing state.", flush=True)
        if prev_doc:
            prev_doc["last_attempt_at"] = fetched_ts
            prev_doc["last_error"] = str(exc)[:180]
            return prev_doc
        fallback = {
            "schema_version": "1.0",
            "status": "FAILED",
            "source": "WSJ Markets Diary (일시 지연)",
            "fetched_at": fetched_ts,
            "as_of_date": None,
            "latest": None,
            "prev_close_snapshot": None,
            "zbt": _compute_zbt_state([]),
            "event_study": ZBT_EVENT_STUDY,
            "history": [],
        }
        write_json_atomic(BREADTH_PATH, fallback)
        return fallback


if __name__ == "__main__":
    collect_market_breadth()
