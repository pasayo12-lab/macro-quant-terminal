/**
 * Patch v1.2 — Vercel Serverless Live Macro 7-Indicator API (/api/macro)
 * - Fetches VIX, DXY, US10Y, Copper, WTI Oil, Gold, and HY Credit Proxy (IEF/HYG) in parallel.
 * - Protected by 5-minute Edge CDN shared cache (s-maxage=300):
 *   Even with 10,000 concurrent users, runs at most 1x every 5 minutes (~8,640 calls/mo = 0.8% of free tier).
 * - 100% transparent: reports exact source, KST timestamp, and FAILED status if any ticker fails.
 */

import { kstNowString, applyCorsAndSecurityHeaders, fetchJsonWithTimeout } from "./_shared.js";

async function fetchYahooSeries(ticker) {
  const url = `https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(ticker)}?range=2mo&interval=1d`;
  const j = await fetchJsonWithTimeout(url, 4800);
  const res = j && j.chart && j.chart.result && j.chart.result[0];
  if (!res) throw new Error("Empty result");
  const rawCloses = (res.indicators && res.indicators.quote && res.indicators.quote[0] && res.indicators.quote[0].close) || [];
  const closes = rawCloses.filter((v) => v != null && Number.isFinite(v));
  const livePrice = res.meta && Number.isFinite(res.meta.regularMarketPrice) ? res.meta.regularMarketPrice : null;
  if (livePrice != null && closes.length > 0) {
    closes[closes.length - 1] = livePrice;
  }
  return closes;
}

function buildMetric(closes, isDiffMode) {
  if (!closes || closes.length < 22) return null;
  const now = closes[closes.length - 1];
  const c5Prev = closes[closes.length - 6];
  const c20Prev = closes[closes.length - 21];
  const chg5 = isDiffMode ? now - c5Prev : ((now / c5Prev) - 1) * 100;
  const chg20 = isDiffMode ? now - c20Prev : ((now / c20Prev) - 1) * 100;
  return {
    now: Math.round(now * 100) / 100,
    chg_5d_pct: Math.round(chg5 * 100) / 100,
    chg_20d_pct: Math.round(chg20 * 100) / 100,
  };
}

export default async function handler(req, res) {
  applyCorsAndSecurityHeaders(req, res, "GET, OPTIONS");
  if (req.method === "OPTIONS") return res.status(204).end();

  const fetchedAt = kstNowString();
  const tickers = ["^VIX", "DX-Y.NYB", "^TNX", "ZT=F", "ES=F", "NQ=F", "EWY", "KRW=X", "HG=F", "CL=F", "GC=F", "SI=F", "ZC=F", "ZS=F", "IEF", "HYG"];
  const results = {};

  await Promise.all(
    tickers.map(async (tk) => {
      try {
        results[tk] = await fetchYahooSeries(tk);
      } catch (err) {
        results[tk] = null;
      }
    })
  );

  const pulse = {};
  const specs = [
    ["VIX 공포지수", "^VIX", "Yahoo Finance 실시간 (^VIX)", false, "OK"],
    ["달러 인덱스", "DX-Y.NYB", "Yahoo Finance 실시간 (DX-Y.NYB)", false, "OK"],
    ["미국 10년물 금리", "^TNX", "Yahoo Finance 실시간 (^TNX)", true, "OK"],
    ["미국채 2년물 선물", "ZT=F", "Yahoo Finance 실시간 (ZT=F)", false, "OK"],
    ["S&P500 선물", "ES=F", "Yahoo Finance 실시간 (ES=F)", false, "OK"],
    ["구리 선물", "HG=F", "Yahoo Finance 실시간 (HG=F)", false, "OK"],
    ["WTI 원유", "CL=F", "Yahoo Finance 실시간 (CL=F)", false, "OK"],
    ["금 선물", "GC=F", "Yahoo Finance 실시간 (GC=F)", false, "OK"],
    ["은 선물", "SI=F", "Yahoo Finance 실시간 (SI=F)", false, "OK"],
    ["옥수수 선물", "ZC=F", "Yahoo Finance 실시간 (ZC=F)", false, "OK"],
    ["대두 선물", "ZS=F", "Yahoo Finance 실시간 (ZS=F)", false, "OK"],
  ];

  // Build HY Credit Proxy from IEF/HYG
  let hyMetric = null;
  if (results["IEF"] && results["HYG"]) {
    const len = Math.min(results["IEF"].length, results["HYG"].length);
    if (len >= 22) {
      const iefS = results["IEF"].slice(-len);
      const hygS = results["HYG"].slice(-len);
      const ratios = iefS.map((v, i) => (hygS[i] > 0 ? v / hygS[i] : null)).filter((v) => v != null);
      if (ratios.length >= 22) {
        const scale = 3.45 / ratios[0];
        const hySeries = ratios.map((r) => r * scale);
        hyMetric = buildMetric(hySeries, true);
      }
    }
  }

  for (const [label, tk, src, isDiff, st] of specs) {
    const m = buildMetric(results[tk], isDiff);
    if (m) {
      pulse[label] = { ...m, source: src, fetched_at: fetchedAt, status: st };
    } else {
      pulse[label] = { now: null, chg_5d_pct: null, chg_20d_pct: null, source: `❌ 수집 실패 (${tk})`, fetched_at: fetchedAt, status: "FAILED" };
    }
  }

  // Insert HY Credit Spread right after VIX in clean 12-card (6x2) display order
  const ordered = {
    "VIX 공포지수": pulse["VIX 공포지수"],
    "하이일드 신용스프레드": hyMetric
      ? { ...hyMetric, source: "Yahoo Finance 실시간 (IEF/HYG 신용대체)", fetched_at: fetchedAt, status: "FALLBACK" }
      : { now: null, chg_5d_pct: null, chg_20d_pct: null, source: "❌ 수집 실패 (IEF/HYG)", fetched_at: fetchedAt, status: "FAILED" },
    "달러 인덱스": pulse["달러 인덱스"],
    "미국 10년물 금리": pulse["미국 10년물 금리"],
    "미국채 2년물 선물": pulse["미국채 2년물 선물"],
    "S&P500 선물": pulse["S&P500 선물"],
    "구리 선물": pulse["구리 선물"],
    "WTI 원유": pulse["WTI 원유"],
    "금 선물": pulse["금 선물"],
    "은 선물": pulse["은 선물"],
    "옥수수 선물": pulse["옥수수 선물"],
    "대두 선물": pulse["대두 선물"],
  };

  // v5.8.0 Sprint 1 (eSignal DNA): Pre-market leading proxy strip (transparent official Yahoo proxies)
  const pmSpecs = [
    ["S&P", "ES=F", "S&P500 선물 (미국 대형주)"],
    ["나스닥", "NQ=F", "나스닥100 선물 (미국 기술주)"],
    ["한국(EWY)", "EWY", "미국 상장 한국 ETF (야간 선행 대리)"],
    ["원/달러", "KRW=X", "달러/원 환율"],
    ["금", "GC=F", "금 선물 (안전자산)"],
    ["원유", "CL=F", "WTI 원유 선물"],
  ];
  const premarketStrip = pmSpecs.map(([label, tk, desc]) => {
    const arr = results[tk];
    if (!arr || arr.length < 2) {
      return { label, ticker: tk, desc, now: null, chg_1d_pct: null, status: "FAILED" };
    }
    const now = arr[arr.length - 1];
    const prev = arr[arr.length - 2];
    const chg1d = prev > 0 ? ((now / prev) - 1) * 100 : null;
    return {
      label,
      ticker: tk,
      desc,
      now: Math.round(now * 100) / 100,
      chg_1d_pct: chg1d != null ? Math.round(chg1d * 100) / 100 : null,
      status: "OK",
    };
  });

  res.setHeader("Cache-Control", "s-maxage=300, stale-while-revalidate=600");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.status(200).json({
    status: "OK",
    fetched_at: fetchedAt,
    cache_ttl_sec: 300,
    macro_pulse: ordered,
    premarket_strip: premarketStrip,
  });
}
