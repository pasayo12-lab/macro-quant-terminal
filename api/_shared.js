/**
 * Patch v3.8 — Shared Vercel Serverless Utilities (non-route helper module)
 * - Prefix "_" prevents Vercel from exposing this file as a public HTTP endpoint.
 * - Strict Origin Allowlist + Security Headers (CORS lockdown against external abuse).
 * - AbortController timeouts for JSON & text fetches so no serverless call hangs.
 * - Rate limiter, FNV-1a hashing, JSON parser, and Gemini cascade with 60-min 404 blacklist.
 */

const DEAD_MODEL_TTL_MS = 60 * 60 * 1000;
const deadModelUntil = new Map();

const ALLOWED_EXACT_ORIGINS = new Set([
  "https://macro-quant-terminal.vercel.app",
  "https://pasayo12-lab.github.io",
]);

const ALLOWED_ORIGIN_PATTERNS = [
  /^https:\/\/macro-quant-terminal-[a-z0-9-]+\.vercel\.app$/i,
  /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i,
];

export function isAllowedOrigin(origin) {
  const o = String(origin || "").trim();
  if (!o) return false;
  if (ALLOWED_EXACT_ORIGINS.has(o)) return true;
  return ALLOWED_ORIGIN_PATTERNS.some((re) => re.test(o));
}

export function applyCorsAndSecurityHeaders(req, res, methods = "GET, OPTIONS", opts = {}) {
  const { strictOrigin = false } = opts;
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("X-Frame-Options", "DENY");
  res.setHeader("Referrer-Policy", "strict-origin-when-cross-origin");
  res.setHeader("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  res.setHeader("Access-Control-Allow-Methods", methods);
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");

  const origin = String(req.headers?.origin || "").trim();
  if (origin) {
    res.setHeader("Vary", "Origin");
    if (isAllowedOrigin(origin)) {
      res.setHeader("Access-Control-Allow-Origin", origin);
      return true;
    }
    if (strictOrigin) {
      return false;
    }
  }
  return true;
}

export function kstNowString() {
  const kst = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const y = kst.getUTCFullYear();
  const m = String(kst.getUTCMonth() + 1).padStart(2, "0");
  const d = String(kst.getUTCDate()).padStart(2, "0");
  const hh = String(kst.getUTCHours()).padStart(2, "0");
  const mm = String(kst.getUTCMinutes()).padStart(2, "0");
  return `${y}-${m}-${d} ${hh}:${mm} KST`;
}

export function decodeXml(s) {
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

export function simpleHash(str) {
  let h = 2166136261;
  const s = String(str || "");
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return (h >>> 0).toString(36);
}

export async function fetchTextWithTimeout(url, timeoutMs = 5000, headers = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        ...headers,
      },
    });
    const text = await resp.text();
    return { ok: resp.ok, status: resp.status, text };
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchJsonWithTimeout(url, timeoutMs = 4800, opts = {}) {
  const { allowNull = false, headers = {} } = opts;
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const resp = await fetch(url, {
      signal: ctrl.signal,
      headers: {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        Accept: "application/json",
        ...headers,
      },
    });
    if (!resp.ok) {
      if (allowNull) return null;
      throw new Error(`HTTP ${resp.status}`);
    }
    return await resp.json();
  } catch (err) {
    if (allowNull) return null;
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export function createRateLimiter(maxReq = 20, windowMs = 10 * 60 * 1000) {
  const map = new Map();
  return function checkLimit(req) {
    const fwd = String(req.headers?.["x-forwarded-for"] || "").split(",")[0].trim();
    const ip = fwd || String(req.socket?.remoteAddress || "anon").slice(0, 64);
    const now = Date.now();
    if (map.size > 500) {
      for (const [k, arr] of map.entries()) {
        const fresh = arr.filter((t) => now - t < windowMs);
        if (fresh.length) map.set(k, fresh);
        else map.delete(k);
      }
    }
    const prev = (map.get(ip) || []).filter((t) => now - t < windowMs);
    if (prev.length >= maxReq) return false;
    prev.push(now);
    map.set(ip, prev);
    return true;
  };
}

export function parseJsonSafe(rawText) {
  if (!rawText) return null;
  try {
    return JSON.parse(rawText);
  } catch (_) {
    const m = String(rawText).match(/\{[\s\S]*\}/);
    if (!m) return null;
    try {
      return JSON.parse(m[0]);
    } catch (_2) {
      return null;
    }
  }
}

export async function callGeminiCascade(apiKey, models, cfg = {}) {
  const {
    parts = [],
    temperature = 0.25,
    maxOutputTokens = 700,
    timeoutMs = 6000,
    responseMimeType = "application/json",
  } = cfg;

  let lastStatus = 500;
  let lastErr = "";
  const now = Date.now();

  for (const model of models) {
    const blockedUntil = deadModelUntil.get(model) || 0;
    if (blockedUntil > now) {
      lastErr = lastErr || `SKIPPED_404(${model})`;
      continue;
    }
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
      const resp = await fetch(url, {
        method: "POST",
        signal: ctrl.signal,
        headers: {
          "Content-Type": "application/json",
          "x-goog-api-key": apiKey,
        },
        body: JSON.stringify({
          contents: [{ parts }],
          generationConfig: {
            temperature,
            maxOutputTokens,
            responseMimeType,
          },
        }),
      });
      lastStatus = resp.status;
      if (resp.status === 404) {
        deadModelUntil.set(model, Date.now() + DEAD_MODEL_TTL_MS);
        lastErr = `HTTP 404 (${model})`;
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
      const text = data?.candidates?.[0]?.content?.parts?.[0]?.text || "";
      if (!text) continue;
      return { ok: true, model, text, status: 200 };
    } catch (_) {
      lastErr = "TIMEOUT";
      continue;
    } finally {
      clearTimeout(timer);
    }
  }
  return { ok: false, lastStatus, lastErr: lastErr || "NO_RESPONSE" };
}
