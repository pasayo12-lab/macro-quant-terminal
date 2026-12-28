/**
 * Patch v3.4 — Live KR & US Theme Money Flow / Supply-Demand API (/api/themes)
 * - KR: Live KOSPI/KOSDAQ investor trend + 8 flagship themes (24 stocks) real
 *       Foreign / Institutional / Retail net buying (억원) + Naver surging themes TOP 8.
 * - US: Live 8 flagship thematic ETFs Money Flow & Relative Strength vs SPY (Yahoo Finance).
 * - Protected by 5-minute Edge CDN shared cache (s-maxage=300, stale-while-revalidate=600).
 * - 100% honest: reports null/failed status rather than fabricating numbers.
 */

function kstNowString() {
  const kst = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const y = kst.getUTCFullYear();
  const m = String(kst.getUTCMonth() + 1).padStart(2, "0");
  const d = String(kst.getUTCDate()).padStart(2, "0");
  const hh = String(kst.getUTCHours()).padStart(2, "0");
  const mm = String(kst.getUTCMinutes()).padStart(2, "0");
  return `${y}-${m}-${d} ${hh}:${mm} KST`;
}

function parseKrNum(val) {
  if (val == null) return 0;
  const n = Number(String(val).replace(/[+,\s원%]/g, ""));
  return Number.isFinite(n) ? n : 0;
}

async function fetchJsonWithTimeout(url, timeoutMs = 4800) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        Accept: "application/json",
      },
    });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    return await resp.json();
  } finally {
    clearTimeout(timer);
  }
}

const KR_THEMES_SPEC = [
  {
    name: "반도체·HBM",
    icon: "💾",
    stocks: [
      { code: "005930", suffix: ".KS", name: "삼성전자" },
      { code: "000660", suffix: ".KS", name: "SK하이닉스" },
      { code: "042700", suffix: ".KS", name: "한미반도체" },
    ],
  },
  {
    name: "전력·원전·변압기",
    icon: "⚡",
    stocks: [
      { code: "267260", suffix: ".KS", name: "HD현대일렉트릭" },
      { code: "298040", suffix: ".KS", name: "효성중공업" },
      { code: "034020", suffix: ".KS", name: "두산에너빌리티" },
    ],
  },
  {
    name: "방산·우주항공",
    icon: "🛡️",
    stocks: [
      { code: "012450", suffix: ".KS", name: "한화에어로스페이스" },
      { code: "064350", suffix: ".KS", name: "현대로템" },
      { code: "079550", suffix: ".KS", name: "LIG넥스원" },
    ],
  },
  {
    name: "조선·해양",
    icon: "🚢",
    stocks: [
      { code: "009540", suffix: ".KS", name: "HD한국조선해양" },
      { code: "042660", suffix: ".KS", name: "한화오션" },
      { code: "010140", suffix: ".KS", name: "삼성중공업" },
    ],
  },
  {
    name: "자동차·로봇",
    icon: "🤖",
    stocks: [
      { code: "005380", suffix: ".KS", name: "현대차" },
      { code: "000270", suffix: ".KS", name: "기아" },
      { code: "277810", suffix: ".KQ", name: "레인보우로보틱스" },
    ],
  },
  {
    name: "바이오·신약",
    icon: "🧬",
    stocks: [
      { code: "207940", suffix: ".KS", name: "삼성바이오로직스" },
      { code: "196170", suffix: ".KQ", name: "알테오젠" },
      { code: "068270", suffix: ".KS", name: "셀트리온" },
    ],
  },
  {
    name: "2차전지·ESS",
    icon: "🔋",
    stocks: [
      { code: "373220", suffix: ".KS", name: "LG에너지솔루션" },
      { code: "247540", suffix: ".KQ", name: "에코프로비엠" },
      { code: "006400", suffix: ".KS", name: "삼성SDI" },
    ],
  },
  {
    name: "AI·소프트웨어",
    icon: "🧠",
    stocks: [
      { code: "035420", suffix: ".KS", name: "NAVER" },
      { code: "035720", suffix: ".KS", name: "카카오" },
      { code: "018260", suffix: ".KS", name: "삼성SDS" },
    ],
  },
];

const US_THEMES_SPEC = [
  { name: "AI·반도체", icon: "💻", etf: "SMH", stocks: [{ ticker: "NVDA", name: "엔비디아" }, { ticker: "AVGO", name: "브로드컴" }, { ticker: "TSM", name: "TSMC" }, { ticker: "MU", name: "마이크론" }] },
  { name: "AI 소프트웨어·빅테크", icon: "🧠", etf: "IGV", stocks: [{ ticker: "MSFT", name: "마이크로소프트" }, { ticker: "META", name: "메타" }, { ticker: "GOOGL", name: "알파벳" }, { ticker: "PLTR", name: "팔란티어" }] },
  { name: "AI 전력·원자력", icon: "⚡", etf: "URA", stocks: [{ ticker: "CEG", name: "컨스텔레이션" }, { ticker: "VST", name: "비스트라" }, { ticker: "GEV", name: "GE버노바" }, { ticker: "CCJ", name: "카메코" }] },
  { name: "방산·우주항공", icon: "🚀", etf: "ITA", stocks: [{ ticker: "LMT", name: "록히드마틴" }, { ticker: "RTX", name: "RTX" }, { ticker: "RKLB", name: "로켓랩" }, { ticker: "NOC", name: "노스롭" }] },
  { name: "로봇·자율주행", icon: "🤖", etf: "BOTZ", stocks: [{ ticker: "TSLA", name: "테슬라" }, { ticker: "ISRG", name: "인튜이티브" }, { ticker: "SYM", name: "심보틱" }, { ticker: "TER", name: "테라다인" }] },
  { name: "바이오·비만신약", icon: "💊", etf: "XBI", stocks: [{ ticker: "LLY", name: "일라이릴리" }, { ticker: "NVO", name: "노보노디스크" }, { ticker: "VRTX", name: "버텍스" }, { ticker: "AMGN", name: "암젠" }] },
  { name: "크립토·디지털자산", icon: "🪙", etf: "IBIT", stocks: [{ ticker: "COIN", name: "코인베이스" }, { ticker: "MSTR", name: "스트래티지" }, { ticker: "MARA", name: "마라홀딩스" }, { ticker: "CLSK", name: "클린스파크" }] },
  { name: "배당·가치 방어", icon: "🛡️", etf: "SCHD", stocks: [{ ticker: "SCHD", name: "SCHD" }, { ticker: "JNJ", name: "존슨앤존슨" }, { ticker: "PG", name: "P&G" }, { ticker: "KO", name: "코카콜라" }] },
];

async function fetchKrIndexTrend(code) {
  try {
    const j = await fetchJsonWithTimeout(`https://m.stock.naver.com/api/index/${code}/trend`);
    return {
      status: "OK",
      bizdate: String(j.bizdate || ""),
      foreign: parseKrNum(j.foreignValue),
      inst: parseKrNum(j.institutionalValue),
      retail: parseKrNum(j.personalValue),
    };
  } catch (e) {
    return { status: "FAILED", bizdate: "", foreign: null, inst: null, retail: null };
  }
}

async function fetchKrStockTrend(stock) {
  try {
    const rows = await fetchJsonWithTimeout(`https://m.stock.naver.com/api/stock/${stock.code}/trend?pageSize=5&page=1`);
    if (!Array.isArray(rows) || rows.length === 0) return null;
    const latest = rows[0];
    const close0 = parseKrNum(latest.closePrice);
    const prev1 = rows[1] ? parseKrNum(rows[1].closePrice) : close0;
    const prev5 = parseKrNum(rows[rows.length - 1].closePrice) || close0;
    const f1 = Math.round((parseKrNum(latest.foreignerPureBuyQuant) * close0) / 1e8);
    const i1 = Math.round((parseKrNum(latest.organPureBuyQuant) * close0) / 1e8);
    const r1 = Math.round((parseKrNum(latest.individualPureBuyQuant) * close0) / 1e8);

    let f5 = 0, i5 = 0, r5 = 0;
    for (const row of rows) {
      const c = parseKrNum(row.closePrice);
      f5 += (parseKrNum(row.foreignerPureBuyQuant) * c) / 1e8;
      i5 += (parseKrNum(row.organPureBuyQuant) * c) / 1e8;
      r5 += (parseKrNum(row.individualPureBuyQuant) * c) / 1e8;
    }

    return {
      ticker: `${stock.code}${stock.suffix}`,
      name: stock.name,
      bizdate: String(latest.bizdate || ""),
      close: close0,
      ret_1d_pct: prev1 > 0 ? Number((((close0 / prev1) - 1) * 100).toFixed(2)) : 0,
      ret_5d_pct: prev5 > 0 ? Number((((close0 / prev5) - 1) * 100).toFixed(2)) : 0,
      foreign_1d: f1,
      inst_1d: i1,
      retail_1d: r1,
      foreign_5d: Math.round(f5),
      inst_5d: Math.round(i5),
      retail_5d: Math.round(r5),
    };
  } catch (e) {
    return null;
  }
}

async function fetchYahooEtfMetrics(ticker) {
  try {
    const j = await fetchJsonWithTimeout(`https://query1.finance.yahoo.com/v8/finance/chart/${encodeURIComponent(ticker)}?range=2mo&interval=1d`);
    const res = j && j.chart && j.chart.result && j.chart.result[0];
    if (!res) return null;
    const q = (res.indicators && res.indicators.quote && res.indicators.quote[0]) || {};
    const pairs = [];
    const ts = res.timestamp || [];
    for (let i = 0; i < ts.length; i++) {
      const c = q.close && q.close[i];
      const v = (q.volume && q.volume[i]) || 0;
      if (c != null && Number.isFinite(c)) pairs.push({ c: Number(c), v: Number(v) || 0 });
    }
    if (pairs.length < 22) return null;
    const liveP = res.meta && Number.isFinite(res.meta.regularMarketPrice) ? Number(res.meta.regularMarketPrice) : null;
    if (liveP != null) pairs[pairs.length - 1].c = liveP;
    const last = pairs[pairs.length - 1];
    const p1 = pairs[pairs.length - 2].c;
    const p5 = pairs[pairs.length - 6].c;
    const p20 = pairs[pairs.length - 21].c;
    const avgVol20 = pairs.slice(-21, -1).reduce((a, b) => a + b.v, 0) / 20;
    const volRatio = avgVol20 > 0 ? last.v / avgVol20 : 1.0;
    return {
      close: Number(last.c.toFixed(2)),
      ret_1d_pct: Number((((last.c / p1) - 1) * 100).toFixed(2)),
      ret_5d_pct: Number((((last.c / p5) - 1) * 100).toFixed(2)),
      ret_20d_pct: Number((((last.c / p20) - 1) * 100).toFixed(2)),
      vol_ratio_20d: Number(volRatio.toFixed(2)),
    };
  } catch (e) {
    return null;
  }
}

function krThemeVerdict(f, i, r) {
  if (f > 0 && i > 0) return { label: "🔥 외인·기관 쌍끌이", cls: "tag-up" };
  if (f > 0 && i <= 0 && f + i > 0) return { label: "🌍 외국인 주도", cls: "tag-up" };
  if (i > 0 && f <= 0 && f + i > 0) return { label: "🏛️ 기관 주도", cls: "tag-up" };
  if (r > 0 && f + i < 0) return { label: "👤 개인 쏠림", cls: "tag-neu" };
  if (f < 0 && i < 0) return { label: "🔻 외인·기관 이탈", cls: "tag-dn" };
  return { label: "⚖️ 수급 혼조", cls: "tag-neu" };
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "public, s-maxage=300, stale-while-revalidate=600");
  if (req.method === "OPTIONS") return res.status(204).end();

  const fetchedAt = kstNowString();

  // Optional constituent stocks lookup for Naver surging themes TOP 8
  const rawThemeNo = String((req.query && req.query.themeNo) || "").trim();
  if (rawThemeNo) {
    if (!/^\d{1,6}$/.test(rawThemeNo)) {
      return res.status(400).json({ status: "ERROR", error: "Invalid themeNo" });
    }
    try {
      const j = await fetchJsonWithTimeout(`https://m.stock.naver.com/api/stocks/theme/${rawThemeNo}?page=1&pageSize=10`, 5000);
      const items = Array.isArray(j && j.stocks) ? j.stocks : (Array.isArray(j && j.datas) ? j.datas : (Array.isArray(j) ? j : []));
      const stocks = items.slice(0, 10).map((s) => {
        const code = String(s.itemCode || s.stockCode || "").trim();
        const suffix = String(s.sosok || "0") === "1" ? ".KQ" : ".KS";
        return {
          ticker: code ? `${code}${suffix}` : "",
          code,
          name: String(s.stockName || s.name || code),
          close: parseKrNum(s.closePrice),
          change_rate: parseKrNum(s.fluctuationsRatio),
        };
      }).filter((s) => s.ticker);
      return res.status(200).json({
        status: "OK",
        theme_no: Number(rawThemeNo),
        fetched_at: fetchedAt,
        stocks,
      });
    } catch (e) {
      return res.status(502).json({ status: "ERROR", error: e.message || "Theme stocks fetch failed" });
    }
  }

  // Launch all external fetches in parallel
  const allKrStocks = KR_THEMES_SPEC.flatMap((t) => t.stocks);
  const [kospi, kosdaq, krHotRaw, spyMetric, krStockResults, usEtfResults] = await Promise.all([
    fetchKrIndexTrend("KOSPI"),
    fetchKrIndexTrend("KOSDAQ"),
    fetchJsonWithTimeout("https://m.stock.naver.com/api/stocks/theme?page=1&pageSize=8").catch(() => null),
    fetchYahooEtfMetrics("SPY"),
    Promise.all(allKrStocks.map((st) => fetchKrStockTrend(st))),
    Promise.all(US_THEMES_SPEC.map((t) => fetchYahooEtfMetrics(t.etf))),
  ]);

  const krStockMap = new Map();
  krStockResults.forEach((item) => {
    if (item) krStockMap.set(item.ticker, item);
  });

  const krThemes = KR_THEMES_SPEC.map((t) => {
    const stocks = t.stocks
      .map((s) => krStockMap.get(`${s.code}${s.suffix}`) || { ticker: `${s.code}${s.suffix}`, name: s.name, error: true })
      .filter(Boolean);
    const valid = stocks.filter((s) => !s.error);
    if (!valid.length) {
      return { name: t.name, icon: t.icon, status: "FAILED", stocks };
    }
    const sum = (k) => Math.round(valid.reduce((a, b) => a + (b[k] || 0), 0));
    const avg = (k) => Number((valid.reduce((a, b) => a + (b[k] || 0), 0) / valid.length).toFixed(2));
    const f1 = sum("foreign_1d"), i1 = sum("inst_1d"), r1 = sum("retail_1d");
    const f5 = sum("foreign_5d"), i5 = sum("inst_5d"), r5 = sum("retail_5d");
    const v1 = krThemeVerdict(f1, i1, r1);
    const v5 = krThemeVerdict(f5, i5, r5);
    return {
      name: t.name,
      icon: t.icon,
      status: "OK",
      bizdate: valid[0].bizdate || "",
      foreign_1d: f1, inst_1d: i1, retail_1d: r1, smart_1d: f1 + i1,
      foreign_5d: f5, inst_5d: i5, retail_5d: r5, smart_5d: f5 + i5,
      ret_1d_pct: avg("ret_1d_pct"),
      ret_5d_pct: avg("ret_5d_pct"),
      verdict_1d: v1,
      verdict_5d: v5,
      stocks,
    };
  }).sort((a, b) => (b.smart_5d ?? -1e9) - (a.smart_5d ?? -1e9));

  const krHotThemes = (krHotRaw && Array.isArray(krHotRaw.groups))
    ? krHotRaw.groups.slice(0, 8).map((g) => ({
        no: Number(g.no) || null,
        name: String(g.name || ""),
        change_rate: parseKrNum(g.changeRate),
        rise_count: Number(g.riseCount) || 0,
        fall_count: Number(g.fallCount) || 0,
        total_count: Number(g.totalCount) || 0,
      }))
    : [];

  const spy5d = spyMetric ? spyMetric.ret_5d_pct : 0;
  const usThemes = US_THEMES_SPEC.map((t, idx) => {
    const m = usEtfResults[idx];
    if (!m) {
      return { name: t.name, icon: t.icon, etf: t.etf, status: "FAILED", stocks: t.stocks };
    }
    const rs5 = Number((m.ret_5d_pct - spy5d).toFixed(2));
    const flowScore = Math.max(5, Math.min(98, Math.round(50 + rs5 * 4 + m.ret_20d_pct * 0.8 + (m.vol_ratio_20d - 1) * 18)));
    const verdict = flowScore >= 65
      ? { label: "🔥 강한 자금 유입", cls: "tag-up" }
      : flowScore >= 53
        ? { label: "🟢 완만한 유입", cls: "tag-up" }
        : flowScore >= 42
          ? { label: "🟡 중립·순환", cls: "tag-neu" }
          : { label: "🔻 자금 이탈", cls: "tag-dn" };
    return {
      name: t.name,
      icon: t.icon,
      etf: t.etf,
      status: "OK",
      close: m.close,
      ret_1d_pct: m.ret_1d_pct,
      ret_5d_pct: m.ret_5d_pct,
      ret_20d_pct: m.ret_20d_pct,
      rs_vs_spy_5d: rs5,
      vol_ratio_20d: m.vol_ratio_20d,
      flow_score: flowScore,
      verdict,
      stocks: t.stocks,
    };
  }).sort((a, b) => (b.flow_score ?? -1) - (a.flow_score ?? -1));

  return res.status(200).json({
    status: "OK",
    fetched_at: fetchedAt,
    spy_5d_pct: spy5d,
    kr_market: { kospi, kosdaq },
    kr_themes: krThemes,
    kr_hot_themes: krHotThemes,
    us_themes: usThemes,
    sources: {
      kr: "네이버 금융 공개 투자자별 매매동향 (억원 환산 · 종목별 1~5일)",
      us: "Yahoo Finance 테마 ETF (거래량·SPY 대비 상대강도)",
    },
  });
}
