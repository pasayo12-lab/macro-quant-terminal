"""
v5.3.0 — Step 5-4 Source Evaluation & Event-Clustering Skeleton (출처 선행성 · 신규성 · 방향성 평가 골격)
- Purely reads state/narrative_archive.jsonl (zero extra API/LLM cost, <0.1s runtime).
- Explicitly defines & persists:
    1) Event-merging rules: same ticker (>=1 overlap) OR title token Jaccard >= 0.45 within a 48h (±2d) window.
    2) 3-axis scoring definitions: Lead (선행성), Novelty (신규성), Directional Accuracy (방향성 + 95% Wilson CI).
    3) Sample-size gate: MIN_SAMPLES_FOR_EVAL = 100 graded items (4~6 weeks). Below 100 -> status = "WARMING_UP",
       and NO source ranking/leaderboard is produced or displayed.
- Saves atomic JSON summary to state/source_evaluation.json.
"""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
import hashlib
import json
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import STATE_DIR, TERMINAL_VERSION  # noqa: E402
from pipeline_utils import write_json_atomic  # noqa: E402

KST = timezone(timedelta(hours=9))
ARCHIVE_PATH = STATE_DIR / "narrative_archive.jsonl"
OUT_PATH = STATE_DIR / "source_evaluation.json"

MIN_SAMPLES_FOR_EVAL = 100
EVENT_MERGE_WINDOW_HOURS = 48
TITLE_JACCARD_THRESHOLD = 0.45

_STOPWORDS = {
    "the", "a", "an", "to", "of", "in", "on", "for", "and", "or", "is", "are", "was", "be",
    "at", "by", "with", "from", "as", "that", "this", "it", "will", "not", "into", "over",
    "what", "how", "why", "here", "here's", "now", "could", "new", "after", "before",
    "미국", "한국", "증시", "주식", "시장", "전망", "오늘", "내년", "관련", "이슈", "속보",
}

_SOURCE_LABELS = {
    "bluesky": "Bluesky",
    "hn": "Hacker News",
    "reddit_vel": "레딧 6h 속도",
    "x_search": "X 검색확인",
    "threads_search": "스레드 검색확인",
    "kr_comm": "한국 커뮤니티",
    "telegram": "텔레그램 공개",
    "muse": "뮤즈 (해외)",
    "gemini": "제미나이 (국내)",
    "rss_news": "RSS 뉴스",
    "rss": "RSS 자동",
    "newsletter": "뉴스레터·RSS",
    "polymarket": "폴리마켓",
    "official_quant": "공식 정량",
    "manual": "수동 입력",
}

_SIGNAL_TYPE_LABELS = {
    "lead": "선행 ([선행])",
    "contrarian_euphoria": "역발상-과열 (하락 채점)",
    "contrarian_panic": "역발상-패닉 (반등 채점)",
    "general": "일반",
}


def wilson_ci_95(hits: int, n: int) -> tuple[float, float]:
    """Exact 95% Wilson score confidence interval (returns percentages 0..100)."""
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = hits / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    lo = max(0.0, round((center - half) * 100.0, 1))
    hi = min(100.0, round((center + half) * 100.0, 1))
    return (lo, hi)


def _parse_item_ts(rec: dict) -> datetime:
    raw_ts = str(rec.get("timestamp") or "").strip()
    if raw_ts:
        try:
            iso = raw_ts.replace("Z", "+00:00")
            dt = datetime.fromisoformat(iso)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KST)
            return dt.astimezone(KST)
        except Exception:
            pass
    raw_date = str(rec.get("date") or "").strip()[:10]
    if re.match(r"^\d{4}-\d{2}-\d{2}$", raw_date):
        try:
            return datetime.strptime(raw_date, "%Y-%m-%d").replace(tzinfo=KST)
        except Exception:
            pass
    return datetime.now(KST)


def _tokenize_title(title: str) -> set[str]:
    clean = re.sub(r"[^0-9A-Za-z가-힣\s]", " ", str(title or "").lower())
    toks = {t for t in clean.split() if len(t) >= 2 and t not in _STOPWORDS}
    return toks


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    inter = len(a & b)
    if inter == 0:
        return 0.0
    return inter / float(len(a | b))


def _norm_signal_type(rec: dict) -> str:
    st = str(rec.get("signal_type") or "").strip().lower()
    if st in _SIGNAL_TYPE_LABELS:
        return st
    title = str(rec.get("title") or rec.get("title_ko") or "")
    if "[역발상-과열]" in title or "[역발상:과열]" in title:
        return "contrarian_euphoria"
    if "[역발상-패닉]" in title or "[역발상:패닉]" in title:
        return "contrarian_panic"
    if "[선행]" in title:
        return "lead"
    return "general"


def _norm_source(rec: dict) -> str:
    st = str(rec.get("source_type") or "").strip().lower()
    ch = str(rec.get("channel") or "").strip().lower()
    # v5.5.0: Fine-grained channel/sub-source tracking first
    if st == "bluesky" or ch.startswith("bluesky"):
        return "bluesky"
    if st == "hn" or ch.startswith("hn/") or ch == "hn" or "hacker news" in ch:
        return "hn"
    if st == "reddit_vel" or ch.startswith("reddit_vel"):
        return "reddit_vel"
    if ch.startswith("x_search") or ch.startswith("x/") or "twitter" in ch:
        return "x_search"
    if ch.startswith("threads"):
        return "threads_search"
    if ch.startswith("kr_comm") or any(k in ch for k in ("디시", "미주갤", "에펨", "종토방", "네이버 금융")):
        return "kr_comm"
    if ch.startswith("tg/") or ch.startswith("telegram") or "텔레그램" in ch:
        return "telegram"
    if st in _SOURCE_LABELS:
        return st
    if "muse" in ch or "뮤즈" in ch:
        return "muse"
    if "gemini" in ch or "제미나이" in ch:
        return "gemini"
    if "rss" in ch or "yahoo" in ch:
        return "rss_news"
    if "polymarket" in ch:
        return "polymarket"
    return st or "manual"


def _load_archive() -> list[dict]:
    if not ARCHIVE_PATH.exists():
        return []
    rows = []
    for line in ARCHIVE_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rec = json.loads(line)
            if isinstance(rec, dict):
                rows.append(rec)
        except Exception:
            continue
    return rows


def run_source_evaluation(save_state: bool = True) -> dict:
    now_kst = datetime.now(KST).strftime("%Y-%m-%d %H:%M KST")
    records = _load_archive()

    enriched = []
    for idx, rec in enumerate(records):
        ts = _parse_item_ts(rec)
        src = _norm_source(rec)
        tickers = {str(t).upper().strip() for t in (rec.get("tickers") or []) if str(t).strip() and str(t).upper() != "MACRO"}
        tokens = _tokenize_title(rec.get("title") or rec.get("title_ko") or "")
        scored = bool(rec.get("outcome_scored"))
        raw_hit = rec.get("hit_5d") if rec.get("hit_5d") is not None else rec.get("outcome_hit")
        sig_type = _norm_signal_type(rec)
        enriched.append({
            "idx": idx,
            "id": str(rec.get("id") or f"row_{idx}"),
            "ts": ts,
            "source": src,
            "signal_type": sig_type,
            "tickers": tickers,
            "tokens": tokens,
            "scored": scored,
            "hit": raw_hit if isinstance(raw_hit, bool) else None,
        })

    # Sort chronologically so earliest report opens each merged event
    enriched.sort(key=lambda x: (x["ts"], x["idx"]))

    # Event clustering within 48h window: shared ticker (>=1) OR title Jaccard >= 0.45
    events: list[dict] = []
    window_delta = timedelta(hours=EVENT_MERGE_WINDOW_HOURS)

    for item in enriched:
        matched_ev = None
        for ev in reversed(events):
            if (item["ts"] - ev["last_ts"]) > window_delta:
                continue
            ticker_overlap = bool(item["tickers"] and (item["tickers"] & ev["tickers"]))
            title_sim = _jaccard(item["tokens"], ev["tokens"]) >= TITLE_JACCARD_THRESHOLD
            if ticker_overlap or title_sim:
                matched_ev = ev
                break
        if matched_ev is None:
            ev_seed = f"{item['ts'].isoformat()}|{item['id']}"
            ev_id = hashlib.sha256(ev_seed.encode("utf-8")).hexdigest()[:10]
            events.append({
                "event_id": ev_id,
                "first_ts": item["ts"],
                "last_ts": item["ts"],
                "first_source": item["source"],
                "sources": {item["source"]},
                "tickers": set(item["tickers"]),
                "tokens": set(item["tokens"]),
                "items": [item],
            })
        else:
            matched_ev["last_ts"] = max(matched_ev["last_ts"], item["ts"])
            matched_ev["sources"].add(item["source"])
            matched_ev["tickers"] |= item["tickers"]
            matched_ev["tokens"] |= item["tokens"]
            matched_ev["items"].append(item)

    total_archived = len(enriched)
    graded_samples = sum(1 for x in enriched if x["scored"])
    multi_source_events = [ev for ev in events if len(ev["sources"]) >= 2]
    is_ready = graded_samples >= MIN_SAMPLES_FOR_EVAL

    # Raw counters per source & per signal_type (NO leaderboard / NO ranking while WARMING_UP)
    src_stats: dict[str, dict] = {}
    sig_stats: dict[str, dict] = {
        k: {"signal_type": k, "label_kr": lbl, "archived_count": 0, "graded_count": 0, "directional_hits": 0}
        for k, lbl in _SIGNAL_TYPE_LABELS.items()
    }
    for item in enriched:
        s = item["source"]
        box = src_stats.setdefault(s, {
            "source": s,
            "label_kr": _SOURCE_LABELS.get(s, s),
            "archived_count": 0,
            "graded_count": 0,
            "directional_hits": 0,
            "events_initiated": 0,
            "multi_source_leads": 0,
            "multi_source_participations": 0,
        })
        box["archived_count"] += 1
        st_box = sig_stats[item["signal_type"]]
        st_box["archived_count"] += 1
        if item["scored"] and item["hit"] is not None:
            box["graded_count"] += 1
            st_box["graded_count"] += 1
            if item["hit"] is True:
                box["directional_hits"] += 1
                st_box["directional_hits"] += 1

    for ev in events:
        init_src = ev["first_source"]
        if init_src in src_stats:
            src_stats[init_src]["events_initiated"] += 1
        if len(ev["sources"]) >= 2:
            if init_src in src_stats:
                src_stats[init_src]["multi_source_leads"] += 1
            for s in ev["sources"]:
                if s in src_stats:
                    src_stats[s]["multi_source_participations"] += 1

    source_list = []
    for box in sorted(src_stats.values(), key=lambda x: x["archived_count"], reverse=True):
        entry = {
            "source": box["source"],
            "label_kr": box["label_kr"],
            "archived_count": box["archived_count"],
            "graded_count": box["graded_count"],
            "events_initiated": box["events_initiated"],
            "multi_source_leads": box["multi_source_leads"],
            "multi_source_participations": box["multi_source_participations"],
        }
        # Only expose derived rates & 95% Wilson CI once global sample gate >= 100 is satisfied
        if is_ready and box["graded_count"] > 0:
            ci_lo, ci_hi = wilson_ci_95(box["directional_hits"], box["graded_count"])
            entry["lead_rate_pct"] = round(
                (box["multi_source_leads"] / box["multi_source_participations"]) * 100.0, 1
            ) if box["multi_source_participations"] > 0 else None
            entry["novelty_rate_pct"] = round(
                (box["events_initiated"] / box["archived_count"]) * 100.0, 1
            ) if box["archived_count"] > 0 else None
            entry["directional_acc_pct"] = round(
                (box["directional_hits"] / box["graded_count"]) * 100.0, 1
            )
            entry["directional_ci95_pct"] = [ci_lo, ci_hi]
        source_list.append(entry)

    signal_type_summary: dict[str, dict] = {}
    for k, st_box in sig_stats.items():
        s_entry = {
            "label_kr": st_box["label_kr"],
            "archived_count": st_box["archived_count"],
            "graded_count": st_box["graded_count"],
        }
        if is_ready and st_box["graded_count"] > 0:
            s_lo, s_hi = wilson_ci_95(st_box["directional_hits"], st_box["graded_count"])
            s_entry["directional_acc_pct"] = round((st_box["directional_hits"] / st_box["graded_count"]) * 100.0, 1)
            s_entry["directional_ci95_pct"] = [s_lo, s_hi]
        signal_type_summary[k] = s_entry

    payload = {
        "schema_version": "1.0",
        "patch_version": TERMINAL_VERSION,
        "updated_at": now_kst,
        "status": "READY" if is_ready else "WARMING_UP",
        "status_label_kr": (
            f"평가 활성화 ({graded_samples}/{MIN_SAMPLES_FOR_EVAL}건)"
            if is_ready
            else f"WARMING UP ({graded_samples}/{MIN_SAMPLES_FOR_EVAL}건)"
        ),
        "leaderboard_enabled": False,
        "min_samples_required": MIN_SAMPLES_FOR_EVAL,
        "graded_samples": graded_samples,
        "total_archived": total_archived,
        "merged_events_total": len(events),
        "multi_source_events_total": len(multi_source_events),
        "scoring_definitions": {
            "event_merge_rule": f"동일 티커 1개 이상 일치 또는 제목 핵심 토큰 Jaccard >= {TITLE_JACCARD_THRESHOLD} + {EVENT_MERGE_WINDOW_HOURS}시간(±2일) 창 내 복수 출처 글을 1개 사건으로 병합",
            "lead_metric": "선행성(Lead): 다출처(2개 이상) 병합 사건 중 최초 포착 출처 비율 (단독 보도 제외)",
            "novelty_metric": "신규성(Novelty): 전체 포착 중 기존 48시간 사건 중복이 아닌 신규 사건 최초 개시 비율",
            "direction_metric": "방향성(Direction): [선행] 추세 방향 · [역발상-과열] 하락 채점 · [역발상-패닉] 반등 채점 (5거래일 실측 + 95% Wilson 신뢰구간)",
            "sample_gate_policy": f"5거래일 사후 채점 표본 {MIN_SAMPLES_FOR_EVAL}건 미만 구간에서는 WARMING UP만 표시하며 출처 순위표를 만들지 않음",
        },
        "by_signal_type": signal_type_summary,
        "sources": source_list,
    }

    if save_state:
        write_json_atomic(OUT_PATH, payload)
    print(
        f"[SOURCE EVAL {TERMINAL_VERSION}] {payload['status_label_kr']} | archived={total_archived} | merged_events={len(events)} (multi-source={len(multi_source_events)})",
        flush=True,
    )
    return payload


if __name__ == "__main__":
    run_source_evaluation()
