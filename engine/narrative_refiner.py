"""
v3.9.2 (v3.9-C) — A+B Hybrid Narrative Refiner & Noise Gate Engine.

Track A (Terminal Self-Collection — runs 365 days even with PC off):
  - Existing official quant states (daily_briefing, polymarket_pulse, macro_debate,
    market_breadth, ohlcv_scan) + Yahoo Finance US headline RSS (fast 5s timeout).
Track B (Google Workspace Macro_Bee_Inbox — Manual + External AI Hybrid):
  - Optional BEE_INBOX_URL (Apps Script JSON endpoint or published CSV) with optional
    BEE_INBOX_TOKEN, plus optional local state/bee_inbox_manual.json synced via
    Antigravity Google Sheets/Drive plugins.
  - Honestly reports track_b_status = "STANDBY" (unconfigured), "CONNECTED_EMPTY" (empty sheet),
    "AUTH_ERROR" (token/API error response), or "FETCH_ERROR" (network/parse failure).

Outputs:
  - state/narrative_feed.json       (public read-only refined feed; visitor AI cost = 0)
  - state/narrative_archive.jsonl   (deduplicated learning log for v4.0 source scoring)
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import STATE_DIR, TERMINAL_VERSION  # noqa: E402
from pipeline_utils import load_json_safe, write_json_atomic  # noqa: E402
from translation_cache import batch_translate_to_korean, is_mostly_english  # noqa: E402

RSS_URL = "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EIXIC,SOXX,NVDA&region=US&lang=en-US"
ARCHIVE_PATH = STATE_DIR / "narrative_archive.jsonl"
FEED_PATH = STATE_DIR / "narrative_feed.json"
MANUAL_INBOX_PATH = STATE_DIR / "bee_inbox_manual.json"
MAX_FEED_ITEMS = 24
MAX_ARCHIVE_LINES = 5000
KST = timezone(timedelta(hours=9))

OFFICIAL_CUES = (
    "fed", "fomc", "powell", "cpi", "pce", "gdp", "payroll", "jobs report",
    "treasury", "bok", "한국은행", "금통위", "재정경제부", "sec", "bls", "bea",
    "earnings", "beats", "misses", "guidance", "official", "wsj",
    "fred", "공식", "발표", "실적", "지표",
)
RUMOR_CUES = (
    "prediction:", "rumor", "sources say", "reportedly", "could", "might", "may",
    "speculat", "weighs", "considers", "talks to", "alleged", "unconfirmed",
    "찌라시", "루머", "카더라", "가능성", "미확인", "전해졌", "소문", "관측", "썰",
)


def _compile_cue_patterns(cues: tuple[str, ...]) -> list[re.Pattern]:
    pats: list[re.Pattern] = []
    for cue in cues:
        c = cue.strip().lower()
        if not c:
            continue
        if all(ord(ch) < 128 for ch in c):
            # Word-boundary matching prevents 'bea' matching 'beat' or 'sec' matching 'sector'
            if c.endswith(":"):
                pats.append(re.compile(r"\b" + re.escape(c)))
            else:
                pats.append(re.compile(r"\b" + re.escape(c) + r"\b"))
        else:
            pats.append(re.compile(re.escape(c)))
    return pats


_OFFICIAL_RES = _compile_cue_patterns(OFFICIAL_CUES)
_RUMOR_RES = _compile_cue_patterns(RUMOR_CUES)

_BLUESKY_HANDLES: tuple[tuple[str, bool], ...] = (
    ("unusualwhales.bsky.social", True),
    ("carlquintanilla.bsky.social", True),
    ("reuters.com", False),
    ("bloomberg.com", False),
    ("wsj.com", False),
)
_SOCIAL_MARKET_RE = re.compile(
    r"\b(?:fed|fomc|cpi|pce|gdp|payroll|tariff|yield|treasury|recession|inflation|rate cut|rate hike|"
    r"s&p|nasdaq|dow|vix|nvidia|nvda|apple|aapl|microsoft|msft|google|googl|meta|amazon|amzn|tesla|tsla|"
    r"amd|tsmc|asml|broadcom|avgo|semiconductor|chip|ai|gpu|datacenter|earnings|guidance|stock|stocks|market|markets|oil|gold|bitcoin|btc)\b",
    re.IGNORECASE,
)
_HN_TECH_RE = re.compile(
    r"\b(?:nvidia|nvda|semiconductor|tsmc|asml|chip|chips|gpu|datacenter|data center|openai|anthropic|"
    r"ai|llm|apple|google|microsoft|meta|amazon|tesla|amd|intel|broadcom|tariff|fed|economy|recession|ipo|cloud)\b",
    re.IGNORECASE,
)


def _parse_signal_type(title: str, raw_text: str = "", explicit: str | None = None) -> tuple[str, int]:
    """Parse 3-way agreed signal tag: [선행] | [역발상-과열] (-1) | [역발상-패닉] (+1) | general (0)."""
    if explicit in ("lead", "contrarian_euphoria", "contrarian_panic", "general"):
        if explicit == "contrarian_euphoria":
            return explicit, -1
        if explicit == "contrarian_panic":
            return explicit, 1
        return explicit, 0
    blob = f"{title} {raw_text}"
    if "[역발상-과열]" in blob or "[역발상:과열]" in blob:
        return "contrarian_euphoria", -1
    if "[역발상-패닉]" in blob or "[역발상:패닉]" in blob:
        return "contrarian_panic", 1
    if "[선행]" in blob:
        return "lead", 0
    return "general", 0


def _now_kst() -> datetime:
    return datetime.now(KST)


def _item_id(track: str, dedup_key: str, url: str = "") -> str:
    raw = f"{track}|{dedup_key.strip().lower()}|{url.strip().lower()}"
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:12]


def _extract_tickers(text: str) -> list[str]:
    found = re.findall(r"\b(?:SPY|QQQ|SOXX|SOXL|QLD|TQQQ|NVDA|AMD|TSLA|AAPL|MSFT|META|GOOGL|AMZN|AVGO|PLTR|SCHD|TLT|GLD|IBIT)\b", text.upper())
    kr = re.findall(r"\b\d{6}(?:\.(?:KS|KQ))?\b", text.upper())
    out: list[str] = []
    for tk in found + kr:
        if tk not in out:
            out.append(tk)
    return out[:5]


def _http_get_text(url: str, timeout: float = 5.0, headers: dict | None = None) -> str:
    req_headers = {"User-Agent": f"Mozilla/5.0 (MacroQuantTerminal/{TERMINAL_VERSION.lstrip('v')})"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    for enc in ("utf-8", "utf-8-sig", "cp949", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", errors="ignore")


def _load_macro_ctx() -> dict:
    brief = load_json_safe(STATE_DIR / "daily_briefing.json", default={}) or {}
    poly = load_json_safe(STATE_DIR / "polymarket_pulse.json", default={}) or {}
    deb = load_json_safe(STATE_DIR / "macro_debate.json", default={}) or {}
    breadth = load_json_safe(STATE_DIR / "market_breadth.json", default={}) or {}
    ohlcv = load_json_safe(STATE_DIR / "ohlcv_scan.json", default={}) or {}
    orch = load_json_safe(STATE_DIR / "orchestrator.json", default={}) or {}

    pulse = ((brief.get("engine1_56asset_ml") or {}).get("macro_pulse")) or {}
    vix_now = (pulse.get("VIX 공포지수") or {}).get("now")
    targets = ohlcv.get("targets") or {}
    qqq_d = ((targets.get("QQQ") or {}).get("daily")) or {}
    zbt = breadth.get("zbt") or {}
    cb = orch.get("circuit_breaker") or {}
    return {
        "as_of_date": brief.get("us_market_close_date") or "",
        "vix": vix_now,
        "qqq_vs_ma200_pct": qqq_d.get("vs_ma200_pct"),
        "zbt_state": zbt.get("state") or "NO_DATA",
        "zbt_ema10": zbt.get("ema10"),
        "zbt_label": zbt.get("label_kr") or "",
        "poly_up_prob": poly.get("gambler_up_prob_pct"),
        "poly_risk": poly.get("risk_on_score_0_100"),
        "poly_markets": poly.get("top_markets") or [],
        "macro_regime": (deb.get("regime") or {}).get("name") or "",
        "macro_verdict": (deb.get("debate") or {}).get("verdict_kr") or "",
        "cb_count": int(cb.get("triggered_count") or 0),
        "raw_breadth": breadth,
        "raw_debate": deb,
        "raw_poly": poly,
    }


def _collect_track_a(ctx: dict) -> list[dict]:
    now_str = _now_kst().strftime("%Y-%m-%d %H:%M KST")
    items: list[dict] = []

    # 1. Official Breadth (WSJ NYSE ZBT)
    bz = (ctx.get("raw_breadth") or {}).get("zbt") or {}
    if bz.get("state") and bz.get("state") != "NO_DATA":
        ema_txt = f"{float(bz['ema10']):.3f}" if bz.get("ema10") is not None else "-"
        days_txt = bz.get("days_collected", 0)
        items.append({
            "track": "A",
            "dedup_key": "zbt_nyse",
            "source_type": "official_quant",
            "channel": "WSJ NYSE 시장 폭 (ZBT)",
            "title": f"NYSE ZBT EMA10 {ema_txt} · {bz.get('label_kr', '누적 중')} ({days_txt}일차)",
            "title_ko": f"공식 거래소 시장 폭(ZBT) EMA10 {ema_txt} — {bz.get('label_kr', '누적 중')}",
            "raw_text": f"공식 WSJ NYSE/NASDAQ 일봉 기반 ZBT 상태 {bz.get('state')}, 누적 {days_txt}일",
            "url": "",
            "timestamp": (ctx.get("raw_breadth") or {}).get("as_of_date") or now_str,
            "tickers": ["SPY", "QQQ"],
            "force_trust": "official",
            "volume_usd": None,
        })

    # 2. Macro Debate Official Cross-Asset Regime
    deb = ctx.get("raw_debate") or {}
    if deb.get("status") == "OK":
        reg_name = (deb.get("regime") or {}).get("name") or "거시 탐색"
        verdict = re.sub(r"<[^>]+>", "", str((deb.get("debate") or {}).get("verdict_kr") or "")).strip()
        items.append({
            "track": "A",
            "dedup_key": "macro_debate_regime",
            "source_type": "official_quant",
            "channel": "FRED·선물 교차자산 체제",
            "title": f"거시 체제 [{reg_name}] — {verdict[:90]}",
            "title_ko": f"교차자산 거시 체제: {reg_name}" + (f" · {verdict[:65]}" if verdict else ""),
            "raw_text": verdict,
            "url": "",
            "timestamp": deb.get("computed_at") or now_str,
            "tickers": ["SPY", "TLT", "GLD"],
            "force_trust": "official",
            "volume_usd": None,
        })

    # 3. Polymarket top 3 bets (liquidity distinguishes consensus vs thin rumor)
    for pm in (ctx.get("poly_markets") or [])[:3]:
        title = str(pm.get("title") or "").strip()
        if not title:
            continue
        vol = float(pm.get("volume_24h_usd") or 0)
        lead = str(pm.get("lead_outcome") or "")
        prob = pm.get("lead_prob_pct", "-")
        cat = str(pm.get("category") or "거시")
        interp = re.sub(r"<[^>]+>", "", str(pm.get("interp_kr") or "")).strip()
        items.append({
            "track": "A",
            "dedup_key": f"poly|{title.strip().lower()}",
            "source_type": "polymarket",
            "channel": f"Polymarket ({cat})",
            "title": f"{title} → {lead} ({prob}%)",
            "title_ko": f"[{cat}] {title[:55]} → {lead} {prob}%",
            "raw_text": interp,
            "url": "",
            "timestamp": (ctx.get("raw_poly") or {}).get("fetched_at") or now_str,
            "tickers": _extract_tickers(title),
            "force_trust": "consensus" if vol >= 500000 else "rumor",
            "volume_usd": round(vol, 0),
        })

    # 4. Fast Yahoo Finance RSS Headlines (graceful skip on offline/timeout)
    try:
        xml_txt = _http_get_text(RSS_URL, timeout=5.0, headers={"Accept": "application/rss+xml, application/xml, text/xml"})
        root = ET.fromstring(xml_txt)
        seen: set[str] = set()
        rss_added = 0
        for node in root.findall(".//item"):
            title = (node.findtext("title") or "").strip()
            link = (node.findtext("link") or "").strip()
            pub = (node.findtext("pubDate") or "").strip()
            if not title or title.lower() in seen:
                continue
            seen.add(title.lower())
            items.append({
                "track": "A",
                "dedup_key": f"rss|{(link or title).strip().lower()}",
                "source_type": "rss_news",
                "channel": "Yahoo Finance RSS",
                "title": title[:160],
                "title_ko": "",
                "raw_text": title[:200],
                "url": link if link.startswith("http") else "",
                "timestamp": pub[:25] or now_str,
                "tickers": _extract_tickers(title),
                "force_trust": None,
                "volume_usd": None,
            })
            rss_added += 1
            if rss_added >= 5:
                break
    except Exception:
        pass

    # 5. Free Official Bluesky Public REST API (getAuthorFeed, zero auth, fast parallel)
    items.extend(_collect_bluesky_posts(now_str))

    # 6. Free Official Hacker News Algolia API (front_page AI/semiconductor/macro narratives)
    items.extend(_collect_hn_tech_narratives(now_str))

    return items


def _truncate_word_boundary(text: str, max_len: int = 125) -> str:
    """Truncate text at a clean word boundary with ellipsis so words are never cut mid-word."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len].rstrip()
    if " " in cut and cut.rfind(" ") >= int(max_len * 0.55):
        cut = cut[:cut.rfind(" ")].rstrip(" ,;:-")
    return cut + "…"


def _collect_bluesky_posts(now_str: str) -> list[dict]:
    """Fetch recent market/macro posts from verified Bluesky finance handles via public REST API."""
    def _fetch_handle(handle: str, is_social: bool) -> list[dict]:
        url = f"https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?actor={urllib.parse.quote(handle)}&limit=5"
        out: list[dict] = []
        try:
            body = _http_get_text(url, timeout=4.0, headers={"Accept": "application/json"})
            data = json.loads(body)
            for row in (data.get("feed") or [])[:5]:
                post = row.get("post") or {}
                rec = post.get("record") or {}
                txt = re.sub(r"\s+", " ", str(rec.get("text") or "")).strip()
                if len(txt) < 20:
                    continue
                tks = _extract_tickers(txt)
                if not tks and not _SOCIAL_MARKET_RE.search(txt):
                    continue
                uri = str(post.get("uri") or "")
                rkey = uri.rsplit("/", 1)[-1] if "/" in uri else ""
                post_url = f"https://bsky.app/profile/{handle}/post/{rkey}" if rkey else f"https://bsky.app/profile/{handle}"
                created = str(rec.get("createdAt") or now_str)[:19]
                short_txt = _truncate_word_boundary(txt, 125)
                out.append({
                    "track": "A",
                    "dedup_key": f"bsky|{handle}|{rkey or short_txt[:60].lower()}",
                    "source_type": "bluesky",
                    "channel": f"bluesky/@{handle}",
                    "signal_type": "lead",
                    "title": f"[선행] {short_txt}",
                    "title_ko": "",
                    "raw_text": _truncate_word_boundary(txt, 210),
                    "url": post_url,
                    "timestamp": created,
                    "tickers": tks,
                    "force_trust": "rumor",
                    "volume_usd": None,
                })
                if len(out) >= 1:
                    break
        except Exception:
            pass
        return out

    collected: list[dict] = []
    try:
        with ThreadPoolExecutor(max_workers=5) as ex:
            futs = [ex.submit(_fetch_handle, h, is_soc) for h, is_soc in _BLUESKY_HANDLES]
            for f in as_completed(futs, timeout=6.0):
                try:
                    collected.extend(f.result())
                except Exception:
                    pass
    except Exception:
        pass
    return collected[:4]


def _collect_hn_tech_narratives(now_str: str) -> list[dict]:
    """Fetch AI/semiconductor/macro tech stories from Hacker News Algolia free API."""
    url = "https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=20"
    out: list[dict] = []
    try:
        body = _http_get_text(url, timeout=4.0, headers={"Accept": "application/json"})
        data = json.loads(body)
        for hit in (data.get("hits") or []):
            title = str(hit.get("title") or "").strip()
            pts = int(hit.get("points") or 0)
            if not title or pts < 30:
                continue
            tks = _extract_tickers(title)
            if not tks and not _HN_TECH_RE.search(title):
                continue
            obj_id = str(hit.get("objectID") or "")
            link = str(hit.get("url") or "").strip()
            if not link.startswith("http") and obj_id:
                link = f"https://news.ycombinator.com/item?id={obj_id}"
            created = str(hit.get("created_at") or now_str)[:19]
            out.append({
                "track": "A",
                "dedup_key": f"hn|{obj_id or title.lower()}",
                "source_type": "hn",
                "channel": "hn/front_page",
                "signal_type": "lead",
                "title": f"[선행] {_truncate_word_boundary(title, 115)} (HN {pts}pt)",
                "title_ko": "",
                "raw_text": f"[선행] Hacker News {pts}pt: {_truncate_word_boundary(title, 175)}",
                "url": link,
                "timestamp": created,
                "tickers": tks,
                "force_trust": "rumor",
                "volume_usd": None,
            })
            if len(out) >= 3:
                break
    except Exception:
        pass
    return out


def _detect_reddit_velocity(track_b_raw: list[dict], now: datetime) -> list[dict]:
    """Detect 6h ticker mention spikes across existing Reddit RSS items (zero extra HTTP calls)."""
    cutoff = now - timedelta(hours=6)
    counts: dict[str, dict] = {}

    def _scan_row(title: str, raw_text: str, tickers: list[str], ts_str: str, url: str) -> None:
        dt = _parse_ts_kst(ts_str, now)
        if dt is not None and dt < cutoff:
            return
        tks = tickers or _extract_tickers(f"{title} {raw_text}")
        if not tks:
            return
        sdir = _infer_sentiment_dir(f"{title} {raw_text}")
        for tk in tks[:3]:
            if tk == "MACRO":
                continue
            box = counts.setdefault(tk, {"count": 0, "bull": 0, "bear": 0, "sample_url": ""})
            box["count"] += 1
            if sdir > 0:
                box["bull"] += 1
            elif sdir < 0:
                box["bear"] += 1
            if not box["sample_url"] and str(url or "").startswith("http"):
                box["sample_url"] = url

    for r in track_b_raw:
        ch = str(r.get("channel") or "").lower()
        u = str(r.get("url") or "").lower()
        if "reddit" in ch or "r/" in ch or "reddit.com" in u:
            _scan_row(str(r.get("title") or ""), str(r.get("raw_text") or ""), r.get("tickers") or [], str(r.get("timestamp") or ""), str(r.get("url") or ""))

    if ARCHIVE_PATH.exists():
        try:
            for ln in ARCHIVE_PATH.read_text(encoding="utf-8", errors="replace").splitlines()[-300:]:
                if not ln.strip():
                    continue
                rec = json.loads(ln)
                ch = str(rec.get("channel") or "").lower()
                if "reddit" in ch or "r/" in ch:
                    _scan_row(str(rec.get("title") or ""), "", rec.get("tickers") or [], str(rec.get("timestamp") or rec.get("date") or ""), "")
        except Exception:
            pass

    now_str = now.strftime("%Y-%m-%d %H:%M KST")
    alerts: list[dict] = []
    for tk, box in sorted(counts.items(), key=lambda kv: kv[1]["count"], reverse=True):
        if box["count"] < 3:
            continue
        is_panic = box["bear"] > box["bull"]
        sig_type = "contrarian_panic" if is_panic else "contrarian_euphoria"
        tag = "[역발상-패닉]" if is_panic else "[역발상-과열]"
        tone_kr = "공포·매도 언급 급증" if is_panic else "환호·관심 언급 급증"
        alerts.append({
            "track": "A",
            "dedup_key": f"reddit_vel|{now.strftime('%Y-%m-%d')}|{tk}",
            "source_type": "reddit_vel",
            "channel": "reddit_vel/6h",
            "signal_type": sig_type,
            "title": f"{tag} Reddit 6h 언급 급증: {tk} ({box['count']}건 · {tone_kr})",
            "title_ko": f"{tag} 레딧 6시간 언급 급증: {tk} ({box['count']}건 · {tone_kr})",
            "raw_text": f"{tag} 기존 레딧 RSS 6시간 내 {tk} {box['count']}건 집중 언급 (긍정 {box['bull']} / 부정 {box['bear']})",
            "url": box["sample_url"],
            "timestamp": now_str,
            "tickers": [tk],
            "force_trust": "rumor",
            "volume_usd": None,
        })
        if len(alerts) >= 2:
            break
    return alerts


def _unwrap_redirect_url(url: str) -> str:
    """Unwrap Meta AI (l.meta.ai/?u=...) or Google (google.com/url?q=...) redirect URLs."""
    u = str(url or "").strip()
    if not u.startswith("http"):
        return ""
    try:
        parsed = urllib.parse.urlparse(u)
        host = (parsed.netloc or "").lower()
        qs = urllib.parse.parse_qs(parsed.query)
        if "l.meta.ai" in host and qs.get("u"):
            cand = urllib.parse.unquote(qs["u"][0]).strip()
            if cand.startswith("http"):
                return cand
        if "google.com" in host and parsed.path == "/url":
            for k in ("q", "url"):
                if qs.get(k):
                    cand = urllib.parse.unquote(qs[k][0]).strip()
                    if cand.startswith("http"):
                        return cand
    except Exception:
        pass
    return u


def _normalize_ticker_list(items: list[str]) -> tuple[list[str], int, int]:
    """Normalize 6-digit KR codes to .KS, filter meta tags, and count (raw_non_meta, invalid) for quality monitoring."""
    out: list[str] = []
    skip = {"MACRO", "NONE", "NULL", "N/A", "ALL", "MARKET", "ETC", "-"}
    valid_re = re.compile(r"^(?:[A-Z]{1,6}(?:[.-][A-Z0-9]{1,3})?|\d{6}\.(?:KS|KQ)|\^[A-Z0-9]{1,8})$")
    checked = 0
    invalid = 0
    for raw in items:
        tk = str(raw or "").strip().upper()
        if not tk or tk in skip:
            continue
        checked += 1
        if re.fullmatch(r"\d{6}", tk):
            tk = f"{tk}.KS"
        if not valid_re.fullmatch(tk):
            invalid += 1
            continue
        if tk not in out:
            out.append(tk)
        if len(out) >= 5:
            break
    return out, checked, invalid


def _normalize_bee_row(row: dict, default_channel: str = "Macro_Bee_Inbox") -> dict | None:
    if not isinstance(row, dict):
        return None
    # Support both English contract keys and Korean Google Sheet header names
    def pick(*keys: str) -> str:
        for k in keys:
            if k in row and row[k] is not None and str(row[k]).strip():
                return str(row[k]).strip()
        return ""

    title = pick("title", "제목", "headline")
    raw_text = pick("raw_text", "content", "핵심내용", "내용", "summary")
    if not title and not raw_text:
        return None
    if not title:
        title = raw_text[:80]

    src_raw = pick("source_type", "출처", "source").lower()
    if any(k in src_raw for k in ("gemini", "제미나이")):
        src_type = "gemini"
    elif any(k in src_raw for k in ("muse", "뮤즈")):
        src_type = "muse"
    elif any(k in src_raw for k in ("report", "뉴스레터", "리포트", "news")):
        src_type = "newsletter"
    elif any(k in src_raw for k in ("manual", "수동", "직접")):
        src_type = "manual"
    else:
        src_type = "external"

    tickers_raw = pick("ticker_tags", "tickers", "관련티커", "티커")
    if isinstance(row.get("tickers"), list):
        tickers, tk_checked, tk_invalid = _normalize_ticker_list([str(t) for t in row["tickers"]])
    elif tickers_raw:
        tickers, tk_checked, tk_invalid = _normalize_ticker_list(re.split(r"[,\s;/]+", tickers_raw))
    else:
        tickers, tk_checked, tk_invalid = _normalize_ticker_list(_extract_tickers(f"{title} {raw_text}"))

    url = _unwrap_redirect_url(pick("url", "link", "링크"))
    return {
        "track": "B",
        "dedup_key": f"bee|{(url or title).strip().lower()}",
        "source_type": src_type,
        "channel": pick("channel", "채널명", "채널") or default_channel,
        "title": title[:160],
        "title_ko": title[:120],
        "raw_text": raw_text[:400],
        "url": url,
        "timestamp": pick("timestamp", "날짜", "date") or _now_kst().strftime("%Y-%m-%d %H:%M KST"),
        "tickers": tickers,
        "_tk_checked": tk_checked,
        "_tk_invalid": tk_invalid,
        "force_trust": None,
        "volume_usd": None,
    }


def _collect_track_b() -> tuple[list[dict], str]:
    items: list[dict] = []
    sources_used: list[str] = []

    # 1. Local plugin drop file (Antigravity Google Sheets/Drive plugins can write here)
    if MANUAL_INBOX_PATH.exists():
        manual_data = load_json_safe(MANUAL_INBOX_PATH, default=[])
        rows = manual_data.get("rows", []) if isinstance(manual_data, dict) else (manual_data if isinstance(manual_data, list) else [])
        added = 0
        for r in rows[:50]:
            norm = _normalize_bee_row(r, "Workspace 로컬 동기화")
            if norm:
                items.append(norm)
                added += 1
        if added > 0:
            sources_used.append(f"로컬시트({added})")

    # 2. Remote Google Apps Script JSON endpoint or published CSV URL
    inbox_url = os.environ.get("BEE_INBOX_URL", "").strip()
    inbox_token = os.environ.get("BEE_INBOX_TOKEN", "").strip()
    if inbox_url and inbox_url.startswith("https://"):
        req_url = inbox_url
        if inbox_token and "token=" not in req_url:
            sep = "&" if "?" in req_url else "?"
            req_url = f"{req_url}{sep}token={urllib.parse.quote(inbox_token)}"
        try:
            headers = {"Accept": "application/json, text/csv"}
            if inbox_token:
                headers["X-Bee-Token"] = inbox_token
            body = _http_get_text(req_url, timeout=6.0, headers=headers)
            stripped = body.lstrip()
            raw_rows: list[dict] = []
            if stripped.startswith("{") or stripped.startswith("["):
                parsed = json.loads(stripped)
                if isinstance(parsed, dict) and parsed.get("error"):
                    return items, "AUTH_ERROR"
                if isinstance(parsed, dict):
                    raw_rows = parsed.get("rows") or parsed.get("items") or parsed.get("data") or []
                elif isinstance(parsed, list):
                    raw_rows = parsed
            else:
                reader = csv.DictReader(io.StringIO(stripped))
                raw_rows = list(reader)
            added = 0
            for r in raw_rows[:50]:
                norm = _normalize_bee_row(r, "Macro_Bee_Inbox")
                if norm:
                    items.append(norm)
                    added += 1
            if added > 0:
                sources_used.append(f"Google Sheets({added})")
            else:
                return items, "CONNECTED_EMPTY"
        except Exception:
            if not items:
                return [], "FETCH_ERROR"

    if items:
        return items, f"ACTIVE ({', '.join(sources_used)})"
    return [], "STANDBY"


def _build_crosscheck_note(trust_level: str, item: dict, ctx: dict) -> str:
    bits: list[str] = []
    vix = ctx.get("vix")
    q200 = ctx.get("qqq_vs_ma200_pct")
    cb = ctx.get("cb_count", 0)
    zbt = ctx.get("zbt_state", "NO_DATA")

    if vix is not None:
        bits.append(f"VIX {float(vix):.2f}")
    if q200 is not None:
        bits.append(f"QQQ 200일선 {float(q200):+.1f}%")
    if zbt in ("ARMED", "TRIGGERED"):
        bits.append(f"ZBT {zbt}")
    if cb >= 2:
        bits.append(f"경보 {cb}건")
    snap = " · ".join(bits) if bits else "거시 기준 지표 참고"

    if item.get("source_type") == "polymarket" and item.get("volume_usd") is not None:
        vol_k = int(round(float(item["volume_usd"]) / 1000.0))
        if trust_level == "rumor":
            return f"24h 베팅액 ${vol_k:,}K로 호가가 얇아 과민 해석 주의 ({snap})"
        return f"실제 자금 ${vol_k:,}K 유입 컨센서스 — {snap}와 나란히 대조"
    if trust_level == "official":
        return f"공식 원천·정량 데이터 기반 체크포인트 ({snap})"
    if trust_level == "rumor":
        return f"추측·미확인 표현 감지 — {snap} 실제 숫자 변화가 동반되는지 확인 필요"
    return f"시장 기대·뉴스 흐름 참고 — 단기 추격 전 {snap} 자리 확인"


def _classify_trust_and_crosscheck(item: dict, ctx: dict) -> dict:
    forced = item.get("force_trust")
    low = f"{item.get('title', '')} {item.get('raw_text', '')}".lower()
    sig_type, _ = _parse_signal_type(item.get("title", ""), item.get("raw_text", ""), item.get("signal_type"))

    if forced in ("official", "consensus", "rumor"):
        trust_level = forced
    elif sig_type in ("contrarian_euphoria", "contrarian_panic") or "[미확인 화제]" in f"{item.get('title', '')} {item.get('raw_text', '')}":
        trust_level = "rumor"
    elif any(rx.search(low) for rx in _RUMOR_RES):
        trust_level = "rumor"
    elif any(rx.search(low) for rx in _OFFICIAL_RES):
        trust_level = "official"
    else:
        trust_level = "consensus"

    label_map = {
        "official": "🟢 공식 근거 확인",
        "consensus": "🟡 시장 기대·컨센서스",
        "rumor": "🔴 미확인 루머·과장 주의",
    }
    return {
        "id": _item_id(item["track"], item.get("dedup_key") or item["title"], item.get("url", "")),
        "track": item["track"],
        "source_type": item.get("source_type", "external"),
        "channel": item.get("channel", ""),
        "signal_type": sig_type,
        "title": item["title"],
        "title_ko": item.get("title_ko") or item["title"],
        "trust_level": trust_level,
        "trust_label": label_map[trust_level],
        "cross_check_note": _build_crosscheck_note(trust_level, item, ctx),
        "tickers": item.get("tickers") or [],
        "url": item.get("url") or "",
        "timestamp": item.get("timestamp") or "",
    }


def _enrich_with_gemini_once(items: list[dict], ctx: dict) -> tuple[list[dict], str]:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key or not items:
        return items, "quant_rules"

    sample = [
        {"idx": idx, "track": x["track"], "title": x["title"], "trust_level": x["trust_level"], "channel": x["channel"]}
        for idx, x in enumerate(items[:10])
    ]
    prompt = (
        "당신은 뉴스·루머 노이즈게이트 편집장입니다. 투자 권유(사세요/파세요/추천)는 절대 쓰지 말고 "
        "비자문 '날씨·자리 브리핑' 말투로만 각 항목의 쉬운 한국어 제목과 거시 지표 대조 1줄 코멘트를 JSON으로 작성하세요.\n"
        f"현재 공식 거시 스냅샷: VIX={ctx.get('vix')}, QQQ_200MA={ctx.get('qqq_vs_ma200_pct')}%, ZBT={ctx.get('zbt_state')}, CB={ctx.get('cb_count')}\n"
        '출력 형식(JSON만): {"items":[{"idx":0,"title_ko":"쉬운 한글 55자 이내","cross_check_note":"거시 숫자 대조 75자 이내"}]}'
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}, {"text": json.dumps(sample, ensure_ascii=False)}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 900, "responseMimeType": "application/json"},
    }
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = (((data.get("candidates") or [{}])[0].get("content") or {}).get("parts") or [{}])[0].get("text", "")
        parsed = json.loads(text) if text.strip().startswith("{") else None
        if not isinstance(parsed, dict) or not isinstance(parsed.get("items"), list):
            return items, "quant_rules"
        for row in parsed["items"]:
            idx = row.get("idx")
            if isinstance(idx, int) and 0 <= idx < len(items):
                tko = str(row.get("title_ko") or "").strip()
                note = str(row.get("cross_check_note") or "").strip()
                if tko:
                    items[idx]["title_ko"] = tko[:90]
                if note:
                    items[idx]["cross_check_note"] = note[:120]
        return items, "gemini"
    except Exception:
        return items, "quant_rules"


BULL_CUES = ("rally", "surge", "beat", "beats", "upgrade", "breakout", "record high", "bull", "상승", "급등", "돌파", "호실적", "강세", "매수")
BEAR_CUES = ("crash", "plunge", "drop", "miss", "misses", "downgrade", "recession", "selloff", "bear", "폭락", "급락", "하락", "우려", "둔화", "매도", "충격")


def _infer_sentiment_dir(title: str) -> int:
    low = str(title or "").lower()
    b = sum(1 for k in BULL_CUES if k in low)
    s = sum(1 for k in BEAR_CUES if k in low)
    if b > s:
        return 1
    if s > b:
        return -1
    return 0


def _score_archive_and_compute_source_trust() -> dict:
    """
    Noise Gate Stage 3 (v4.2.0):
    1) Score matured (>=5 trading days old) archive items against actual QQQ 5D returns.
    2) Compute per-channel official ratio, 5D hit rate, and adaptive trust weight (0.30..1.50).
    """
    if not ARCHIVE_PATH.exists():
        return {"total_archived": 0, "scored_5d": 0, "channels": []}

    records: list[dict] = []
    try:
        for ln in ARCHIVE_PATH.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            try:
                records.append(json.loads(ln))
            except Exception:
                continue
    except Exception:
        return {"total_archived": 0, "scored_5d": 0, "channels": []}

    # Load QQQ daily closes if local/CI market_data.parquet exists
    qqq_dates: list[str] = []
    qqq_closes: list[float] = []
    try:
        import pandas as pd
        from config import DATA_DIR
        mp = DATA_DIR / "market_data.parquet"
        if mp.exists():
            df_m = pd.read_parquet(mp)
            if "QQQ" in df_m.columns:
                s_q = df_m["QQQ"].dropna()
                qqq_dates = [str(d.date()) for d in s_q.index]
                qqq_closes = [float(v) for v in s_q.values]
    except Exception:
        pass

    mutated = False
    if len(qqq_dates) >= 6:
        import bisect
        for rec in records:
            if rec.get("outcome_scored"):
                continue
            d_str = str(rec.get("date") or "")[:10]
            if not d_str:
                continue
            pos = bisect.bisect_left(qqq_dates, d_str)
            if pos + 5 < len(qqq_closes):
                c0 = qqq_closes[pos]
                c5 = qqq_closes[pos + 5]
                if c0 > 0:
                    ret5 = round((c5 / c0 - 1.0) * 100.0, 2)
                    sig_type, forced_dir = _parse_signal_type(rec.get("title", ""), "", rec.get("signal_type"))
                    rec["signal_type"] = sig_type
                    if forced_dir != 0:
                        sdir = forced_dir
                    else:
                        sdir = int(rec.get("sentiment_dir") if rec.get("sentiment_dir") is not None else _infer_sentiment_dir(rec.get("title", "")))
                    rec["sentiment_dir"] = sdir
                    rec["actual_qqq_5d_pct"] = ret5
                    rec["outcome_scored"] = True
                    hit_val = (None if sdir == 0 else bool((sdir > 0) == (ret5 >= 0.0)))
                    rec["hit_5d"] = hit_val
                    rec["outcome_hit"] = hit_val
                    mutated = True

    if mutated:
        tmp_path = ARCHIVE_PATH.with_suffix(".jsonl.tmp")
        tmp_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in records[-MAX_ARCHIVE_LINES:]) + "\n", encoding="utf-8")
        os.replace(tmp_path, ARCHIVE_PATH)

    by_ch: dict[str, dict] = {}
    scored_total = 0
    for rec in records:
        ch = str(rec.get("channel") or "기타").strip()
        st = by_ch.setdefault(ch, {"channel": ch, "track": rec.get("track", "A"), "total": 0, "official": 0, "rumor": 0, "scored": 0, "hits": 0})
        st["total"] += 1
        tl = str(rec.get("trust_level") or "")
        if tl == "official":
            st["official"] += 1
        elif tl == "rumor":
            st["rumor"] += 1
        if rec.get("outcome_scored") and rec.get("hit_5d") is not None:
            st["scored"] += 1
            scored_total += 1
            if rec.get("hit_5d"):
                st["hits"] += 1

    ch_list = []
    for st in by_ch.values():
        tot = max(st["total"], 1)
        off_pct = round(st["official"] / tot * 100.0, 1)
        rum_pct = round(st["rumor"] / tot * 100.0, 1)
        hit_pct = round(st["hits"] / st["scored"] * 100.0, 1) if st["scored"] >= 3 else None
        # Adaptive trust weight (0.30..1.50): rewards official backing & post-hoc 5D hit rate, penalizes rumor noise
        base_w = 1.0 + (off_pct / 100.0) * 0.35 - (rum_pct / 100.0) * 0.45
        if hit_pct is not None:
            base_w += ((hit_pct - 50.0) / 50.0) * 0.35
        weight = round(max(0.30, min(1.50, base_w)), 2)
        if st["scored"] < 3:
            grade = "축적중"
        elif weight >= 1.10:
            grade = "A·신뢰"
        elif weight >= 0.85:
            grade = "B·보통"
        else:
            grade = "C·주의"
        ch_list.append({
            "channel": st["channel"],
            "track": st["track"],
            "total": st["total"],
            "official_pct": off_pct,
            "rumor_pct": rum_pct,
            "scored_5d": st["scored"],
            "hit_5d_pct": hit_pct,
            "trust_weight": weight,
            "grade": grade,
        })

    ch_list.sort(key=lambda x: (x["trust_weight"], x["total"]), reverse=True)
    return {
        "total_archived": len(records),
        "scored_5d": scored_total,
        "channels": ch_list[:10],
    }


def _append_archive(date_str: str, items: list[dict]) -> None:
    existing_lines: list[str] = []
    seen_keys: set[str] = set()
    if ARCHIVE_PATH.exists():
        try:
            for ln in ARCHIVE_PATH.read_text(encoding="utf-8").splitlines():
                if not ln.strip():
                    continue
                existing_lines.append(ln)
                try:
                    obj = json.loads(ln)
                    seen_keys.add(f"{obj.get('date')}|{obj.get('id')}")
                except Exception:
                    pass
        except Exception:
            existing_lines = []

    added = 0
    for it in items:
        key = f"{date_str}|{it['id']}"
        if key in seen_keys:
            continue
        sig_type, forced_dir = _parse_signal_type(it.get("title", ""), "", it.get("signal_type"))
        sdir = forced_dir if forced_dir != 0 else _infer_sentiment_dir(it.get("title", ""))
        rec = {
            "date": date_str,
            "timestamp": it.get("timestamp") or date_str,
            "id": it["id"],
            "track": it["track"],
            "source_type": it["source_type"],
            "channel": it["channel"],
            "signal_type": sig_type,
            "trust_level": it["trust_level"],
            "title": it["title"][:120],
            "tickers": it["tickers"],
            "sentiment_dir": sdir,
            "outcome_scored": False,
        }
        existing_lines.append(json.dumps(rec, ensure_ascii=False))
        seen_keys.add(key)
        added += 1

    if added == 0 and ARCHIVE_PATH.exists():
        return
    trimmed = existing_lines[-MAX_ARCHIVE_LINES:]
    tmp_path = ARCHIVE_PATH.with_suffix(".jsonl.tmp")
    tmp_path.write_text("\n".join(trimmed) + "\n", encoding="utf-8")
    os.replace(tmp_path, ARCHIVE_PATH)


def _parse_ts_kst(ts_str: str, now_kst: datetime | None = None) -> datetime | None:
    """Best-effort parser for KST / ISO-8601 / RFC2822 timestamps into KST datetime (guards against Sheets UTC+9 double-shift)."""
    s = str(ts_str or "").strip()
    if not s:
        return None
    dt: datetime | None = None
    try:
        iso = s.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(iso)
        dt = parsed.astimezone(KST) if parsed.tzinfo else parsed.replace(tzinfo=KST)
    except Exception:
        for fmt in ("%Y-%m-%d %H:%M KST", "%Y-%m-%d %H:%M:%S KST", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %z"):
            try:
                parsed = datetime.strptime(s, fmt)
                dt = parsed.astimezone(KST) if parsed.tzinfo else parsed.replace(tzinfo=KST)
                break
            except Exception:
                continue
    if dt is not None and now_kst is not None and dt > now_kst + timedelta(minutes=15):
        # Google Sheets often serializes naive KST timestamps with trailing 'Z', causing a +9h future shift
        shifted = dt - timedelta(hours=9)
        dt = shifted if shifted <= now_kst + timedelta(minutes=15) else now_kst
    return dt


def _compute_pipeline_monitor(raw_rows: list[dict], now: datetime) -> dict:
    """v5.0.0: Per-source 24h survival & quality monitor (count, last_success, dedup%, missing_url%, invalid_ticker%)."""
    cutoff = now - timedelta(hours=24)
    groups = [
        ("muse", "뮤즈 (해외)"),
        ("gemini", "제미나이 (국내)"),
        ("rss", "RSS·뉴스레터"),
        ("social_auto", "SNS·테크 자동 (Bluesky/HN/레딧)"),
        ("manual", "수동 입력"),
    ]
    buckets: dict[str, dict] = {
        k: {
            "key": k,
            "label": lbl,
            "raw_total": 0,
            "count_24h": 0,
            "dup_count": 0,
            "missing_url": 0,
            "tk_checked": 0,
            "tk_invalid": 0,
            "last_dt": None,
            "seen_ids": set(),
        }
        for k, lbl in groups
    }

    def _map_bucket(src_type: str) -> str | None:
        if src_type == "muse":
            return "muse"
        if src_type == "gemini":
            return "gemini"
        if src_type == "manual":
            return "manual"
        if src_type in ("bluesky", "hn", "reddit_vel"):
            return "social_auto"
        if src_type in ("newsletter", "external", "rss_news"):
            return "rss"
        return None

    for r in raw_rows:
        bkey = _map_bucket(str(r.get("source_type") or ""))
        if not bkey:
            continue
        b = buckets[bkey]
        b["raw_total"] += 1
        cid = _item_id(r["track"], r.get("dedup_key") or r["title"], r.get("url", ""))
        if cid in b["seen_ids"]:
            b["dup_count"] += 1
        else:
            b["seen_ids"].add(cid)
        if not str(r.get("url") or "").startswith("http"):
            b["missing_url"] += 1
        b["tk_checked"] += int(r.get("_tk_checked") or 0)
        b["tk_invalid"] += int(r.get("_tk_invalid") or 0)
        dt = _parse_ts_kst(r.get("timestamp", ""), now)
        if dt is not None:
            if b["last_dt"] is None or dt > b["last_dt"]:
                b["last_dt"] = dt
            if dt >= cutoff:
                b["count_24h"] += 1
        else:
            # No parseable timestamp -> count conservatively in batch
            b["count_24h"] += 1

    out_sources = []
    for k, _ in groups:
        b = buckets[k]
        tot = b["raw_total"]
        dedup_pct = round(b["dup_count"] / tot * 100.0, 1) if tot > 0 else 0.0
        miss_url_pct = round(b["missing_url"] / tot * 100.0, 1) if tot > 0 else 0.0
        inv_tk_pct = round(b["tk_invalid"] / b["tk_checked"] * 100.0, 1) if b["tk_checked"] > 0 else 0.0
        last_kst = b["last_dt"].strftime("%m-%d %H:%M") if b["last_dt"] else "대기"
        status = "OK" if b["count_24h"] > 0 else ("STANDBY" if k == "manual" else "IDLE")
        out_sources.append({
            "key": k,
            "label": b["label"],
            "status": status,
            "count_24h": b["count_24h"],
            "raw_total": tot,
            "last_success_kst": last_kst,
            "dedup_rate_pct": dedup_pct,
            "missing_url_pct": miss_url_pct,
            "invalid_ticker_pct": inv_tk_pct,
        })
    return {
        "updated_at_kst": now.strftime("%Y-%m-%d %H:%M KST"),
        "sources": out_sources,
    }


def run_narrative_refiner() -> dict:
    now = _now_kst()
    date_str = now.strftime("%Y-%m-%d")
    ctx = _load_macro_ctx()

    track_a_raw = _collect_track_a(ctx)
    track_b_raw, track_b_status = _collect_track_b()
    # v5.5.0: Reddit 6h mention velocity contrarian detector (zero extra HTTP calls)
    reddit_vel_items = _detect_reddit_velocity(track_b_raw, now)
    if reddit_vel_items:
        track_a_raw.extend(reddit_vel_items)

    # Prioritize curated AI/manual Track B rows (muse/gemini/manual) ahead of automated RSS
    _prio = {"muse": 0, "gemini": 0, "manual": 1}
    track_b_sorted = sorted(track_b_raw, key=lambda r: _prio.get(r.get("source_type", ""), 2))

    # v5.0.0: Per-source 24h survival & quality monitor (computed on raw pre-dedup rows)
    pipeline_monitor = _compute_pipeline_monitor(track_b_sorted + track_a_raw, now)

    # Archive ALL deduplicated Track B + Track A items for maximum 5D trust-learning coverage
    all_deduped: list[dict] = []
    seen_all: set[str] = set()
    for raw in track_b_sorted + track_a_raw:
        cid = _item_id(raw["track"], raw.get("dedup_key") or raw["title"], raw.get("url", ""))
        if cid in seen_all:
            continue
        seen_all.add(cid)
        all_deduped.append(_classify_trust_and_crosscheck(raw, ctx))

    # Select top MAX_FEED_ITEMS (24) for public display: up to 14 prioritized Track B + 10 balanced Track A
    tb_display = [x for x in all_deduped if x["track"] == "B"][:14]
    ta_all = [x for x in all_deduped if x["track"] == "A"]
    ta_rvel = [x for x in ta_all if x.get("source_type") == "reddit_vel"]
    ta_bsky = [x for x in ta_all if x.get("source_type") == "bluesky"]
    ta_hn = [x for x in ta_all if x.get("source_type") == "hn"]
    # Balanced 3-slot social allocation: 1+1+1 when reddit_vel triggers, else Bluesky 2 + HN 1
    if ta_rvel:
        ta_social = ta_rvel[:1] + ta_bsky[:1] + ta_hn[:1]
    else:
        ta_social = ta_bsky[:2] + ta_hn[:1]
    # Backfill up to 3 social slots if one source had 0 items
    if len(ta_social) < 3:
        seen_soc = {x["id"] for x in ta_social}
        for cand in ta_rvel + ta_bsky + ta_hn:
            if cand["id"] not in seen_soc:
                ta_social.append(cand)
                seen_soc.add(cand["id"])
                if len(ta_social) >= 3:
                    break
    ta_core = [x for x in ta_all if x.get("source_type") not in ("reddit_vel", "bluesky", "hn")]
    ta_slots = max(0, MAX_FEED_ITEMS - len(tb_display))
    ta_display = (ta_core[:max(0, ta_slots - len(ta_social))] + ta_social)[:ta_slots]
    deduped = (tb_display + ta_display)[:MAX_FEED_ITEMS]

    # v5.7.0: Full 24-item English->Korean translation via hash cache + 1-shot Gemini batch
    tr_req = []
    for idx, x in enumerate(deduped):
        raw_t = str(x.get("title") or "").strip()
        cur_ko = str(x.get("title_ko") or "").strip()
        # Translate when title_ko is empty OR still predominantly English
        if is_mostly_english(raw_t) and (not cur_ko or is_mostly_english(cur_ko)):
            tr_req.append({"key": str(idx), "text": raw_t, "is_rumor": x.get("trust_level") == "rumor"})
    if tr_req:
        tr_map = batch_translate_to_korean(tr_req)
        for k_idx, ko_txt in tr_map.items():
            deduped[int(k_idx)]["title_ko"] = ko_txt

    enriched, mode = _enrich_with_gemini_once(deduped, ctx)

    off_cnt = sum(1 for x in enriched if x["trust_level"] == "official")
    con_cnt = sum(1 for x in enriched if x["trust_level"] == "consensus")
    rum_cnt = sum(1 for x in enriched if x["trust_level"] == "rumor")
    tb_cnt = sum(1 for x in enriched if x["track"] == "B")
    ta_cnt = sum(1 for x in enriched if x["track"] == "A")

    summary_kr = (
        f"공식 근거 {off_cnt}건 · 시장 기대 {con_cnt}건 · 루머 주의 {rum_cnt}건 "
        f"(자체 수집 A {ta_cnt}건 / 워크스페이스 B {tb_cnt}건 · {track_b_status})"
    )

    feed = {
        "schema_version": "1.0",
        "generated_at_kst": now.strftime("%Y-%m-%d %H:%M KST"),
        "track_a_count": ta_cnt,
        "track_b_count": tb_cnt,
        "track_b_status": track_b_status,
        "cross_check_mode": mode,
        "counts": {"official": off_cnt, "consensus": con_cnt, "rumor": rum_cnt},
        "summary_kr": summary_kr,
        "items": enriched,
        "sources": {
            "track_a": "WSJ NYSE ZBT · FRED/선물 교차자산 체제 · Polymarket · Yahoo RSS · Bluesky · Hacker News · Reddit 6h 속도",
            "track_b": "Google Workspace Macro_Bee_Inbox (수동 구글폼 · Gemini Pro · 뮤즈 Gmail 라벨)",
        },
    }

    _append_archive(date_str, all_deduped)
    source_trust = _score_archive_and_compute_source_trust()
    feed["source_trust"] = source_trust
    feed["pipeline_monitor"] = pipeline_monitor
    write_json_atomic(FEED_PATH, feed)
    print(f"[NARRATIVE] {summary_kr} | mode={mode} | archive={source_trust['total_archived']} scored5d={source_trust['scored_5d']}", flush=True)
    return feed


if __name__ == "__main__":
    run_narrative_refiner()
