/**
 * Patch v3.9 — Stateless Read-Only BYOK Broker Proxy (/api/broker-proxy)
 * - Principle 4 Legal & Security Design:
 *   1. READ-ONLY BALANCE INQUIRY ALLOWLIST ONLY (zero order/cancel endpoints exist).
 *   2. STATELESS: appKey, appSecret, access_token are held in request memory only and NEVER logged or stored.
 *   3. Strict Origin Allowlist (403) + Cache-Control: no-store + IP rate limit (15/10m).
 *   4. Supported official personal REST APIs: Korea Investment (KIS), Kiwoom REST API.
 *      (KakaoPay/Toss/banks/insurers do not expose personal REST APIs -> use Adapter A Vision/CSV.)
 */
import { applyCorsAndSecurityHeaders, createRateLimiter } from "./_shared.js";

const checkBrokerLimit = createRateLimiter(15, 10 * 60 * 1000);
const TIMEOUT_MS = 6500;

async function fetchJsonStrict(url, options = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  try {
    const resp = await fetch(url, { ...options, signal: ctrl.signal });
    const text = await resp.text();
    let json = null;
    try { json = JSON.parse(text); } catch (_) { json = null; }
    return { ok: resp.ok, status: resp.status, json };
  } finally {
    clearTimeout(timer);
  }
}

function toNum(v) {
  const n = Number(String(v ?? 0).replace(/,/g, "").trim());
  return Number.isFinite(n) ? n : 0;
}

async function queryKisReadOnly({ mode, appKey, appSecret, accountNo, accountPrdtCd, market }) {
  const base = mode === "paper"
    ? "https://openapivts.koreainvestment.com:29443"
    : "https://openapi.koreainvestment.com:9443";

  const cano = String(accountNo || "").replace(/[^0-9]/g, "").slice(0, 8);
  const prdt = String(accountPrdtCd || "01").replace(/[^0-9]/g, "").slice(0, 2).padStart(2, "0");
  if (cano.length !== 8) {
    return { status: "ERROR", error: "한국투자증권 계좌번호 앞 8자리를 정확히 입력해 주세요." };
  }

  const tokRes = await fetchJsonStrict(`${base}/oauth2/tokenP`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ grant_type: "client_credentials", appkey: appKey, appsecret: appSecret }),
  });
  const token = tokRes.json?.access_token;
  if (!tokRes.ok || !token) {
    const msg = tokRes.json?.error_description || tokRes.json?.msg1 || `인증 실패 (HTTP ${tokRes.status})`;
    return { status: "ERROR", error: `한투 인증 실패: ${String(msg).slice(0, 100)}` };
  }

  const holdings = [];
  let cashKrw = 0;
  const notes = [];

  if (market === "all" || market === "kr") {
    const krParams = new URLSearchParams({
      CANO: cano,
      ACNT_PRDT_CD: prdt,
      AFHR_FLPR_YN: "N",
      OFL_YN: "",
      INQR_DVSN: "02",
      UNPR_DVSN: "01",
      FUND_STTL_ICLD_YN: "N",
      FNCG_AMT_AUTO_RDPT_YN: "N",
      PRCS_DVSN: "00",
      CTX_AREA_FK100: "",
      CTX_AREA_NK100: "",
    });
    const krTrId = mode === "paper" ? "VTTC8434R" : "TTTC8434R";
    const krRes = await fetchJsonStrict(`${base}/uapi/domestic-stock/v1/trading/inquire-balance?${krParams.toString()}`, {
      method: "GET",
      headers: {
        "Content-Type": "application/json; charset=utf-8",
        authorization: `Bearer ${token}`,
        appkey: appKey,
        appsecret: appSecret,
        tr_id: krTrId,
        custtype: "P",
      },
    });
    if (krRes.ok && krRes.json && krRes.json.rt_cd === "0") {
      const out1 = Array.isArray(krRes.json.output1) ? krRes.json.output1 : [];
      for (const r of out1) {
        const code = String(r.pdno || "").trim();
        const qty = toNum(r.hldg_qty);
        const avg = toNum(r.pchs_avg_pric);
        if (!code || !(qty > 0) || !(avg > 0)) continue;
        holdings.push({
          ticker: /^\d{6}$/.test(code) ? `${code}.KS` : code,
          name_kr: String(r.prdt_name || code).trim().slice(0, 50),
          qty,
          avg_price: avg,
          avg_currency: "KRW",
        });
      }
      const out2 = Array.isArray(krRes.json.output2) ? krRes.json.output2[0] : null;
      if (out2) cashKrw = Math.max(0, Math.round(toNum(out2.dnca_tot_amt)));
      notes.push(`국내 ${out1.length}건`);
    } else {
      notes.push("국내 조회 응답 없음");
    }
  }

  if (market === "all" || market === "us") {
    const usParams = new URLSearchParams({
      CANO: cano,
      ACNT_PRDT_CD: prdt,
      OVRS_EXCG_CD: "NASD",
      TR_CRCY_CD: "USD",
      CTX_AREA_FK200: "",
      CTX_AREA_NK200: "",
    });
    const usTrId = mode === "paper" ? "VTTS3012R" : "TTTS3012R";
    const usRes = await fetchJsonStrict(`${base}/uapi/overseas-stock/v1/trading/inquire-balance?${usParams.toString()}`, {
      method: "GET",
      headers: {
        "Content-Type": "application/json; charset=utf-8",
        authorization: `Bearer ${token}`,
        appkey: appKey,
        appsecret: appSecret,
        tr_id: usTrId,
        custtype: "P",
      },
    });
    if (usRes.ok && usRes.json && usRes.json.rt_cd === "0") {
      const out1 = Array.isArray(usRes.json.output1) ? usRes.json.output1 : [];
      for (const r of out1) {
        const sym = String(r.ovrs_pdno || "").trim().toUpperCase();
        const qty = toNum(r.ovrs_cblc_qty);
        const avg = toNum(r.pchs_avg_pric);
        if (!sym || !(qty > 0) || !(avg > 0)) continue;
        holdings.push({
          ticker: sym,
          name_kr: String(r.ovrs_item_name || sym).trim().slice(0, 50),
          qty,
          avg_price: avg,
          avg_currency: "USD",
        });
      }
      notes.push(`해외(US) ${out1.length}건`);
    } else {
      notes.push("해외 조회 응답 없음");
    }
  }

  return {
    status: "OK",
    broker: "kis",
    mode,
    read_only: true,
    holdings: holdings.slice(0, 30),
    cash_krw: cashKrw,
    note: `한투(${mode === "paper" ? "모의" : "실전"}) 조회전용 완료 · ${notes.join(" / ")} · 키 서버 미저장`,
  };
}

async function queryKiwoomReadOnly({ mode, appKey, appSecret }) {
  const base = mode === "paper"
    ? "https://mockapi.kiwoom.com"
    : "https://api.kiwoom.com";

  const tokRes = await fetchJsonStrict(`${base}/oauth2/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json;charset=UTF-8" },
    body: JSON.stringify({ grant_type: "client_credentials", appkey: appKey, secretkey: appSecret }),
  });
  const token = tokRes.json?.token || tokRes.json?.access_token;
  if (!tokRes.ok || !token) {
    const msg = tokRes.json?.return_msg || tokRes.json?.error_description || `인증 실패 (HTTP ${tokRes.status})`;
    return { status: "ERROR", error: `키움 인증 실패: ${String(msg).slice(0, 100)}` };
  }

  const balRes = await fetchJsonStrict(`${base}/api/dostk/acnt`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json;charset=UTF-8",
      authorization: `Bearer ${token}`,
      "api-id": "kt00018",
    },
    body: JSON.stringify({ qry_tp: "1", dmst_stex_tp: "KRX" }),
  });

  if (!balRes.ok || !balRes.json || (balRes.json.return_code !== undefined && Number(balRes.json.return_code) !== 0)) {
    const msg = balRes.json?.return_msg || `잔고 조회 실패 (HTTP ${balRes.status})`;
    return { status: "ERROR", error: `키움 조회 실패: ${String(msg).slice(0, 100)}` };
  }

  const rows = Array.isArray(balRes.json.acnt_evlt_remn_indv_tot) ? balRes.json.acnt_evlt_remn_indv_tot : [];
  const holdings = [];
  for (const r of rows) {
    const rawCode = String(r.stk_cd || "").replace(/^A/, "").trim();
    const qty = toNum(r.rmnd_qty);
    const avg = toNum(r.pur_pric);
    if (!rawCode || !(qty > 0) || !(avg > 0)) continue;
    holdings.push({
      ticker: /^\d{6}$/.test(rawCode) ? `${rawCode}.KS` : rawCode,
      name_kr: String(r.stk_nm || rawCode).trim().slice(0, 50),
      qty,
      avg_price: avg,
      avg_currency: "KRW",
    });
  }
  const cashKrw = Math.max(0, Math.round(toNum(balRes.json.d2_entra || balRes.json.prsm_dpst_aset_amt)));

  return {
    status: "OK",
    broker: "kiwoom",
    mode,
    read_only: true,
    holdings: holdings.slice(0, 30),
    cash_krw: cashKrw,
    note: `키움(${mode === "paper" ? "모의" : "실전"}) 조회전용 완료 · 국내 ${holdings.length}건 · 키 서버 미저장`,
  };
}

export default async function handler(req, res) {
  if (!applyCorsAndSecurityHeaders(req, res, "POST, OPTIONS", { strictOrigin: true })) {
    return res.status(403).json({ status: "ERROR", error: "허용되지 않은 출처(Origin)입니다." });
  }
  res.setHeader("Cache-Control", "no-store");
  if (req.method === "OPTIONS") return res.status(204).end();
  if (req.method !== "POST") return res.status(405).json({ status: "ERROR", error: "POST only" });
  if (!checkBrokerLimit(req)) {
    return res.status(429).json({ status: "ERROR", error: "요청이 너무 많습니다. 잠시 후 다시 시도해 주세요." });
  }

  try {
    const body = typeof req.body === "string" ? JSON.parse(req.body) : (req.body || {});
    const broker = String(body.broker || "").toLowerCase();
    const mode = body.mode === "paper" ? "paper" : "real";
    const market = ["all", "kr", "us"].includes(body.market) ? body.market : "all";
    const appKey = String(body.appKey || "").trim();
    const appSecret = String(body.appSecret || "").trim();

    if (!["kis", "kiwoom"].includes(broker)) {
      return res.status(400).json({ status: "ERROR", error: "지원하지 않는 증권사입니다. (한국투자·키움 지원 / 카카오페이·토스·은행·보험은 캡처/CSV 이용)" });
    }
    if (appKey.length < 10 || appSecret.length < 10) {
      return res.status(400).json({ status: "ERROR", error: "조회전용 App Key와 Secret Key를 정확히 입력해 주세요." });
    }

    const result = broker === "kis"
      ? await queryKisReadOnly({
          mode,
          appKey,
          appSecret,
          accountNo: body.accountNo,
          accountPrdtCd: body.accountPrdtCd,
          market,
        })
      : await queryKiwoomReadOnly({ mode, appKey, appSecret });

    return res.status(200).json(result);
  } catch (_) {
    return res.status(200).json({ status: "ERROR", error: "증권사 API 응답 시간 초과 또는 일시 오류입니다. 키/IP 허용 설정을 확인해 주세요." });
  }
}
