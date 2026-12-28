/**
 * Patch v2.3 — Free Live US Market Breaking News & Macro Shock Keyword Alert (/api/news)
 * - Fetches Yahoo Finance RSS for S&P500/Nasdaq/Semis (zero API key, zero cost).
 * - Flags macro shock keywords (Fed, CPI, Tariff, Chip Ban, War, Hormuz, Recession, Rate, Crash).
 * - Protected by 5-minute Edge CDN shared cache (s-maxage=300).
 */

const RSS_URL = "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EIXIC,SOXX,NVDA&region=US&lang=en-US";

// Warm-instance cache so identical headline batches spend 0 Gemini tokens
let lastCacheKey = "";
let lastEnrichedMap = null;

const NEWS_PROMPT = `당신은 미국 증시 속보 번역·요약 에디터입니다.
입력된 영어 뉴스 제목 배열 각각에 대해 아래 JSON 형식으로만 답하세요 (다른 텍스트 금지):
{"items":[{"idx":0,"title_ko":"자연스러운 한국어 번역 (55자 이내, 괄호/따옴표 없이)","impact_bias":"bullish|bearish|mixed|neutral","impact_note":"주가·업종에 미친/줄 영향을 쉬운 한국어 1줄 평가 (65자 이내)"}]}
impact_bias 기준:
- bullish: 지수·핵심 종목 호재/상승 요인
- bearish: 지수·핵심 종목 악재/하락 압력
- mixed: 종목·업종별 희비 교차 (예: 일부 하락, 일부 반사이익)
- neutral: 단순 전망/참고/중립`;

async function enrichHeadlinesWithGemini(items) {
  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey || !Array.isArray(items) || !items.length) return null;

  const key = items.map((x) => x.title).join("||");
  if (key === lastCacheKey && lastEnrichedMap) return lastEnrichedMap;

  const payload = items.map((x, idx) => ({ idx, title: x.title }));
  const models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"];

  for (const model of models) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 4800);
    try {
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
      const resp = await fetch(url, {
        method: "POST",
        signal: ctrl.signal,
        headers: {
          "Content-Type": "application/json",
          "x-goog-api-key": apiKey,
        },
        body: JSON.stringify({
          contents: [
            {
              parts: [
                { text: NEWS_PROMPT },
                { text: JSON.stringify(payload) },
              ],
            },
          ],
          generationConfig: {
            temperature: 0.2,
            maxOutputTokens: 560,
            responseMimeType: "application/json",
          },
        }),
      });
      if (!resp.ok) continue;
      const data = await resp.json();
      const rawText = data?.candidates?.[0]?.content?.parts?.[0]?.text || "";
      if (!rawText) continue;

      let parsed = null;
      try {
        parsed = JSON.parse(rawText);
      } catch (_) {
        const m = rawText.match(/\{[\s\S]*\}/);
        if (m) parsed = JSON.parse(m[0]);
      }
      const list = Array.isArray(parsed?.items) ? parsed.items : null;
      if (!list || !list.length) continue;

      const validBias = new Set(["bullish", "bearish", "mixed", "neutral"]);
      const outMap = new Map();
      for (const row of list) {
        const idx = Number(row.idx);
        if (!Number.isInteger(idx) || idx < 0 || idx >= items.length) continue;
        const bias = validBias.has(String(row.impact_bias || "").toLowerCase())
          ? String(row.impact_bias).toLowerCase()
          : "neutral";
        outMap.set(idx, {
          title_ko: String(row.title_ko || "").replace(/^[\("'\s]+|[\)"'\s]+$/g, "").slice(0, 90),
          impact_bias: bias,
          impact_note: String(row.impact_note || "").trim().slice(0, 120),
        });
      }
      if (outMap.size > 0) {
        lastCacheKey = key;
        lastEnrichedMap = outMap;
        return outMap;
      }
    } catch (_) {
      continue;
    } finally {
      clearTimeout(timer);
    }
  }
  return null;
}

const SHOCK_RULES = [
  { tag: "⚡ 연준·금리", words: ["fed", "fomc", "powell", "rate cut", "rate hike", "interest rate", "yield", "treasury", "한국은행", "bok", "금통위"] },
  { tag: "⚡ 물가·경기", words: ["cpi", "inflation", "recession", "jobs", "payroll", "gdp", "stagflation"] },
  { tag: "⚡ 정책·관세·칩", words: ["tariff", "export", "ban", "sanction", "chip", "china", "congress", "trade war", "재정경제부", "기획재정부", "moef"] },
  { tag: "⚡ 지정학·유가", words: ["war", "iran", "hormuz", "oil", "crude", "strike", "middle east"] },
  { tag: "⚡ 급락·경보", words: ["crash", "plunge", "selloff", "sell-off", "slump", "tumble", "panic"] },
];

function decodeXml(s) {
  return String(s || "")
    .replace(/<!\[CDATA\[(.*?)\]\]>/gs, "$1")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .trim();
}

function kstNowString() {
  const kst = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const y = kst.getUTCFullYear();
  const m = String(kst.getUTCMonth() + 1).padStart(2, "0");
  const d = String(kst.getUTCDate()).padStart(2, "0");
  const hh = String(kst.getUTCHours()).padStart(2, "0");
  const mm = String(kst.getUTCMinutes()).padStart(2, "0");
  return `${y}-${m}-${d} ${hh}:${mm} KST`;
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method === "OPTIONS") return res.status(204).end();

  const fetchedAt = kstNowString();
  try {
    const r = await fetch(RSS_URL, {
      headers: { "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" },
    });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const xml = await r.text();

    const items = [];
    const seen = new Set();
    const itemRegex = /<item>([\s\S]*?)<\/item>/gi;
    let match;
    while ((match = itemRegex.exec(xml)) !== null) {
      const block = match[1];
      const titleM = block.match(/<title>([\s\S]*?)<\/title>/i);
      const linkM = block.match(/<link>([\s\S]*?)<\/link>/i);
      const pubM = block.match(/<pubDate>([\s\S]*?)<\/pubDate>/i);
      const title = decodeXml(titleM ? titleM[1] : "");
      const link = decodeXml(linkM ? linkM[1] : "");
      const pubDate = decodeXml(pubM ? pubM[1] : "");
      if (!title || seen.has(title)) continue;
      seen.add(title);

      const low = title.toLowerCase();
      let shockTag = null;
      for (const rule of SHOCK_RULES) {
        if (rule.words.some((w) => low.includes(w))) {
          shockTag = rule.tag;
          break;
        }
      }
      items.push({
        title,
        link: link.startsWith("http") ? link : "",
        pubDate,
        is_shock: Boolean(shockTag),
        tag: shockTag || "📰 시장 속보",
      });
      if (items.length >= 12) break;
    }

    // Prioritize shock-tagged headlines first, then latest general headlines (top 4)
    items.sort((a, b) => Number(b.is_shock) - Number(a.is_shock));
    const top4 = items.slice(0, 4);
    const shockCount = top4.filter((x) => x.is_shock).length;

    const enriched = await enrichHeadlinesWithGemini(top4);
    const finalItems = top4.map((it, idx) => {
      const e = enriched ? enriched.get(idx) : null;
      return {
        ...it,
        title_ko: e ? e.title_ko : "",
        impact_bias: e ? e.impact_bias : "neutral",
        impact_note: e ? e.impact_note : "",
      };
    });

    res.setHeader("Cache-Control", "public, s-maxage=900, stale-while-revalidate=1800");
    return res.status(200).json({
      status: "OK",
      source: "Yahoo Finance 글로벌 속보 RSS",
      fetched_at: fetchedAt,
      shock_count: shockCount,
      translated: Boolean(enriched),
      items: finalItems,
    });
  } catch (err) {
    res.setHeader("Cache-Control", "s-maxage=60");
    return res.status(200).json({
      status: "FAILED",
      source: "❌ 속보 피드 일시 지연",
      fetched_at: fetchedAt,
      shock_count: 0,
      items: [],
    });
  }
}
