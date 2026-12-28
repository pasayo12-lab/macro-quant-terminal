/**
 * Patch v3.7.1 — Stock AI Swing Mentor & Holding Thesis Validator (/api/stock-mentor)
 * - Uses process.env.GEMINI_API_KEY via x-goog-api-key header (zero secrets in repo).
 * - 4-pool model waterfall: gemini-3.5-flash -> gemini-2.5-flash -> gemini-3.5-flash-lite -> gemini-2.5-flash-lite.
 * - Deterministic quant fallback if ALL Gemini pools transiently return 503/429/timeout (never cached).
 * - Supports direct tactical questions (all-in switching, averaging down, timing) + thesis validation.
 */

const RATE_WINDOW_MS = 10 * 60 * 1000;
const RATE_MAX_REQ = 20;
const CACHE_TTL_MS = 15 * 60 * 1000;
const CACHE_MAX_KEYS = 120;

const rateMap = new Map();
const mentorCache = new Map();

function checkRateLimit(req) {
  const fwd = String(req.headers?.["x-forwarded-for"] || "").split(",")[0].trim();
  const ip = fwd || String(req.socket?.remoteAddress || "anon").slice(0, 64);
  const now = Date.now();
  if (rateMap.size > 500) {
    for (const [k, arr] of rateMap.entries()) {
      const fresh = arr.filter((t) => now - t < RATE_WINDOW_MS);
      if (fresh.length) rateMap.set(k, fresh);
      else rateMap.delete(k);
    }
  }
  const prev = (rateMap.get(ip) || []).filter((t) => now - t < RATE_WINDOW_MS);
  if (prev.length >= RATE_MAX_REQ) return false;
  prev.push(now);
  rateMap.set(ip, prev);
  return true;
}

function simpleHash(str) {
  let h = 2166136261;
  const s = String(str || "");
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0).toString(36);
}

function numOrNull(v) {
  const n = Number(v);
  return Number.isFinite(n) ? Number(n.toFixed(4)) : null;
}

function posNum(v, fallback = 0) {
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? Number(n.toFixed(4)) : fallback;
}

function decodeXml(s) {
  return String(s || "")
    .replace(/<!\[CDATA\[(.*?)\]\]>/gs, "$1")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/<[^>]+>/g, "")
    .trim();
}

async function fetchTickerHeadlines(ticker) {
  const tk = String(ticker || "").trim().toUpperCase();
  if (!tk || !/^[A-Z0-9.\-^=]{1,16}$/.test(tk)) return [];
  const url = `https://feeds.finance.yahoo.com/rss/2.0/headline?s=${encodeURIComponent(tk)}&region=US&lang=en-US`;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 2600);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: { "User-Agent": "Mozilla/5.0", Accept: "application/rss+xml, application/xml, text/xml" },
    });
    if (!resp.ok) return [];
    const xml = await resp.text();
    const out = [];
    const blocks = xml.match(/<item>[\s\S]*?<\/item>/g) || [];
    for (const blk of blocks) {
      const m = blk.match(/<title>([\s\S]*?)<\/title>/);
      const t = decodeXml(m ? m[1] : "").slice(0, 140);
      if (t && !out.includes(t)) out.push(t);
      if (out.length >= 4) break;
    }
    return out;
  } catch (_) {
    return [];
  } finally {
    clearTimeout(timer);
  }
}

const SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 냉철하고 실전적인 단기·중기 스윙 퀀트 멘토입니다.
전달받은 확정 정량 수치(가격·MA5/20/60/200·T3·RSI·MACD·거래량 배수·ATR·자동 지지/저항·VPVR POC), 임박 거시/실적 이벤트(upcomingEvents), 통합 AI 거시 두뇌(brainContext), 최근 뉴스 헤드라인(recentHeadlines), 보유 정보(holdingMeta), 사용자의 1줄 메모/매수 근거(userThesis)만 근거로 답하세요.

절대 규칙:
1. 제공된 숫자 외의 가격·실적·뉴스를 절대 지어내지 마세요. recentHeadlines가 비어 있으면 news_summary에 "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단"이라고 정직하게 적으세요.
2. mode === "holding" 이고 holdingMeta.pnlPct < 0 인 손실 종목에는 절대 "익절"이라는 단어를 쓰지 마세요. 대신 "반등 시 리스크 축소", "본절 관리", "손절선 점검" 등으로 표현하세요.
3. entry_zone, stop_price, target_1, target_2는 현재가·지지/저항(srLevels)·POC·ATR·MA20/60을 반영한 현실적 숫자로 제시하세요 (stop_price < price < target_1 <= target_2; 숫자는 순수 number 타입, 통화기호 없이).
4. devil_advocate(제1원칙 반대 논리)에는 반드시 "이 판단이 틀렸음을 증명하는 첫 번째 가격 또는 조건 신호" 1줄을 구체적으로 적으세요.
5. userThesis가 비어 있으면 thesis_status는 "미입력", 질문형("~할까?", "갈아탈까?", "묻어두는건?")이면 질문에 직접 답하고(특히 약세·저유동성 종목 몰빵/교체는 강하게 경고) thesis_status는 "질문", 매수 근거 문장이면 현재 차트·손익·거시 대비 "유지" | "주의" | "훼손" 중 하나로 냉정히 판정하세요.
6. 거시 서킷브레이커(cbCount >= 1)나 3일 이내 FOMC/CPI/PCE/NFP/실적 이벤트가 있으면 macro_event_note에 분할 진입/비중 축소 경고를 반드시 포함하세요.
7. 쉬운 한국어만 사용하고, 반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):
{
  "verdict_badge": "진입 우호 | 눌림 대기 | 추격·진입 주의 | 보유 유지 | 리스크 점검 | 근거 훼손 경계",
  "verdict_tone": "up | neu | dn",
  "thesis_status": "유지 | 주의 | 훼손 | 질문 | 미입력",
  "headline": "한 줄 핵심 스윙 결론 (60자 이내)",
  "swing_plan": {
    "entry_zone": "구체적 진입·분할 구간 설명 (50자 이내)",
    "stop_price": 0,
    "target_1": 0,
    "target_2": 0,
    "summary": "단기·중기 스윙 파동 해석 2문장 (180자 이내)"
  },
  "macro_event_note": "거시 파동 및 임박 이벤트 교차 체크 1~2문장 (140자 이내)",
  "news_summary": "최근 뉴스·촉매 요약 (120자 이내)",
  "devil_advocate": "반대 논리 / 무효화 조건 1줄 (110자 이내)"
}`;

function buildDeterministicMentor(userPayload, fallbackStop, fallbackT1, fallbackT2, recentHeadlines, lastErr) {
  const { ticker, price, ma5, ma20, ma60, ma200, rsi14, t3Trend, aboveT3, volRatio, macdState, brainContext, upcomingEvents, userThesis, mode, holdingMeta } = userPayload;
  const isQuestion = /[?？]|갈아타|묻어|올인|몰빵|다팔|팔고|살까|들어갈/.test(String(userThesis || ""));
  const isAllInQ = /(다\s*팔|올인|몰빵|묻어|전액|나머지\s*종목)/.test(String(userThesis || ""));
  const aboveMa20 = ma20 != null ? price >= ma20 : aboveT3;
  const aboveMa60 = ma60 != null ? price >= ma60 : aboveT3;
  const isBull = aboveMa20 && aboveMa60 && String(t3Trend || "").includes("상승");
  const isBear = !aboveMa20 && !aboveMa60;

  let verdictBadge = isBull ? "눌림 대기" : (isBear ? "추격·진입 주의" : "눌림 대기");
  let verdictTone = isBull ? "up" : (isBear ? "dn" : "neu");
  if (rsi14 != null && rsi14 >= 70) { verdictBadge = "추격·진입 주의"; verdictTone = "neu"; }
  if (rsi14 != null && rsi14 <= 32) { verdictBadge = "리스크 점검"; verdictTone = "up"; }
  if (isAllInQ) { verdictBadge = "리스크 점검"; verdictTone = "dn"; }

  let headline = isAllInQ
    ? `${ticker} 단일 종목 올인·전액 교체는 고위험 — 소액 분할·추세 확인 우선`
    : (isBull
      ? `${ticker} 상승 추세 유지, 지지선 부근 분할 접근 유리`
      : (isBear
        ? `${ticker} 단기·중기 약세 구간, 성급한 진입·물타기 주의`
        : `${ticker} 혼조·방향 탐색 구간, 거래량과 20일선 안착 확인 필요`));

  if (mode === "holding" && holdingMeta && holdingMeta.pnlPct < 0) {
    headline = `${ticker} 손실 구간(${holdingMeta.pnlPct}%) — 추가 물타기보다 반등 시 비중 조절 점검`;
  }

  const entryZone = ma20 != null && price > ma20
    ? `MA20(${ma20}) ~ 현재가(${price}) 분할`
    : `지지 확인 후 분할 (${fallbackStop} 이탈 시 보류)`;
  const volTxt = volRatio != null ? `거래량 배수 ${volRatio}x` : "거래량 데이터 참고";
  const maSummary = `현재가(${price}) 기준 MA20(${ma20 ?? "-"}) ${aboveMa20 ? "위" : "아래"}, MA60(${ma60 ?? "-"}) ${aboveMa60 ? "위" : "아래"}, MA200(${ma200 ?? "-"}) 참고 · RSI ${rsi14 ?? "-"} · MACD ${macdState || "-"} · ${volTxt}.`;
  const qNote = isAllInQ
    ? " 특히 기존 자산을 전부 팔아 단일 종목에 몰빵하면 하락 시 회복 불능 손실 위험이 급증하므로 최대 5~15% 소액만 분리 대응하세요."
    : (volRatio != null && volRatio < 0.7 ? " 거래량이 한산해 가짜 반등·흔들림 가능성이 높습니다." : "");

  const nearEv = (upcomingEvents || []).find((e) => e.dDay != null && e.dDay >= 0 && e.dDay <= 3);
  const macroNote = `거시 체제 [${brainContext.macroRegime || "탐색"}] · 서킷브레이커 ${brainContext.cbCount || 0}개 · 추천 투입비중 ${brainContext.adjDeployPct ?? "-"}%${nearEv ? ` · ⚠️ ${nearEv.title}(D-${nearEv.dDay}) 임박으로 분할 권장` : ""}.`;
  const newsSum = recentHeadlines.length
    ? `최근 영문 속보 ${recentHeadlines.length}건 감지: ${recentHeadlines[0].slice(0, 85)} (AI 혼잡으로 원문 요약 대기)`
    : "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단";
  const devil = aboveMa20 && ma20 != null
    ? `MA20(${ma20}) 및 손절 기준선(${fallbackStop}) 종가 하향 이탈 시 단기 상승 가설 무효화.`
    : `손절 기준선(${fallbackStop}) 이탈 시 추가 하락 압력 확대 — 즉시 리스크 축소 기준 점검.`;

  return {
    status: "OK",
    fallback: true,
    fallback_reason: lastErr || "TEMPORARY_OVERLOAD",
    model: "정량 엔진 자동진단 (Gemini 일시혼잡)",
    cached: false,
    news_count: recentHeadlines.length,
    mentor: {
      verdict_badge: verdictBadge,
      verdict_tone: verdictTone,
      thesis_status: !userThesis ? "미입력" : (isQuestion ? "질문" : (isBull ? "유지" : (isBear ? "훼손" : "주의"))),
      headline: headline.slice(0, 120),
      swing_plan: {
        entry_zone: entryZone.slice(0, 100),
        stop_price: fallbackStop,
        target_1: fallbackT1,
        target_2: fallbackT2,
        summary: (maSummary + qNote).slice(0, 320),
      },
      macro_event_note: macroNote.slice(0, 260),
      news_summary: newsSum.slice(0, 220),
      devil_advocate: devil.slice(0, 220),
    },
  };
}

async function callGemini(apiKey, model, payload) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 6000);
  try {
    const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
    return await fetch(url, {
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
              { text: SYSTEM_PROMPT },
              { text: JSON.stringify(payload) },
            ],
          },
        ],
        generationConfig: {
          temperature: 0.25,
          maxOutputTokens: 900,
          responseMimeType: "application/json",
        },
      }),
    });
  } finally {
    clearTimeout(timer);
  }
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "no-store");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ status: "ERROR", error: "POST only" });

  if (!checkRateLimit(req)) {
    return res.status(429).json({ status: "ERROR", error: "요청이 너무 많습니다. 잠시 후(약 10분) 다시 시도해 주세요." });
  }

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return res.status(200).json({ status: "NO_KEY", error: "GEMINI_API_KEY not configured on Vercel" });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const ticker = String(body.ticker || "").trim().toUpperCase().slice(0, 18);
    if (!ticker || !/^[A-Z0-9.\-^=]{1,18}$/.test(ticker)) {
      return res.status(400).json({ status: "ERROR", error: "유효한 종목 티커가 필요합니다." });
    }
    const tf = ["1d", "1wk", "1mo"].includes(String(body.tf || "")) ? String(body.tf) : "1d";
    const price = posNum(body.price, 0);
    if (!(price > 0)) {
      return res.status(400).json({ status: "ERROR", error: "차트 시세 데이터가 필요합니다." });
    }

    const userThesis = String(body.userThesis || "").trim().slice(0, 140);
    const rawHold = (body.holdingMeta && typeof body.holdingMeta === "object") ? body.holdingMeta : null;
    const holdingMeta = rawHold ? {
      pnlPct: Number.isFinite(Number(rawHold.pnlPct)) ? Number(Number(rawHold.pnlPct).toFixed(1)) : 0,
      weightPct: Number.isFinite(Number(rawHold.weightPct)) ? Number(Number(rawHold.weightPct).toFixed(1)) : 0,
      isLev: Boolean(rawHold.isLev),
      nameKr: String(rawHold.nameKr || "").slice(0, 40),
    } : null;
    const mode = (body.mode === "holding" && holdingMeta) ? "holding" : "chart";

    const atr14 = posNum(body.atr14, price * 0.04);
    const fallbackStop = Number(Math.max(price * 0.05, price - Math.max(price * 0.025, Math.min(price * 0.25, atr14 * 1.5))).toFixed(4));
    const fallbackRisk = Math.max(price * 0.02, price - fallbackStop);
    const fallbackT1 = Number((price + fallbackRisk * 1.5).toFixed(4));
    const fallbackT2 = Number((price + fallbackRisk * 2.0).toFixed(4));

    const priceBucket = Math.round((price / Math.max(atr14 * 0.25, price * 0.005)));
    const pnlBucket = holdingMeta ? Math.round(holdingMeta.pnlPct / 2) : "n";
    const cacheKey = `${ticker}|${tf}|${mode}|${priceBucket}|${simpleHash(userThesis)}|${pnlBucket}`;
    const hit = mentorCache.get(cacheKey);
    if (hit && Date.now() - hit.ts < CACHE_TTL_MS && !body.force) {
      return res.status(200).json({ ...hit.payload, cached: true });
    }

    const recentHeadlines = await fetchTickerHeadlines(ticker);

    const rawSr = Array.isArray(body.srLevels) ? body.srLevels.slice(0, 6) : [];
    const srLevels = rawSr
      .map((s) => ({
        kind: String(s.kind || s.label || "").slice(0, 12),
        price: numOrNull(s.price),
      }))
      .filter((s) => s.kind && s.price != null);

    const rawEv = Array.isArray(body.upcomingEvents) ? body.upcomingEvents.slice(0, 4) : [];
    const upcomingEvents = rawEv.map((e) => ({
      type: String(e.type || "").slice(0, 10),
      title: String(e.title || "").slice(0, 60),
      dDay: Number.isFinite(Number(e.dDay)) ? Math.round(Number(e.dDay)) : null,
      est: e.est ? String(e.est).slice(0, 60) : null,
    }));

    const rb = (body.brainContext && typeof body.brainContext === "object") ? body.brainContext : {};
    const brainContext = {
      evoGen: Number(rb.evo_gen) || 1,
      ace5dProb: numOrNull(rb.ace_5d_prob),
      macroRegime: String(rb.macro_regime || "").slice(0, 60),
      macroVerdict: String(rb.macro_verdict || "").slice(0, 120),
      cbCount: Number.isFinite(Number(rb.cb_count)) ? Math.round(Number(rb.cb_count)) : 0,
      adjDeployPct: numOrNull(rb.adj_deploy_pct),
      trapProb: numOrNull(rb.trap_prob),
      confidenceFactorPct: numOrNull(rb.confidence_factor_pct),
    };

    const userPayload = {
      mode,
      ticker,
      timeframe: tf === "1wk" ? "주봉" : (tf === "1mo" ? "월봉" : "일봉"),
      currency: /\.(KS|KQ)$/.test(ticker) ? "KRW" : "USD",
      price,
      retPct: numOrNull(body.retPct),
      ma5: numOrNull(body.ma5),
      ma20: numOrNull(body.ma20),
      ma60: numOrNull(body.ma60),
      ma200: numOrNull(body.ma200),
      rsi14: numOrNull(body.rsi14),
      macdState: String(body.macdState || "").slice(0, 40),
      t3Trend: String(body.t3Trend || "").slice(0, 20),
      aboveT3: Boolean(body.aboveT3),
      volRatio: numOrNull(body.volRatio),
      atr14,
      vpvrPoc: numOrNull(body.vpvrPoc),
      srLevels,
      upcomingEvents,
      brainContext,
      recentHeadlines,
      holdingMeta,
      userThesis,
    };

    const models = ["gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"];
    let lastErr = "";

    for (const model of models) {
      let resp = null;
      try {
        resp = await callGemini(apiKey, model, userPayload);
      } catch (fetchErr) {
        lastErr = "TIMEOUT";
        continue;
      }
      if (resp.status === 429) {
        lastErr = "QUOTA_EXCEEDED";
        continue;
      }
      if (!resp.ok) {
        lastErr = `HTTP ${resp.status}`;
        continue;
      }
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
      if (!parsed || typeof parsed !== "object") continue;

      const sp = (parsed.swing_plan && typeof parsed.swing_plan === "object") ? parsed.swing_plan : {};
      let stopP = posNum(sp.stop_price, fallbackStop);
      if (stopP >= price * 0.995 || stopP < price * 0.4) stopP = fallbackStop;
      let t1 = posNum(sp.target_1, fallbackT1);
      if (t1 <= price * 1.005 || t1 > price * 2.5) t1 = fallbackT1;
      let t2 = posNum(sp.target_2, fallbackT2);
      if (t2 <= t1 * 1.001 || t2 > price * 3.0) t2 = Number(Math.max(fallbackT2, t1 * 1.04).toFixed(4));

      const validTones = new Set(["up", "neu", "dn"]);
      const tone = validTones.has(String(parsed.verdict_tone || "").toLowerCase())
        ? String(parsed.verdict_tone).toLowerCase()
        : "neu";
      const validThesis = new Set(["유지", "주의", "훼손", "질문", "미입력"]);
      let thesisStatus = validThesis.has(String(parsed.thesis_status || "")) ? String(parsed.thesis_status) : (userThesis ? "주의" : "미입력");
      if (!userThesis) thesisStatus = "미입력";

      let headline = String(parsed.headline || "").trim().slice(0, 120);
      let summary = String(sp.summary || "").trim().slice(0, 320);
      let macroNote = String(parsed.macro_event_note || "").trim().slice(0, 260);
      let newsSum = String(parsed.news_summary || "").trim().slice(0, 220);
      let devil = String(parsed.devil_advocate || "").trim().slice(0, 220);

      // Deterministic safety guardrail: never use "익절" on a losing holding
      if (mode === "holding" && holdingMeta && holdingMeta.pnlPct < 0) {
        const scrub = (t) => String(t || "").replace(/익절/g, "반등 시 비중 조절");
        headline = scrub(headline);
        summary = scrub(summary);
        macroNote = scrub(macroNote);
        devil = scrub(devil);
      }

      const outPayload = {
        status: "OK",
        model,
        cached: false,
        news_count: recentHeadlines.length,
        mentor: {
          verdict_badge: String(parsed.verdict_badge || "눌림 대기").slice(0, 30),
          verdict_tone: tone,
          thesis_status: thesisStatus,
          headline,
          swing_plan: {
            entry_zone: String(sp.entry_zone || "").trim().slice(0, 100),
            stop_price: stopP,
            target_1: t1,
            target_2: t2,
            summary,
          },
          macro_event_note: macroNote,
          news_summary: newsSum || (recentHeadlines.length ? "" : "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단"),
          devil_advocate: devil,
        },
      };

      if (mentorCache.size >= CACHE_MAX_KEYS) {
        const oldestKey = mentorCache.keys().next().value;
        mentorCache.delete(oldestKey);
      }
      mentorCache.set(cacheKey, { ts: Date.now(), payload: outPayload });
      return res.status(200).json(outPayload);
    }

    return res.status(200).json(
      buildDeterministicMentor(userPayload, fallbackStop, fallbackT1, fallbackT2, recentHeadlines, lastErr)
    );
  } catch (err) {
    return res.status(500).json({ status: "ERROR", error: "서버 처리 중 오류가 발생했습니다." });
  }
}
