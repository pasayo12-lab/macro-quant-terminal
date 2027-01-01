"""
v5.7.0 — Hash-Keyed Korean Translation Cache (state/translation_cache.json)
- Keyed by normalized title SHA-1 hash so the same English headline is never re-translated.
- Auto-prunes to MAX_CACHE_ENTRIES (500) and MAX_AGE_DAYS (30) on every save (atomic I/O).
- Preserves tickers, official macro indicators, and numbers verbatim.
- Preserves uncertainty wording ("~라는 관측/주장/가능성") for rumor/unverified items.
- Returns original English honestly on API error/missing key (zero fabricated translations).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import STATE_DIR  # noqa: E402
from pipeline_utils import load_json_safe, write_json_atomic  # noqa: E402

KST = timezone(timedelta(hours=9))
CACHE_PATH = STATE_DIR / "translation_cache.json"
MAX_CACHE_ENTRIES = 500
MAX_AGE_DAYS = 30

_LATIN_RE = re.compile(r"[A-Za-z]")
_HANGUL_RE = re.compile(r"[가-힣]")


def text_hash(text: str) -> str:
    norm = re.sub(r"\s+", " ", str(text or "").strip().lower())
    return hashlib.sha1(norm.encode("utf-8", errors="ignore")).hexdigest()[:16]


def is_mostly_english(text: str) -> bool:
    """Return True when text is predominantly English (prevents false positives on Korean + ticker titles)."""
    s = str(text or "").strip()
    if not s:
        return False
    latin = len(_LATIN_RE.findall(s))
    hangul = len(_HANGUL_RE.findall(s))
    if latin < 8:
        return False
    total_alpha = latin + hangul
    if total_alpha <= 0:
        return False
    return (hangul / float(total_alpha)) < 0.25


def translate_outcome_kr(label: str) -> str:
    """Deterministic Korean localization for common Polymarket leading outcome labels."""
    raw = str(label or "").strip()
    if not raw:
        return ""
    low = raw.lower()
    exact = {
        "yes": "예 (Yes)",
        "no": "아니오 (No)",
        "no change": "금리 동결",
        "hold": "동결",
        "pause": "동결",
        "cut": "금리 인하",
        "hike": "금리 인상",
        "rate cut": "금리 인하",
        "rate hike": "금리 인상",
    }
    if low in exact:
        return exact[low]
    # Handle patterns like "25 bps decrease", "50+ bps decrease", "25 bps increase"
    m = re.match(r"^(\d+)(\+?)\s*bps?\s*(decrease|cut|lower|reduction)$", low)
    if m:
        return f"{m.group(1)}bp{m.group(2)} 인하"
    m = re.match(r"^(\d+)(\+?)\s*bps?\s*(increase|hike|raise)$", low)
    if m:
        return f"{m.group(1)}bp{m.group(2)} 인상"
    if "no change" in low:
        return "금리 동결"
    return raw


def _load_and_prune_cache() -> dict[str, dict]:
    raw = load_json_safe(CACHE_PATH, default={}) or {}
    entries = raw.get("entries") if isinstance(raw, dict) else {}
    if not isinstance(entries, dict):
        return {}
    cutoff = (datetime.now(KST) - timedelta(days=MAX_AGE_DAYS)).strftime("%Y-%m-%d")
    pruned: dict[str, dict] = {}
    for k, v in entries.items():
        if not isinstance(v, dict) or not v.get("ko"):
            continue
        last_used = str(v.get("last_used") or v.get("created") or "")[:10]
        if last_used and last_used < cutoff:
            continue
        pruned[str(k)] = v
    return pruned


def _save_cache(entries: dict[str, dict]) -> None:
    # Keep newest MAX_CACHE_ENTRIES by last_used
    if len(entries) > MAX_CACHE_ENTRIES:
        ordered = sorted(
            entries.items(),
            key=lambda kv: str(kv[1].get("last_used") or kv[1].get("created") or ""),
            reverse=True,
        )[:MAX_CACHE_ENTRIES]
        entries = dict(ordered)
    payload = {
        "schema_version": "1.0",
        "updated_at_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "max_entries": MAX_CACHE_ENTRIES,
        "max_age_days": MAX_AGE_DAYS,
        "count": len(entries),
        "entries": entries,
    }
    write_json_atomic(CACHE_PATH, payload)


def batch_translate_to_korean(items: list[dict], timeout_s: float = 10.0) -> dict[str, str]:
    """
    Translate a batch of English headlines/titles to Korean using hash cache + 1 Gemini call.
    Each item: {"key": str, "text": str, "is_rumor": bool (optional)}.
    Returns mapping: key -> translated Korean string (only for successfully translated items).
    """
    if not items:
        return {}
    today = datetime.now(KST).strftime("%Y-%m-%d")
    cache = _load_and_prune_cache()
    result: dict[str, str] = {}
    misses: list[dict] = []
    cache_mutated = False

    for it in items:
        key = str(it.get("key") or "")
        text = str(it.get("text") or "").strip()
        if not key or not text or not is_mostly_english(text):
            continue
        h = text_hash(text)
        hit = cache.get(h)
        if hit and str(hit.get("ko") or "").strip():
            result[key] = str(hit["ko"]).strip()
            if hit.get("last_used") != today:
                hit["last_used"] = today
                cache_mutated = True
        else:
            misses.append({"idx": len(misses), "key": key, "hash": h, "text": text[:200], "is_rumor": bool(it.get("is_rumor"))})

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if misses and api_key:
        batch = misses[:30]
        sample = [{"idx": m["idx"], "text": m["text"], "is_rumor": m["is_rumor"]} for m in batch]
        prompt = (
            "당신은 금융·거시경제 뉴스 번역가입니다. 아래 영어 제목/질문을 자연스러운 한국어(65자 이내)로 번역하세요.\n"
            "필수 규칙:\n"
            "1) 티커(NVDA, QQQ, SPY 등)·공식 지표명(FOMC, CPI, PCE, VIX, GDP, EPS)·숫자·고유명사는 원문 그대로 유지.\n"
            "2) is_rumor가 true인 항목은 절대 단정적으로 번역하지 말고 '~라는 관측', '~라는 주장', '~가능성' 등 불확실성 표현 유지.\n"
            "3) 투자 권유(사세요/파세요/추천) 표현 절대 금지.\n"
            'JSON만 출력: {"items":[{"idx":0,"ko":"한국어 번역"}]}'
        )
        payload = {
            "contents": [{"parts": [{"text": prompt}, {"text": json.dumps(sample, ensure_ascii=False)}]}],
            "generationConfig": {"temperature": 0.15, "maxOutputTokens": 2400, "responseMimeType": "application/json"},
        }
        models = ("gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-2.0-flash")
        last_err = ""
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                req = urllib.request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=max(timeout_s, 14.0)) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                raw_out = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "")
                clean_out = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_out.strip(), flags=re.IGNORECASE)
                m_obj = re.search(r"\{[\s\S]*\}", clean_out)
                parsed = json.loads(m_obj.group(0)) if m_obj else None
                if isinstance(parsed, dict) and isinstance(parsed.get("items"), list):
                    added = 0
                    for row in parsed["items"]:
                        idx = row.get("idx")
                        ko = str(row.get("ko") or "").strip()
                        if isinstance(idx, int) and 0 <= idx < len(batch) and ko:
                            m = batch[idx]
                            result[m["key"]] = ko[:110]
                            cache[m["hash"]] = {
                                "orig": m["text"][:160],
                                "ko": ko[:110],
                                "created": today,
                                "last_used": today,
                            }
                            cache_mutated = True
                            added += 1
                    print(f"[TRANSLATE] model={model} translated={added}/{len(batch)} cache_total={len(cache)}", flush=True)
                    break
                last_err = f"{model}: bad_json"
            except Exception as exc:
                last_err = f"{model}: {type(exc).__name__} {getattr(exc, 'code', '')}".strip()
                continue
        else:
            print(f"[TRANSLATE] fallback_original ({last_err})", flush=True)

    if cache_mutated or (CACHE_PATH.exists() and len(cache) > MAX_CACHE_ENTRIES):
        try:
            _save_cache(cache)
        except Exception:
            pass

    return result
