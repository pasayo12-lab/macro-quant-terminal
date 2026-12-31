/**
 * Patch v3.9.1 (v3.9-B) — Multi-Skill Stock AI Router (/api/stock-mentor)
 * - Keeps Vercel Hobby 12-function limit intact by routing via `body.task`:
 *     * "swing"    (default, backward compatible): 스윙 멘토링 + 일봉 캔들(#70) + 변동성 드래그(#74)
 *     * "compare"  (#68 4위): 2종목 맞대결 AI 첨언
 *     * "earnings" (#68 2위): 어닝스 요약 (실적 수치 날조 금지)
 *     * "dcf"      (#68 3위): 간이 DCF 가정 점검 & 제1원칙 역질문
 *     * "industry" (#68 5위): 산업 -> 수혜주 밸류체인 리서치
 * - Principle 4: friendly non-advisory "날씨·자리 브리핑" tone, zero user-memo retention.
 */
import { decodeXml, applyCorsAndSecurityHeaders, createRateLimiter, simpleHash, callGeminiCascade, parseJsonSafe } from "./_shared.js";

const CACHE_TTL_MS = 15 * 60 * 1000;
const INDUSTRY_CACHE_TTL_MS = 30 * 60 * 1000;
const CACHE_MAX_KEYS = 160;
const GEMINI_MODELS = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"];

const checkRateLimit = createRateLimiter(25, 10 * 60 * 1000);
const mentorCache = new Map();

function setCache(key, payload) {
  if (mentorCache.size >= CACHE_MAX_KEYS) {
    mentorCache.delete(mentorCache.keys().next().value);
  }
  mentorCache.set(key, { ts: Date.now(), payload });
}

function getCache(key, ttl = CACHE_TTL_MS) {
  const hit = mentorCache.get(key);
  if (hit && Date.now() - hit.ts < ttl) return hit.payload;
  return null;
}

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

function safeTicker(raw) {
  const tk = String(raw || "").trim().toUpperCase().slice(0, 18);
  return tk && /^[A-Z0-9.\-^=]{1,18}$/.test(tk) ? tk : "";
}

function cleanBrain(rb) {
  const b = (rb && typeof rb === "object") ? rb : {};
  return {
    evoGen: Number(b.evo_gen) || 1,
    ace5dProb: numOrNull(b.ace_5d_prob),
    macroRegime: String(b.macro_regime || "").slice(0, 60),
    macroVerdict: String(b.macro_verdict || "").slice(0, 120),
    cbCount: Number.isFinite(Number(b.cb_count)) ? Math.round(Number(b.cb_count)) : 0,
    adjDeployPct: numOrNull(b.adj_deploy_pct),
    trapProb: numOrNull(b.trap_prob),
    confidenceFactorPct: numOrNull(b.confidence_factor_pct),
    zbtState: String(b.zbt_state || "NO_DATA").slice(0, 24),
    zbtEma10: numOrNull(b.zbt_ema10),
    zbtLabel: String(b.zbt_label || "").slice(0, 80),
    vrpSpreadPct: numOrNull(b.vrp_spread_pct),
    yenCarry: (b.yen_carry && typeof b.yen_carry === "object") ? {
      score: numOrNull(b.yen_carry.score),
      levelKr: String(b.yen_carry.level_kr || "").slice(0, 48),
      usdjpy: numOrNull(b.yen_carry.usdjpy),
      spreadPct: numOrNull(b.yen_carry.spread_pct),
    } : null,
    spxEps: (b.spx_eps && typeof b.spx_eps === "object") ? {
      peRatio: numOrNull(b.spx_eps.pe_ratio),
      statusKr: String(b.spx_eps.status_kr || "").slice(0, 64),
    } : null,
    narrativeItems: Array.isArray(b.narrative_items)
      ? b.narrative_items.slice(0, 5).map((it) => ({
          title: String(it.title || "").slice(0, 110),
          source: String(it.channel || it.source_type || "").slice(0, 32),
          grade: String(it.trust_label || it.trust_level || "미확인 화제").slice(0, 16),
          trustLevel: String(it.trust_level || "rumor").slice(0, 16),
          timestamp: String(it.timestamp || "").slice(0, 16),
        })).filter((it) => it.title)
      : [],
  };
}

async function fetchTickerHeadlines(ticker, limit = 4) {
  const tk = safeTicker(ticker);
  if (!tk) return [];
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
      if (out.length >= limit) break;
    }
    return out;
  } catch (_) {
    return [];
  } finally {
    clearTimeout(timer);
  }
}

const SWING_SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 냉철하고 실전적인 단기·중기 스윙 퀀트 멘토입니다.
전달받은 확정 정량 수치(가격·MA5/20/60/200·T3·RSI·MACD·거래량 배수·ATR·자동 지지/저항·VPVR POC), 시계열 모멘텀 6단계(tsMomentum, #76), AVWAP ±1σ 바운스 4단계(avwapBounce, #70), 일봉 캔들 패턴(candlePattern), 정배열 점수(alignScore), 참고 확률(scenarioProb), 변동성 드래그(volDrag), 임박 거시/실적 이벤트(upcomingEvents), 통합 AI 거시 두뇌(brainContext), 최근 뉴스 헤드라인(recentHeadlines), 보유 정보(holdingMeta), 사용자의 1줄 메모/매수 근거(userThesis)만 근거로 답하세요.

절대 규칙:
1. 제공된 숫자 외의 가격·실적·뉴스를 절대 지어내지 마세요. recentHeadlines가 비어 있으면 news_summary에 "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단"이라고 정직하게 적으세요.
2. mode === "holding" 이고 holdingMeta.pnlPct < 0 인 손실 종목에는 절대 "익절"이라는 단어를 쓰지 마세요. 대신 "반등 시 리스크 축소", "본절 관리", "손절선 점검" 등으로 표현하세요.
3. entry_zone, stop_price, target_1, target_2는 현재가·지지/저항(srLevels)·POC·ATR·MA20/60을 반영한 현실적 숫자로 제시하세요 (stop_price < price < target_1 < target_2; 숫자는 순수 number 타입, 통화기호 없이).
4. candle_note에는 candlePattern(#70)을 초보자가 1초 만에 이해하도록 일봉 매수/매도 심리 1문장으로 해설하세요.
5. hold_vs_reentry_note에는 volDrag(#74: 현물 1x 포함 -0.5*(L*sigma)^2 변동성 잠식 + 추세 효율비율)를 근거로 "추세가 살아있어 보유가 상대적으로 편한 자리"인지 "횡보 흔들림으로 잠식이 생겨 지지선·재진입 기준 점검이 유리한 자리"인지 비자문 톤으로 1~2문장 정리하세요.
6. devil_advocate(제1원칙 반대 논리)에는 반드시 "이 흐름 해석이 틀렸음을 보여주는 첫 번째 가격 또는 조건 신호" 1줄을 구체적으로 적으세요.
7. userThesis가 비어 있으면 thesis_status는 "미입력", 질문형("~할까?", "갈아탈까?", "묻어두는건?")이면 해당 자리의 위험도와 체크 포인트를 직접 설명하고 thesis_status는 "질문", 매수 근거 문장이면 현재 차트·손익·거시 대비 "유지" | "주의" | "훼손" 중 하나로 냉정히 판정하세요.
8. 거시 서킷브레이커(cbCount >= 1)나 3일 이내 FOMC/CPI/PCE/NFP/실적 이벤트가 있으면 macro_event_note에 흔들림 주의 포인트를 포함하세요. brainContext.zbtState가 "TRIGGERED" 또는 "ARMED"이면 공식 NYSE 시장 폭(ZBT) 강세 초입/임박 가능성을 자연스럽게 녹여 성급한 패닉 이탈을 경계하세요. brainContext.yenCarry(엔캐리 경보)나 brainContext.spxEps(S&P500 vs EPS 밸류 상태)가 있으면 거시 배경에 함께 반영하세요.
8-1. [노이즈게이트 인용 규칙] brainContext.narrativeItems(뮤즈·제미나이·RSS 정제 이슈)가 전달되면 news_summary 또는 macro_event_note에 인용할 때 반드시 출처·등급(공식/시장 기대/미확인 화제)·시각을 함께 밝히세요. 특히 등급이 "미확인 화제"(trustLevel === "rumor")인 항목은 비중이나 판단을 직접 바꾸지 말고, 실제 차트·정량 흐름과 대조하는 참고로만 언급하세요.
8-2. [스윙 3축 합의 일치] swing3Axis(추세·가격위치·손익비 3축 합의, SHADOW)가 전달되면 화면의 3축 합의 칩과 모순되지 않도록 같은 3축 기준으로 차트 자리를 설명하세요.
9. [4원칙 법적 안전선 & 친절·직설 '날씨·자리 브리핑' 말투] "사세요/파세요/갈아타세요/AI인 나는 아마 샀을듯" 같은 직접·우회 투자 권유 표현을 절대 쓰지 마세요. 대신 주어를 '지금 차트·시장의 자리(날씨·체력)'로 두어 직설적이고 친절하게 설명하세요.
10. 쉬운 한국어만 사용하고, 반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):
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
  "candle_note": "일봉 캔들 패턴 심리 해설 1문장 (120자 이내)",
  "hold_vs_reentry_note": "변동성 드래그(1x/2x/3x) 기반 추세 보유 vs 재진입 기준 점검 1~2문장 (180자 이내)",
  "macro_event_note": "거시 파동·ZBT·임박 이벤트 교차 체크 1~2문장 (140자 이내)",
  "news_summary": "최근 뉴스·촉매 요약 (120자 이내)",
  "devil_advocate": "반대 논리 / 흐름 약화 기준 1줄 (110자 이내)"
}`;

function buildDeterministicMentor(userPayload, fallbackStop, fallbackT1, fallbackT2, recentHeadlines, lastErr) {
  const {
    ticker, price, ma20, ma60, ma200, rsi14, t3Trend, aboveT3, volRatio, macdState,
    bollingerVolRegime, tsMomentum, avwapBounce, swing3Axis, candlePattern, volDrag, alignScore, brainContext, upcomingEvents,
    userThesis, mode, holdingMeta,
  } = userPayload;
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
  const alignTxt = alignScore && alignScore.total != null ? ` · 정배열 ${alignScore.total}점` : "";
  const bbTxt = bollingerVolRegime ? ` · 볼린저+거래량 [${bollingerVolRegime}]` : "";
  const tsTxt = tsMomentum && tsMomentum.stage ? ` · TS모멘텀 [${tsMomentum.stage}, Z=${tsMomentum.zNow ?? "-"}]` : "";
  const avTxt = avwapBounce && avwapBounce.label ? ` · AVWAP [${avwapBounce.label}]` : "";
  const s3Txt = swing3Axis && swing3Axis.label ? ` · 스윙 3축합의 [${swing3Axis.label}${swing3Axis.detail ? `: ${swing3Axis.detail}` : ""}]` : "";
  const maSummary = `현재가(${pTxt}) 기준 MA20(${m20Txt}) ${aboveMa20 ? "위" : "아래"}, MA60(${m60Txt}) ${aboveMa60 ? "위" : "아래"}, MA200(${m200Txt}) 참고 · RSI ${rsi14 ?? "-"} · MACD ${macdState || "-"} · ${volTxt}${alignTxt}${bbTxt}${tsTxt}${avTxt}${s3Txt}.`;
  const qNote = isAllInQ
    ? " 특히 기존 자산을 한 종목에 몰아두면 하락 시 회복 부담이 크게 커지는 구조이므로 분산 기준과 손실 한도를 먼저 확인해볼 구간입니다."
    : (volRatio != null && volRatio < 0.7 ? " 거래량이 한산해 가짜 반등·흔들림 가능성이 높습니다." : "");

  const candleNote = candlePattern && candlePattern.name
    ? `[${candlePattern.name}] ${candlePattern.plainKr || "최근 일봉 매수·매도 힘겨루기 구간"}`
    : "최근 일봉 캔들 패턴 참고 대기 — 거래량 동반 여부를 함께 확인해 보세요.";

  const dragNote = volDrag && volDrag.annualDragPct != null
    ? `${volDrag.leverageL || 1}배 기준 연 변동성 드래그 약 ${volDrag.annualDragPct}% (추세 효율 ${volDrag.effRatio ?? "-"}). ${volDrag.plainKr || "횡보 시 복리 잠식과 지지선 이탈 기준을 함께 점검할 자리입니다."}`
    : "변동성이 높아지면 현물(1x)도 복리 잠식이 커지므로, 추세 효율과 20일선 지지 여부를 함께 점검해 볼 자리입니다.";

  const nearEv = (upcomingEvents || []).find((e) => e.dDay != null && e.dDay >= 0 && e.dDay <= 3);
  const zbtNote = brainContext.zbtState === "TRIGGERED"
    ? " · ⚡ 공식 NYSE ZBT 강세 초입 신호(성급한 이탈보다 시장 폭 확인)"
    : (brainContext.zbtState === "ARMED" ? " · ⚡ 공식 NYSE ZBT 임박 관찰 구간" : "");
  const ycNote = brainContext.yenCarry && brainContext.yenCarry.score != null
    ? ` · 엔캐리 ${brainContext.yenCarry.score}/100(${brainContext.yenCarry.levelKr || "-"})`
    : "";
  const spxNote = brainContext.spxEps && brainContext.spxEps.peRatio != null
    ? ` · S&P PER ${brainContext.spxEps.peRatio}x`
    : "";
  const macroNote = `거시 체제 [${brainContext.macroRegime || "탐색"}] · 서킷브레이커 ${brainContext.cbCount || 0}개 · 참고 투입비중 ${brainContext.adjDeployPct ?? "-"}%${zbtNote}${ycNote}${spxNote}${nearEv ? ` · ⚠️ ${nearEv.title}(D-${nearEv.dDay}) 임박으로 흔들림 주의` : ""}.`;
  const narrHit = Array.isArray(brainContext.narrativeItems) && brainContext.narrativeItems.length ? brainContext.narrativeItems[0] : null;
  const narrTxt = narrHit
    ? `[노이즈게이트 · ${narrHit.source || "피드"} · ${narrHit.grade} · ${narrHit.timestamp || "최근"}] ${narrHit.title.slice(0, 80)}${narrHit.trustLevel === "rumor" ? " (미확인 화제: 비중 변경 없이 차트 흐름과 대조 참고)" : ""}`
    : "";
  const newsSum = narrTxt
    ? `${narrTxt}${recentHeadlines.length ? ` | 영문 속보: ${recentHeadlines[0].slice(0, 60)}` : ""}`
    : (recentHeadlines.length
      ? `최근 영문 속보 ${recentHeadlines.length}건 감지: ${recentHeadlines[0].slice(0, 85)} (AI 혼잡으로 원문 요약 대기)`
      : "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단");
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
      candle_note: candleNote.slice(0, 140),
      hold_vs_reentry_note: dragNote.slice(0, 200),
      macro_event_note: macroNote.slice(0, 260),
      news_summary: newsSum.slice(0, 220),
      devil_advocate: devil.slice(0, 220),
    },
  };
}

function scrubStockMetric(s) {
  const o = (s && typeof s === "object") ? s : {};
  const ticker = safeTicker(o.ticker);
  if (!ticker) return null;
  return {
    ticker,
    name: String(o.name || ticker).slice(0, 40),
    price: posNum(o.price, 0),
    ret1m: numOrNull(o.ret1m),
    ret3m: numOrNull(o.ret3m),
    ret1y: numOrNull(o.ret1y),
    mdd1y: numOrNull(o.mdd1y),
    vol20: numOrNull(o.vol20),
    alignScore: numOrNull(o.alignScore),
    rsi14: numOrNull(o.rsi14),
    t3Trend: String(o.t3Trend || "-").slice(0, 20),
    volDragPct: numOrNull(o.volDragPct),
    effRatio: numOrNull(o.effRatio),
  };
}

const COMPARE_SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 직설적이고 친절한 2종목 맞대결 비교 퀀트 분석가입니다.
전달받은 확정 정량 수치(stockA, stockB, corr1y, brainContext, headlinesA, headlinesB)만 근거로 두 종목의 현재 체력과 자리를 비교하세요.

절대 규칙:
1. 제공된 숫자 외의 수치·실적을 절대 지어내지 마세요.
2. [4원칙 법적 안전선 & '날씨·자리 브리핑' 톤] "A를 사세요/B로 갈아타세요/AI인 나는 A 선택" 같은 직접·우회 투자 권유 금지. "체력 비교상 A가 탄탄", "안정 성향에 맞는 자리 vs 탄력 성향에 맞는 자리"처럼 객관적 비교로 답하세요.
3. 쉬운 한국어만 사용하고 반드시 아래 JSON 형식으로만 응답하세요:
{
  "verdict_badge": "⚖️ 체력 비교: A 우세 | ⚖️ 체력 비교: B 우세 | ⚖️ 막상막하 · 성향별 선택 자리",
  "headline": "한 줄 핵심 요약 (65자 이내)",
  "a_edge": "A 종목이 지금 더 유리한 강점 1~2문장 (140자 이내)",
  "b_edge": "B 종목이 지금 더 유리한 강점 1~2문장 (140자 이내)",
  "situation_fit": "어떤 시장·보유 상황(방어/탄력/분산)에 각 자리가 어울리는지 1~2문장 (160자 이내)",
  "devil_advocate": "이 비교 판정이 뒤집힐 첫 번째 신호 1줄 (110자 이내)"
}`;

async function handleCompareTask(body, apiKey, res) {
  const stockA = scrubStockMetric(body.stockA);
  const stockB = scrubStockMetric(body.stockB);
  if (!stockA || !stockB || !(stockA.price > 0) || !(stockB.price > 0)) {
    return res.status(400).json({ status: "ERROR", error: "비교할 두 종목의 유효한 시세 데이터가 필요합니다." });
  }
  const corr1y = numOrNull(body.corr1y);
  const brainContext = cleanBrain(body.brainContext);
  const bA = Math.round(stockA.price * 20);
  const bB = Math.round(stockB.price * 20);
  const cacheKey = `compare|${stockA.ticker}|${stockB.ticker}|${bA}|${bB}`;
  const cached = getCache(cacheKey);
  if (cached && !body.force) {
    return res.status(200).json({ ...cached, cached: true });
  }

  const [headlinesA, headlinesB] = await Promise.all([
    fetchTickerHeadlines(stockA.ticker, 2),
    fetchTickerHeadlines(stockB.ticker, 2),
  ]);

  const payload = { stockA, stockB, corr1y, brainContext, headlinesA, headlinesB };
  const resG = apiKey ? await callGeminiCascade(apiKey, GEMINI_MODELS, {
    parts: [{ text: COMPARE_SYSTEM_PROMPT }, { text: JSON.stringify(payload) }],
    temperature: 0.25,
    maxOutputTokens: 700,
    timeoutMs: 6000,
  }) : { ok: false, lastErr: "NO_KEY" };

  if (resG.ok) {
    const parsed = parseJsonSafe(resG.text);
    if (parsed && typeof parsed === "object") {
      const out = {
        status: "OK",
        task: "compare",
        model: resG.model,
        cached: false,
        compare: {
          verdict_badge: String(parsed.verdict_badge || "⚖️ 체력 비교").slice(0, 44),
          headline: String(parsed.headline || "").slice(0, 120),
          a_edge: String(parsed.a_edge || "").slice(0, 220),
          b_edge: String(parsed.b_edge || "").slice(0, 220),
          situation_fit: String(parsed.situation_fit || "").slice(0, 240),
          devil_advocate: String(parsed.devil_advocate || "").slice(0, 180),
        },
      };
      setCache(cacheKey, out);
      return res.status(200).json(out);
    }
  }

  const scoreA = (Number(stockA.alignScore) || 50) * 0.45 + (Number(stockA.ret3m) || 0) * 0.6 - Math.abs(Number(stockA.mdd1y) || 20) * 0.35 - (Number(stockA.vol20) || 20) * 0.25;
  const scoreB = (Number(stockB.alignScore) || 50) * 0.45 + (Number(stockB.ret3m) || 0) * 0.6 - Math.abs(Number(stockB.mdd1y) || 20) * 0.35 - (Number(stockB.vol20) || 20) * 0.25;
  const diff = scoreA - scoreB;
  const winner = Math.abs(diff) < 3 ? "막상막하" : (diff > 0 ? stockA.ticker : stockB.ticker);
  const badge = winner === "막상막하"
    ? "⚖️ 막상막하 · 성향별 선택 자리"
    : `⚖️ 체력 비교: ${winner} 탄탄`;
  const corrTxt = corr1y != null ? `두 종목 1년 상관계수는 ${corr1y.toFixed(2)}로 ${Math.abs(corr1y) >= 0.75 ? "동조성이 매우 높습니다(분산 효과 제한)." : "일정 수준 분산 효과가 기대됩니다."}` : "";
  return res.status(200).json({
    status: "OK",
    task: "compare",
    fallback: true,
    model: "정량 엔진 비교진단",
    cached: false,
    compare: {
      verdict_badge: badge,
      headline: winner === "막상막하"
        ? `${stockA.ticker}와 ${stockB.ticker}의 단·중기 체력이 비슷한 균형 자리`
        : `추세 정배열·낙폭 방어·변동성 균형 기준 ${winner} 쪽 흐름이 더 안정적`,
      a_edge: `${stockA.ticker}: 3개월 ${stockA.ret3m ?? "-"}% · 정배열 ${stockA.alignScore ?? "-"}점 · 1Y MDD ${stockA.mdd1y ?? "-"}% · 드래그 연 ${stockA.volDragPct ?? "-"}%.`,
      b_edge: `${stockB.ticker}: 3개월 ${stockB.ret3m ?? "-"}% · 정배열 ${stockB.alignScore ?? "-"}점 · 1Y MDD ${stockB.mdd1y ?? "-"}% · 드래그 연 ${stockB.volDragPct ?? "-"}%.`,
      situation_fit: `낮은 변동성·방어력이 우선이면 MDD와 연변동성이 작은 쪽, 추세 탄력이 우선이면 3개월 수익률과 정배열이 높은 쪽 자리가 어울립니다. ${corrTxt}`.trim(),
      devil_advocate: "정배열 점수가 낮은 종목이 거래량 동반 돌파로 20일선·60일선을 회복하면 우열 구도가 바뀔 수 있습니다.",
    },
  });
}

const EARNINGS_SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 정직한 어닝스(실적) 브리핑 분석가입니다.
절대 규칙 (2원칙 정직성 & 4원칙 법적 안전선):
1. 전달받은 calendarEst, recentHeadlines, userMemo, price/ret20d/ret60d, brainContext에 실제로 적힌 숫자·사실만 사용하세요. 없는 매출/EPS/가이던스 숫자를 절대 지어내지 마세요.
2. 자료가 부족하면 data_honesty_note에 정직하게 "무료 공개 속보·일정 기준 요약이며 세부 재무제표 원문(10-K/어닝콜)은 직접 확인 필요"라고 명시하세요.
3. userMemo 내용은 요약에만 참고하고 저장하지 마세요.
4. "사세요/파세요" 등 투자 권유 금지. '날씨·자리 브리핑' 톤으로 아래 JSON 형식으로만 응답하세요:
{
  "verdict_badge": "☀️ 실적 기대 우호 | ⛅ 관전·혼조 자리 | 🌧️ 실적 경계·흔들림 주의",
  "headline": "한 줄 핵심 요약 (65자 이내)",
  "key_points": ["핵심 포인트 1", "핵심 포인트 2", "핵심 포인트 3"],
  "bull_catalysts": "긍정 촉매 체크 1~2문장 (140자 이내)",
  "risk_watch": "실적 전후 주의할 리스크 1~2문장 (140자 이내)",
  "chart_spot_note": "주가 위치(20일/60일 흐름) 기준 선반영·흔들림 체크 1문장 (120자 이내)",
  "data_honesty_note": "근거 범위 및 한계 명시 1줄 (100자 이내)"
}`;

async function handleEarningsTask(body, apiKey, res) {
  const ticker = safeTicker(body.ticker);
  if (!ticker) {
    return res.status(400).json({ status: "ERROR", error: "유효한 종목 티커가 필요합니다." });
  }
  const price = posNum(body.price, 0);
  const ret20d = numOrNull(body.ret20d);
  const ret60d = numOrNull(body.ret60d);
  const calendarEst = String(body.calendarEst || "").trim().slice(0, 140);
  const userMemo = String(body.userMemo || "").trim().slice(0, 400);
  const brainContext = cleanBrain(body.brainContext);

  const cacheKey = `earnings|${ticker}|${simpleHash(calendarEst)}|${simpleHash(userMemo)}`;
  const cached = getCache(cacheKey);
  if (cached && !body.force) {
    return res.status(200).json({ ...cached, cached: true });
  }

  const recentHeadlines = await fetchTickerHeadlines(ticker, 5);
  const payload = { ticker, price: price || null, ret20d, ret60d, calendarEst, userMemo, recentHeadlines, brainContext };

  const resG = apiKey ? await callGeminiCascade(apiKey, GEMINI_MODELS, {
    parts: [{ text: EARNINGS_SYSTEM_PROMPT }, { text: JSON.stringify(payload) }],
    temperature: 0.2,
    maxOutputTokens: 800,
    timeoutMs: 6500,
  }) : { ok: false, lastErr: "NO_KEY" };

  if (resG.ok) {
    const parsed = parseJsonSafe(resG.text);
    if (parsed && typeof parsed === "object") {
      const kps = Array.isArray(parsed.key_points)
        ? parsed.key_points.map((x) => String(x || "").slice(0, 120)).filter(Boolean).slice(0, 4)
        : [];
      const out = {
        status: "OK",
        task: "earnings",
        model: resG.model,
        cached: false,
        news_count: recentHeadlines.length,
        earnings: {
          verdict_badge: String(parsed.verdict_badge || "⛅ 관전·혼조 자리").slice(0, 40),
          headline: String(parsed.headline || "").slice(0, 120),
          key_points: kps,
          bull_catalysts: String(parsed.bull_catalysts || "").slice(0, 200),
          risk_watch: String(parsed.risk_watch || "").slice(0, 200),
          chart_spot_note: String(parsed.chart_spot_note || "").slice(0, 160),
          data_honesty_note: String(parsed.data_honesty_note || "공개 속보·캘린더 컨센서스 기준 요약이며 원문 재무제표와 함께 확인하세요.").slice(0, 140),
        },
      };
      setCache(cacheKey, out);
      return res.status(200).json(out);
    }
  }

  const keyPts = [];
  if (calendarEst) keyPts.push(`캘린더 예상치: ${calendarEst}`);
  if (userMemo) keyPts.push(`입력 메모 반영: ${userMemo.slice(0, 90)}`);
  recentHeadlines.slice(0, 2).forEach((h) => keyPts.push(`최근 속보: ${h.slice(0, 100)}`));
  if (!keyPts.length) keyPts.push("현재 공개된 실적 예상치/속보가 부족해 가격 추세 중심으로 확인이 필요합니다.");
  const hotRun = ret20d != null && ret20d >= 12;
  return res.status(200).json({
    status: "OK",
    task: "earnings",
    fallback: true,
    model: "정량·속보 기본 요약",
    cached: false,
    news_count: recentHeadlines.length,
    earnings: {
      verdict_badge: hotRun ? "🌧️ 실적 경계·흔들림 주의" : "⛅ 관전·혼조 자리",
      headline: `${ticker} 실적 체크 — ${recentHeadlines.length ? `속보 ${recentHeadlines.length}건 감지` : "속보 없음 · 가격 위치 점검 우선"}`,
      key_points: keyPts,
      bull_catalysts: calendarEst ? "시장 컨센서스 상회 및 다음 분기 가이던스 유지 여부가 핵심 체크 포인트입니다." : "신규 매출 성장률 및 마진 가이던스 발표 내용을 직접 확인해 보세요.",
      risk_watch: hotRun ? `최근 20일 +${ret20d}% 급등으로 기대감 선반영 부담이 큰 자리입니다.` : "발표 직후 시간외 갭 변동성에 유의하세요.",
      chart_spot_note: `20일 흐름 ${ret20d ?? "-"}% · 60일 흐름 ${ret60d ?? "-"}% · 거시 체제 [${brainContext.macroRegime || "탐색"}].`,
      data_honesty_note: "무료 공개 속보·일정 기반 요약이며 정확한 EPS·매출 원문(IR/10-K)은 별도 확인이 필요합니다.",
    },
  });
}

const DCF_SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 냉철한 간이 DCF(현금흐름할인) 가정 감사관입니다.
절대 규칙:
1. '현재가(사실)'와 'FCF·성장률·할인율·영구성장률(사용자 가정)'을 엄격히 분리해 평가하세요.
2. [4원칙] "저평가니 사세요 / 고평가니 파세요" 금지. 가정의 현실성, 민감도, 반증 질문만 제시하세요.
3. 쉬운 한국어만 사용하고 반드시 아래 JSON 형식으로만 응답하세요:
{
  "verdict_badge": "☀️ 가정상 여유 폭 있음 | ⛅ 가정에 따라 갈리는 자리 | 🔥 낙관 가정 의존 주의",
  "headline": "한 줄 핵심 평가 (65자 이내)",
  "assumption_audit": "성장률·할인율·영구성장률 가정이 현실적인지 감사 2문장 (180자 이내)",
  "sensitivity_note": "할인율(WACC) ±1%p 변화가 적정가에 주는 민감도 경고 1~2문장 (150자 이내)",
  "reverse_question": "제1원칙 역질문 1줄 (예: 이 성장률이 5년 유지되려면 무엇이 사실이어야 할까?) (120자 이내)"
}`;

async function handleDcfTask(body, apiKey, res) {
  const ticker = safeTicker(body.ticker);
  const price = posNum(body.price, 0);
  if (!ticker || !(price > 0)) {
    return res.status(400).json({ status: "ERROR", error: "유효한 종목과 현재가가 필요합니다." });
  }
  const dcf = {
    ticker,
    price,
    fcfPerShare: numOrNull(body.fcfPerShare),
    growthPct: numOrNull(body.growthPct),
    waccPct: numOrNull(body.waccPct),
    termGrowthPct: numOrNull(body.termGrowthPct),
    fairBear: numOrNull(body.fairBear),
    fairBase: numOrNull(body.fairBase),
    fairBull: numOrNull(body.fairBull),
    marginPct: numOrNull(body.marginPct),
    vol20Pct: numOrNull(body.vol20Pct),
    brainContext: cleanBrain(body.brainContext),
  };

  const cacheKey = `dcf|${ticker}|${Math.round(price * 10)}|${dcf.fcfPerShare}|${dcf.growthPct}|${dcf.waccPct}|${dcf.termGrowthPct}`;
  const cached = getCache(cacheKey);
  if (cached && !body.force) {
    return res.status(200).json({ ...cached, cached: true });
  }

  const resG = apiKey ? await callGeminiCascade(apiKey, GEMINI_MODELS, {
    parts: [{ text: DCF_SYSTEM_PROMPT }, { text: JSON.stringify(dcf) }],
    temperature: 0.2,
    maxOutputTokens: 650,
    timeoutMs: 6000,
  }) : { ok: false, lastErr: "NO_KEY" };

  if (resG.ok) {
    const parsed = parseJsonSafe(resG.text);
    if (parsed && typeof parsed === "object") {
      const out = {
        status: "OK",
        task: "dcf",
        model: resG.model,
        cached: false,
        audit: {
          verdict_badge: String(parsed.verdict_badge || "⛅ 가정에 따라 갈리는 자리").slice(0, 40),
          headline: String(parsed.headline || "").slice(0, 120),
          assumption_audit: String(parsed.assumption_audit || "").slice(0, 240),
          sensitivity_note: String(parsed.sensitivity_note || "").slice(0, 200),
          reverse_question: String(parsed.reverse_question || "").slice(0, 160),
        },
      };
      setCache(cacheKey, out);
      return res.status(200).json(out);
    }
  }

  const spread = (dcf.waccPct ?? 9) - (dcf.termGrowthPct ?? 2.5);
  const gap = dcf.marginPct ?? 0;
  const aggGrowth = (dcf.growthPct ?? 0) >= 18;
  return res.status(200).json({
    status: "OK",
    task: "dcf",
    fallback: true,
    model: "정량 DCF 가정 점검기",
    cached: false,
    audit: {
      verdict_badge: gap >= 15 && !aggGrowth ? "☀️ 가정상 여유 폭 있음" : (gap <= -15 || aggGrowth ? "🔥 낙관 가정 의존 주의" : "⛅ 가정에 따라 갈리는 자리"),
      headline: `${ticker} 기본 가정 괴리율 ${gap >= 0 ? "+" : ""}${gap}% (사실: 현재가 / 가정: FCF·성장률·할인율)`,
      assumption_audit: `할인율(${dcf.waccPct}%)과 영구성장률(${dcf.termGrowthPct}%) 차이는 ${spread.toFixed(1)}%p입니다. ${aggGrowth ? "연 18% 이상 고성장을 5년 유지하는 가정은 매우 도전적이므로 보수적 시나리오를 우선 대조해 보세요." : "성장률 가정이 과도한지 최근 3년 실제 FCF 추이와 비교 점검이 필요합니다."}`,
      sensitivity_note: spread < 5
        ? "할인율과 영구성장률 간격이 좁아(5%p 미만) 금리가 1%p만 올라도 적정가가 크게 흔들리는 민감 구간입니다."
        : "할인율 ±1%p 변화 시 적정가 범위(보수~낙관)를 단일 숫자 대신 구간으로 해석하는 것이 안전합니다.",
      reverse_question: `현재 주가(${price})가 정당화되려면 입력한 FCF와 연 ${dcf.growthPct}% 성장이 5년 동안 흔들리지 않을 실제 근거는 무엇인가요?`,
    },
  });
}

const INDUSTRY_FALLBACKS = [
  {
    match: /반도체|ai|hbm|gpu|칩|semiconductor/i,
    industry_weather: "☀️ 구조적 수요 강세 · 변동성 동반",
    headline: "AI 연산·HBM 병목 중심의 밸류체인 점검 자리",
    bottleneck_key: "고대역폭메모리(HBM) 패키징(CoWoS) · 선단 공정 수율 · 데이터센터 전력 공급",
    value_chain: [
      { tier: "설계 · AI 칩 대장", desc: "학습·추론 가속기 및 네트워킹 칩", tickers: [{ symbol: "NVDA", name: "엔비디아", role: "AI GPU 대장" }, { symbol: "AVGO", name: "브로드컴", role: "맞춤형 ASIC·네트워크" }, { symbol: "AMD", name: "AMD", role: "추론·대안 GPU" }] },
      { tier: "메모리 · 파운드리 병목", desc: "HBM 적층 및 선단 파운드리 공급망", tickers: [{ symbol: "000660.KS", name: "SK하이닉스", role: "HBM 선두" }, { symbol: "005930.KS", name: "삼성전자", role: "메모리·파운드리" }, { symbol: "TSM", name: "TSMC", role: "선단 파운드리 독점" }] },
      { tier: "장비 · ETF 분산", desc: "공정 미세화 장비 및 섹터 분산", tickers: [{ symbol: "ASML", name: "ASML", role: "EUV 노광장비" }, { symbol: "SOXX", name: "SOXX ETF", role: "반도체 대표 분산" }] },
    ],
    risk_invalidator: "빅테크 AI 설비투자(CapEx) 가이던스 축소 또는 재고 조정 신호 발생 시 밸류체인 전반 흔들림 주의.",
  },
  {
    match: /전력|데이터센터|원전|smr|에너지|grid|nuclear|power/i,
    industry_weather: "☀️ 중장기 증설 사이클 · 정책 민감",
    headline: "AI 데이터센터 전력 병목 · 송배전 및 무탄소 발전 점검",
    bottleneck_key: "초고압 변압기 납기 지연 · 전력망 인허가 · 24시간 기저전원 확보",
    value_chain: [
      { tier: "기저전원 · 원전 유틸리티", desc: "데이터센터 직결 전력 계약 후보", tickers: [{ symbol: "CEG", name: "컨스텔레이션", role: "미국 원전 대장" }, { symbol: "VST", name: "비스트라", role: "복합화력·원전 전력" }, { symbol: "034020.KS", name: "두산에너빌리티", role: "원전 주기기·SMR" }] },
      { tier: "전력기기 · 냉각 인프라", desc: "변압기·배전·액침냉각 병목", tickers: [{ symbol: "267260.KS", name: "HD현대일렉트릭", role: "초고압 변압기" }, { symbol: "VRT", name: "버티브", role: "데이터센터 전력·냉각" }, { symbol: "ETN", name: "이튼", role: "전력 관리 장비" }] },
      { tier: "섹터 ETF · 연료", desc: "전력망·우라늄 분산 노출", tickers: [{ symbol: "XLU", name: "XLU ETF", role: "미국 유틸리티" }, { symbol: "URA", name: "URA ETF", role: "우라늄 테마" }] },
    ],
    risk_invalidator: "빅테크 전력 계약 지연, 금리 급등(유틸리티 할인 부담), 변압기 수주잔고 둔화 시 흐름 약화.",
  },
  {
    match: /로봇|피지컬|자율주행|자동화|robot/i,
    industry_weather: "⛅ 성장 기대 높음 · 실적 확인 단계",
    headline: "피지컬 AI · 액추에이터·감속기 등 핵심 부품 병목 체크",
    bottleneck_key: "정밀 감속기·센서 원가 절감 · 실제 공장 도입 ROI 입증",
    value_chain: [
      { tier: "플랫폼 · 소프트웨어", desc: "로봇 두뇌·자율주행 AI 스택", tickers: [{ symbol: "TSLA", name: "테슬라", role: "옵티머스·FSD" }, { symbol: "NVDA", name: "엔비디아", role: "로봇 시뮬레이션/칩" }] },
      { tier: "산업 자동화 · 의료 로봇", desc: "이미 현금흐름이 나오는 실전 기업", tickers: [{ symbol: "ISRG", name: "인튜이티브 서지컬", role: "수술 로봇" }, { symbol: "SYM", name: "심보틱", role: "물류 창고 자동화" }] },
      { tier: "국내 로봇 · 부품", desc: "협동로봇·액추에이터 국내 밸류체인", tickers: [{ symbol: "277810.KQ", name: "레인보우로보틱스", role: "협동·휴머노이드" }, { symbol: "454910.KS", name: "두산로보틱스", role: "협동로봇 플랫폼" }] },
    ],
    risk_invalidator: "양산 일정 지연 또는 고금리 국면에서 적자 테마주 멀티플 축소 주의.",
  },
  {
    match: /방산|국방|defense|우주|항공/i,
    industry_weather: "☀️ 수주잔고 기반 방어력 양호",
    headline: "글로벌 국방 예산 확대 · 납기·수출 파이프라인 점검",
    bottleneck_key: "탄약·엔진 생산 캐파(CAPA) 증설 속도 및 해외 정부 계약 승인",
    value_chain: [
      { tier: "국내 방산 수출 대장", desc: "유럽·중동 수주잔고 기반", tickers: [{ symbol: "012450.KS", name: "한화에어로스페이스", role: "자주포·항공엔진" }, { symbol: "079550.KS", name: "LIG넥스원", role: "유도무기·방공" }, { symbol: "064350.KS", name: "현대로템", role: "전차·철도" }] },
      { tier: "미국 글로벌 프라임", desc: "안정적 국방 예산 기반 대형주", tickers: [{ symbol: "LMT", name: "록히드마틴", role: "전투기·미사일 방어" }, { symbol: "RTX", name: "RTX", role: "항공엔진·방공" }, { symbol: "ITA", name: "ITA ETF", role: "미국 항공방산 ETF" }] },
    ],
    risk_invalidator: "지정학 긴장 완화, 정부 예산 삭감 논의, 급등 후 수주 공백기 발생 시 단기 숨고르기.",
  },
  {
    match: /바이오|헬스|비만|glp|제약|bio/i,
    industry_weather: "⛅ 임상·규제 이벤트 민감 구간",
    headline: "비만/대사질환 및 신약 파이프라인 상업화 점검",
    bottleneck_key: "임상 3상 데이터 신뢰성 · 생산설비 공급능력 · 보험 급여 적용",
    value_chain: [
      { tier: "글로벌 빅파마 대장", desc: "상업화 매출·현금흐름 보유", tickers: [{ symbol: "LLY", name: "일라이릴리", role: "GLP-1 선두" }, { symbol: "NVO", name: "노보노디스크", role: "비만·당뇨" }] },
      { tier: "국내 CDMO · 바이오", desc: "글로벌 위탁생산·기술수출", tickers: [{ symbol: "207940.KS", name: "삼성바이오로직스", role: "글로벌 CDMO" }, { symbol: "196170.KQ", name: "알테오젠", role: "피하주사 플랫폼" }] },
      { tier: "섹터 분산 ETF", desc: "개별 임상 실패 리스크 완화", tickers: [{ symbol: "XLV", name: "XLV ETF", role: "미국 헬스케어" }] },
    ],
    risk_invalidator: "약가 인하 규제 압박, 경쟁사 경구용 임상 성공, 개별 신약 임상 실패 시 급변동 주의.",
  },
];

const INDUSTRY_SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 산업 -> 밸류체인 수혜주 리서치 분석가입니다.
사용자가 입력한 산업/테마를 ①병목(돈이 실제로 몰리는 구간), ②상류/대장/직접수혜/ETF 분산 단계, ③국내(.KS/.KQ) 및 미국(티커) 대표 관련주, ④반증/리스크로 구조화하세요.

절대 규칙:
1. 실제 존재하는 대표 티커만 사용하세요 (예: NVDA, AVGO, CEG, 000660.KS, 005930.KS). 확실하지 않은 소형주/티커는 절대 지어내지 마세요.
2. [4원칙 법적 안전선] "사세요/추천/매수" 금지. 역할을 객관적으로 설명하는 '날씨·자리 브리핑' 톤 유지.
3. 반드시 아래 JSON 형식으로만 응답하세요:
{
  "industry_weather": "☀️/⛅/🌧️ + 짧은 상태 라벨 (24자 이내)",
  "headline": "한 줄 핵심 요약 (65자 이내)",
  "bottleneck_key": "현재 산업의 가장 큰 병목 1줄 (100자 이내)",
  "value_chain": [
    {
      "tier": "밸류체인 단계명 (예: 대장·설계)",
      "desc": "왜 이 구간이 핵심인지 1줄 (80자 이내)",
      "tickers": [
        { "symbol": "티커", "name": "종목명", "role": "역할 12자 이내" }
      ]
    }
  ],
  "risk_invalidator": "이 산업 가설이 깨지는 첫 번째 조건 1줄 (120자 이내)"
}`;

async function handleIndustryTask(body, apiKey, res) {
  const topic = String(body.topic || "").trim().slice(0, 80);
  if (topic.length < 2) {
    return res.status(400).json({ status: "ERROR", error: "조사할 산업이나 테마명을 2자 이상 입력해 주세요." });
  }
  const brainContext = cleanBrain(body.brainContext);
  const cacheKey = `industry|${simpleHash(topic.toLowerCase())}`;
  const cached = getCache(cacheKey, INDUSTRY_CACHE_TTL_MS);
  if (cached && !body.force) {
    return res.status(200).json({ ...cached, cached: true });
  }

  const resG = apiKey ? await callGeminiCascade(apiKey, GEMINI_MODELS, {
    parts: [{ text: INDUSTRY_SYSTEM_PROMPT }, { text: JSON.stringify({ topic, brainContext }) }],
    temperature: 0.25,
    maxOutputTokens: 900,
    timeoutMs: 7000,
  }) : { ok: false, lastErr: "NO_KEY" };

  if (resG.ok) {
    const parsed = parseJsonSafe(resG.text);
    if (parsed && typeof parsed === "object" && Array.isArray(parsed.value_chain) && parsed.value_chain.length) {
      const cleanedChain = parsed.value_chain.slice(0, 4).map((tier) => ({
        tier: String(tier.tier || "관련 단계").slice(0, 36),
        desc: String(tier.desc || "").slice(0, 110),
        tickers: (Array.isArray(tier.tickers) ? tier.tickers : [])
          .slice(0, 4)
          .map((t) => ({
            symbol: safeTicker(t.symbol),
            name: String(t.name || t.symbol || "").slice(0, 28),
            role: String(t.role || "").slice(0, 24),
          }))
          .filter((t) => t.symbol),
      })).filter((tier) => tier.tickers.length > 0);

      if (cleanedChain.length) {
        const out = {
          status: "OK",
          task: "industry",
          model: resG.model,
          cached: false,
          research: {
            industry_weather: String(parsed.industry_weather || "⛅ 산업 흐름 점검 중").slice(0, 32),
            headline: String(parsed.headline || `${topic} 밸류체인 구조`).slice(0, 120),
            bottleneck_key: String(parsed.bottleneck_key || "").slice(0, 140),
            value_chain: cleanedChain,
            risk_invalidator: String(parsed.risk_invalidator || "").slice(0, 160),
          },
        };
        setCache(cacheKey, out);
        return res.status(200).json(out);
      }
    }
  }

  const hit = INDUSTRY_FALLBACKS.find((item) => item.match.test(topic));
  const research = hit ? {
    industry_weather: hit.industry_weather,
    headline: hit.headline,
    bottleneck_key: hit.bottleneck_key,
    value_chain: hit.value_chain,
    risk_invalidator: hit.risk_invalidator,
  } : {
    industry_weather: "⛅ 테마 탐색 · 직접 검증 필요",
    headline: `'${topic}' 관련 대표 지수·대형주 중심 점검 안내`,
    bottleneck_key: "AI 일시 혼잡으로 기본 구조 안내 — 매출 비중·수주잔고 증가 기업을 우선 확인하세요.",
    value_chain: [
      { tier: "시장 기준선 ETF", desc: "개별주 쏠림 전 지수 흐름부터 점검", tickers: [{ symbol: "QQQ", name: "나스닥100", role: "성장주 기준" }, { symbol: "SPY", name: "S&P500", role: "미국 시장 기준" }, { symbol: "SOXX", name: "반도체 ETF", role: "기술 하드웨어" }] },
    ],
    risk_invalidator: "실적 가시성 없는 단순 기대감 테마는 금리·거래량 둔화 시 변동성이 크게 확대됩니다.",
  };
  return res.status(200).json({
    status: "OK",
    task: "industry",
    fallback: true,
    model: hit ? "기본 밸류체인 사전 (Gemini 일시혼잡)" : "기본 탐색 안내 (Gemini 일시혼잡)",
    cached: false,
    research,
  });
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

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const task = String(body.task || "swing").toLowerCase();

    if (task === "compare") return await handleCompareTask(body, apiKey, res);
    if (task === "earnings") return await handleEarningsTask(body, apiKey, res);
    if (task === "dcf") return await handleDcfTask(body, apiKey, res);
    if (task === "industry") return await handleIndustryTask(body, apiKey, res);

    if (!apiKey) {
      return res.status(200).json({ status: "NO_KEY", error: "GEMINI_API_KEY not configured on Vercel" });
    }

    const ticker = safeTicker(body.ticker);
    if (!ticker) {
      return res.status(400).json({ status: "ERROR", error: "유효한 종목 티커가 필요합니다." });
    }
    const tf = ["1d", "1wk", "1mo"].includes(String(body.tf || "")) ? String(body.tf) : "1d";
    const price = posNum(body.price, 0);
    if (!(price > 0)) {
      return res.status(400).json({ status: "ERROR", error: "차트 시세 데이터가 필요합니다." });
    }

    const userThesis = String(body.userThesis || "").trim().slice(0, 140);
    const depth = String(body.depth || "beginner").toLowerCase() === "pro" ? "pro" : "beginner";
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
    const fallbackT1 = Number((price + fallbackRisk * 1.2).toFixed(4));
    const fallbackT2 = Number((price + fallbackRisk * 2.2).toFixed(4));

    const priceBucket = Math.round((price / Math.max(atr14 * 0.25, price * 0.005)));
    const pnlBucket = holdingMeta ? Math.round(holdingMeta.pnlPct / 2) : "n";
    const cacheKey = `swing|${ticker}|${tf}|${mode}|${depth}|${priceBucket}|${simpleHash(userThesis)}|${pnlBucket}`;
    const hit = getCache(cacheKey);
    if (hit && !body.force) {
      return res.status(200).json({ ...hit, cached: true });
    }

    const recentHeadlines = await fetchTickerHeadlines(ticker, 4);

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

    const tsMomentum = (body.tsMomentum && typeof body.tsMomentum === "object") ? {
      stage: String(body.tsMomentum.stage || "").slice(0, 32),
      zNow: numOrNull(body.tsMomentum.zNow),
      zPrev5: numOrNull(body.tsMomentum.zPrev5),
      detail: String(body.tsMomentum.detail || "").slice(0, 100),
    } : null;

    const avwapBounce = (body.avwapBounce && typeof body.avwapBounce === "object") ? {
      step: numOrNull(body.avwapBounce.step),
      label: String(body.avwapBounce.label || "").slice(0, 32),
      avwap: numOrNull(body.avwapBounce.avwap),
      zDist: numOrNull(body.avwapBounce.zDist),
      detail: String(body.avwapBounce.detail || "").slice(0, 100),
    } : null;

    const candlePattern = (body.candlePattern && typeof body.candlePattern === "object") ? {
      name: String(body.candlePattern.name || "").slice(0, 32),
      tone: String(body.candlePattern.tone || "neu").slice(0, 10),
      plainKr: String(body.candlePattern.plainKr || "").slice(0, 120),
    } : null;

    const alignScore = (body.alignScore && typeof body.alignScore === "object") ? {
      total: numOrNull(body.alignScore.total),
      short: numOrNull(body.alignScore.short),
      mid: numOrNull(body.alignScore.mid),
      long: numOrNull(body.alignScore.long),
    } : null;

    const scenarioProb = (body.scenarioProb && typeof body.scenarioProb === "object") ? {
      up: numOrNull(body.scenarioProb.up),
      flat: numOrNull(body.scenarioProb.flat),
      dn: numOrNull(body.scenarioProb.dn),
    } : null;

    const volDrag = (body.volDrag && typeof body.volDrag === "object") ? {
      leverageL: Number.isFinite(Number(body.volDrag.leverageL)) ? Number(body.volDrag.leverageL) : 1,
      sigma20Pct: numOrNull(body.volDrag.sigma20Pct),
      annualDragPct: numOrNull(body.volDrag.annualDragPct),
      effRatio: numOrNull(body.volDrag.effRatio),
      regimeBadge: String(body.volDrag.regimeBadge || "").slice(0, 44),
      plainKr: String(body.volDrag.plainKr || "").slice(0, 140),
    } : null;

    const swing3Axis = (body.swing3Axis && typeof body.swing3Axis === "object") ? {
      label: String(body.swing3Axis.label || "").slice(0, 32),
      detail: String(body.swing3Axis.detail || "").slice(0, 80),
      passedCount: numOrNull(body.swing3Axis.passedCount),
    } : null;

    const brainContext = cleanBrain(body.brainContext);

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
      tsMomentum,
      avwapBounce,
      swing3Axis,
      candlePattern,
      alignScore,
      scenarioProb,
      volDrag,
      srLevels,
      upcomingEvents,
      brainContext,
      recentHeadlines,
      holdingMeta,
      userThesis,
    };

    const depthInstruction = depth === "pro"
      ? "사용자 모드: 실전 — 핵심 수치·손익비·상대강도 중심으로 간결하게 답하세요."
      : "사용자 모드: 입문 — 전문 용어를 쉬운 일상어로 풀어 친절하게 설명하세요.";

    const resG = await callGeminiCascade(apiKey, GEMINI_MODELS, {
      parts: [{ text: SWING_SYSTEM_PROMPT }, { text: depthInstruction }, { text: JSON.stringify(userPayload) }],
      temperature: 0.25,
      maxOutputTokens: 1050,
      timeoutMs: 6500,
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
        if (t2 <= t1 * 1.005 || t2 > price * 3.0) t2 = Number(Math.max(fallbackT2, t1 * 1.05).toFixed(4));

        const validTones = new Set(["up", "neu", "dn"]);
        const tone = validTones.has(String(parsed.verdict_tone || "").toLowerCase())
          ? String(parsed.verdict_tone).toLowerCase()
          : "neu";
        const validThesis = new Set(["유지", "주의", "훼손", "질문", "미입력"]);
        let thesisStatus = validThesis.has(String(parsed.thesis_status || "")) ? String(parsed.thesis_status) : (userThesis ? "주의" : "미입력");
        if (!userThesis) thesisStatus = "미입력";

        let headline = String(parsed.headline || "").trim().slice(0, 120);
        let summary = String(sp.summary || "").trim().slice(0, 320);
        let candleNote = String(parsed.candle_note || "").trim().slice(0, 150);
        let holdDragNote = String(parsed.hold_vs_reentry_note || "").trim().slice(0, 220);
        let macroNote = String(parsed.macro_event_note || "").trim().slice(0, 260);
        let newsSum = String(parsed.news_summary || "").trim().slice(0, 220);
        let devil = String(parsed.devil_advocate || "").trim().slice(0, 220);

        if (mode === "holding" && holdingMeta && holdingMeta.pnlPct < 0) {
          const scrub = (t) => String(t || "").replace(/익절/g, "반등 시 비중 조절");
          headline = scrub(headline);
          summary = scrub(summary);
          candleNote = scrub(candleNote);
          holdDragNote = scrub(holdDragNote);
          macroNote = scrub(macroNote);
          devil = scrub(devil);
        }

        if (!candleNote && candlePattern && candlePattern.name) {
          candleNote = `[${candlePattern.name}] ${candlePattern.plainKr || ""}`;
        }
        if (!holdDragNote && volDrag && volDrag.annualDragPct != null) {
          holdDragNote = `${volDrag.leverageL || 1}배 연 드래그 약 ${volDrag.annualDragPct}% (추세 효율 ${volDrag.effRatio ?? "-"}) · ${volDrag.plainKr || ""}`;
        }

        const outPayload = {
          status: "OK",
          task: "swing",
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
            candle_note: candleNote,
            hold_vs_reentry_note: holdDragNote,
            macro_event_note: macroNote,
            news_summary: newsSum || (recentHeadlines.length ? "" : "최근 영문 속보 없음 — 가격·수급·거시 지표 중심으로 판단"),
            devil_advocate: devil,
          },
        };

        setCache(cacheKey, outPayload);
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
