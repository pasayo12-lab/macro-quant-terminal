/**
 * Patch v3.9 — Read-Only Multi-Asset Vision Parser (/api/parse-screenshot)
 * - Supports KakaoPay Securities (fractional shares, mixed KRW/USD avg price, cash),
 *   Toss, Kiwoom, KIS, Samsung, Mirae, NH, Webull, Robinhood, bank cash & insurance summary screens.
 * - Single-call multi-image batch (up to 5 screenshots in 1 Gemini call).
 * - Zero-byte retention: images are parsed in memory and discarded immediately.
 * - Strict Origin Allowlist (403) + IP rate limit (10/10m).
 */
import { applyCorsAndSecurityHeaders, createRateLimiter, callGeminiCascade, parseJsonSafe } from "./_shared.js";

const checkScreenshotRateLimit = createRateLimiter(10, 10 * 60 * 1000);

const SYSTEM_PROMPT = `You extract read-only wealth data from Korean/US financial app screenshots (KakaoPay Securities, Toss, Kiwoom, KIS, Samsung, Mirae, NH, Webull, Robinhood, bank deposit/cash accounts, insurance summary apps).
Return ONLY valid JSON with this exact schema:
{"holdings":[{"ticker":"QLD","name_kr":"QLD","qty":33.83,"avg_price":121549,"avg_currency":"KRW"}],"cash_items":[{"label":"카카오페이증권 예수금","amount_krw":1200000}],"insurance_items":[{"name":"삼성생명 저축보험","category":"저축성","surrender_krw":5000000,"monthly_krw":200000}]}

CRITICAL Rules:
1. holdings (stocks/ETFs):
   - ticker: Standard Yahoo Finance ticker. For US stocks/ETFs use exact uppercase symbol (e.g. NVDA, TSLA, QQQ, SPY, SOXL, QLD, SCHD, GSIT, OPEN, BTQ). NEVER substitute a different company's ticker!
   - For Korean stocks use 6-digit code + ".KS" (KOSPI) or ".KQ" (KOSDAQ) if known (e.g. 삼성전자 -> 005930.KS, SK하이닉스 -> 000660.KS, HL만도 -> 204320.KS, 삼성SDI -> 006400.KS, 네이버 -> 035420.KS, 현대차 -> 005380.KS); otherwise put the exact Korean stock name.
   - name_kr: Exact stock display name shown on the screenshot.
   - qty: positive number of shares held (KakaoPay/Toss fractional decimals like 0.0001 or 33.83 allowed).
   - avg_price: positive average purchase price per share (strip commas/currency symbols).
   - avg_currency: Check the unit next to avg_price (or the $ / 원 toggle). If shown in "원" (e.g. "내 평균 121,549원" even for US stocks like QLD/TSLA), set avg_currency to "KRW". Only set "USD" when clearly in US dollars (e.g. "$77.81").
   - Skip items with NO average purchase price shown.
2. cash_items (optional — bank deposits, savings, brokerage 예수금/예치금, MMF/CMA cash):
   - Only include explicit cash/deposit balances clearly visible in KRW (strip commas/원). If none shown, return [].
3. insurance_items (optional — insurance summary screens):
   - name: concise insurer + product name (never copy policy numbers or resident IDs!).
   - category: "저축성" (savings/annuity/cash-value) or "보장성" (protection/health/term).
   - surrender_krw: surrender value / 해약환급금 / 적립금 in KRW if visible (else 0).
   - monthly_krw: monthly premium / 월 납입보험료 in KRW if visible (else 0).
   - If none shown, return [].
4. Privacy rule: IGNORE personal names, account numbers, policy numbers, phone numbers, and resident IDs completely.`;

export default async function handler(req, res) {
  if (!applyCorsAndSecurityHeaders(req, res, "POST, OPTIONS", { strictOrigin: true })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
  res.setHeader("Cache-Control", "no-store");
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
      { text: SYSTEM_PROMPT + (imgList.length > 1 ? "\nMultiple screenshots are attached; merge holdings, cash_items, and insurance_items into one JSON object and deduplicate identical items." : "") },
      ...imgList.map((x) => ({ inline_data: { mime_type: x.mime, data: x.b64 } })),
    ];
    const models = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"];
    const resG = await callGeminiCascade(apiKey, models, {
      parts,
      temperature: 0,
      maxOutputTokens: imgList.length > 1 ? 1300 : 850,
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
          name_kr: String(h.name_kr || ticker).trim().slice(0, 50),
          qty,
          avg_price,
          avg_currency: String(h.avg_currency || h.currency || "KRW").toUpperCase() === "USD" ? "USD" : "KRW",
        });
        if (cleaned.length >= 25) break;
      }

      const rawCash = Array.isArray(parsed?.cash_items) ? parsed.cash_items : [];
      const cashSeen = new Set();
      const cashItems = [];
      for (const c of rawCash) {
        const label = String(c?.label || "현금·예수금").trim().slice(0, 40);
        const amount_krw = Math.round(Number(String(c?.amount_krw || 0).replace(/[,$원₩\s]/g, "")));
        if (!label || !(amount_krw > 0)) continue;
        const ck = `${label}|${amount_krw}`;
        if (cashSeen.has(ck)) continue;
        cashSeen.add(ck);
        cashItems.push({ label, amount_krw });
        if (cashItems.length >= 15) break;
      }

      const rawIns = Array.isArray(parsed?.insurance_items) ? parsed.insurance_items : [];
      const insSeen = new Set();
      const insuranceItems = [];
      for (const ins of rawIns) {
        const name = String(ins?.name || "").trim().slice(0, 50);
        const category = String(ins?.category || "") === "저축성" ? "저축성" : "보장성";
        const surrender_krw = Math.max(0, Math.round(Number(String(ins?.surrender_krw || 0).replace(/[,$원₩\s]/g, "")) || 0));
        const monthly_krw = Math.max(0, Math.round(Number(String(ins?.monthly_krw || 0).replace(/[,$원₩\s]/g, "")) || 0));
        if (!name || (surrender_krw === 0 && monthly_krw === 0)) continue;
        if (insSeen.has(name)) continue;
        insSeen.add(name);
        insuranceItems.push({ name, category, surrender_krw, monthly_krw });
        if (insuranceItems.length >= 15) break;
      }

      return res.status(200).json({
        status: "OK",
        model: resG.model,
        batch_size: imgList.length,
        holdings: cleaned,
        cash_items: cashItems,
        insurance_items: insuranceItems,
      });
    }

    if (resG.lastStatus === 429 || resG.lastErr === "QUOTA_EXCEEDED") {
      return res.status(200).json({ status: "QUOTA", error: "일일 무료 한도 도달 — 잠시 후 다시 시도해 주세요" });
    }
    return res.status(200).json({ status: "ERROR", error: resG.lastErr || "AI 인식 실패" });
  } catch (err) {
    return res.status(200).json({ status: "ERROR", error: "이미지 분석 처리 중 오류가 발생했습니다." });
  }
}
