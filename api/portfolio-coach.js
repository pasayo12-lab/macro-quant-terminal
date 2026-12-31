/**
 * Patch v3.7.2 — Personalized Portfolio AI Coach & Thesis Validator (/api/portfolio-coach)
 * - Uses shared api/_shared.js (rate limit, 404 dead-model blacklist, cascade).
 * - Model chain: gemini-3.5-flash -> gemini-3.5-flash-lite -> gemini-2.5-flash.
 * - 10-min warm-instance cache (coachCache) prevents duplicate Gemini token burn on re-clicks.
 * - Zero storage of PII; strictly respects actual PnL (never tells losing positions to take profit).
 */
import { applyCorsAndSecurityHeaders, createRateLimiter, simpleHash, callGeminiCascade, parseJsonSafe } from "./_shared.js";

const COACH_CACHE_TTL_MS = 10 * 60 * 1000;
const COACH_CACHE_MAX = 80;
const coachCache = new Map();
const checkCoachRateLimit = createRateLimiter(15, 10 * 60 * 1000);

const SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 차분하고 현실적인 퀀트 포트폴리오 코치입니다.
사용자의 목표 금액, 선택한 투자 방식(드롭다운), 직접 작성한 투자 원칙(주관식 메모), 오늘의 거시 시장 환경, 통합 AI 두뇌 컨텍스트(진화 Gen N 리그·거시경제 체제·오답 반성 교훈·함정 경보), 실제 보유 종목(비중·실제 손익률·RSI·20일선 위치·레버리지 여부·종목별 매수근거 thesis)을 모두 반영해 맞춤 조언을 작성하세요.

절대 규칙:
1. 손실 중인 종목(pnlPct < 0)에 절대 "익절"이라는 표현을 쓰지 마세요. 손실 중 RSI가 높으면 "반등 과열(추가 추격 매수·물타기 주의, 반등 시 리스크 축소 검토)"로 표현하세요.
2. 사용자의 주관식 메모(customStrategy)와 목표 금액(targetAmountMan)을 반드시 직접 언급하고 반영하세요.
3. brainContext가 제공되면 오늘의 거시 체제(macroRegime), AI리그(evoGen, ace5dProb, trapProb), 시장 폭(zbtState/zbtLabel), 엔캐리 경보(yenCarry), S&P500 밸류(spxEps), 오답 반성 교훈(reflectionLessons) 중 핵심 1~2개를 조언에 자연스럽게 녹여내세요. (ZBT가 TRIGGERED/ARMED이면 시장 폭 강세 초입 가능성을 참고해 성급한 패닉 이탈을 경계하는 맥락으로 반영하세요.)
3-1. brainContext.narrativeItems(노이즈게이트 정제 이슈)를 언급할 때는 반드시 출처·등급(공식/시장 기대/미확인 화제)·시각을 함께 표기하고, 등급이 "미확인 화제"(trustLevel === "rumor")인 항목은 계좌 비중 판단을 직접 바꾸지 말고 보유 종목 흐름과 대조하는 참고로만 다루세요.
4. 선택한 투자 방식(또는 주관식 메모)과 실제 포트폴리오가 충돌하면 솔직하게 짚어주세요 (예: 안정/원금방어 지향인데 레버리지 ETF 비중이 높음, 단일 종목 쏠림 등).
5. 보유 종목에 thesis(매수 근거)가 적혀 있으면 thesis_checks 배열에 종목별 상태를 "유지" | "주의" | "훼손" 중 하나로 냉정히 재검증해 주세요 (thesis가 없는 종목은 thesis_checks에 넣지 마세요).
6. [4원칙 법적 안전선 & 친절·직설 '날씨·자리 브리핑' 말투] "지금 사세요/파세요/갈아타세요/AI인 나는 살듯" 같은 직접·우회 투자 자문·일임 권유 표현을 절대 쓰지 마세요. 대신 현재 계좌 균형, 편중·변동성 체크 포인트, 참고 시나리오를 쉬운 한국어로 친절·직설적으로 설명하세요 (최종 판단·실행은 본인 몫).
7. 반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):
{
  "headline": "한 줄 날씨·자리 핵심 진단 (50자 이내)",
  "goal_gap_strategy": "목표 금액 대비 현재 위치와 투자 방식 정합성 평가 (2~3문장)",
  "action_items": ["점검해볼 체크 포인트 1", "점검해볼 체크 포인트 2", "점검해볼 체크 포인트 3"],
  "thesis_checks": [{"name": "종목명", "status": "유지|주의|훼손", "note": "현재 가격·손익·거시 대비 매수근거 유효성 1줄"}],
  "caution": "주의해서 살펴볼 리스크 한 줄"
}`;

export default async function handler(req, res) {
  if (!applyCorsAndSecurityHeaders(req, res, "POST, OPTIONS", { strictOrigin: true })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ status: "ERROR", error: "POST only" });
  if (!checkCoachRateLimit(req)) {
    return res.status(429).json({ status: "ERROR", error: "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요." });
  }

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return res.status(200).json({ status: "NO_KEY", error: "GEMINI_API_KEY not configured on Vercel" });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const targetAmountMan = Math.max(0, Number(body.targetAmountMan) || 0);
    const totalValMan = Math.max(0, Number(body.totalValMan) || 0);
    const totalPnlPct = Number.isFinite(Number(body.totalPnlPct)) ? Number(Number(body.totalPnlPct).toFixed(2)) : 0;
    const styleLabel = String(body.styleLabel || "균형·분할매매형").slice(0, 80);
    const customStrategy = String(body.customStrategy || "").trim().slice(0, 300);
    const marketNote = String(body.marketNote || "").trim().slice(0, 200);
    const rawHoldings = Array.isArray(body.holdings) ? body.holdings : [];
    const holdings = rawHoldings.slice(0, 25).map((h) => ({
      name: String(h.name || "").slice(0, 60),
      weightPct: Number.isFinite(Number(h.weightPct)) ? Number(Number(h.weightPct).toFixed(1)) : 0,
      pnlPct: Number.isFinite(Number(h.pnlPct)) ? Number(Number(h.pnlPct).toFixed(1)) : 0,
      rsi14: Number.isFinite(Number(h.rsi14)) ? Number(Number(h.rsi14).toFixed(1)) : 50,
      vsMa20: h.vsMa20 === "위" ? "위" : "아래",
      isLev: Boolean(h.isLev),
      thesis: String(h.thesis || "").trim().slice(0, 140),
    })).filter((h) => h.name);

    if (!holdings.length) {
      return res.status(400).json({ status: "ERROR", error: "분석할 보유 종목이 없습니다." });
    }

    const rawBrain = (body.brainContext && typeof body.brainContext === "object") ? body.brainContext : null;
    const brainContext = rawBrain ? {
      evoGen: Number(rawBrain.evo_gen) || 1,
      evoChampWeight: Number.isFinite(Number(rawBrain.evo_champ_weight)) ? Number(rawBrain.evo_champ_weight) : null,
      aceName: String(rawBrain.ace_name || "").slice(0, 60),
      ace5dProb: Number.isFinite(Number(rawBrain.ace_5d_prob)) ? Number(rawBrain.ace_5d_prob) : 50,
      macroRegime: String(rawBrain.macro_regime || "").slice(0, 80),
      macroVerdict: String(rawBrain.macro_verdict || "").slice(0, 140),
      trapProb: Number.isFinite(Number(rawBrain.trap_prob)) ? Number(rawBrain.trap_prob) : 25,
      confidenceFactorPct: Number.isFinite(Number(rawBrain.confidence_factor_pct)) ? Number(rawBrain.confidence_factor_pct) : 100,
      zbtState: String(rawBrain.zbt_state || "NO_DATA").slice(0, 24),
      zbtLabel: String(rawBrain.zbt_label || "").slice(0, 80),
      vrpSpreadPct: Number.isFinite(Number(rawBrain.vrp_spread_pct)) ? Number(rawBrain.vrp_spread_pct) : null,
      yenCarry: (rawBrain.yen_carry && typeof rawBrain.yen_carry === "object") ? {
        score: Number.isFinite(Number(rawBrain.yen_carry.score)) ? Number(rawBrain.yen_carry.score) : null,
        levelKr: String(rawBrain.yen_carry.level_kr || "").slice(0, 48),
      } : null,
      spxEps: (rawBrain.spx_eps && typeof rawBrain.spx_eps === "object") ? {
        peRatio: Number.isFinite(Number(rawBrain.spx_eps.pe_ratio)) ? Number(rawBrain.spx_eps.pe_ratio) : null,
        statusKr: String(rawBrain.spx_eps.status_kr || "").slice(0, 64),
      } : null,
      narrativeItems: Array.isArray(rawBrain.narrative_items)
        ? rawBrain.narrative_items.slice(0, 5).map((it) => ({
            title: String(it.title || "").slice(0, 110),
            source: String(it.channel || it.source_type || "").slice(0, 32),
            grade: String(it.trust_label || it.trust_level || "미확인 화제").slice(0, 16),
            trustLevel: String(it.trust_level || "rumor").slice(0, 16),
            timestamp: String(it.timestamp || "").slice(0, 16),
          })).filter((it) => it.title)
        : [],
      reflectionLessons: Array.isArray(rawBrain.reflection_lessons)
        ? rawBrain.reflection_lessons.slice(0, 4).map((x) => String(x || "").slice(0, 180)).filter(Boolean)
        : [],
    } : null;

    const userPayload = {
      targetAmountMan,
      totalValMan,
      totalPnlPct,
      styleLabel,
      customStrategy,
      marketNote,
      brainContext,
      holdings,
    };

    const cacheKey = simpleHash(JSON.stringify({ targetAmountMan, totalValMan, totalPnlPct: Math.round(totalPnlPct), styleLabel, customStrategy, holdings }));
    const hit = coachCache.get(cacheKey);
    if (hit && Date.now() - hit.ts < COACH_CACHE_TTL_MS && !body.force) {
      return res.status(200).json({ ...hit.payload, cached: true });
    }

    const models = ["gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"];
    const resG = await callGeminiCascade(apiKey, models, {
      parts: [{ text: SYSTEM_PROMPT }, { text: JSON.stringify(userPayload) }],
      temperature: 0.3,
      maxOutputTokens: 950,
      timeoutMs: 6500,
    });

    if (resG.ok) {
      const parsed = parseJsonSafe(resG.text);
      if (parsed && typeof parsed === "object") {
        const validSt = new Set(["유지", "주의", "훼손"]);
        const thesisChecks = Array.isArray(parsed.thesis_checks)
          ? parsed.thesis_checks
              .slice(0, 12)
              .map((t) => ({
                name: String(t?.name || "").slice(0, 50),
                status: validSt.has(String(t?.status || "")) ? String(t.status) : "주의",
                note: String(t?.note || "").slice(0, 180),
              }))
              .filter((t) => t.name && t.note)
          : [];

        const outPayload = {
          status: "OK",
          model: resG.model,
          cached: false,
          advice: {
            headline: String(parsed.headline || "").slice(0, 140),
            goal_gap_strategy: String(parsed.goal_gap_strategy || "").slice(0, 500),
            action_items: Array.isArray(parsed.action_items)
              ? parsed.action_items.slice(0, 4).map((x) => String(x || "").slice(0, 260)).filter(Boolean)
              : [],
            thesis_checks: thesisChecks,
            caution: String(parsed.caution || "").slice(0, 260),
          },
        };
        if (coachCache.size >= COACH_CACHE_MAX) {
          coachCache.delete(coachCache.keys().next().value);
        }
        coachCache.set(cacheKey, { ts: Date.now(), payload: outPayload });
        return res.status(200).json(outPayload);
      }
    }

    return res.status(200).json({
      status: "ERROR",
      error: resG.lastErr || "AI 심층 처방 응답을 받지 못했습니다.",
    });
  } catch (err) {
    return res.status(500).json({ status: "ERROR", error: "서버 처리 중 오류가 발생했습니다." });
  }
}
