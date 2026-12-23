/**
 * Patch v1.7 — Free Visitor Counter Relay (/api/visits)
 * - Tracks Today (KST) & Total visits via abacus.jasoncameron.dev (zero DB, zero cost).
 * - Supports ?mode=get (read-only, no increment) or default hit (increment once per browser session).
 */

function kstDateKey() {
  const now = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const y = now.getUTCFullYear();
  const m = String(now.getUTCMonth() + 1).padStart(2, "0");
  const d = String(now.getUTCDate()).padStart(2, "0");
  return `${y}${m}${d}`;
}

async function callAbacus(action, key) {
  const r = await fetch(`https://abacus.jasoncameron.dev/${action}/pasayo12-macro-quant/${key}`);
  if (!r.ok) return null;
  const j = await r.json();
  return typeof j.value === "number" ? j.value : null;
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("X-Content-Type-Options", "nosniff");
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
