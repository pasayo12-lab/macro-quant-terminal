/**
 * Patch v3.6 — Macro Economic Calendar & Event Risk Countdown (/api/calendar)
 * - Official 2027 (plus early 2028) US Fed FOMC, BLS NFP, BLS CPI, and BEA Core PCE release dates.
 * - Converts Eastern Time (08:30 / 14:00 ET) accurately to KST accounting for US Daylight Saving Time.
 * - Fetches latest actual prints in parallel from free public FRED CSV endpoints (fail-soft to null).
 * - Protected by 1-hour Edge CDN shared cache (s-maxage=3600): zero secrets, zero LLM tokens.
 */

function kstNowString() {
  const kst = new Date(Date.now() + 9 * 60 * 60 * 1000);
  const y = kst.getUTCFullYear();
  const m = String(kst.getUTCMonth() + 1).padStart(2, "0");
  const d = String(kst.getUTCDate()).padStart(2, "0");
  const hh = String(kst.getUTCHours()).padStart(2, "0");
  const mm = String(kst.getUTCMinutes()).padStart(2, "0");
  return `${y}-${m}-${d} ${hh}:${mm} KST`;
}

function nthSundayOfMonth(year, month0, n) {
  const first = new Date(Date.UTC(year, month0, 1));
  const firstDow = first.getUTCDay();
  const firstSun = 1 + ((7 - firstDow) % 7);
  return firstSun + (n - 1) * 7;
}

function isUsDst(year, month1, day) {
  // US DST: 2nd Sunday in March through 1st Sunday in November
  const dstStartDay = nthSundayOfMonth(year, 2, 2); // March
  const dstEndDay = nthSundayOfMonth(year, 10, 1);  // November
  const md = month1 * 100 + day;
  if (md > 300 + dstStartDay && md < 1100 + dstEndDay) return true;
  if (md === 300 + dstStartDay) return true;
  return false;
}

function etToUtcMsAndKstLabel(dateStr, hourEt, minEt) {
  const [y, m, d] = dateStr.split("-").map(Number);
  const offsetHours = isUsDst(y, m, d) ? 4 : 5; // EDT=UTC-4, EST=UTC-5
  const utcMs = Date.UTC(y, m - 1, d, hourEt + offsetHours, minEt, 0);
  const kstDate = new Date(utcMs + 9 * 60 * 60 * 1000);
  const km = String(kstDate.getUTCMonth() + 1).padStart(2, "0");
  const kd = String(kstDate.getUTCDate()).padStart(2, "0");
  const kh = String(kstDate.getUTCHours()).padStart(2, "0");
  const kmin = String(kstDate.getUTCMinutes()).padStart(2, "0");
  const dow = ["일", "월", "화", "수", "목", "금", "토"][kstDate.getUTCDay()];
  return { utcMs, kstLabel: `${km}/${kd}(${dow}) ${kh}:${kmin} KST` };
}

const RAW_SCHEDULE = [
  // --- FOMC (14:00 ET) ---
  { type: "FOMC", date: "2027-01-27", h: 14, m: 0, impact: 3, has_sep: false, title: "FOMC 금리 결정" },
  { type: "FOMC", date: "2027-03-17", h: 14, m: 0, impact: 3, has_sep: true, title: "FOMC 금리 결정 · 점도표" },
  { type: "FOMC", date: "2027-04-28", h: 14, m: 0, impact: 3, has_sep: false, title: "FOMC 금리 결정" },
  { type: "FOMC", date: "2027-06-09", h: 14, m: 0, impact: 3, has_sep: true, title: "FOMC 금리 결정 · 점도표" },
  { type: "FOMC", date: "2027-07-28", h: 14, m: 0, impact: 3, has_sep: false, title: "FOMC 금리 결정" },
  { type: "FOMC", date: "2027-09-15", h: 14, m: 0, impact: 3, has_sep: true, title: "FOMC 금리 결정 · 점도표" },
  { type: "FOMC", date: "2027-10-27", h: 14, m: 0, impact: 2, has_sep: false, title: "FOMC 전략회의 (금리결정 없음)" },
  { type: "FOMC", date: "2027-11-17", h: 14, m: 0, impact: 3, has_sep: true, title: "FOMC 금리 결정 · 점도표" },
  { type: "FOMC", date: "2028-01-26", h: 14, m: 0, impact: 3, has_sep: false, title: "FOMC 금리 결정" },
  // --- NFP Employment Situation (08:30 ET) ---
  { type: "NFP", date: "2027-01-08", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 12월분)" },
  { type: "NFP", date: "2027-02-05", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 1월분)" },
  { type: "NFP", date: "2027-03-05", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 2월분)" },
  { type: "NFP", date: "2027-04-02", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 3월분)" },
  { type: "NFP", date: "2027-05-07", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 4월분)" },
  { type: "NFP", date: "2027-06-04", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 5월분)" },
  { type: "NFP", date: "2027-07-02", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 6월분)" },
  { type: "NFP", date: "2027-08-06", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 7월분)" },
  { type: "NFP", date: "2027-09-03", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 8월분)" },
  { type: "NFP", date: "2027-10-08", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 9월분)" },
  { type: "NFP", date: "2027-11-05", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 10월분)" },
  { type: "NFP", date: "2027-12-03", h: 8, m: 30, impact: 3, title: "미국 고용지표 (NFP · 11월분)" },
  // --- CPI (08:30 ET) ---
  { type: "CPI", date: "2027-01-13", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 12월분)" },
  { type: "CPI", date: "2027-02-11", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 1월분)" },
  { type: "CPI", date: "2027-03-10", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 2월분)" },
  { type: "CPI", date: "2027-04-13", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 3월분)" },
  { type: "CPI", date: "2027-05-12", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 4월분)" },
  { type: "CPI", date: "2027-06-10", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 5월분)" },
  { type: "CPI", date: "2027-07-14", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 6월분)" },
  { type: "CPI", date: "2027-08-11", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 7월분)" },
  { type: "CPI", date: "2027-09-14", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 8월분)" },
  { type: "CPI", date: "2027-10-14", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 9월분)" },
  { type: "CPI", date: "2027-11-10", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 10월분)" },
  { type: "CPI", date: "2027-12-10", h: 8, m: 30, impact: 3, title: "미국 소비자물가 (CPI · 11월분)" },
  // --- Core PCE (08:30 ET) ---
  { type: "PCE", date: "2027-01-28", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 12월분)" },
  { type: "PCE", date: "2027-02-25", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 1월분)" },
  { type: "PCE", date: "2027-03-31", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 2월분)" },
  { type: "PCE", date: "2027-04-29", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 3월분)" },
  { type: "PCE", date: "2027-05-27", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 4월분)" },
  { type: "PCE", date: "2027-06-25", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 5월분)" },
  { type: "PCE", date: "2027-07-29", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 6월분)" },
  { type: "PCE", date: "2027-08-25", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 7월분)" },
  { type: "PCE", date: "2027-09-30", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 8월분)" },
  { type: "PCE", date: "2027-10-28", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 9월분)" },
  { type: "PCE", date: "2027-11-24", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 10월분)" },
  { type: "PCE", date: "2027-12-22", h: 8, m: 30, impact: 3, title: "연준 선호 물가 (PCE · 11월분)" },
];

const GUIDES_KR = {
  FOMC: "금리 인하·비둘기파 발언 시 나스닥·반도체 호재 / 매파·동결 강화 시 단기 변동성 급등",
  CPI: "예상치 하회 시 금리 인하 기대↑(증시 호재) / 상회 시 국채금리 급등·기술주 부담",
  PCE: "연준이 가장 중시하는 근원 물가 지표 — 예상 하회 시 안도 랠리, 상회 시 긴축 경계",
  NFP: "적당한 고용(골디락스)이 최선 — 과열은 금리 부담, 급냉(실업률↑)은 침체 공포 유발",
};

async function fetchFredSeriesTail(seriesId, count = 16) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 3200);
  try {
    const url = `https://fred.stlouisfed.org/graph/fredgraph.csv?id=${encodeURIComponent(seriesId)}`;
    const r = await fetch(url, { signal: ctrl.signal, headers: { "User-Agent": "Mozilla/5.0" } });
    if (!r.ok) return null;
    const text = await r.text();
    const lines = text.trim().split(/\r?\n/);
    const rows = [];
    for (let i = lines.length - 1; i >= 1 && rows.length < count; i--) {
      const parts = lines[i].split(",");
      if (parts.length < 2) continue;
      const v = Number(parts[1]);
      if (!parts[0] || !Number.isFinite(v)) continue;
      rows.push({ date: parts[0], value: v });
    }
    return rows.length ? rows : null;
  } catch (_) {
    return null;
  } finally {
    clearTimeout(timer);
  }
}

export default async function handler(req, res) {
  res.setHeader("Access-Control-Allow-Origin", "*");
  res.setHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type");
  res.setHeader("X-Content-Type-Options", "nosniff");
  if (req.method === "OPTIONS") return res.status(204).end();

  const [fedRows, cpiRows, pceRows, unrateRows, payemsRows] = await Promise.all([
    fetchFredSeriesTail("DFEDTARU", 4),
    fetchFredSeriesTail("CPIAUCSL", 16),
    fetchFredSeriesTail("PCEPILFE", 16),
    fetchFredSeriesTail("UNRATE", 4),
    fetchFredSeriesTail("PAYEMS", 4),
  ]);

  const actuals = { FOMC: null, CPI: null, PCE: null, NFP: null };
  if (fedRows && fedRows[0]) {
    actuals.FOMC = `상단 ${fedRows[0].value.toFixed(2)}% (${fedRows[0].date.slice(0, 7)})`;
  }
  if (cpiRows && cpiRows.length >= 13) {
    const yoy = ((cpiRows[0].value / cpiRows[12].value) - 1) * 100;
    actuals.CPI = `YoY ${yoy.toFixed(2)}% (${cpiRows[0].date.slice(0, 7)})`;
  }
  if (pceRows && pceRows.length >= 13) {
    const yoy = ((pceRows[0].value / pceRows[12].value) - 1) * 100;
    actuals.PCE = `근원 YoY ${yoy.toFixed(2)}% (${pceRows[0].date.slice(0, 7)})`;
  }
  if (unrateRows && unrateRows[0] && payemsRows && payemsRows.length >= 2) {
    const diffK = Math.round(payemsRows[0].value - payemsRows[1].value);
    const sgn = diffK >= 0 ? "+" : "";
    actuals.NFP = `${sgn}${diffK}K · 실업률 ${unrateRows[0].value.toFixed(1)}% (${payemsRows[0].date.slice(0, 7)})`;
  } else if (unrateRows && unrateRows[0]) {
    actuals.NFP = `실업률 ${unrateRows[0].value.toFixed(1)}% (${unrateRows[0].date.slice(0, 7)})`;
  }

  const cutoffMs = Date.now() - 12 * 60 * 60 * 1000;
  const events = RAW_SCHEDULE
    .map((ev) => {
      const { utcMs, kstLabel } = etToUtcMsAndKstLabel(ev.date, ev.h, ev.m);
      return {
        id: `${ev.type}_${ev.date}`,
        type: ev.type,
        title: ev.title,
        date_et: ev.date,
        kst_label: kstLabel,
        utc_ms: utcMs,
        impact: ev.impact,
        has_sep: Boolean(ev.has_sep),
        prev_actual: actuals[ev.type] || null,
        guide_kr: ev.type === "FOMC" && ev.impact === 2
          ? "금리 결정 없는 중장기 통화정책 전략 회의 — 발언 뉘앙스 위주로 참고"
          : GUIDES_KR[ev.type],
      };
    })
    .filter((ev) => ev.utc_ms >= cutoffMs)
    .sort((a, b) => a.utc_ms - b.utc_ms)
    .slice(0, 16);

  res.setHeader("Cache-Control", "public, s-maxage=3600, stale-while-revalidate=7200");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.status(200).json({
    status: "OK",
    fetched_at: kstNowString(),
    source: "Fed · BLS · BEA 공식 2027 일정" + (Object.values(actuals).some(Boolean) ? " + FRED 직전 실측치" : ""),
    actuals,
    events,
  });
}
