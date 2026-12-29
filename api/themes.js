/**
 * Patch v3.9.2 (v3.9-C) — Live KR & US Theme Money Flow, Quant Scan & AI Theme Explainer (/api/themes)
 * - Multiplexes POST { action: "explain" } into /api/themes to preserve Vercel Hobby 12/12 API route limit.
 * - KR: KOSPI/KOSDAQ investor trend + 8 flagship themes (24 stocks, roles, spark_5d, turnover, 3D persistence)
 *       + Naver surging themes TOP 8 + Top 30 trading-value primary scan.
 * - US: 8 flagship thematic ETFs (spark_10d, turnover, 3D persistence, RS vs SPY, strength_score 0..100).
 * - Leader vs Laggard parallel comparison for top active KR/US themes.
 * - GET: 5-minute Edge CDN shared cache. POST: strictOrigin 403, no-store, IP rate limit, 15m warm cache.
 */

import {
  kstNowString,
  applyCorsAndSecurityHeaders,
  fetchJsonWithTimeout,
  createRateLimiter,
  simpleHash,
  callGeminiCascade,
  parseJsonSafe,
} from "./_shared.js";

const THEME_AI_TTL_MS = 15 * 60 * 1000;
const themeAiCache = new Map();
const checkThemeAiLimit = createRateLimiter(20, 10 * 60 * 1000);
const GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"];

function parseKrNum(val) {
  if (val == null) return 0;
  const n = Number(String(val).replace(/[+,\s원%]/g, ""));
  return Number.isFinite(n) ? n : 0;
}

function parseKrOptionalNum(val) {
  if (val == null || String(val).trim() === "") return null;
  const n = Number(String(val).replace(/[+,\s원%백만억]/g, ""));
  return Number.isFinite(n) ? n : null;
}

const KR_THEMES_SPEC = [
  {
    name: "반도체·HBM",
    icon: "💾",
    stocks: [
      { code: "005930", suffix: ".KS", name: "삼성전자", role: "leader" },
      { code: "000660", suffix: ".KS", name: "SK하이닉스", role: "direct" },
      { code: "042700", suffix: ".KS", name: "한미반도체", role: "benefit" },
    ],
  },
  {
    name: "전력·원전·변압기",
    icon: "⚡",
    stocks: [
      { code: "267260", suffix: ".KS", name: "HD현대일렉트릭", role: "leader" },
      { code: "298040", suffix: ".KS", name: "효성중공업", role: "direct" },
      { code: "034020", suffix: ".KS", name: "두산에너빌리티", role: "benefit" },
    ],
  },
  {
    name: "방산·우주항공",
    icon: "🛡️",
    stocks: [
      { code: "012450", suffix: ".KS", name: "한화에어로스페이스", role: "leader" },
      { code: "064350", suffix: ".KS", name: "현대로템", role: "direct" },
      { code: "079550", suffix: ".KS", name: "LIG넥스원", role: "benefit" },
    ],
  },
  {
    name: "조선·해양",
    icon: "🚢",
    stocks: [
      { code: "009540", suffix: ".KS", name: "HD한국조선해양", role: "leader" },
      { code: "042660", suffix: ".KS", name: "한화오션", role: "direct" },
      { code: "010140", suffix: ".KS", name: "삼성중공업", role: "benefit" },
    ],
  },
  {
    name: "자동차·로봇",
    icon: "🤖",
    stocks: [
      { code: "005380", suffix: ".KS", name: "현대차", role: "leader" },
      { code: "000270", suffix: ".KS", name: "기아", role: "direct" },
      { code: "277810", suffix: ".KQ", name: "레인보우로보틱스", role: "benefit" },
    ],
  },
  {
    name: "바이오·신약",
    icon: "🧬",
    stocks: [
      { code: "207940", suffix: ".KS", name: "삼성바이오로직스", role: "leader" },
      { code: "196170", suffix: ".KQ", name: "알테오젠", role: "direct" },
      { code: "068270", suffix: ".KS", name: "셀트리온", role: "benefit" },
    ],
  },
  {
    name: "2차전지·ESS",
    icon: "🔋",
    stocks: [
      { code: "373220", suffix: ".KS", name: "LG에너지솔루션", role: "leader" },
      { code: "247540", suffix: ".KQ", name: "에코프로비엠", role: "direct" },
      { code: "006400", suffix: ".KS", name: "삼성SDI", role: "benefit" },
    ],
  },
  {
    name: "AI·소프트웨어",
    icon: "🧠",
    stocks: [
      { code: "035420", suffix: ".KS", name: "NAVER", role: "leader" },
      { code: "035720", suffix: ".KS", name: "카카오", role: "direct" },
      { code: "018260", suffix: ".KS", name: "삼성SDS", role: "benefit" },
    ],
  },
];

const US_THEMES_SPEC = [
  { name: "AI·반도체", icon: "💻", etf: "SMH", stocks: [{ ticker: "NVDA", name: "엔비디아", role: "leader" }, { ticker: "AVGO", name: "브로드컴", role: "direct" }, { ticker: "TSM", name: "TSMC", role: "direct" }, { ticker: "MU", name: "마이크론", role: "benefit" }] },
  { name: "AI 소프트웨어·빅테크", icon: "🧠", etf: "IGV", stocks: [{ ticker: "MSFT", name: "마이크로소프트", role: "leader" }, { ticker: "META", name: "메타", role: "direct" }, { ticker: "GOOGL", name: "알파벳", role: "direct" }, { ticker: "PLTR", name: "팔란티어", role: "benefit" }] },
  { name: "AI 전력·원자력", icon: "⚡", etf: "URA", stocks: [{ ticker: "CEG", name: "컨스텔레이션", role: "leader" }, { ticker: "VST", name: "비스트라", role: "direct" }, { ticker: "GEV", name: "GE버노바", role: "direct" }, { ticker: "CCJ", name: "카메코", role: "benefit" }] },
  { name: "방산·우주항공", icon: "🚀", etf: "ITA", stocks: [{ ticker: "LMT", name: "록히드마틴", role: "leader" }, { ticker: "RTX", name: "RTX", role: "direct" }, { ticker: "RKLB", name: "로켓랩", role: "direct" }, { ticker: "NOC", name: "노스롭", role: "benefit" }] },
  { name: "로봇·자율주행", icon: "🤖", etf: "BOTZ", stocks: [{ ticker: "TSLA", name: "테슬라", role: "leader" }, { ticker: "ISRG", name: "인튜이티브", role: "direct" }, { ticker: "SYM", name: "심보틱", role: "direct" }, { ticker: "TER", name: "테라다인", role: "benefit" }] },
  { name: "바이오·비만신약", icon: "💊", etf: "XBI", stocks: [{ ticker: "LLY", name: "일라이릴리", role: "leader" }, { ticker: "NVO", name: "노보노디스크", role: "direct" }, { ticker: "VRTX", name: "버텍스", role: "direct" }, { ticker: "AMGN", name: "암젠", role: "benefit" }] },
  { name: "크립토·디지털자산", icon: "💎", etf: "IBIT", stocks: [{ ticker: "COIN", name: "코인베이스", role: "leader" }, { ticker: "MSTR", name: "스트래티지", role: "direct" }, { ticker: "MARA", name: "마라홀딩스", role: "direct" }, { ticker: "CLSK", name: "클린스파크", role: "benefit" }] },
  { name: "배당·가치 방어", icon: "🛡️", etf: "SCHD", stocks: [{ ticker: "ABBV", name: "애브비", role: "leader" }, { ticker: "JNJ", name: "존슨앤존슨", role: "direct" }, { ticker: "PG", name: "P&G", role: "direct" }, { ticker: "KO", name: "코카콜라", role: "benefit" }] },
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
    const rows = await fetchJsonWithTimeout(`https://m.stock.naver.com/api/stock/${stock.code}/trend?pageSize=10&page=1`);
    if (!Array.isArray(rows) || rows.length === 0) return null;
    const latest = rows[0];
    const recent5 = rows.slice(0, 5);
    const close0 = parseKrNum(latest.closePrice);
    const prev1 = rows[1] ? parseKrNum(rows[1].closePrice) : close0;
    const prev5 = parseKrNum(recent5[recent5.length - 1].closePrice) || close0;
    const f1 = Math.round((parseKrNum(latest.foreignerPureBuyQuant) * close0) / 1e8);
    const i1 = Math.round((parseKrNum(latest.organPureBuyQuant) * close0) / 1e8);
    const r1 = Math.round((parseKrNum(latest.individualPureBuyQuant) * close0) / 1e8);

    let f5 = 0, i5 = 0, r5 = 0;
    for (const row of recent5) {
      const c = parseKrNum(row.closePrice);
      f5 += (parseKrNum(row.foreignerPureBuyQuant) * c) / 1e8;
      i5 += (parseKrNum(row.organPureBuyQuant) * c) / 1e8;
      r5 += (parseKrNum(row.individualPureBuyQuant) * c) / 1e8;
    }

    // 3-day persistence: count of last 3 sessions with smart money net buy > 0 or price holding up
    let persistence3d = 0;
    for (let k = 0; k < Math.min(3, rows.length); k++) {
      const rk = rows[k];
      const ck = parseKrNum(rk.closePrice);
      const cp = rows[k + 1] ? parseKrNum(rows[k + 1].closePrice) : ck;
      const smartK = parseKrNum(rk.foreignerPureBuyQuant) + parseKrNum(rk.organPureBuyQuant);
      if (smartK > 0 || ck >= cp) persistence3d++;
    }

    // Turnover (억원) — only from real fields; null if unavailable
    let turnover1dEok = null;
    const rawVal = parseKrOptionalNum(latest.accumulatedTradingValue);
    const rawVol = parseKrOptionalNum(latest.accumulatedTradingVolume);
    if (rawVal != null && rawVal > 0) {
      turnover1dEok = rawVal >= 1e6 ? Math.round(rawVal / 1e8) : Math.round(rawVal / 100);
    } else if (rawVol != null && rawVol > 0 && close0 > 0) {
      turnover1dEok = Math.round((rawVol * close0) / 1e8);
    }

    // Chronological sparkline closes (up to 8 sessions)
    const spark5d = rows
      .slice(0, 8)
      .reverse()
      .map((r) => parseKrNum(r.closePrice))
      .filter((n) => n > 0);

    return {
      ticker: `${stock.code}${stock.suffix}`,
      name: stock.name,
      role: stock.role || "benefit",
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
      turnover_1d_eok: turnover1dEok,
      persistence_3d: persistence3d,
      spark_5d: spark5d,
    };
  } catch (e) {
    return null;
  }
}

async function fetchKrTop30Turnover() {
  const parseList = (json, suffix) => {
    const items = Array.isArray(json && json.stocks)
      ? json.stocks
      : (Array.isArray(json && json.datas) ? json.datas : (Array.isArray(json) ? json : []));
    return items.map((s) => {
      const code = String(s.itemCode || s.stockCode || "").trim();
      if (!code) return null;
      const close = parseKrNum(s.closePrice);
      const rawVal = parseKrOptionalNum(s.accumulatedTradingValue);
      const rawValK = parseKrOptionalNum(s.accumulatedTradingValueKrwHangeul ? null : s.accumulatedTradingValueRaw);
      let turnoverEok = null;
      if (rawValK != null && rawValK > 0) {
        turnoverEok = Math.round(rawValK / 1e8);
      } else if (rawVal != null && rawVal > 0) {
        // Naver quantTop accumulatedTradingValue is typically in million KRW
        turnoverEok = rawVal >= 1e7 ? Math.round(rawVal / 1e8) : Math.round(rawVal / 100);
      } else {
        const vol = parseKrOptionalNum(s.accumulatedTradingVolume);
        if (vol != null && vol > 0 && close > 0) turnoverEok = Math.round((vol * close) / 1e8);
      }
      return {
        ticker: `${code}${suffix}`,
        code,
        name: String(s.stockName || s.name || code),
        close,
        change_rate: parseKrNum(s.fluctuationsRatio),
        turnover_eok: turnoverEok,
      };
    }).filter((x) => x && x.close > 0);
  };

  try {
    const [kospiRaw, kosdaqRaw] = await Promise.all([
      fetchJsonWithTimeout("https://m.stock.naver.com/api/stocks/quantTop/KOSPI?page=1&pageSize=20", 4200, { allowNull: true }),
      fetchJsonWithTimeout("https://m.stock.naver.com/api/stocks/quantTop/KOSDAQ?page=1&pageSize=15", 4200, { allowNull: true }),
    ]);
    const combined = [...parseList(kospiRaw, ".KS"), ...parseList(kosdaqRaw, ".KQ")];
    const seen = new Set();
    const deduped = [];
    for (const row of combined) {
      if (seen.has(row.ticker)) continue;
      seen.add(row.ticker);
      deduped.push(row);
    }
    deduped.sort((a, b) => (b.turnover_eok ?? -1) - (a.turnover_eok ?? -1));
    return deduped.slice(0, 30);
  } catch (_) {
    return [];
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

    let persistence3d = 0;
    for (let k = pairs.length - 3; k < pairs.length; k++) {
      if (k > 0 && pairs[k].c >= pairs[k - 1].c) persistence3d++;
    }
    const spark10d = pairs.slice(-10).map((p) => Number(p.c.toFixed(2)));
    const turnover1dMusd = last.v > 0 ? Math.round((last.v * last.c) / 1e6) : null;

    return {
      close: Number(last.c.toFixed(2)),
      ret_1d_pct: Number((((last.c / p1) - 1) * 100).toFixed(2)),
      ret_5d_pct: Number((((last.c / p5) - 1) * 100).toFixed(2)),
      ret_20d_pct: Number((((last.c / p20) - 1) * 100).toFixed(2)),
      vol_ratio_20d: Number(volRatio.toFixed(2)),
      turnover_1d_musd: turnover1dMusd,
      persistence_3d: persistence3d,
      spark_10d: spark10d,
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

function buildThemeQuantFallback(theme, market, depth) {
  const name = String(theme.name || "테마");
  const score = Number(theme.strength_score ?? theme.flow_score ?? 50);
  const r5 = Number(theme.ret_5d_pct ?? 0);
  const pers = Number(theme.persistence_3d ?? 0);
  const weather = score >= 68
    ? "☀️ 흐름 좋음 · 관심 자리"
    : score >= 52
      ? "⛅ 완만한 순환 · 지켜보기"
      : score >= 40
        ? "🌥️ 방향 탐색 · 혼조"
        : "🌧️ 자금 이탈 · 방어 점검";

  const stocks = Array.isArray(theme.stocks) ? theme.stocks : [];
  const leader = stocks.find((s) => s.role === "leader") || stocks[0];
  const laggard = stocks.length > 1 ? stocks[stocks.length - 1] : null;
  const isPro = depth === "pro";

  const summary = isPro
    ? `${name} 강도 ${score}/100 · 5일 ${r5 >= 0 ? "+" : ""}${r5.toFixed(1)}% · 3일 지속성 ${pers}/3일. ${market === "us" ? `SPY 대비 상대강도 ${theme.rs_vs_spy_5d ?? "-"}%p, 거래량 ${theme.vol_ratio_20d ?? "-"}x.` : `외인+기관 5일 ${(theme.smart_5d ?? 0).toLocaleString("ko-KR")}억.`}`
    : `${name} 테마는 최근 5일 ${r5 >= 0 ? "+" : ""}${r5.toFixed(1)}% 움직였고, 자금 강도 ${score}점으로 ${score >= 60 ? "돈이 꽤 모이는 분위기" : score <= 42 ? "돈이 빠져나가는 분위기" : "눈치를 보는 중간 분위기"}입니다.`;

  const leaderNote = leader
    ? (laggard && laggard.name !== leader.name
      ? `👑 대장주 ${leader.name} 중심으로 흐름을 확인하고, 🔗 후발주 ${laggard.name}까지 온기가 번지는지 비교해 보세요.`
      : `👑 대장주 ${leader.name}의 거래량과 추세 유지 여부가 테마 전체 체력의 기준점입니다.`)
    : "대표 종목의 거래량 유지 여부를 함께 확인해 보세요.";

  const riskNote = pers <= 1
    ? "최근 3거래일 중 연속성이 약해 하루짜리 반짝 움직임(단기 과열) 가능성에 주의하세요."
    : "금리·지수 급변 시 테마 내 후발주부터 흔들림이 커질 수 있으니 분할 관찰이 안전합니다.";

  return {
    status: "OK",
    mode: "quant",
    weather_badge: weather,
    summary,
    leader_note: leaderNote,
    risk_note: riskNote,
  };
}

async function handleThemeExplain(req, res) {
  if (!checkThemeAiLimit(req)) {
    return res.status(429).json({ status: "ERROR", error: "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요." });
  }
  const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
  const market = body.market === "us" ? "us" : "kr";
  const depth = String(body.depth || "beginner").toLowerCase() === "pro" ? "pro" : "beginner";
  const theme = (body.theme && typeof body.theme === "object") ? body.theme : null;
  if (!theme || !theme.name) {
    return res.status(400).json({ status: "ERROR", error: "유효한 테마 데이터가 필요합니다." });
  }

  const slimTheme = {
    name: String(theme.name).slice(0, 40),
    etf: theme.etf ? String(theme.etf).slice(0, 12) : undefined,
    strength_score: Number(theme.strength_score ?? theme.flow_score ?? 50),
    ret_1d_pct: Number(theme.ret_1d_pct ?? 0),
    ret_5d_pct: Number(theme.ret_5d_pct ?? 0),
    ret_20d_pct: theme.ret_20d_pct != null ? Number(theme.ret_20d_pct) : undefined,
    rs_vs_spy_5d: theme.rs_vs_spy_5d != null ? Number(theme.rs_vs_spy_5d) : undefined,
    vol_ratio_20d: theme.vol_ratio_20d != null ? Number(theme.vol_ratio_20d) : undefined,
    smart_5d: theme.smart_5d != null ? Number(theme.smart_5d) : undefined,
    persistence_3d: Number(theme.persistence_3d ?? 0),
    rise_count: theme.rise_count,
    fall_count: theme.fall_count,
    stocks: (Array.isArray(theme.stocks) ? theme.stocks : []).slice(0, 4).map((s) => ({
      name: String(s.name || s.ticker || "").slice(0, 24),
      role: String(s.role || "benefit"),
      ret_5d_pct: s.ret_5d_pct != null ? Number(s.ret_5d_pct) : null,
    })),
  };

  const cacheKey = simpleHash(`${market}|${depth}|${JSON.stringify(slimTheme)}`);
  const hit = themeAiCache.get(cacheKey);
  if (hit && Date.now() - hit.ts < THEME_AI_TTL_MS) {
    return res.status(200).json({ ...hit.payload, cached: true });
  }

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    const fb = buildThemeQuantFallback(slimTheme, market, depth);
    return res.status(200).json(fb);
  }

  const depthRule = depth === "pro"
    ? "실전 투자자 눈높이로 수급·상대강도·거래대금 지속성 수치 중심으로 간결히 정리하세요."
    : "입문자 눈높이로 전문 용어를 일상어로 풀어 친절하고 쉽게 1~2문장으로 설명하세요.";

  const prompt = `당신은 한·미 테마 수급을 읽어주는 친절한 퀀트 해설가입니다.
절대 매수/매도 권유("사세요/파세요/추천/AI인 나는 샀을듯")를 쓰지 말고 비자문 '날씨·자리 브리핑' 말투로만 답하세요.
${depthRule}
JSON 형식으로만 출력하세요:
{
  "weather_badge": "☀️ 흐름 좋음 · 관심 자리 | ⛅ 완만한 순환 · 지켜보기 | 🔥 단기 과열 · 흔들림 주의 | 🌧️ 자금 이탈 · 방어 점검",
  "summary": "테마 돈의 흐름 핵심 요약 1~2문장 (130자 이내)",
  "leader_note": "👑 대장주 / 🎯 직접수혜 / 🔗 수혜주 움직임 비교 1문장 (110자 이내)",
  "risk_note": "주의할 흔들림 조건 1문장 (100자 이내)"
}`;

  const resG = await callGeminiCascade(apiKey, GEMINI_MODELS, {
    parts: [{ text: prompt }, { text: JSON.stringify({ market, theme: slimTheme }) }],
    temperature: 0.25,
    maxOutputTokens: 420,
    timeoutMs: 5200,
  });

  if (resG.ok) {
    const parsed = parseJsonSafe(resG.text);
    if (parsed && parsed.summary) {
      const out = {
        status: "OK",
        mode: "ai",
        weather_badge: String(parsed.weather_badge || "⛅ 완만한 순환 · 지켜보기").slice(0, 40),
        summary: String(parsed.summary || "").slice(0, 220),
        leader_note: String(parsed.leader_note || "").slice(0, 180),
        risk_note: String(parsed.risk_note || "").slice(0, 160),
      };
      if (themeAiCache.size > 120) themeAiCache.delete(themeAiCache.keys().next().value);
      themeAiCache.set(cacheKey, { ts: Date.now(), payload: out });
      return res.status(200).json(out);
    }
  }

  return res.status(200).json(buildThemeQuantFallback(slimTheme, market, depth));
}

function avgNormalizedSpark(stocks, field) {
  const validCurves = stocks
    .map((s) => (Array.isArray(s[field]) ? s[field].filter((n) => Number.isFinite(n) && n > 0) : []))
    .filter((arr) => arr.length >= 2);
  if (!validCurves.length) return [];
  const minLen = Math.min(...validCurves.map((c) => c.length));
  const out = [];
  for (let i = 0; i < minLen; i++) {
    let sumNorm = 0;
    for (const c of validCurves) {
      const sliced = c.slice(c.length - minLen);
      sumNorm += (sliced[i] / sliced[0]) * 100;
    }
    out.push(Number((sumNorm / validCurves.length).toFixed(2)));
  }
  return out;
}

export default async function handler(req, res) {
  const isPost = req.method === "POST";
  if (!applyCorsAndSecurityHeaders(req, res, "GET, POST, OPTIONS", { strictOrigin: isPost })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
  if (req.method === "OPTIONS") return res.status(204).end();

  if (isPost) {
    res.setHeader("Cache-Control", "no-store");
    try {
      return await handleThemeExplain(req, res);
    } catch (_) {
      return res.status(500).json({ status: "ERROR", error: "테마 AI 해설 처리 오류" });
    }
  }

  res.setHeader("Cache-Control", "public, s-maxage=300, stale-while-revalidate=600");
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
      const stocks = items.slice(0, 10).map((s, idx) => {
        const code = String(s.itemCode || s.stockCode || "").trim();
        const suffix = String(s.sosok || "0") === "1" ? ".KQ" : ".KS";
        return {
          ticker: code ? `${code}${suffix}` : "",
          code,
          name: String(s.stockName || s.name || code),
          role: idx === 0 ? "leader" : (idx <= 2 ? "direct" : "benefit"),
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
  const [kospi, kosdaq, krHotRaw, krTop30, spyMetric, krStockResults, usEtfResults] = await Promise.all([
    fetchKrIndexTrend("KOSPI"),
    fetchKrIndexTrend("KOSDAQ"),
    fetchJsonWithTimeout("https://m.stock.naver.com/api/stocks/theme?page=1&pageSize=8").catch(() => null),
    fetchKrTop30Turnover(),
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
      .map((s) => krStockMap.get(`${s.code}${s.suffix}`) || { ticker: `${s.code}${s.suffix}`, name: s.name, role: s.role, error: true })
      .filter(Boolean);
    const valid = stocks.filter((s) => !s.error);
    if (!valid.length) {
      return { name: t.name, icon: t.icon, status: "FAILED", stocks };
    }
    const sum = (k) => Math.round(valid.reduce((a, b) => a + (b[k] || 0), 0));
    const avg = (k) => Number((valid.reduce((a, b) => a + (b[k] || 0), 0) / valid.length).toFixed(2));
    const f1 = sum("foreign_1d"), i1 = sum("inst_1d"), r1 = sum("retail_1d");
    const f5 = sum("foreign_5d"), i5 = sum("inst_5d"), r5 = sum("retail_5d");
    const ret1 = avg("ret_1d_pct");
    const ret5 = avg("ret_5d_pct");
    const v1 = krThemeVerdict(f1, i1, r1);
    const v5 = krThemeVerdict(f5, i5, r5);
    const riseCount = valid.filter((s) => s.ret_1d_pct > 0).length;
    const fallCount = valid.filter((s) => s.ret_1d_pct < 0).length;
    const persistence3d = Math.round(valid.reduce((a, b) => a + (b.persistence_3d || 0), 0) / valid.length);
    const totalTurnover = valid.some((s) => s.turnover_1d_eok != null)
      ? Math.round(valid.reduce((a, b) => a + (b.turnover_1d_eok || 0), 0))
      : null;

    // Strength Score 0..100 (smart money bias + 5D return + breadth + 3D persistence)
    const smartTilt = (f5 + i5) / Math.max(200, Math.abs(f5) + Math.abs(i5) + Math.abs(r5));
    const strengthScore = Math.max(
      5,
      Math.min(
        98,
        Math.round(50 + smartTilt * 22 + ret5 * 2.2 + ((riseCount / valid.length) - 0.5) * 14 + (persistence3d - 1.5) * 6)
      )
    );
    const spark5d = avgNormalizedSpark(valid, "spark_5d");

    return {
      name: t.name,
      icon: t.icon,
      status: "OK",
      bizdate: valid[0].bizdate || "",
      foreign_1d: f1, inst_1d: i1, retail_1d: r1, smart_1d: f1 + i1,
      foreign_5d: f5, inst_5d: i5, retail_5d: r5, smart_5d: f5 + i5,
      ret_1d_pct: ret1,
      ret_5d_pct: ret5,
      strength_score: strengthScore,
      total_turnover_eok: totalTurnover,
      rise_count: riseCount,
      fall_count: fallCount,
      persistence_3d: persistence3d,
      spark_5d: spark5d,
      verdict_1d: v1,
      verdict_5d: v5,
      stocks,
    };
  }).sort((a, b) => (b.strength_score ?? -1) - (a.strength_score ?? -1));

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
      strength_score: flowScore,
      turnover_1d_musd: m.turnover_1d_musd,
      persistence_3d: m.persistence_3d,
      spark_10d: m.spark_10d,
      verdict,
      stocks: t.stocks,
    };
  }).sort((a, b) => (b.flow_score ?? -1) - (a.flow_score ?? -1));

  // Leader vs Laggard parallel comparison (Top 4 active KR themes + Top 4 active US themes)
  const leaderVsLaggard = [];
  for (const t of krThemes.filter((x) => x.status === "OK").slice(0, 4)) {
    const valid = (t.stocks || []).filter((s) => !s.error && s.ret_5d_pct != null);
    if (valid.length < 2) continue;
    const ranked = [...valid].sort((a, b) => (b.ret_5d_pct ?? -999) - (a.ret_5d_pct ?? -999));
    const lead = ranked[0];
    const lag = ranked[ranked.length - 1];
    const spread = Number(((lead.ret_5d_pct ?? 0) - (lag.ret_5d_pct ?? 0)).toFixed(2));
    leaderVsLaggard.push({
      market: "kr",
      theme_name: t.name,
      icon: t.icon,
      strength_score: t.strength_score,
      leader: { ticker: lead.ticker, name: lead.name, ret_5d_pct: lead.ret_5d_pct, smart_5d: (lead.foreign_5d || 0) + (lead.inst_5d || 0) },
      laggard: { ticker: lag.ticker, name: lag.name, ret_5d_pct: lag.ret_5d_pct, smart_5d: (lag.foreign_5d || 0) + (lag.inst_5d || 0) },
      spread_5d_pct: spread,
      note_kr: spread >= 6
        ? `선도주 독주(+${spread}%p 격차) — 후발주 키맞추기 vs 소외 구분 필요`
        : `테마 내 보폭 안정(${spread}%p 격차) — 동반 수급 여부 점검`,
    });
  }
  for (const t of usThemes.filter((x) => x.status === "OK").slice(0, 4)) {
    const st = t.stocks || [];
    if (st.length < 2) continue;
    const lead = st[0];
    const lag = st[st.length - 1];
    leaderVsLaggard.push({
      market: "us",
      theme_name: t.name,
      icon: t.icon,
      etf: t.etf,
      strength_score: t.strength_score,
      leader: { ticker: lead.ticker, name: lead.name, ret_5d_pct: t.ret_5d_pct },
      laggard: { ticker: lag.ticker, name: lag.name, ret_5d_pct: null },
      spread_5d_pct: null,
      note_kr: `대표 ETF(${t.etf}) 5일 ${t.ret_5d_pct >= 0 ? "+" : ""}${t.ret_5d_pct}% · 2종목 맞대결로 상대 강도 확인 가능`,
    });
  }

  return res.status(200).json({
    status: "OK",
    fetched_at: fetchedAt,
    spy_5d_pct: spy5d,
    kr_market: { kospi, kosdaq },
    kr_themes: krThemes,
    kr_hot_themes: krHotThemes,
    kr_top30_turnover: krTop30,
    us_themes: usThemes,
    leader_vs_laggard: leaderVsLaggard,
    sources: {
      kr: "네이버 금융 공개 투자자별 매매동향 (억원 · 거래대금·지속성·역할 배지)",
      us: "Yahoo Finance 테마 ETF (거래량·SPY 대비 상대강도·3일 지속성)",
    },
  });
}
