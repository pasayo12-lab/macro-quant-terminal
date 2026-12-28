/**
 * Patch v3.7 — Personalized Portfolio AI Coach & Thesis Validator (/api/portfolio-coach)
 * - Uses process.env.GEMINI_API_KEY via x-goog-api-key header (zero secrets in repo).
 * - Model chain: gemini-3.5-flash FIRST (stronger reasoning quality), fallback to gemini-3.5-flash-lite.
 * - Security (#04): per-IP rate limit (15 req / 10 min) + Zero storage: never logs or persists portfolio inputs.
 * - Strictly respects actual PnL (never tells losing positions to take profit).
 */

const RATE_WINDOW_MS = 10 * 60 * 1000;
const RATE_MAX_REQ = 15;
const coachRateMap = new Map();

function checkCoachRateLimit(req) {
  const fwd = String(req.headers?.["x-forwarded-for"] || "").split(",")[0].trim();
  const ip = fwd || String(req.socket?.remoteAddress || "anon").slice(0, 64);
  const now = Date.now();
  if (coachRateMap.size > 500) {
    for (const [k, arr] of coachRateMap.entries()) {
      const fresh = arr.filter((t) => now - t < RATE_WINDOW_MS);
      if (fresh.length) coachRateMap.set(k, fresh);
      else coachRateMap.delete(k);
    }
  }
  const prev = (coachRateMap.get(ip) || []).filter((t) => now - t < RATE_WINDOW_MS);
  if (prev.length >= RATE_MAX_REQ) return false;
  prev.push(now);
  coachRateMap.set(ip, prev);
  return true;
}

const SYSTEM_PROMPT = `당신은 한국 개인 투자자를 돕는 차분하고 현실적인 퀀트 포트폴리오 코치입니다.
사용자의 목표 금액, 선택한 투자 방식(드롭다운), 직접 작성한 투자 원칙(주관식 메모), 오늘의 거시 시장 환경, 통합 AI 두뇌 컨텍스트(진화 Gen N 리그·거시경제 체제·오답 반성 교훈·함정 경보), 실제 보유 종목(비중·실제 손익률·RSI·20일선 위치·레버리지 여부·종목별 매수근거 thesis)을 모두 반영해 맞춤 조언을 작성하세요.

절대 규칙:
1. 손실 중인 종목(pnlPct < 0)에 절대 "익절"이라는 표현을 쓰지 마세요. 손실 중 RSI가 높으면 "반등 과열(추가 추격 매수·물타기 주의, 반등 시 리스크 축소 검토)"로 표현하세요.
2. 사용자의 주관식 메모(customStrategy)와 목표 금액(targetAmountMan)을 반드시 직접 언급하고 반영하세요.
3. brainContext가 제공되면 오늘의 거시 체제(macroRegime), AI리그(evoGen, ace5dProb, trapProb), 오답 반성 교훈(reflectionLessons) 중 핵심 1~2개를 조언에 자연스럽게 녹여내세요.
4. 선택한 투자 방식(또는 주관식 메모)과 실제 포트폴리오가 충돌하면 솔직하게 짚어주세요 (예: 안정/원금방어 지향인데 레버리지 ETF 비중이 높음, 단일 종목 쏠림 등).
5. 보유 종목에 thesis(매수 근거)가 적혀 있으면 thesis_checks 배열에 종목별 상태를 "유지" | "주의" | "훼손" 중 하나로 냉정히 재검증해 주세요 (thesis가 없는 종목은 thesis_checks에 넣지 마세요).
6. 쉬운 한국어만 쓰고 전문 용어는 풀어서 설명하며, 막연한 응원 대신 구체적 행동(추가 매수 보류, 비중 조절, 목표치 대비 단계별 계획 등)을 제시하세요.
7. 반드시 아래 JSON 형식으로만 응답하세요 (다른 텍스트 금지):
{
  "headline": "한 줄 핵심 진단 (50자 이내)",
  "goal_gap_strategy": "목표 금액 대비 현재 위치와 투자 방식 정합성 평가 (2~3문장)",
  "action_items": ["구체적 실행 항목 1", "구체적 실행 항목 2", "구체적 실행 항목 3"],
  "thesis_checks": [{"name": "종목명", "status": "유지|주의|훼손", "note": "현재 가격·손익·거시 대비 매수근거 유효성 1줄"}],
  "caution": "반드시 피해야 할 실수 한 줄 경고"
}`;

async function callGemini(apiKey, model, userPayload) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 6500);
  try {
    const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
    const body = {
      contents: [
        {
          parts: [
            { text: SYSTEM_PROMPT },
            { text: JSON.stringify(userPayload) },
          ],
        },
      ],
      generationConfig: {
        temperature: 0.3,
        maxOutputTokens: 950,
        responseMimeType: "application/json",
      },
    };
    return await fetch(url, {
      method: "POST",
      signal: ctrl.signal,
      headers: {
        "Content-Type": "application/json",
        "x-goog-api-key": apiKey,
      },
      body: JSON.stringify(body),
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

    const models = ["gemini-3.5-flash", "gemini-2.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash-lite"];
    let lastErr = "";

    for (const model of models) {
      let resp = null;
      try {
        resp = await callGemini(apiKey, model, userPayload);
      } catch (_fe) {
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

      return res.status(200).json({
        status: "OK",
        model,
        advice: {
          headline: String(parsed.headline || "").slice(0, 140),
          goal_gap_strategy: String(parsed.goal_gap_strategy || "").slice(0, 500),
          action_items: Array.isArray(parsed.action_items)
            ? parsed.action_items.slice(0, 4).map((x) => String(x || "").slice(0, 260)).filter(Boolean)
            : [],
          thesis_checks: thesisChecks,
          caution: String(parsed.caution || "").slice(0, 260),
        },
      });
    }

    return res.status(200).json({
      status: "ERROR",
      error: lastErr || "AI 심층 처방 응답을 받지 못했습니다.",
    });
  } catch (err) {
    return res.status(500).json({ status: "ERROR", error: "서버 처리 중 오류가 발생했습니다." });
  }
}
