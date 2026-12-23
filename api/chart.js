/**
 * Vercel Serverless Function — Free Global Stock/ETF Relay (/api/chart?ticker=NVDA)
 * - Read-only proxy to Yahoo Finance v8 chart API (1-year daily OHLCV)
 * - Supports ALL global tickers: US (NVDA, SPY), KR (005930.KS, 000660.KS), Crypto (BTC-USD)
 * - Zero secrets, zero database, 100% free tier on Vercel Hobby plan.
 */

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  const raw = String(req.query.ticker || "").trim().toUpperCase();
  if (!raw || !/^[A-Z0-9.\-^=]{1,20}$/.test(raw)) {
    return res.status(400).json({ error: "올바른 티커를 입력해 주세요." });
  }

  const range = String(req.query.range || "1y");
  const interval = String(req.query.interval || "1d");
  const yhUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(raw)}?range=${encodeURIComponent(range)}&interval=${encodeURIComponent(interval)}`;

  try {
    const resp = await fetch(yhUrl, {
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
      },
    });
    const text = await resp.text();
    res.setHeader("Cache-Control", "s-maxage=180, stale-while-revalidate=300");
    res.setHeader("Content-Type", "application/json; charset=utf-8");
    return res.status(resp.status).send(text);
  } catch (err) {
    return res.status(502).json({ error: "Yahoo Finance 연결 오류", detail: String(err) });
  }
}
