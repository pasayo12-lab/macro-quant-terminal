/**
 * Patch v3.8 — Free Visitor Counter Relay (/api/visits)
 * - Uses shared CORS/security headers & 3.5s AbortController timeout so slow responses never hang.
 * - Tracks Today (KST) & Total visits via abacus.jasoncameron.dev (zero DB, zero cost).
 */
import { applyCorsAndSecurityHeaders, fetchJsonWithTimeout } from "./_shared.js";

function kstDateKey() {
  const now = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const y = now.getUTCFullYear();
  const m = String(now.getUTCMonth() + 1).padStart(2, "0");
  const d = String(now.getUTCDate()).padStart(2, "0");
  return `${y}${m}${d}`;
}

async function callAbacus(action, key) {
  const j = await fetchJsonWithTimeout(`https://abacus.jasoncameron.dev/${action}/pasayo12-macro-quant/${key}`, 3500, { allowNull: true });
  return j && typeof j.value === "number" ? j.value : null;
}

export default async function handler(req, res) {
  applyCorsAndSecurityHeaders(req, res, "GET, OPTIONS");
  if (req.method === "OPTIONS") return res.status(204).end();

  const mode = String(req.query.mode || "hit") === "get" ? "get" : "hit";
  const dayKey = `day-${kstDateKey()}`;

  try {
    const [today, total] = await Promise.all([
      callAbacus(mode, dayKey),
      callAbacus(mode, "total-visits"),
    ]);
    res.setHeader("Cache-Control", "no-store");
    return res.status(200).json({ ok: true, today: today ?? 1, total: total ?? 1 });
  } catch (err) {
    return res.status(200).json({ ok: false, today: null, total: null });
  }
}
