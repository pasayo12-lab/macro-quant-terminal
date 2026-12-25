/**
 * Patch v3.1 — Ultra-Token-Efficient Brokerage Screenshot Parser (/api/parse-screenshot)
 * - Uses process.env.GEMINI_API_KEY (never hardcoded, zero secrets in repo).
 * - Tries gemini-2.5-flash-lite first (highest free-tier quota & lowest token cost), falls back to gemini-2.5-flash.
 * - Strictly extracts ONLY { ticker, name_kr, qty, avg_price, currency } from Korean/US brokerage screenshots.
 * - Image is discarded immediately after parsing (0 bytes stored).
 */

const SYSTEM_PROMPT = `You extract stock holdings from a brokerage account screenshot (Korean or US apps like Toss, Kiwoom, KIS, Samsung, Mirae, NH, Webull, Robinhood).
Return ONLY valid JSON with this exact schema:
{"holdings":[{"ticker":"QLD","name_kr":"QLD","qty":33.83,"avg_price":121549,"avg_currency":"KRW"}]}

CRITICAL Rules:
- ticker: Standard Yahoo Finance ticker.
  * For US stocks/ETFs use exact uppercase symbol (e.g. NVDA, TSLA, QQQ, SPY, SOXL, QLD, SCHD, GSIT, OPEN, DVLT, RAM, BTQ).
  * NEVER substitute a different company's ticker! If a name starts with an uppercase ticker like "BTQ 테크놀로지스", use "BTQ" (NOT BTBT). If "GSI 테크놀로지", use "GSIT". If "오픈도어 테크놀로지스", use "OPEN".
  * For Korean stocks use 6-digit code + ".KS" (KOSPI) or ".KQ" (KOSDAQ) if known (e.g. 삼성전자 -> 005930.KS, SK하이닉스 -> 000660.KS, HL만도 -> 204320.KS, 삼성SDI -> 006400.KS, 네이버 -> 035420.KS, 현대차 -> 005380.KS); otherwise put the exact Korean stock name.
- name_kr: Exact stock display name shown on the screenshot (e.g. "HL만도", "삼성SDI", "BTQ 테크놀로지스", "오픈도어 테크놀로지스", "QLD").
- qty: positive number of shares held (decimals like 33.83 or 0.0001 allowed).
- avg_price: positive average purchase price per share (strip commas and currency symbols).
- avg_currency: VERY IMPORTANT! Look at the unit next to avg_price (or the $ / 원 toggle at top). If the screenshot shows "원" next to the average price (e.g. "내 평균 121,549원" even for US stocks like QLD or TSLA!), you MUST set avg_currency to "KRW". Only set "USD" when the average price is clearly in US dollars (e.g. "$77.81" or "$512.50").
- Skip items that have NO average purchase price shown (e.g. warrants with only share count and no price).
- Ignore totals, cash balances, headers, profit/loss columns, and personal account numbers.
- If no valid holdings are found, return {"holdings":[]}.`;

async function callGemini(apiKey, model, imageBase64, mimeType) {
  const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
  const body = {
    contents: [
      {
        parts: [
          { text: SYSTEM_PROMPT },
          { inline_data: { mime_type: mimeType, data: imageBase64 } },
        ],
      },
    ],
    generationConfig: {
      temperature: 0,
      maxOutputTokens: 700,
      responseMimeType: "application/json",
    },
  };
  const resp = await fetch(url, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-goog-api-key": apiKey,
    },
    body: JSON.stringify(body),
  });
  return resp;
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ status: "ERROR", error: "POST only" });

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return res.status(200).json({ status: "NO_KEY", error: "GEMINI_API_KEY not configured on Vercel" });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const imageBase64 = String(body.imageBase64 || "").replace(/^data:[^;]+;base64,/, "");
    const mimeType = /^image\/(jpeg|jpg|png|webp)$/.test(String(body.mimeType || ""))
      ? String(body.mimeType)
      : "image/jpeg";

    if (!imageBase64 || imageBase64.length < 100) {
      return res.status(400).json({ status: "ERROR", error: "이미지 데이터가 비어 있습니다." });
    }
    if (imageBase64.length > 3_200_000) {
      return res.status(413).json({ status: "ERROR", error: "이미지 용량이 너무 큽니다." });
    }

    const models = ["gemini-3.5-flash-lite", "gemini-3.5-flash"];
    let lastStatus = 500;
    let lastErr = "";

    for (const model of models) {
      const resp = await callGemini(apiKey, model, imageBase64, mimeType);
      lastStatus = resp.status;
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
      const list = Array.isArray(parsed?.holdings) ? parsed.holdings : [];
      const cleaned = list
        .map((h) => ({
          ticker: String(h.ticker || h.name_kr || "").trim(),
          name_kr: String(h.name_kr || h.ticker || "").trim(),
          qty: Number(String(h.qty || 0).replace(/,/g, "")),
          avg_price: Number(String(h.avg_price || 0).replace(/[,$원₩\s]/g, "")),
          avg_currency: String(h.avg_currency || h.currency || "KRW").toUpperCase() === "USD" ? "USD" : "KRW",
        }))
        .filter((h) => h.ticker && h.qty > 0 && h.avg_price > 0)
        .slice(0, 25);

      return res.status(200).json({
        status: "OK",
        model,
        holdings: cleaned,
      });
    }

    if (lastStatus === 429 || lastErr === "QUOTA_EXCEEDED") {
      return res.status(200).json({ status: "QUOTA", error: "일일 무료 한도 도달 — 로컬 OCR로 자동 전환" });
    }
    return res.status(200).json({ status: "ERROR", error: lastErr || "AI 인식 실패" });
  } catch (err) {
    return res.status(200).json({ status: "ERROR", error: String(err) });
  }
}
