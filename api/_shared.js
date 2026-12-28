/**
 * Patch v3.7.2 — Shared Vercel Serverless Utilities (non-route helper module)
 * - Prefix "_" prevents Vercel from exposing this file as a public HTTP endpoint.
 * - Eliminates duplicated KST formatting, XML decoding, fetch timeouts, rate limiters,
 *   FNV-1a hashing, and Gemini cascade logic across api/*.js.
 * - Includes 60-minute warm-instance blacklist for HTTP 404 (retired) Gemini models
 *   so zero round-trips are wasted on dead model IDs.
 */

const DEAD_MODEL_TTL_MS = 60 * 60 * 1000;
const deadModelUntil = new Map();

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
