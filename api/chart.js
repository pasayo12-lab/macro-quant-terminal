/**
 * Vercel Serverless Function — Free Global Stock/ETF Relay (/api/chart?ticker=NVDA)
 * - Read-only proxy to Yahoo Finance v8 chart API (1-year daily OHLCV)
 * - Supports ALL global tickers: US (NVDA, SPY), KR (005930.KS, 000660.KS), Crypto (BTC-USD)
 * - Zero secrets, zero database, 100% free tier on Vercel Hobby plan.
 */

import { applyCorsAndSecurityHeaders, fetchJsonWithTimeout, fetchTextWithTimeout } from "./_shared.js";

const ALLOWED_RANGES = new Set(["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"]);
const ALLOWED_INTERVALS = new Set(["1d", "1wk", "1mo"]);

async function handleStockSearch(req, res) {
  const q = String(req.query.q || "").trim();
  if (!q || q.length > 40) {
    return res.status(200).json({ items: [] });
  }

  const hasAscii = /[A-Za-z0-9]/.test(q);
  const naverUrl = `https://ac.stock.naver.com/ac?q=${encodeURIComponent(q)}&target=stock,index,marketindicator`;
  const yahooUrl = `https://query2.finance.yahoo.com/v1/finance/search?q=${encodeURIComponent(q)}&quotesCount=8&newsCount=0`;

  const [naverRes, yahooRes] = await Promise.all([
    fetchJsonWithTimeout(naverUrl, 3500, { "User-Agent": "Mozilla/5.0" }).catch(() => null),
    hasAscii ? fetchJsonWithTimeout(yahooUrl, 3500, { "User-Agent": "Mozilla/5.0" }).catch(() => null) : Promise.resolve(null),
  ]);

  const seen = new Set();
  const krItems = [];
  const usItems = [];
  const otherItems = [];

  const pushItem = (ticker, code, name, market, nation) => {
    const tk = String(ticker || "").trim().toUpperCase();
    if (!tk || seen.has(tk)) return;
    seen.add(tk);
    const obj = { ticker: tk, code: String(code || tk), name: String(name || tk), market: String(market || ""), nation: String(nation || "") };
    if (nation === "KR") krItems.push(obj);
    else if (nation === "US") usItems.push(obj);
    else otherItems.push(obj);
  };

  if (naverRes && naverRes.ok && naverRes.data && Array.isArray(naverRes.data.items)) {
    for (const it of naverRes.data.items) {
      const nation = String(it.nationCode || "").toUpperCase();
      const typeCode = String(it.typeCode || "").toUpperCase();
      const code = String(it.code || "").trim();
      const name = String(it.name || "").trim();
      if (!code || !name) continue;
      if (nation === "KOR" && /^\d{6}$/.test(code)) {
        const suffix = typeCode === "KOSDAQ" ? ".KQ" : ".KS";
        pushItem(`${code}${suffix}`, code, name, typeCode || "KRX", "KR");
      } else if (nation === "USA" && /^[A-Z0-9.\-]{1,10}$/.test(code)) {
        pushItem(code, code, name, typeCode || "US", "US");
      }
    }
  }

  if (yahooRes && yahooRes.ok && yahooRes.data && Array.isArray(yahooRes.data.quotes)) {
    for (const qt of yahooRes.data.quotes) {
      const sym = String(qt.symbol || "").trim().toUpperCase();
      const qtype = String(qt.quoteType || "").toUpperCase();
      if (!sym || !["EQUITY", "ETF", "INDEX", "CRYPTOCURRENCY"].includes(qtype)) continue;
      const name = String(qt.shortname || qt.longname || sym).trim();
      const exch = String(qt.exchDisp || qt.exchange || qtype);
      const isKr = sym.endsWith(".KS") || sym.endsWith(".KQ");
      const isUs = !sym.includes(".") || sym.endsWith("-USD");
      pushItem(sym, sym.replace(/\.(KS|KQ)$/, ""), name, exch, isKr ? "KR" : (isUs ? "US" : "GLB"));
    }
  }

  const items = [...krItems, ...usItems, ...otherItems].slice(0, 10);
  res.setHeader("Cache-Control", "s-maxage=3600, stale-while-revalidate=86400");
  return res.status(200).json({ items });
}

export default async function handler(req, res) {
  applyCorsAndSecurityHeaders(req, res, "GET, OPTIONS");

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  if (String(req.query.action || "").toLowerCase() === "search") {
    return handleStockSearch(req, res);
  }

  const raw = String(req.query.ticker || "").trim().toUpperCase();
  if (!raw || !/^[A-Z0-9.\-^=]{1,20}$/.test(raw)) {
    return res.status(400).json({ error: "올바른 티커를 입력해 주세요." });
  }

  const reqRange = String(req.query.range || "1y");
  const reqInterval = String(req.query.interval || "1d");
  const range = ALLOWED_RANGES.has(reqRange) ? reqRange : "1y";
  const interval = ALLOWED_INTERVALS.has(reqInterval) ? reqInterval : "1d";
  const yhUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(raw)}?range=${encodeURIComponent(range)}&interval=${encodeURIComponent(interval)}`;

  try {
    const resp = await fetchTextWithTimeout(yhUrl, 6500, { Accept: "application/json" });
    res.setHeader("Cache-Control", "s-maxage=180, stale-while-revalidate=300");
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    return res.status(resp.status).send(resp.text);
  } catch (err) {
    const isTimeout = err && err.name === "AbortError";
    return res.status(isTimeout ? 504 : 502).json({
      error: isTimeout ? "Yahoo Finance 응답 시간 초과" : "Yahoo Finance 연결 오류",
      detail: String(err),
    });
  }
}
