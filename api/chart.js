/**
 * Vercel Serverless Function — Free Global Stock/ETF Relay (/api/chart?ticker=NVDA)
 * - Read-only proxy to Yahoo Finance v8 chart API (1-year daily OHLCV)
 * - Supports ALL global tickers: US (NVDA, SPY), KR (005930.KS, 000660.KS), Crypto (BTC-USD)
 * - Zero secrets, zero database, 100% free tier on Vercel Hobby plan.
 */

import { applyCorsAndSecurityHeaders, fetchTextWithTimeout } from "./_shared.js";

const ALLOWED_RANGES = new Set(["5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"]);
const ALLOWED_INTERVALS = new Set(["1d", "1wk", "1mo"]);

export default async function handler(req, res) {
  applyCorsAndSecurityHeaders(req, res, "GET, OPTIONS");

  if (req.method === "OPTIONS") {
    return res.status(204).end();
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
