/**
 * Patch v3.6.2 — Macro Economic & Big-Tech Earnings Calendar (/api/calendar)
 * - Official 2027 (plus early 2028) US Fed FOMC, BLS NFP, BLS CPI, BEA Core PCE dates
 *   plus M7 Big-Tech Q4 Earnings release dates (post-close 16:05 ET).
 * - Converts Eastern Time (08:30 / 14:00 / 16:05 ET) accurately to KST accounting for US DST.
 * - Fetches live official actuals in parallel from fast zero-key APIs (replaced timed-out FRED):
 *     * FOMC: NY Fed EFFR API (markets.newyorkfed.org)
 *     * CPI / Core CPI / UNRATE / PAYEMS: BLS Public API v1 (api.bls.gov)
 *     * Core PCE: BEA NIPA via DBnomics API (api.db.nomics.world)
 * - Protected by 1-hour Edge CDN shared cache (s-maxage=3600): zero secrets, zero LLM tokens.
 */

import { kstNowString, applyCorsAndSecurityHeaders, fetchJsonWithTimeout as _fetchJson } from "./_shared.js";

function nthSundayOfMonth(year, month0, n) {
  const first = new Date(Date.UTC(year, month0, 1));
  const firstDow = first.getUTCDay();
  const firstSun = 1 + ((7 - firstDow) % 7);
  return firstSun + (n - 1) * 7;
}

function isUsDst(year, month1, day) {
  const dstStartDay = nthSundayOfMonth(year, 2, 2); // 2nd Sunday of March
  const dstEndDay = nthSundayOfMonth(year, 10, 1);  // 1st Sunday of November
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

function addDaysIso(dateStr, days) {
  const [y, m, d] = dateStr.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + days));
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

// Regular FOMC decision dates whose Minutes are released +21 days later at 14:00 ET
const FOMC_MINUTES_SOURCE_DATES = [
  { decision: "2026-12-09", label: "12월" },
  { decision: "2027-01-27", label: "1월" },
  { decision: "2027-03-17", label: "3월" },
  { decision: "2027-04-28", label: "4월" },
  { decision: "2027-06-09", label: "6월" },
  { decision: "2027-07-28", label: "7월" },
  { decision: "2027-09-15", label: "9월" },
  { decision: "2027-11-17", label: "11월" },
  { decision: "2028-01-26", label: "1월" },
];

const FOMC_MINUTES_SCHEDULE = FOMC_MINUTES_SOURCE_DATES.map((item) => ({
  type: "FOMC_MIN",
  date: addDaysIso(item.decision, 21),
  h: 14,
  m: 0,
  impact: 3,
  has_sep: false,
  title: `${item.label} FOMC 의사록 공개`,
}));

const RAW_SCHEDULE = [
  // --- FOMC Minutes (Decision + 21 days, 14:00 ET) ---
  ...FOMC_MINUTES_SCHEDULE,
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
  // --- M7 Big-Tech Q4 Earnings (Post-Close ~16:05 ET, Yahoo consensus baseline) ---
  { type: "EARN", ticker: "MSFT", date: "2027-01-28", h: 16, m: 5, impact: 3, title: "마이크로소프트 (MSFT) 실적발표", est: "EPS 예상 $4.85 · 매출 $96.7B" },
  { type: "EARN", ticker: "META", date: "2027-01-28", h: 16, m: 5, impact: 3, title: "메타 (META) 실적발표", est: "EPS 예상 $8.72 · 매출 $75.2B" },
  { type: "EARN", ticker: "TSLA", date: "2027-01-28", h: 16, m: 5, impact: 2, title: "테슬라 (TSLA) 실적발표", est: "EPS 예상 $0.50 · 매출 $29.1B" },
  { type: "EARN", ticker: "AAPL", date: "2027-01-29", h: 16, m: 5, impact: 3, title: "애플 (AAPL) 실적발표", est: "EPS 예상 $2.92 · 매출 $156.6B" },
  { type: "EARN", ticker: "GOOGL", date: "2027-02-04", h: 16, m: 5, impact: 3, title: "알파벳/구글 (GOOGL) 실적발표", est: "EPS 예상 $3.25 · 매출 $142.3B" },
  { type: "EARN", ticker: "AMZN", date: "2027-02-05", h: 16, m: 5, impact: 3, title: "아마존 (AMZN) 실적발표", est: "EPS 예상 $2.49 · 매출 $245.0B" },
  { type: "EARN", ticker: "NVDA", date: "2027-02-25", h: 16, m: 5, impact: 3, title: "엔비디아 (NVDA) 실적발표", est: "EPS 예상 $2.87 · 매출 $130.4B" },
];

const GUIDES_KR = {
  FOMC: "금리 인하·비둘기파 발언 시 나스닥·반도체 호재 / 매파·동결 강화 시 단기 변동성 급등",
  FOMC_MIN: "직전 FOMC 내부 매파/비둘기파 위원 수와 금리 경로 논의 공개 — 예상보다 매파적이면 금리 상승·기술주 변동성 확대",
  CPI: "예상치 하회 시 금리 인하 기대↑(증시 호재) / 상회 시 국채금리 급등·기술주 부담",
  PCE: "연준이 가장 중시하는 근원 물가 지표 — 예상 하회 시 안도 랠리, 상회 시 긴축 경계",
  NFP: "적당한 고용(골디락스)이 최선 — 과열은 금리 부담, 급냉(실업률↑)은 침체 공포 유발",
  EARN: "실적·가이던스 동시 상회 시 나스닥·섹터 동반 강세 / 장 마감 직후 갭 변동성 주의",
};

// Patch v3.7 (#08~#10): Dual-lens interpretation (BOK Washington = Policy tone / BOK New York = Market & IB reaction)
const DUAL_LENS_KR = {
  FOMC: {
    policy_lens: "성명서 문구 변화 · 점도표 중위값 · 파월 기자회견 매파/비둘기파 톤 (한은 워싱턴주재원 요약 참고)",
    market_lens: "미 2년·10년물 국채금리 반응 · 달러(DXY) · 월가 IB 컨센서스 평가 (한은 뉴욕사무소 리포트 참고)",
  },
  FOMC_MIN: {
    policy_lens: "직전 회의 위원들 간 인하/동결/인상 이견 분포와 인플레이션·고용 리스크 평가 문구 점검",
    market_lens: "공개 직후(14:00 ET / 04:00 KST) 미 2년·10년물 국채금리 및 다음 FOMC 금리 선물 확률 변동 확인",
  },
  CPI: {
    policy_lens: "근원 서비스·주거비 둔화 여부와 연준 물가 목표(2%) 복귀 경로 재확인",
    market_lens: "헤드라인 vs 컨센서스 서프라이즈 폭 · 금리 선물(FedWatch) 인하 확률 재가격화 · IB 코멘트",
  },
  PCE: {
    policy_lens: "연준 선호 근원 PCE(Supercore 포함)가 정책금리 인하/동결 근거로 쓰이는 뉘앙스 점검",
    market_lens: "발표 직후 국채금리·나스닥 선물 반응 및 다음 FOMC 경로 반영 변화",
  },
  NFP: {
    policy_lens: "실업률(Sahm Rule)·임금 상승률이 연준 이중책무(물가/고용) 균형에 주는 신호",
    market_lens: "고용 과열 vs 급냉 해석 — 주식·채권 동조/역조 움직임과 월가 침체 우려 변화",
  },
};

const BOK_LINKS = {
  snapshot: "https://snapshot.bok.or.kr/",
  overseas: "https://www.bok.or.kr/portal/bbs/B0000249/list.do?menuNo=200765",
};

const fetchJsonWithTimeout = (url, timeoutMs = 4500) => _fetchJson(url, timeoutMs, { allowNull: true });

function calcBlsYoY(seriesJson) {
  const data = seriesJson?.Results?.series?.[0]?.data;
  if (!Array.isArray(data) || !data.length) return null;
  const latest = data.find((d) => /^M(0[1-9]|1[0-2])$/.test(d.period) && Number.isFinite(Number(d.value)));
  if (!latest) return null;
  const prevYear = String(Number(latest.year) - 1);
  const yearAgo = data.find((d) => d.year === prevYear && d.period === latest.period && Number.isFinite(Number(d.value)));
  if (!yearAgo) return null;
  const yoy = ((Number(latest.value) / Number(yearAgo.value)) - 1) * 100;
  return { yoy, label: `${latest.year}-${latest.period.slice(1)}` };
}

let lastGoodPce = null;

export default async function handler(req, res) {
  applyCorsAndSecurityHeaders(req, res, "GET, OPTIONS");
  if (req.method === "OPTIONS") return res.status(204).end();

  const [effrJson, cpiJson, coreCpiJson, unrateJson, payemsJson, pceJson] = await Promise.all([
    fetchJsonWithTimeout("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/2.json", 4500),
    fetchJsonWithTimeout("https://api.bls.gov/publicAPI/v1/timeseries/data/CUSR0000SA0", 5000),
    fetchJsonWithTimeout("https://api.bls.gov/publicAPI/v1/timeseries/data/CUSR0000SA0L1E", 5000),
    fetchJsonWithTimeout("https://api.bls.gov/publicAPI/v1/timeseries/data/LNS14000000", 5000),
    fetchJsonWithTimeout("https://api.bls.gov/publicAPI/v1/timeseries/data/CES0000000001", 5000),
    fetchJsonWithTimeout("https://api.db.nomics.world/v22/series/BEA/NIPA-T20804/DPCCRG-M?observations=1&limit=1", 7500),
  ]);

  const actuals = { FOMC: null, CPI: null, PCE: null, NFP: null };

  // 1) NY Fed EFFR
  const ref = effrJson?.refRates?.[0];
  if (ref && Number.isFinite(Number(ref.percentRate))) {
    const lo = Number(ref.targetRateFrom);
    const hi = Number(ref.targetRateTo);
    const rangeTxt = Number.isFinite(lo) && Number.isFinite(hi) ? `목표 ${lo.toFixed(2)}~${hi.toFixed(2)}% · ` : "";
    actuals.FOMC = `${rangeTxt}실효 ${Number(ref.percentRate).toFixed(2)}% (${String(ref.effectiveDate || "").slice(0, 10)})`;
  }

  // 2) BLS CPI & Core CPI YoY
  const hCpi = calcBlsYoY(cpiJson);
  const cCpi = calcBlsYoY(coreCpiJson);
  if (hCpi) {
    actuals.CPI = cCpi
      ? `YoY ${hCpi.yoy.toFixed(2)}% · 근원 ${cCpi.yoy.toFixed(2)}% (${hCpi.label})`
      : `YoY ${hCpi.yoy.toFixed(2)}% (${hCpi.label})`;
  }

  // 3) BLS Unemployment Rate + Non-Farm Payroll MoM change
  const urList = unrateJson?.Results?.series?.[0]?.data;
  const payList = payemsJson?.Results?.series?.[0]?.data;
  const urLatest = Array.isArray(urList) ? urList.find((d) => /^M(0[1-9]|1[0-2])$/.test(d.period) && Number.isFinite(Number(d.value))) : null;
  const payValid = Array.isArray(payList) ? payList.filter((d) => /^M(0[1-9]|1[0-2])$/.test(d.period) && Number.isFinite(Number(d.value))) : [];
  if (urLatest && payValid.length >= 2) {
    const diffK = Math.round(Number(payValid[0].value) - Number(payValid[1].value));
    const sgn = diffK >= 0 ? "+" : "";
    actuals.NFP = `${sgn}${diffK}K · 실업률 ${Number(urLatest.value).toFixed(1)}% (${urLatest.year}-${urLatest.period.slice(1)})`;
  } else if (urLatest) {
    actuals.NFP = `실업률 ${Number(urLatest.value).toFixed(1)}% (${urLatest.year}-${urLatest.period.slice(1)})`;
  }

  // 4) DBnomics BEA Core PCE YoY
  const pceDoc = pceJson?.series?.docs?.[0];
  if (pceDoc && Array.isArray(pceDoc.period) && Array.isArray(pceDoc.value)) {
    const pts = [];
    for (let i = 0; i < Math.min(pceDoc.period.length, pceDoc.value.length); i++) {
      const v = Number(pceDoc.value[i]);
      if (pceDoc.period[i] && Number.isFinite(v)) pts.push({ p: pceDoc.period[i], v });
    }
    if (pts.length >= 13) {
      const cur = pts[pts.length - 1];
      const ago = pts[pts.length - 13];
      const yoy = ((cur.v / ago.v) - 1) * 100;
      actuals.PCE = `근원 YoY ${yoy.toFixed(2)}% (${cur.p})`;
      lastGoodPce = actuals.PCE;
    }
  }
  if (!actuals.PCE && lastGoodPce) {
    actuals.PCE = lastGoodPce;
  }

  const cutoffMs = Date.now() - 12 * 60 * 60 * 1000;
  const events = RAW_SCHEDULE
    .map((ev) => {
      const { utcMs, kstLabel } = etToUtcMsAndKstLabel(ev.date, ev.h, ev.m);
      return {
        id: `${ev.type}_${ev.ticker || "MACRO"}_${ev.date}`,
        type: ev.type,
        ticker: ev.ticker || null,
        title: ev.title,
        date_et: ev.date,
        kst_label: kstLabel,
        utc_ms: utcMs,
        impact: ev.impact,
        has_sep: Boolean(ev.has_sep),
        prev_actual: ev.type === "EARN" ? (ev.est || null) : (actuals[ev.type === "FOMC_MIN" ? "FOMC" : ev.type] || null),
        guide_kr: ev.type === "FOMC" && ev.impact === 2
          ? "금리 결정 없는 중장기 통화정책 전략 회의 — 발언 뉘앙스 위주로 참고"
          : GUIDES_KR[ev.type],
        policy_lens: DUAL_LENS_KR[ev.type]?.policy_lens || null,
        market_lens: DUAL_LENS_KR[ev.type]?.market_lens || null,
      };
    })
    .filter((ev) => ev.utc_ms >= cutoffMs)
    .sort((a, b) => a.utc_ms - b.utc_ms)
    .slice(0, 24);

  const allActualsReady = Object.values(actuals).every(Boolean);
  res.setHeader(
    "Cache-Control",
    allActualsReady
      ? "public, s-maxage=3600, stale-while-revalidate=7200"
      : "public, s-maxage=120, stale-while-revalidate=300"
  );
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  return res.status(200).json({
    status: "OK",
    fetched_at: kstNowString(),
    source: "NY Fed · BLS · BEA(DBnomics) · Yahoo 컨센서스",
    bok_links: BOK_LINKS,
    actuals,
    events,
  });
}
