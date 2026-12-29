/**
 * Patch v3.9 — Integrated Portfolio Holdings News AI Assistant (/api/holding-news, #1)
 * - Fetches Yahoo Finance RSS in parallel for top 8 unique holding tickers (2600ms timeout).
 * - Batches headlines in 1 compact Gemini call with friendly non-advisory 「날씨·자리 브리핑」 tone.
 * - Strict Origin Allowlist (403) + IP rate limit (15/10m) + 15-min warm cache.
 * - Zero-downtime fallback: still returns fetched RSS items even if Gemini is temporarily busy.
 */
import { decodeXml, applyCorsAndSecurityHeaders, createRateLimiter, simpleHash, callGeminiCascade, parseJsonSafe } from "./_shared.js";

const CACHE_TTL_MS = 15 * 60 * 1000;
const CACHE_MAX = 60;
const newsCache = new Map();
const checkLimit = createRateLimiter(15, 10 * 60 * 1000);

async function fetchRssForTicker(ticker) {
  const tk = String(ticker || "").trim().toUpperCase();
  if (!tk || !/^[A-Z0-9.\-^=]{1,18}$/.test(tk)) return [];
  const url = `https://feeds.finance.yahoo.com/rss/2.0/headline?s=${encodeURIComponent(tk)}&region=US&lang=en-US`;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 2600);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: { "User-Agent": "Mozilla/5.0", Accept: "application/rss+xml, application/xml, text/xml" },
    });
    if (!resp.ok) return [];
    const xml = await resp.text();
    const out = [];
    const blocks = xml.match(/<item>[\s\S]*?<\/item>/g) || [];
    for (const blk of blocks) {
      const tm = blk.match(/<title>([\s\S]*?)<\/title>/i);
      const lm = blk.match(/<link>([\s\S]*?)<\/link>/i);
      const pm = blk.match(/<pubDate>([\s\S]*?)<\/pubDate>/i);
      const title = decodeXml(tm ? tm[1] : "").slice(0, 150);
      const link = decodeXml(lm ? lm[1] : "");
      const pubDate = decodeXml(pm ? pm[1] : "");
      if (!title) continue;
      out.push({
        ticker: tk,
        title,
        link: link.startsWith("http") ? link : "",
        pubDate,
      });
      if (out.length >= 2) break;
    }
    return out;
  } catch (_) {
    return [];
  } finally {
    clearTimeout(timer);
  }
}

const SYSTEM_PROMPT = `당신은 한국 개인 투자자를 위해 보유종목 뉴스를 한 화면에 쉽게 요약해 주는 AI 비서입니다.
[4원칙 법적 안전선 & 친절·직설 '날씨·자리 브리핑' 말투]
- "사세요/파세요/갈아타세요/AI인 나는 살듯" 같은 직접·우회 투자 권유 문구를 절대 쓰지 마세요.
- 대신 주어를 뉴스·시장 분위기로 두어 초보자도 1초 만에 이해할 수 있게 핵심만 친절하고 직설적으로 전달하세요.
반드시 아래 JSON 형식으로만 답하세요 (다른 텍스트 금지):
{
  "portfolio_brief": "보유종목 전체 뉴스 날씨 1줄 요약 (75자 이내)",
  "items": [{"idx": 0, "title_ko": "자연스러운 한국어 번역 (55자 이내)", "impact_bias": "bullish|bearish|mixed|neutral", "impact_note": "주가·업종 분위기 영향 1줄 (60자 이내)"}]
}`;

export default async function handler(req, res) {
  if (!applyCorsAndSecurityHeaders(req, res, "POST, OPTIONS", { strictOrigin: true })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
  res.setHeader("Cache-Control", "no-store");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ status: "ERROR", error: "POST only" });
  if (!checkLimit(req)) {
    return res.status(429).json({ status: "ERROR", error: "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요." });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const rawHoldings = Array.isArray(body.holdings) ? body.holdings : [];
    const seenTk = new Set();
    const targets = [];
    for (const h of rawHoldings) {
      const tk = String(h?.ticker || "").trim().toUpperCase();
      if (!tk || !/^[A-Z0-9.\-^=]{1,18}$/.test(tk) || seenTk.has(tk)) continue;
      seenTk.add(tk);
      targets.push({ ticker: tk, name: String(h?.name_kr || tk).slice(0, 30) });
      if (targets.length >= 8) break;
    }
    if (!targets.length) {
      return res.status(400).json({ status: "ERROR", error: "조회할 보유 종목이 없습니다." });
    }

    const cacheKey = simpleHash(targets.map((x) => x.ticker).sort().join(","));
    const hit = newsCache.get(cacheKey);
    if (hit && Date.now() - hit.ts < CACHE_TTL_MS && !body.force) {
      return res.status(200).json({ ...hit.payload, cached: true });
    }

    const batches = await Promise.all(targets.map((t) => fetchRssForTicker(t.ticker)));
    const dedup = new Set();
    const nameMap = new Map(targets.map((t) => [t.ticker, t.name]));
    const items = [];
    for (const arr of batches) {
      for (const it of arr) {
        if (dedup.has(it.title)) continue;
        dedup.add(it.title);
        items.push({ ...it, name: nameMap.get(it.ticker) || it.ticker });
        if (items.length >= 10) break;
      }
      if (items.length >= 10) break;
    }

    if (!items.length) {
      return res.status(200).json({
        status: "OK",
        translated: false,
        cached: false,
        portfolio_brief: "최근 수집된 보유종목 영문 속보가 없습니다 — 차트·거시 날씨 위주로 확인해 보세요.",
        items: [],
      });
    }

    const apiKey = (process.env.GEMINI_API_KEY || "").trim();
    let brief = `보유종목 최근 속보 ${items.length}건을 모았습니다. (AI 요약 일시 대기)`;
    let translated = false;
    let outItems = items.map((it) => ({ ...it, title_ko: "", impact_bias: "neutral", impact_note: "" }));

    if (apiKey) {
      const promptItems = items.map((x, idx) => ({ idx, ticker: x.ticker, name: x.name, title: x.title }));
      const models = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"];
      const resG = await callGeminiCascade(apiKey, models, {
        parts: [{ text: SYSTEM_PROMPT }, { text: JSON.stringify(promptItems) }],
        temperature: 0.25,
        maxOutputTokens: 780,
        timeoutMs: 5500,
      });
      if (resG.ok) {
        const parsed = parseJsonSafe(resG.text);
        if (parsed && typeof parsed === "object") {
          const validBias = new Set(["bullish", "bearish", "mixed", "neutral"]);
          if (parsed.portfolio_brief) {
            brief = String(parsed.portfolio_brief).trim().slice(0, 120);
          }
          const map = new Map();
          if (Array.isArray(parsed.items)) {
            for (const row of parsed.items) {
              const idx = Number(row?.idx);
              if (!Number.isInteger(idx) || idx < 0 || idx >= items.length) continue;
              const bias = validBias.has(String(row.impact_bias || "").toLowerCase())
                ? String(row.impact_bias).toLowerCase()
                : "neutral";
              map.set(idx, {
                title_ko: String(row.title_ko || "").slice(0, 90),
                impact_bias: bias,
                impact_note: String(row.impact_note || "").slice(0, 110),
              });
            }
          }
          if (map.size > 0) {
            translated = true;
            outItems = items.map((it, idx) => {
              const e = map.get(idx);
              return {
                ...it,
                title_ko: e ? e.title_ko : "",
                impact_bias: e ? e.impact_bias : "neutral",
                impact_note: e ? e.impact_note : "",
              };
            });
          }
        }
      }
    }

    const payload = {
      status: "OK",
      translated,
      cached: false,
      portfolio_brief: brief,
      items: outItems,
    };
    if (translated) {
      if (newsCache.size >= CACHE_MAX) newsCache.delete(newsCache.keys().next().value);
      newsCache.set(cacheKey, { ts: Date.now(), payload });
    }
    return res.status(200).json(payload);
  } catch (_) {
    return res.status(200).json({ status: "ERROR", error: "보유종목 뉴스 수집 중 일시 오류가 발생했습니다." });
  }
}
