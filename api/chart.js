/**
 * Vercel Serverless Function — Free Global Stock/ETF Relay (/api/chart?ticker=NVDA)
 * - Read-only proxy to Yahoo Finance v8 chart API (1-year daily OHLCV)
 * - Supports ALL global tickers: US (NVDA, SPY), KR (005930.KS, 000660.KS), Crypto (BTC-USD)
 * - Zero secrets, zero database, 100% free tier on Vercel Hobby plan.
 */

import { applyCorsAndSecurityHeaders, fetchJsonWithTimeout, fetchTextWithTimeout } from "./_shared.js";

const ALLOWED_RANGES = new Set(["1d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "5y", "10y", "max"]);
const ALLOWED_INTERVALS = new Set(["5m", "15m", "1d", "1wk", "1mo"]);

function _rawVal(obj) {
  if (obj == null) return null;
  if (typeof obj === "number") return Number.isFinite(obj) ? obj : null;
  if (typeof obj === "object" && Number.isFinite(obj.raw)) return obj.raw;
  return null;
}

let _yhCookie = "";
let _yhCrumb = "";
let _yhCrumbTs = 0;

async function getYahooAuth(force = false) {
  if (!force && _yhCookie && _yhCrumb && (Date.now() - _yhCrumbTs) < 1800000) {
    return { cookie: _yhCookie, crumb: _yhCrumb };
  }
  const ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36";
  try {
    const r1 = await fetch("https://fc.yahoo.com", { headers: { "User-Agent": ua }, redirect: "manual" });
    const rawSet = typeof r1.headers.getSetCookie === "function"
      ? r1.headers.getSetCookie()
      : [r1.headers.get("set-cookie") || ""];
    const cookie = rawSet.map((c) => String(c || "").split(";")[0].trim()).filter(Boolean).join("; ");
    if (!cookie) return null;
    const r2 = await fetch("https://query1.finance.yahoo.com/v1/test/getcrumb", {
      headers: { "User-Agent": ua, Cookie: cookie },
    });
    if (!r2.ok) return null;
    const crumb = (await r2.text()).trim();
    if (!crumb) return null;
    _yhCookie = cookie;
    _yhCrumb = crumb;
    _yhCrumbTs = Date.now();
    return { cookie, crumb };
  } catch {
    return null;
  }
}

async function fetchYahooQuoteSummary(raw, modules) {
  const auth = await getYahooAuth(false);
  if (!auth) return null;
  const ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36";
  const url = `https://query2.finance.yahoo.com/v10/finance/quoteSummary/${encodeURIComponent(raw)}?modules=${modules}&crumb=${encodeURIComponent(auth.crumb)}`;
  try {
    const ctrl = new AbortController();
    const t = setTimeout(() => ctrl.abort(), 5000);
    const r = await fetch(url, { headers: { "User-Agent": ua, Cookie: auth.cookie, Accept: "application/json" }, signal: ctrl.signal });
    clearTimeout(t);
    if (!r.ok) return null;
    return await r.json();
  } catch {
    return null;
  }
}

function _parseNaverNum(s) {
  if (!s || /N\/A|-/i.test(String(s).trim())) return null;
  const n = Number(String(s).replace(/[^\d.\-]/g, ""));
  return Number.isFinite(n) ? n : null;
}

async function fetchNaverKrValuation(code6) {
  try {
    const j = await fetchJsonWithTimeout(`https://m.stock.naver.com/api/stock/${encodeURIComponent(code6)}/integration`, 4000, { allowNull: true });
    if (!j || !Array.isArray(j.totalInfos)) return null;
    const out = {};
    for (const it of j.totalInfos) {
      if (!it || !it.code) continue;
      if (it.code === "per") out.per = _parseNaverNum(it.value);
      else if (it.code === "pbr") out.pbr = _parseNaverNum(it.value);
      else if (it.code === "dividendYieldRatio") {
        const d = _parseNaverNum(it.value);
        out.div = d != null ? d / 100 : null;
      }
    }
    return out;
  } catch {
    return null;
  }
}

async function handleStockSummary(req, res) {
  const raw = String(req.query.ticker || "").trim().toUpperCase();
  if (!raw || !/^[A-Z0-9.\-^=]{1,20}$/.test(raw)) {
    return res.status(400).json({ error: "올바른 티커를 입력해 주세요." });
  }
  const isKr6 = /^\d{6}\.(KS|KQ)$/.test(raw);
  const krCode = isKr6 ? raw.slice(0, 6) : "";
  const modules = "price,summaryDetail,defaultKeyStatistics,financialData,earnings,incomeStatementHistoryQuarterly";
  const chartMetaUrl = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(raw)}?range=1y&interval=1d`;

  const [qsData, chartData, naverKr] = await Promise.all([
    fetchYahooQuoteSummary(raw, modules),
    fetchJsonWithTimeout(chartMetaUrl, 4500, { allowNull: true }),
    isKr6 ? fetchNaverKrValuation(krCode) : Promise.resolve(null),
  ]);

  const qr = qsData && qsData.quoteSummary && qsData.quoteSummary.result && qsData.quoteSummary.result[0];
  const cm = chartData && chartData.chart && chartData.chart.result && chartData.chart.result[0] && chartData.chart.result[0].meta;

  const price = (qr && qr.price) || {};
  const sd = (qr && qr.summaryDetail) || {};
  const ks = (qr && qr.defaultKeyStatistics) || {};
  const fd = (qr && qr.financialData) || {};
  const earnQ = (qr && qr.earnings && qr.earnings.financialsChart && qr.earnings.financialsChart.quarterly) || [];
  const incList = (qr && qr.incomeStatementHistoryQuarterly && qr.incomeStatementHistoryQuarterly.incomeStatementHistory) || [];

  let quarterly = earnQ.slice(-4).map((q) => ({
    date: String(q.date || ""),
    revenue: _rawVal(q.revenue),
    netIncome: _rawVal(q.earnings),
  })).filter((q) => q.date && (q.revenue != null || q.netIncome != null));

  if (quarterly.length === 0) {
    quarterly = incList.slice(0, 4).reverse().map((st) => ({
      date: (st && st.endDate && st.endDate.fmt) ? String(st.endDate.fmt).slice(0, 7) : "",
      revenue: _rawVal(st && st.totalRevenue),
      netIncome: _rawVal(st && st.netIncome),
    })).filter((q) => q.date && (q.revenue != null || q.netIncome != null));
  }

  const rawDiv = _rawVal(sd.trailingAnnualDividendYield) ?? _rawVal(sd.dividendYield);
  const yhSafeDiv = (rawDiv != null && rawDiv > 0 && rawDiv <= 0.15) ? rawDiv : null;

  const out = {
    ticker: raw,
    name: String(price.shortName || price.longName || (cm && (cm.shortName || cm.longName)) || raw),
    quoteType: String(price.quoteType || (cm && cm.instrumentType) || ""),
    currency: String(price.currency || (cm && cm.currency) || (raw.endsWith(".KS") || raw.endsWith(".KQ") ? "KRW" : "USD")),
    regularMarketPrice: _rawVal(price.regularMarketPrice) ?? (cm && Number.isFinite(cm.regularMarketPrice) ? cm.regularMarketPrice : null),
    marketCap: _rawVal(price.marketCap) ?? _rawVal(sd.marketCap),
    fiftyTwoWeekLow: _rawVal(sd.fiftyTwoWeekLow) ?? (cm && Number.isFinite(cm.fiftyTwoWeekLow) ? cm.fiftyTwoWeekLow : null),
    fiftyTwoWeekHigh: _rawVal(sd.fiftyTwoWeekHigh) ?? (cm && Number.isFinite(cm.fiftyTwoWeekHigh) ? cm.fiftyTwoWeekHigh : null),
    trailingPE: naverKr ? (naverKr.per ?? null) : _rawVal(sd.trailingPE),
    forwardPE: naverKr ? null : (_rawVal(sd.forwardPE) ?? _rawVal(ks.forwardPE)),
    priceToBook: naverKr ? (naverKr.pbr ?? null) : _rawVal(ks.priceToBook),
    returnOnEquity: _rawVal(fd.returnOnEquity),
    dividendYield: naverKr ? (naverKr.div ?? null) : yhSafeDiv,
    quarterly,
    source: naverKr
      ? "네이버 금융(밸류) · Yahoo Finance(실적)"
      : (qr ? "Yahoo Finance 공식 요약 (AI 목표가 제외)" : "Yahoo Finance 차트 메타 (재무 요약 미제공)"),
  };

  res.setHeader("Cache-Control", "s-maxage=900, stale-while-revalidate=3600");
  return res.status(200).json(out);
}

async function handleStockSearch(req, res) {
  const q = String(req.query.q || "").trim();
  if (!q || q.length > 40) {
    return res.status(200).json({ items: [] });
  }

  const hasAscii = /[A-Za-z0-9]/.test(q);
  const naverUrl = `https://ac.stock.naver.com/ac?q=${encodeURIComponent(q)}&target=stock,index,marketindicator`;
  const yahooUrl = `https://query2.finance.yahoo.com/v1/finance/search?q=${encodeURIComponent(q)}&quotesCount=8&newsCount=0`;

  const [naverData, yahooData] = await Promise.all([
    fetchJsonWithTimeout(naverUrl, 3500, { allowNull: true }),
    hasAscii ? fetchJsonWithTimeout(yahooUrl, 3500, { allowNull: true }) : Promise.resolve(null),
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

  if (naverData && Array.isArray(naverData.items)) {
    for (const it of naverData.items) {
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

  if (yahooData && Array.isArray(yahooData.quotes)) {
    for (const qt of yahooData.quotes) {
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

  const act = String(req.query.action || "").toLowerCase();
  if (act === "search") {
    return handleStockSearch(req, res);
  }
  if (act === "summary") {
    return handleStockSummary(req, res);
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
