/**
 * Patch v1.2 — Vercel Serverless Live Polymarket Macro Consensus API (/api/polymarket)
 * - Fetches live high-volume Fed / Economy / Finance / Crypto events from Polymarket Gamma API.
 * - Protected by 5-minute Edge CDN shared cache (s-maxage=300) so traffic spikes never overload free tier.
 */

const GAMMA_URL = "https://gamma-api.polymarket.com/events";
const TAG_SPECS = [
  ["fed", "연준/금리", 12],
  ["economy", "거시/지정학", 12],
  ["finance", "금융/AI", 12],
  ["crypto", "크립토 위험선호", 10],
];
const MACRO_KEYWORDS = [
  "fed", "rate", "recession", "inflation", "cpi", "gdp", "s&p", "sp500", "nasdaq",
  "stock", "oil", "hormuz", "tariff", "default", "downgrade", "bitcoin", "btc", "gold", "treasury", "yield", "company"
];

import { kstNowString, applyCorsAndSecurityHeaders, fetchJsonWithTimeout } from "./_shared.js";

const MONTHS_EN = [
  "january", "february", "march", "april", "may", "june",
  "july", "august", "september", "october", "november", "december",
];

function isExpiredEvent(ev, nowMs) {
  if (!ev || ev.closed === true || ev.active === false || ev.archived === true) return true;
  const endRaw = ev.endDate || ev.end_date_iso || ev.endDateIso;
  if (endRaw) {
    const endMs = Date.parse(String(endRaw));
    if (Number.isFinite(endMs) && endMs <= nowMs) return true;
  }
  const nowDt = new Date(nowMs);
  const curYear = nowDt.getUTCFullYear();
  const curMonth0 = nowDt.getUTCMonth(); // 0=Jan .. 11=Dec
  const title = String(ev.title || "").toLowerCase();
  const slug = String(ev.slug || "").toLowerCase();
  const hay = `${title} ${slug}`;

  // Exclude explicit past-year markets (e.g. "in 2026" / "end of 2026" / "december-2026") unless a current/future year is also referenced
  const years = [...hay.matchAll(/\b(20\d{2})\b/g)].map((m) => Number(m[1]));
  if (years.length > 0 && Math.max(...years) < curYear) return true;

  // Exclude month-only rollover titles whose month just ended (e.g. "in December?" on Jan 1)
  const mHit = title.match(/\bin\s+(january|february|march|april|may|june|july|august|september|october|november|december)\b/);
  if (mHit && years.length === 0) {
    const mIdx = MONTHS_EN.indexOf(mHit[1]);
    if (mIdx >= 0) {
      if (curMonth0 === 0 && mIdx === 11) return true; // December market in January
      if (mIdx < curMonth0) return true;
    }
  }
  return false;
}

function safeList(val) {
  if (Array.isArray(val)) return val;
  if (typeof val === "string") {
    try { const p = JSON.parse(val); return Array.isArray(p) ? p : []; } catch { return []; }
  }
  return [];
}

function extractLeading(ev) {
  const markets = ev.markets || [];
  if (!markets.length) return null;
  let bestLabel = null, bestProb = -1;

  if (markets.length === 1) {
    const m = markets[0];
    const outs = safeList(m.outcomes), prices = safeList(m.outcomePrices);
    for (let i = 0; i < Math.min(outs.length, prices.length); i++) {
      const pf = parseFloat(prices[i]);
      if (Number.isFinite(pf) && pf > bestProb) { bestProb = pf; bestLabel = String(outs[i]); }
    }
    return bestLabel != null ? [bestLabel, Math.round(bestProb * 1000) / 10] : null;
  }

  for (const m of markets) {
    if (m.closed === true || m.active === false) continue;
    const outs = safeList(m.outcomes), prices = safeList(m.outcomePrices);
    let yp = null;
    for (let i = 0; i < Math.min(outs.length, prices.length); i++) {
      if (String(outs[i]).trim().toLowerCase() === "yes") {
        const pf = parseFloat(prices[i]);
        if (Number.isFinite(pf)) yp = pf;
        break;
      }
    }
    if (yp == null && prices.length > 0) {
      const pf = parseFloat(prices[0]);
      if (Number.isFinite(pf)) yp = pf;
    }
    if (yp != null && yp > bestProb) {
      bestProb = yp;
      bestLabel = String(m.groupItemTitle || m.question || "Yes").trim();
    }
  }
  if (bestLabel != null && bestProb >= 0 && bestProb <= 1) {
    if (bestLabel === String(ev.title || "").trim() && bestProb < 0.5) {
      return ["No (미달성)", Math.round((1 - bestProb) * 1000) / 10];
    }
    return [bestLabel, Math.round(bestProb * 1000) / 10];
  }
  return null;
}

function scoreSentiment(title, label, prob) {
  const t = title.toLowerCase(), l = label.toLowerCase();
  if (t.includes("fed") && (t.includes("decision") || t.includes("cut") || t.includes("hike") || t.includes("rate"))) {
    if (l.includes("cut") || l.includes("decrease") || l.includes("lower")) return [0.6 * (prob / 100), "금리 인하 우세 (주식 호재)"];
    if (l.includes("hike") || l.includes("increase") || l.includes("raise")) return [-0.7 * (prob / 100), "금리 인상 경계 (주식 부담)"];
    if (l.includes("no change") || l.includes("hold") || l.includes("pause")) return [0.15 * (prob / 100), "금리 동결 유력 (중립~안정)"];
    return [0, "연준 금리 경로 탐색 중"];
  }
  if (t.includes("recession")) {
    return l === "yes" ? [-0.8 * (prob / 100), "경기침체 베팅 우세 (주의)"] : [0.5 * (prob / 100), "경기침체 가능성 낮음 (안정)"];
  }
  if (t.includes("default") || t.includes("downgrade")) {
    return prob >= 40 ? [-0.5 * (prob / 100), "신용/부도 리스크 경계"] : [0.2, "신용 리스크 제한적"];
  }
  if (t.includes("hormuz") || t.includes("normal") || t.includes("ceasefire")) {
    return l === "yes" ? [0.45 * (prob / 100), "지정학 완화 기대 (유가·증시 호재)"] : [-0.35 * (prob / 100), "지정학 긴장 지속 (유가 경계)"];
  }
  if (t.includes("bitcoin") || t.includes("btc")) {
    return [prob >= 50 ? 0.25 : -0.15, "크립토 위험자산 심리 반영"];
  }
  return [0, "거시 이벤트 실시간 모니터링"];
}

export default async function handler(req, res) {
  applyCorsAndSecurityHeaders(req, res, "GET, OPTIONS");
  if (req.method === "OPTIONS") return res.status(204).end();

  const fetchedAt = kstNowString();
  const seen = new Set();
  const rawEvents = [];

  await Promise.all(
    TAG_SPECS.map(async ([slug, catKr, lim]) => {
      try {
        const u = `${GAMMA_URL}?tag_slug=${slug}&active=true&closed=false&limit=${lim}&order=volume24hr&ascending=false`;
        const arr = await fetchJsonWithTimeout(u, 4800, { headers: { "User-Agent": "MacroQuantTerminal/1.2" } });
        for (const ev of arr || []) {
          const eid = ev.id || ev.slug || ev.title;
          if (eid && !seen.has(eid)) {
            seen.add(eid);
            ev._cat_kr = catKr;
            rawEvents.push(ev);
          }
        }
      } catch {}
    })
  );

  if (!rawEvents.length) {
    res.setHeader("Cache-Control", "s-maxage=60");
    return res.status(200).json({
      status: "FAILED",
      source: "❌ 수집 실패 (Polymarket Gamma API 응답 없음)",
      fetched_at: fetchedAt,
      top_markets: [],
    });
  }

  const nowMs = Date.now();
  const parsed = [];
  for (const ev of rawEvents) {
    if (isExpiredEvent(ev, nowMs)) continue;
    const title = String(ev.title || "").trim();
    if (!title) continue;
    const tLow = title.toLowerCase();
    if (!MACRO_KEYWORDS.some((kw) => tLow.includes(kw))) continue;
    const vol24 = parseFloat(ev.volume24hr || 0);
    if (vol24 < 5000) continue;
    const lead = extractLeading(ev);
    if (!lead) continue;
    const [leadOutcome, leadProb] = lead;
    const endRaw = ev.endDate || ev.end_date_iso || ev.endDateIso || null;
    const endMs = endRaw ? Date.parse(String(endRaw)) : NaN;
    // Exclude already-decided same-day bets (>=99.5% probability expiring within 24h)
    if (leadProb >= 99.5 && Number.isFinite(endMs) && (endMs - nowMs) <= 24 * 3600 * 1000) continue;
    const [tilt, interpKr] = scoreSentiment(title, leadOutcome, leadProb);
    parsed.push({
      category: ev._cat_kr || "거시",
      title,
      end_date: endRaw ? String(endRaw).slice(0, 10) : null,
      lead_outcome: leadOutcome,
      lead_prob_pct: leadProb,
      volume_24h_usd: Math.round(vol24),
      sentiment_tilt: Math.round(tilt * 1000) / 1000,
      interp_kr: interpKr,
    });
  }

  parsed.sort((a, b) => b.volume_24h_usd - a.volume_24h_usd);
  const catCounts = {};
  const topMarkets = [];
  for (const cat of ["연준/금리", "거시/지정학", "금융/AI", "크립토 위험선호"]) {
    for (const m of parsed) {
      if (m.category === cat && (catCounts[cat] || 0) < 2 && topMarkets.length < 6) {
        topMarkets.push(m);
        catCounts[cat] = (catCounts[cat] || 0) + 1;
      }
    }
  }
  topMarkets.sort((a, b) => b.volume_24h_usd - a.volume_24h_usd);

  let wSum = 0, tSum = 0;
  for (const m of topMarkets) {
    let w = Math.log10(Math.max(m.volume_24h_usd, 1000));
    if (m.category === "연준/금리") w *= 1.6;
    else if (m.category === "거시/지정학") w *= 1.3;
    wSum += w;
    tSum += w * m.sentiment_tilt;
  }
  const avgTilt = tSum / Math.max(wSum, 1e-6);
  const gamblerProb = Math.round(Math.max(35, Math.min(68, 50 + avgTilt * 28)) * 10) / 10;
  const riskScore = Math.round(Math.max(15, Math.min(85, 50 + avgTilt * 55)) * 10) / 10;

  let summaryKr = `폴리마켓 거시 베팅은 뚜렷한 쏠림 없는 중립 탐색 구간(상승확률 ${gamblerProb}%)입니다.`;
  if (gamblerProb >= 55) summaryKr = `실제 돈이 걸린 폴리마켓 대형 거시 베팅은 위험선호(상승 우세 · ${gamblerProb}%) 쪽에 무게를 싣고 있습니다.`;
  else if (gamblerProb <= 45) summaryKr = `폴리마켓 거시 베팅 자금이 금리·지정학·신용 경계(하락 경계 · 상승확률 ${gamblerProb}%)로 쏠려 있습니다.`;

  res.setHeader("Cache-Control", "s-maxage=300, stale-while-revalidate=600");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.status(200).json({
    status: "OK",
    source: "Polymarket Gamma API 실시간 (5분 공용캐시)",
    fetched_at: fetchedAt,
    cache_ttl_sec: 300,
    gambler_up_prob_pct: gamblerProb,
    risk_on_score_0_100: riskScore,
    summary_kr: summaryKr,
    top_markets: topMarkets,
  });
}
