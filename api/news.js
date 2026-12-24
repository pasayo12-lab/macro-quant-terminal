/**
 * Patch v2.3 — Free Live US Market Breaking News & Macro Shock Keyword Alert (/api/news)
 * - Fetches Yahoo Finance RSS for S&P500/Nasdaq/Semis (zero API key, zero cost).
 * - Flags macro shock keywords (Fed, CPI, Tariff, Chip Ban, War, Hormuz, Recession, Rate, Crash).
 * - Protected by 5-minute Edge CDN shared cache (s-maxage=300).
 */

const RSS_URL = "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%5EGSPC,%5EIXIC,SOXX,NVDA&region=US&lang=en-US";

const SHOCK_RULES = [
  { tag: "⚡ 연준·금리", words: ["fed", "fomc", "powell", "rate cut", "rate hike", "interest rate", "yield", "treasury"] },
  { tag: "⚡ 물가·경기", words: ["cpi", "inflation", "recession", "jobs", "payroll", "gdp", "stagflation"] },
  { tag: "⚡ 정책·관세·칩", words: ["tariff", "export", "ban", "sanction", "chip", "china", "congress", "trade war"] },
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

    res.setHeader("Cache-Control", "s-maxage=300, stale-while-revalidate=600");
    return res.status(200).json({
      status: "OK",
      source: "Yahoo Finance 글로벌 속보 RSS (5분 공용캐시)",
      fetched_at: fetchedAt,
      shock_count: shockCount,
      items: top4,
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
