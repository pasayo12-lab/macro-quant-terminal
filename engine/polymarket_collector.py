"""
Polymarket Live Macro Gambler Consensus Collector ("도박사 모델링")
- Queries Polymarket's public read-only Gamma API (no API key required) in parallel.
- Extracts high-volume Macro / Fed / Finance / Crypto Risk-On prediction markets.
- Computes a calibrated Gambler Bullish Probability (%) and Risk-On Score (0~100).
- Strictly transparent: records exact source, KST fetch timestamp, 24h volume, and explicit FAILED status if unreachable.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import re
from typing import Dict, List, Optional, Tuple

import requests

from config import STATE_DIR
from translation_cache import batch_translate_to_korean, translate_outcome_kr

GAMMA_EVENTS_URL = "https://gamma-api.polymarket.com/events"

TAG_SPECS = [
    ("fed", "연준/금리", 12),
    ("economy", "거시/지정학", 12),
    ("finance", "금융/AI", 12),
    ("crypto", "크립토 위험선호", 10),
]

_MONTHS_EN = (
    "january", "february", "march", "april", "may", "june",
    "july", "august", "september", "october", "november", "december",
)


def _is_expired_event(ev: dict, now_utc: datetime) -> bool:
    if not ev or ev.get("closed") is True or ev.get("active") is False or ev.get("archived") is True:
        return True
    end_raw = ev.get("endDate") or ev.get("end_date_iso") or ev.get("endDateIso")
    if end_raw:
        try:
            end_dt = datetime.fromisoformat(str(end_raw).replace("Z", "+00:00"))
            if end_dt.tzinfo is None:
                end_dt = end_dt.replace(tzinfo=timezone.utc)
            if end_dt <= now_utc:
                return True
        except Exception:
            pass
    cur_year = now_utc.year
    cur_month = now_utc.month  # 1..12
    title = str(ev.get("title") or "").lower()
    slug = str(ev.get("slug") or "").lower()
    hay = f"{title} {slug}"
    years = [int(y) for y in re.findall(r"\b(20\d{2})\b", hay)]
    if years and max(years) < cur_year:
        return True
    m_hit = re.search(r"\bin\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b", title)
    if m_hit and not years:
        m_num = _MONTHS_EN.index(m_hit.group(1)) + 1
        if cur_month == 1 and m_num == 12:
            return True
        if m_num < cur_month:
            return True
    return False

MACRO_KEYWORDS = (
    "fed",
    "rate",
    "recession",
    "inflation",
    "cpi",
    "gdp",
    "s&p",
    "sp500",
    "nasdaq",
    "stock",
    "oil",
    "hormuz",
    "tariff",
    "default",
    "downgrade",
    "bitcoin",
    "btc",
    "gold",
    "treasury",
    "yield",
    "company",
)


def _safe_json_list(val) -> list:
    if isinstance(val, list):
        return val
    if isinstance(val, str):
        try:
            parsed = json.loads(val)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []
    return []


def _extract_leading_outcome(ev: dict) -> Optional[Tuple[str, float]]:
    """Extract the highest-probability active sub-market or Yes/No outcome from an event."""
    markets = ev.get("markets") or []
    if not markets:
        return None

    best_label = None
    best_prob = -1.0

    # Single binary market event (e.g. Strait of Hormuz Yes/No)
    if len(markets) == 1:
        m = markets[0]
        outcomes = _safe_json_list(m.get("outcomes"))
        prices = _safe_json_list(m.get("outcomePrices"))
        if outcomes and prices and len(outcomes) == len(prices):
            for o, p in zip(outcomes, prices):
                try:
                    pf = float(p)
                except Exception:
                    continue
                if pf > best_prob:
                    best_prob = pf
                    best_label = str(o)
        if best_label is not None and 0.0 <= best_prob <= 1.0:
            return best_label, round(best_prob * 100.0, 1)
        return None

    # Multi-market event (e.g. Fed Decision in January: 25bps cut / No change / 25bps hike)
    for m in markets:
        if m.get("closed") is True or m.get("active") is False:
            continue
        outcomes = _safe_json_list(m.get("outcomes"))
        prices = _safe_json_list(m.get("outcomePrices"))
        yes_prob = None
        for o, p in zip(outcomes, prices):
            if str(o).strip().lower() == "yes":
                try:
                    yes_prob = float(p)
                except Exception:
                    yes_prob = None
                break
        if yes_prob is None and prices:
            try:
                yes_prob = float(prices[0])
            except Exception:
                continue
        if yes_prob is not None and yes_prob > best_prob:
            best_prob = yes_prob
            lbl = m.get("groupItemTitle") or m.get("question") or "Yes"
            best_label = str(lbl).strip()

    if best_label is not None and 0.0 <= best_prob <= 1.0:
        if best_label == str(ev.get("title") or "").strip() and best_prob < 0.5:
            return "No (미달성)", round((1.0 - best_prob) * 100.0, 1)
        return best_label, round(best_prob * 100.0, 1)
    return None


def _fetch_tag(tag_slug: str, cat_kr: str, limit: int) -> Tuple[str, List[dict], Optional[str]]:
    try:
        r = requests.get(
            GAMMA_EVENTS_URL,
            params={
                "tag_slug": tag_slug,
                "active": "true",
                "closed": "false",
                "limit": limit,
                "order": "volume24hr",
                "ascending": "false",
            },
            timeout=10,
            headers={"User-Agent": "MacroQuantTerminal/1.0"},
        )
        if not r.ok:
            return tag_slug, [], f"HTTP {r.status_code}"
        data = r.json()
        out = []
        for ev in data:
            ev["_cat_kr"] = cat_kr
            out.append(ev)
        return tag_slug, out, None
    except Exception as exc:
        return tag_slug, [], str(exc)


def _score_event_sentiment(title: str, lead_label: str, lead_prob: float) -> Tuple[float, str]:
    """
    Map a macro prediction market's leading outcome into a directional risk-on tilt (-1.0 to +1.0)
    and a plain-Korean interpretation.
    """
    t = title.lower()
    l = lead_label.lower()

    if "fed" in t and ("decision" in t or "cut" in t or "hike" in t or "rate" in t):
        if "cut" in l or "decrease" in l or "lower" in l:
            return +0.6 * (lead_prob / 100.0), "금리 인하 우세 (주식 호재)"
        if "hike" in l or "increase" in l or "raise" in l:
            return -0.7 * (lead_prob / 100.0), "금리 인상 경계 (주식 부담)"
        if "no change" in l or "hold" in l or "pause" in l:
            return +0.15 * (lead_prob / 100.0), "금리 동결 유력 (중립~안정)"
        return 0.0, "연준 금리 경로 탐색 중"

    if "recession" in t:
        if l == "yes":
            return -0.8 * (lead_prob / 100.0), "경기침체 베팅 우세 (주의)"
        return +0.5 * (lead_prob / 100.0), "경기침체 가능성 낮음 (안정)"

    if "default" in t or "downgrade" in t:
        if lead_prob >= 40.0:
            return -0.5 * (lead_prob / 100.0), "신용/부도 리스크 경계"
        return +0.2, "신용 리스크 제한적"

    if "hormuz" in t or "normal" in t or "ceasefire" in t:
        if l == "yes":
            return +0.45 * (lead_prob / 100.0), "지정학 완화 기대 (유가·증시 호재)"
        return -0.35 * (lead_prob / 100.0), "지정학 긴장 지속 (유가 경계)"

    if "bitcoin" in t or "btc" in t:
        return +0.25 if lead_prob >= 50.0 else -0.15, "크립토 위험자산 심리 반영"

    return 0.0, "거시 이벤트 실시간 모니터링"


def collect_polymarket_consensus() -> Dict:
    fetched_ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    seen_ids = set()
    raw_events: List[dict] = []
    errors: List[str] = []

    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(_fetch_tag, slug, cat, lim) for slug, cat, lim in TAG_SPECS]
        for f in as_completed(futs):
            slug, evs, err = f.result()
            if err:
                errors.append(f"{slug}: {err}")
            for ev in evs:
                eid = ev.get("id") or ev.get("slug") or ev.get("title")
                if eid and eid not in seen_ids:
                    seen_ids.add(eid)
                    raw_events.append(ev)

    if not raw_events:
        res = {
            "status": "FAILED",
            "source": "❌ 수집 실패 (Polymarket Gamma API 응답 없음)",
            "fetched_at": fetched_ts,
            "errors": errors,
            "gambler_up_prob_pct": None,
            "risk_on_score_0_100": None,
            "summary_kr": "폴리마켓 API 연결에 실패하여 이번 회차 도박사 지표는 제외되었습니다.",
            "top_markets": [],
        }
        (STATE_DIR / "polymarket_pulse.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
        return res

    now_utc = datetime.now(timezone.utc)
    parsed_markets = []
    for ev in raw_events:
        if _is_expired_event(ev, now_utc):
            continue
        title = str(ev.get("title") or "").strip()
        if not title:
            continue
        t_low = title.lower()
        if not any(kw in t_low for kw in MACRO_KEYWORDS):
            continue
        vol24 = float(ev.get("volume24hr") or 0.0)
        if vol24 < 5000.0:
            continue
        lead = _extract_leading_outcome(ev)
        if not lead:
            continue
        lead_label, lead_prob = lead
        end_raw = ev.get("endDate") or ev.get("end_date_iso") or ev.get("endDateIso")
        if lead_prob >= 99.5 and end_raw:
            try:
                end_dt = datetime.fromisoformat(str(end_raw).replace("Z", "+00:00"))
                if end_dt.tzinfo is None:
                    end_dt = end_dt.replace(tzinfo=timezone.utc)
                if (end_dt - now_utc).total_seconds() <= 86400:
                    continue
            except Exception:
                pass
        tilt, interp_kr = _score_event_sentiment(title, lead_label, lead_prob)
        parsed_markets.append(
            {
                "category": ev.get("_cat_kr", "거시"),
                "title": title,
                "title_ko": "",
                "end_date": str(end_raw)[:10] if end_raw else None,
                "lead_outcome": lead_label,
                "lead_outcome_ko": translate_outcome_kr(lead_label),
                "lead_prob_pct": lead_prob,
                "volume_24h_usd": round(vol24, 0),
                "sentiment_tilt": round(tilt, 3),
                "interp_kr": interp_kr,
                "slug": ev.get("slug", ""),
            }
        )

    # Sort by 24h volume descending and enforce category diversity (max 2 per category)
    parsed_markets.sort(key=lambda x: x["volume_24h_usd"], reverse=True)
    cat_counts: Dict[str, int] = {}
    top_markets: List[dict] = []
    # Prioritize Fed & Economy first, then fill remaining slots up to 6
    priority_order = ["연준/금리", "거시/지정학", "금융/AI", "크립토 위험선호"]
    for cat in priority_order:
        for m in parsed_markets:
            if m["category"] == cat and cat_counts.get(cat, 0) < 2 and len(top_markets) < 6:
                top_markets.append(m)
                cat_counts[cat] = cat_counts.get(cat, 0) + 1
    top_markets.sort(key=lambda x: x["volume_24h_usd"], reverse=True)

    # v5.7.0: Translate top Polymarket English questions via hash cache (0 duplicate calls)
    if top_markets:
        tr_map = batch_translate_to_korean(
            [{"key": str(i), "text": m["title"], "is_rumor": float(m.get("volume_24h_usd") or 0) < 500000} for i, m in enumerate(top_markets)]
        )
        for i, m in enumerate(top_markets):
            if str(i) in tr_map:
                m["title_ko"] = tr_map[str(i)]

    if not top_markets:
        gambler_prob = 50.0
        risk_score = 50.0
        summary = "주요 거시 베팅 시장에서 뚜렷한 방향성 편향이 없는 중립 상태입니다."
    else:
        # Volume-weighted sentiment tilt (log-scaled volume so 1 crypto market doesn't drown Fed)
        import math

        w_sum = 0.0
        t_sum = 0.0
        for m in top_markets:
            w = math.log10(max(m["volume_24h_usd"], 1000.0))
            if m["category"] == "연준/금리":
                w *= 1.6
            elif m["category"] == "거시/지정학":
                w *= 1.3
            w_sum += w
            t_sum += w * m["sentiment_tilt"]
        avg_tilt = t_sum / max(w_sum, 1e-6)  # roughly -0.6 to +0.6
        gambler_prob = round(max(35.0, min(68.0, 50.0 + avg_tilt * 28.0)), 1)
        risk_score = round(max(15.0, min(85.0, 50.0 + avg_tilt * 55.0)), 1)

        if gambler_prob >= 55.0:
            summary = f"실제 돈이 걸린 폴리마켓 대형 거시 베팅은 위험선호(상승 우세 · {gambler_prob}%) 쪽에 무게를 싣고 있습니다."
        elif gambler_prob <= 45.0:
            summary = f"폴리마켓 거시 베팅 자금이 금리·지정학·신용 경계(하락 경계 · 상승확률 {gambler_prob}%)로 쏠려 있습니다."
        else:
            summary = f"폴리마켓 거시 베팅은 뚜렷한 쏠림 없는 중립 탐색 구간(상승확률 {gambler_prob}%)입니다."

    res = {
        "status": "OK",
        "source": "Polymarket Gamma API (실시간 베팅 오즈)",
        "fetched_at": fetched_ts,
        "errors": errors,
        "total_scanned_events": len(raw_events),
        "gambler_up_prob_pct": gambler_prob,
        "risk_on_score_0_100": risk_score,
        "summary_kr": summary,
        "top_markets": top_markets,
    }
    (STATE_DIR / "polymarket_pulse.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    return res


if __name__ == "__main__":
    out = collect_polymarket_consensus()
    print(f"[POLYMARKET] status={out['status']} | prob={out['gambler_up_prob_pct']}% | risk_score={out['risk_on_score_0_100']}")
    for m in out["top_markets"]:
        print(f"  [{m['category']}] {m['title']} -> {m['lead_outcome']} ({m['lead_prob_pct']}%) | 24h ${m['volume_24h_usd']:,.0f} | {m['interp_kr']}")
