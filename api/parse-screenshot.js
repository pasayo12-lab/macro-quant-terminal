/**
 * Patch v3.7.2 — Ultra-Token-Efficient Multi-Image Brokerage Screenshot Parser (/api/parse-screenshot)
 * - Uses process.env.GEMINI_API_KEY via x-goog-api-key header (zero secrets in repo).
 * - Uses gemini-3.5-flash-lite first (highest free-tier quota & lowest token cost), falls back to gemini-3.5-flash / 2.5-flash.
 * - Supports single-call multi-image batch ({ images: [{ imageBase64, mimeType }] }, up to 5 screenshots in 1 Gemini call
 *   = ~70% input token & ~80% RPM savings) plus legacy single-image { imageBase64, mimeType }.
 * - Images are discarded immediately after parsing (0 bytes stored).
 */
import { applyCorsAndSecurityHeaders, createRateLimiter, callGeminiCascade, parseJsonSafe } from "./_shared.js";

const checkScreenshotRateLimit = createRateLimiter(10, 10 * 60 * 1000);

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

export default async function handler(req, res) {
  if (!applyCorsAndSecurityHeaders(req, res, "POST, OPTIONS", { strictOrigin: true })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ status: "ERROR", error: "POST only" });
  if (!checkScreenshotRateLimit(req)) {
    return res.status(429).json({ status: "ERROR", error: "요청이 너무 많습니다. 잠시 후(10분 이내) 다시 시도해 주세요." });
  }

  const apiKey = (process.env.GEMINI_API_KEY || "").trim();
  if (!apiKey) {
    return res.status(200).json({ status: "NO_KEY", error: "GEMINI_API_KEY not configured on Vercel" });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const cleanImg = (raw) => {
      const b64 = String(raw?.imageBase64 || "").replace(/^data:[^;]+;base64,/, "");
      const mime = /^image\/(jpeg|jpg|png|webp)$/.test(String(raw?.mimeType || "")) ? String(raw.mimeType) : "image/jpeg";
      return { b64, mime };
    };
    const imgList = Array.isArray(body.images) && body.images.length
      ? body.images.slice(0, 5).map(cleanImg).filter((x) => x.b64 && x.b64.length >= 100)
      : [cleanImg(body)].filter((x) => x.b64 && x.b64.length >= 100);

    if (!imgList.length) {
      return res.status(400).json({ status: "ERROR", error: "이미지 데이터가 비어 있습니다." });
    }
    const totalLen = imgList.reduce((acc, x) => acc + x.b64.length, 0);
    if (totalLen > 3_800_000) {
      return res.status(413).json({ status: "ERROR", error: "이미지 총 용량이 너무 큽니다." });
    }

    const parts = [
      { text: SYSTEM_PROMPT + (imgList.length > 1 ? "\nMultiple screenshots are attached; merge ALL holdings into one JSON array and deduplicate identical tickers." : "") },
      ...imgList.map((x) => ({ inline_data: { mime_type: x.mime, data: x.b64 } })),
    ];
    const models = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"];
    const resG = await callGeminiCascade(apiKey, models, {
      parts,
      temperature: 0,
      maxOutputTokens: imgList.length > 1 ? 1100 : 700,
      timeoutMs: 9000,
    });

    if (resG.ok) {
      const parsed = parseJsonSafe(resG.text);
      const list = Array.isArray(parsed?.holdings) ? parsed.holdings : [];
      const seen = new Set();
      const cleaned = [];
      for (const h of list) {
        const ticker = String(h.ticker || h.name_kr || "").trim();
        const qty = Number(String(h.qty || 0).replace(/,/g, ""));
        const avg_price = Number(String(h.avg_price || 0).replace(/[,$원₩\s]/g, ""));
        if (!ticker || !(qty > 0) || !(avg_price > 0)) continue;
        const key = ticker.toUpperCase();
        if (seen.has(key)) continue;
        seen.add(key);
        cleaned.push({
          ticker,
          name_kr: String(h.name_kr || ticker).trim(),
          qty,
          avg_price,
          avg_currency: String(h.avg_currency || h.currency || "KRW").toUpperCase() === "USD" ? "USD" : "KRW",
        });
        if (cleaned.length >= 25) break;
      }
      return res.status(200).json({
        status: "OK",
        model: resG.model,
        batch_size: imgList.length,
        holdings: cleaned,
      });
    }

    if (resG.lastStatus === 429 || resG.lastErr === "QUOTA_EXCEEDED") {
      return res.status(200).json({ status: "QUOTA", error: "일일 무료 한도 도달 — 잠시 후 다시 시도해 주세요" });
    }
    return res.status(200).json({ status: "ERROR", error: resG.lastErr || "AI 인식 실패" });
  } catch (err) {
    return res.status(200).json({ status: "ERROR", error: String(err) });
  }
}
