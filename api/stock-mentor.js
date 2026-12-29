/**
 * Patch v3.7.2 — Stock AI Swing Mentor & Holding Thesis Validator (/api/stock-mentor)
 * - Uses shared api/_shared.js (rate limit, 404 dead-model blacklist, cascade).
 * - Model chain: gemini-3.5-flash -> gemini-3.5-flash-lite -> gemini-2.5-flash.
 * - Clean decimal formatting in deterministic fallback (no 658.8019 leaks).
 * - Deterministic quant fallback if ALL Gemini pools transiently return 503/429/timeout (never cached).
 */
import { decodeXml, applyCorsAndSecurityHeaders, createRateLimiter, simpleHash, callGeminiCascade, parseJsonSafe } from "./_shared.js";

const CACHE_TTL_MS = 15 * 60 * 1000;
const CACHE_MAX_KEYS = 120;

const checkRateLimit = createRateLimiter(20, 10 * 60 * 1000);
const mentorCache = new Map();

function fmtPrice(v, isKr = false) {
  const n = Number(v);
  if (!Number.isFinite(n)) return "-";
  if (isKr && n >= 1000) return Math.round(n).toLocaleString("ko-KR");
  return Math.abs(n) < 2 ? n.toFixed(4) : n.toFixed(2);
}

function numOrNull(v) {
  const n = Number(v);
  return Number.isFinite(n) ? Number(n.toFixed(4)) : null;
}

function posNum(v, fallback = 0) {
  const n = Number(v);
  return Number.isFinite(n) && n > 0 ? Number(n.toFixed(4)) : fallback;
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
4. devil_advocate(제1원칙 반대 논리)에는 반드시 "이 흐름 해석이 틀렸음을 보여주는 첫 번째 가격 또는 조건 신호" 1줄을 구체적으로 적으세요.
5. userThesis가 비어 있으면 thesis_status는 "미입력", 질문형("~할까?", "갈아탈까?", "묻어두는건?")이면 해당 자리의 위험도와 체크 포인트를 직접 설명하고(특히 약세·저유동성 종목 쏠림 위험 강조) thesis_status는 "질문", 매수 근거 문장이면 현재 차트·손익·거시 대비 "유지" | "주의" | "훼손" 중 하나로 냉정히 판정하세요.
6. 거시 서킷브레이커(cbCount >= 1)나 3일 이내 FOMC/CPI/PCE/NFP/실적 이벤트가 있으면 macro_event_note에 흔들림·변동성 주의 포인트를 반드시 포함하세요. 또한 brainContext.zbtState가 "TRIGGERED" 또는 "ARMED"이면 NYSE 시장 폭(ZBT) 강세 초입/임박 가능성을 macro_event_note에 자연스럽게 녹여 성급한 패닉 이탈을 경계하세요.
7. [4원칙 법적 안전선 & 친절·직설 '날씨·자리 브리핑' 말투] "사세요/파세요/갈아타세요/AI인 나는 아마 샀을듯" 같은 직접·우회 투자 권유 표현을 절대 쓰지 마세요. 대신 주어를 '지금 차트·시장의 자리(날씨·체력)'로 두어 초보자도 1초 만에 이해하도록 직설적이고 친절하게 설명하세요.
8. 쉬운 한국어만 사용하고, 반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):
{
  "verdict_badge": "☀️ 흐름 좋음 · 관심 자리 | ⛅ 애매한 자리 · 지켜보기 | 🔥 단기 과열 · 흔들림 주의 | 🌧️ 하락 압력 · 방어 점검 | ⚖️ 보유 흐름 점검 | 🛡️ 근거 훼손 경계",
  "verdict_tone": "up | neu | dn",
  "thesis_status": "유지 | 주의 | 훼손 | 질문 | 미입력",
  "headline": "날씨·자리 브리핑 한 줄 핵심 요약 (60자 이내)",
  "swing_plan": {
    "entry_zone": "참고 가격 구간 설명 (50자 이내)",
    "stop_price": 0,
    "target_1": 0,
    "target_2": 0,
    "summary": "단기·중기 파동 상태 해석 2문장 (180자 이내)"
  },
  "macro_event_note": "거시 파동·ZBT·임박 이벤트 교차 체크 1~2문장 (140자 이내)",
  "news_summary": "최근 뉴스·촉매 요약 (120자 이내)",
  "devil_advocate": "반대 논리 / 흐름 약화 기준 1줄 (110자 이내)"
}`;

function buildDeterministicMentor(userPayload, fallbackStop, fallbackT1, fallbackT2, recentHeadlines, lastErr) {
  const { ticker, price, ma5, ma20, ma60, ma200, rsi14, t3Trend, aboveT3, volRatio, macdState, bollingerVolRegime, brainContext, upcomingEvents, userThesis, mode, holdingMeta } = userPayload;
  const isQuestion = /[?？]|갈아타|묻어|올인|몰빵|다팔|팔고|살까|들어갈/.test(String(userThesis || ""));
  const isAllInQ = /(다\s*팔|올인|몰빵|묻어|전액|나머지\s*종목)/.test(String(userThesis || ""));
  const aboveMa20 = ma20 != null ? price >= ma20 : aboveT3;
  const aboveMa60 = ma60 != null ? price >= ma60 : aboveT3;
  const isBull = aboveMa20 && aboveMa60 && String(t3Trend || "").includes("상승");
  const isBear = !aboveMa20 && !aboveMa60;

  let verdictBadge = isBull ? "☀️ 흐름 좋음 · 관심 자리" : (isBear ? "🌧️ 하락 압력 · 방어 점검" : "⛅ 애매한 자리 · 지켜보기");
  let verdictTone = isBull ? "up" : (isBear ? "dn" : "neu");
  if (rsi14 != null && rsi14 >= 70) { verdictBadge = "🔥 단기 과열 · 흔들림 주의"; verdictTone = "neu"; }
  if (rsi14 != null && rsi14 <= 32) { verdictBadge = "🌧️ 과매도 구간 · 지지 확인"; verdictTone = "up"; }
  if (isAllInQ) { verdictBadge = "🛡️ 근거 훼손 경계"; verdictTone = "dn"; }

  let headline = isAllInQ
    ? `${ticker} 한 종목 쏠림 시 흔들림 위험이 큰 자리 — 비중 점검 우선`
    : (isBull
      ? `${ticker} 힘이 붙는 상승 흐름 — 기준선 지지 여부를 확인하는 관심 자리`
      : (isBear
        ? `${ticker} 하락 압력이 남은 자리 — 바닥 확인 전 신중한 방어 점검 구간`
        : `${ticker} 방향이 아직 안 정해진 자리 — 거래량과 20일선 안착 확인 구간`));

  if (mode === "holding" && holdingMeta && holdingMeta.pnlPct < 0) {
    headline = `${ticker} 손실 구간(${holdingMeta.pnlPct}%) — 반등 시 비중·방어 기준을 점검해볼 자리`;
  }

  const isKr = /\.(KS|KQ)$/.test(String(ticker || ""));
  const pTxt = fmtPrice(price, isKr);
  const sTxt = fmtPrice(fallbackStop, isKr);
  const m20Txt = ma20 != null ? fmtPrice(ma20, isKr) : "-";
  const m60Txt = ma60 != null ? fmtPrice(ma60, isKr) : "-";
  const m200Txt = ma200 != null ? fmtPrice(ma200, isKr) : "-";
  const entryZone = ma20 != null && price > ma20
    ? `MA20(${m20Txt}) ~ 현재가(${pTxt}) 참고 구간`
    : `지지 확인 구간 (${sTxt} 이탈 시 흐름 약화)`;
  const volTxt = volRatio != null ? `거래량 배수 ${volRatio}x` : "거래량 데이터 참고";
  const bbTxt = bollingerVolRegime ? ` · 볼린저+거래량 [${bollingerVolRegime}]` : "";
  const maSummary = `현재가(${pTxt}) 기준 MA20(${m20Txt}) ${aboveMa20 ? "위" : "아래"}, MA60(${m60Txt}) ${aboveMa60 ? "위" : "아래"}, MA200(${m200Txt}) 참고 · RSI ${rsi14 ?? "-"} · MACD ${macdState || "-"} · ${volTxt}${bbTxt}.`;
  const qNote = isAllInQ
    ? " 특히 기존 자산을 한 종목에 몰아두면 하락 시 회복 부담이 크게 커지는 구조이므로 분산 기준과 손실 한도를 먼저 확인해볼 구간입니다."
    : (volRatio != null && volRatio < 0.7 ? " 거래량이 한산해 가짜 반등·흔들림 가능성이 높습니다." : "");

  const nearEv = (upcomingEvents || []).find((e) => e.dDay != null && e.dDay >= 0 && e.dDay <= 3);
  const zbtNote = brainContext.zbtState === "TRIGGERED"
    ? " · ⚡ 공식 NYSE ZBT 강세 초입 신호(성급한 이탈보다 시장 폭 확인)"
    : (brainContext.zbtState === "ARMED" ? " · ⚡ 공식 NYSE ZBT 임박 관찰 구간" : "");
  const macroNote = `거시 체제 [${brainContext.macroRegime || "탐색"}] · 서킷브레이커 ${brainContext.cbCount || 0}개 · 참고 투입비중 ${brainContext.adjDeployPct ?? "-"}%${zbtNote}${nearEv ? ` · ⚠️ ${nearEv.title}(D-${nearEv.dDay}) 임박으로 흔들림 주의` : ""}.`;
  const newsSum = recentHeadlines.length
    ? `최근 영문 속보 ${recentHeadlines.length}건 감지: ${recentHeadlines[0].slice(0, 85)} (AI 혼잡으로 원문 요약 대기)`
    : "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단";
  const devil = aboveMa20 && ma20 != null
    ? `MA20(${m20Txt}) 및 참고 기준선(${sTxt}) 종가 하향 이탈 시 단기 상승 흐름 약화.`
    : `참고 기준선(${sTxt}) 이탈 시 하락 압력이 더 커질 수 있는 자리 — 방어 기준 점검 필요.`;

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

export default async function handler(req, res) {
  if (!applyCorsAndSecurityHeaders(req, res, "POST, OPTIONS", { strictOrigin: true })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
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
      zbtState: String(rb.zbt_state || "NO_DATA").slice(0, 24),
      zbtEma10: numOrNull(rb.zbt_ema10),
      zbtLabel: String(rb.zbt_label || "").slice(0, 80),
      vrpSpreadPct: numOrNull(rb.vrp_spread_pct),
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
      bollingerVolRegime: String(body.bollingerVolRegime || "").slice(0, 60),
      srLevels,
      upcomingEvents,
      brainContext,
      recentHeadlines,
      holdingMeta,
      userThesis,
    };

    const models = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"];
    const resG = await callGeminiCascade(apiKey, models, {
      parts: [{ text: SYSTEM_PROMPT }, { text: JSON.stringify(userPayload) }],
      temperature: 0.25,
      maxOutputTokens: 900,
      timeoutMs: 6000,
    });

    if (resG.ok) {
      const parsed = parseJsonSafe(resG.text);
      if (parsed && typeof parsed === "object") {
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

        if (mode === "holding" && holdingMeta && holdingMeta.pnlPct < 0) {
          const scrub = (t) => String(t || "").replace(/익절/g, "반등 시 비중 조절");
          headline = scrub(headline);
          summary = scrub(summary);
          macroNote = scrub(macroNote);
          devil = scrub(devil);
        }

        const outPayload = {
          status: "OK",
          model: resG.model,
          cached: false,
          news_count: recentHeadlines.length,
          mentor: {
            verdict_badge: String(parsed.verdict_badge || "⛅ 애매한 자리 · 지켜보기").slice(0, 36),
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
          mentorCache.delete(mentorCache.keys().next().value);
        }
        mentorCache.set(cacheKey, { ts: Date.now(), payload: outPayload });
        return res.status(200).json(outPayload);
      }
    }

    return res.status(200).json(
      buildDeterministicMentor(userPayload, fallbackStop, fallbackT1, fallbackT2, recentHeadlines, resG.lastErr)
    );
  } catch (err) {
    return res.status(500).json({ status: "ERROR", error: "서버 처리 중 오류가 발생했습니다." });
  }
}
