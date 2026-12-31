// --- 8. PATCH v3.0 SUPABASE GOOGLE AUTH + PRIVATE PORTFOLIO SANDBOX & AI COACH ---
let sbClient = null;
let sbUser = null;
const PF_LOCAL_KEY = 'qcc_portfolio_sandbox_v3';
let pfState = { target_amount: 0, cash_krw: 0, hedge_style: 'split', custom_strategy: '', holdings: [] };
let pfMetaSaveTimer = null;

const STYLE_LABELS = {
  conservative: '🛡️ 안정·배당형',
  split: '⚖️ 균형·분할매매형',
  inverse: '🚀 공격·성장형',
  cash: '💎 장기 적립·존버형',
  swing: '⚡ 단기 스윙·모멘텀형',
};

function escapeHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function loadLocalPortfolio() {
  try {
    const raw = JSON.parse(localStorage.getItem(PF_LOCAL_KEY) || 'null');
    if (raw && typeof raw === 'object') {
      pfState = {
        target_amount: Math.max(0, Number(raw.target_amount) || 0),
        cash_krw: Math.max(0, Number(raw.cash_krw) || 0),
        hedge_style: raw.hedge_style || 'split',
        custom_strategy: String(raw.custom_strategy || '').slice(0, 240),
        holdings: Array.isArray(raw.holdings) ? raw.holdings : [],
      };
    }
  } catch (e) {}
  applyPortfolioInputs();
  if (typeof loadWealthLedger === 'function') loadWealthLedger();
  if (typeof loadByokInputs === 'function') loadByokInputs();
}

function applyPortfolioInputs() {
  const tEl = document.getElementById('pfTarget');
  const cmEl = document.getElementById('pfCashMan');
  const hEl = document.getElementById('pfHedgeStyle');
  const cEl = document.getElementById('pfCustomStrategy');
  if (tEl) tEl.value = pfState.target_amount > 0 ? pfState.target_amount : '';
  if (cmEl) cmEl.value = (Number(pfState.cash_krw) > 0) ? Math.round(Number(pfState.cash_krw) / 10000) : '';
  if (hEl) hEl.value = pfState.hedge_style || 'split';
  if (cEl) cEl.value = pfState.custom_strategy || '';
}

async function persistPortfolio() {
  try { localStorage.setItem(PF_LOCAL_KEY, JSON.stringify(pfState)); } catch (e) {}
  const badge = document.getElementById('pfSyncBadge');
  if (sbClient && sbUser) {
    try {
      const { error } = await sbClient.from('user_portfolios').upsert({
        user_id: sbUser.id,
        target_amount: Number(pfState.target_amount) || 0,
        cash_krw: Math.max(0, Number(pfState.cash_krw) || 0),
        currency: 'KRW',
        hedge_style: pfState.hedge_style || 'split',
        custom_strategy: String(pfState.custom_strategy || '').slice(0, 240),
        holdings: pfState.holdings || [],
        watchlist: getWatchlist(),
        updated_at: new Date().toISOString(),
      }, { onConflict: 'user_id' });
      if (!error && badge) {
        badge.innerHTML = '☁️ <span class="up">구글 클라우드 저장 완료</span>';
      } else if (error && badge) {
        badge.innerHTML = '⚠️ 클라우드 저장 지연 (로컬 보관됨)';
      }
    } catch (e) {}
  }
}

async function syncFromSupabase() {
  if (!sbClient || !sbUser) return;
  const badge = document.getElementById('pfSyncBadge');
  try {
    const { data, error } = await sbClient
      .from('user_portfolios')
      .select('target_amount, cash_krw, hedge_style, custom_strategy, holdings, watchlist')
      .eq('user_id', sbUser.id)
      .maybeSingle();
    if (!error && data) {
      const prevPfSig = JSON.stringify(pfState);
      const prevWlSig = JSON.stringify(getWatchlist());
      pfState = {
        target_amount: Number(data.target_amount) || 5000,
        cash_krw: Math.max(0, Number(data.cash_krw) || 0),
        hedge_style: data.hedge_style || 'split',
        custom_strategy: String(data.custom_strategy || '').slice(0, 240),
        holdings: Array.isArray(data.holdings) ? data.holdings : [],
      };
      const pfChanged = JSON.stringify(pfState) !== prevPfSig;
      try { localStorage.setItem(PF_LOCAL_KEY, JSON.stringify(pfState)); } catch (e) {}
      if (Array.isArray(data.watchlist) && data.watchlist.length > 0) {
        const nextWl = data.watchlist.slice(0, 20);
        const wlChanged = JSON.stringify(nextWl) !== prevWlSig;
        try { localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(nextWl)); } catch (e) {}
        if (wlChanged || !(window._lazyDone && window._lazyDone.watchlist)) {
          if (window._lazyDone) window._lazyDone.watchlist = true;
          refreshWatchlist();
        }
      } else if (prevWlSig !== JSON.stringify(DEFAULT_WATCHLIST)) {
        persistPortfolio();
      }
      applyPortfolioInputs();
      if (badge) badge.innerHTML = '☁️ <span class="up">구글 계정 동기화 중</span>';
      if (pfChanged || !pfLastAnalyzed.length) {
        if (window._lazyDone) window._lazyDone.portfolio = true;
        refreshPortfolioSandbox();
      }
      await syncDrawingsFromSupabase();
    } else if (!error && !data && pfState.holdings.length > 0) {
      // Migrate existing local sandbox into cloud on first login
      await persistPortfolio();
      await syncDrawingsFromSupabase();
    } else if (!error && badge) {
      badge.innerHTML = '☁️ <span class="up">구글 계정 연결됨</span>';
      await syncDrawingsFromSupabase();
    }
  } catch (e) {}
}

function updateAuthUI(user) {
  sbUser = user || null;
  const btn = document.getElementById('authBtn');
  const badge = document.getElementById('pfSyncBadge');
  if (sbUser) {
    const shortId = (sbUser.email || '내 계정').split('@')[0].slice(0, 12);
    if (btn) btn.innerHTML = `🟢 ${shortId} · 로그아웃`;
    if (badge) badge.innerHTML = '☁️ <span class="up">구글 계정 동기화 중</span>';
  } else {
    if (btn) btn.innerHTML = '🔐 구글 로그인';
    if (badge) badge.innerHTML = '💾 로컬 저장 (구글 로그인 시 클라우드 동기화)';
  }
  updateDrawSyncBadge();
}

async function initSupabaseAuth() {
  if (typeof window.supabase === 'undefined') return;
  try {
    sbClient = window.supabase.createClient(SUPABASE_URL, SUPABASE_KEY);
    const { data } = await sbClient.auth.getSession();
    updateAuthUI(data && data.session ? data.session.user : null);
    if (sbUser) await syncFromSupabase();
    sbClient.auth.onAuthStateChange(async (_event, session) => {
      updateAuthUI(session ? session.user : null);
      if (session && session.user) await syncFromSupabase();
    });
  } catch (e) {}
}

async function handleAuthClick() {
  if (!sbClient) {
    alert('인증 모듈을 불러오는 중입니다. 잠시 후 다시 눌러주세요.');
    return;
  }
  if (sbUser) {
    if (confirm('로그아웃 하시겠습니까? (클라우드에 저장된 계좌는 안전하게 유지됩니다)')) {
      await sbClient.auth.signOut();
      updateAuthUI(null);
    }
    return;
  }
  try {
    const { error } = await sbClient.auth.signInWithOAuth({
      provider: 'google',
      options: { redirectTo: window.location.origin + window.location.pathname },
    });
    if (error) {
      alert('구글 로그인 연결 전입니다: ' + error.message);
    }
  } catch (e) {
    alert('구글 로그인 중 오류가 발생했습니다.');
  }
}

function savePortfolioMeta(refetch = false) {
  const tEl = document.getElementById('pfTarget');
  const cmEl = document.getElementById('pfCashMan');
  const hEl = document.getElementById('pfHedgeStyle');
  const cEl = document.getElementById('pfCustomStrategy');
  pfState.target_amount = Math.max(0, Number(tEl ? tEl.value : 5000) || 0);
  pfState.cash_krw = Math.max(0, Number(cmEl ? cmEl.value : 0) || 0) * 10000;
  pfState.hedge_style = hEl ? hEl.value : 'split';
  pfState.custom_strategy = cEl ? String(cEl.value || '').trim().slice(0, 240) : '';
  persistPortfolio();
  if (refetch || !pfLastAnalyzed.length) refreshPortfolioSandbox();
  else renderPortfolioTableAndAdvice();
}

function savePortfolioMetaDebounced() {
  const tEl = document.getElementById('pfTarget');
  const cmEl = document.getElementById('pfCashMan');
  const hEl = document.getElementById('pfHedgeStyle');
  const cEl = document.getElementById('pfCustomStrategy');
  pfState.target_amount = Math.max(0, Number(tEl ? tEl.value : 5000) || 0);
  pfState.cash_krw = Math.max(0, Number(cmEl ? cmEl.value : 0) || 0) * 10000;
  pfState.hedge_style = hEl ? hEl.value : 'split';
  pfState.custom_strategy = cEl ? String(cEl.value || '').trim().slice(0, 240) : '';
  if (pfLastAnalyzed.length) renderPortfolioTableAndAdvice();
  clearTimeout(pfMetaSaveTimer);
  pfMetaSaveTimer = setTimeout(() => persistPortfolio(), 450);
}

function addPortfolioHolding() {
  const tkInp = document.getElementById('pfAddTicker');
  const qtyInp = document.getElementById('pfAddQty');
  const avgInp = document.getElementById('pfAddAvg');
  const curSel = document.getElementById('pfAddCur');
  const rawName = (tkInp ? tkInp.value : '').trim();
  const normTk = normalizeTicker(rawName);
  const qty = Number(qtyInp ? qtyInp.value : 0);
  const avg = Number(avgInp ? avgInp.value : 0);
  const avgCur = (curSel ? curSel.value : 'KRW').toUpperCase();
  if (!normTk || !(qty > 0) || !(avg > 0)) {
    alert('종목명(예: QQQ, NVDA, 삼성전자), 수량, 평단가를 모두 입력해 주세요.');
    return;
  }
  const item = { ticker: normTk, name_kr: rawName !== normTk ? rawName : '', qty, avg_price: avg, avg_currency: avgCur };
  const idx = pfState.holdings.findIndex(h => h.ticker === normTk);
  if (idx >= 0) {
    if (pfState.holdings[idx].thesis) item.thesis = String(pfState.holdings[idx].thesis).slice(0, 140);
    pfState.holdings[idx] = item;
  } else if (pfState.holdings.length < 30) {
    pfState.holdings.push(item);
  }
  if (tkInp) tkInp.value = '';
  if (qtyInp) qtyInp.value = '';
  if (avgInp) avgInp.value = '';
  persistPortfolio();
  refreshPortfolioSandbox();
}

let pfDisplayCurrency = localStorage.getItem('qcc_pf_disp_cur') || 'KRW';
let pfSortKey = localStorage.getItem('qcc_pf_sort_key') || 'val';
let pfSortDir = localStorage.getItem('qcc_pf_sort_dir') || 'desc';
let pfLastAnalyzed = [];

function sortPortfolioBy(key) {
  if (pfSortKey === key) {
    pfSortDir = (pfSortDir === 'desc') ? 'asc' : 'desc';
  } else {
    pfSortKey = key;
    pfSortDir = (key === 'name') ? 'asc' : 'desc';
  }
  try {
    localStorage.setItem('qcc_pf_sort_key', pfSortKey);
    localStorage.setItem('qcc_pf_sort_dir', pfSortDir);
  } catch (e) {}
  renderPortfolioTableAndAdvice();
}

function updatePfSortIcons() {
  ['name', 'qty', 'price', 'pnl', 'val', 'risk'].forEach(k => {
    const el = document.getElementById('pfSort_' + k);
    if (!el) return;
    if (k === pfSortKey) el.innerHTML = pfSortDir === 'asc' ? '<span class="up">▲</span>' : '<span class="dn">▼</span>';
    else el.textContent = '⇅';
  });
}

function setPfDisplayCurrency(cur, btnEl) {
  pfDisplayCurrency = (cur === 'USD') ? 'USD' : 'KRW';
  try { localStorage.setItem('qcc_pf_disp_cur', pfDisplayCurrency); } catch (e) {}
  document.querySelectorAll('#pfCurToggle .tf-btn').forEach(b => {
    b.classList.toggle('active', b.dataset.cur === pfDisplayCurrency);
  });
  if (pfLastAnalyzed.length) renderPortfolioTableAndAdvice();
  else refreshPortfolioSandbox();
}

function removePortfolioHolding(tk) {
  pfState.holdings = pfState.holdings.filter(h => h.ticker !== tk);
  persistPortfolio();
  refreshPortfolioSandbox();
}

// --- 8B. PATCH v3.1 ACCOUNT SCREENSHOT AI AUTO-IMPORTER (GEMINI VISION + LOCAL OCR FALLBACK) ---
let scannedCandidates = [];
let scannedCashItems = [];
let scannedInsuranceItems = [];
let scannedByokCashKrw = null;

function compressImageToBase64(file, maxW = 1280, maxH = 2200, quality = 0.88) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const scale = Math.min(1, maxW / Math.max(img.width, 1), maxH / Math.max(img.height, 1));
        const w = Math.round(img.width * scale);
        const h = Math.round(img.height * scale);
        const canvas = document.createElement('canvas');
        canvas.width = w;
        canvas.height = h;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(img, 0, 0, w, h);
        const dataUrl = canvas.toDataURL('image/jpeg', quality);
        resolve(dataUrl.split(',')[1]);
      };
      img.onerror = reject;
      img.src = reader.result;
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

function renderScanPreview(list, engineLabel, extra = {}) {
  scannedCandidates = list || [];
  scannedCashItems = Array.isArray(extra.cash_items) ? extra.cash_items : [];
  scannedInsuranceItems = Array.isArray(extra.insurance_items) ? extra.insurance_items : [];
  scannedByokCashKrw = (typeof extra.byok_cash_krw === 'number' && extra.byok_cash_krw > 0) ? Math.round(extra.byok_cash_krw) : null;
  const box = document.getElementById('pfScanPreview');
  if (!box) return;
  if (!scannedCandidates.length && !scannedCashItems.length && !scannedInsuranceItems.length && !scannedByokCashKrw) {
    box.style.display = 'block';
    box.innerHTML = `<div class="subcard" style="border-color:rgba(239,83,80,0.4);"><span class="dn">⚠️ 인식된 종목·현금·보험 항목이 없습니다.</span> <span class="muted">글자가 잘 보이도록 보유 화면을 캡처하거나 CSV 형식을 확인해 주세요.</span></div>`;
    return;
  }
  const rowsHtml = scannedCandidates.map((it, idx) => {
    const cur = (it.avg_currency || it.currency || 'KRW').toUpperCase() === 'USD' ? 'USD' : 'KRW';
    return `
    <tr>
      <td><input type="checkbox" id="scChk_${idx}" checked></td>
      <td><input id="scTk_${idx}" value="${escapeHtml(normalizeTicker(it.ticker || it.name_kr || ''))}" style="width:102px;padding:5px 7px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.5px;"></td>
      <td><input id="scQty_${idx}" type="number" step="any" value="${it.qty}" style="width:76px;padding:5px 7px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.5px;"></td>
      <td><input id="scAvg_${idx}" type="number" step="any" value="${it.avg_price}" style="width:98px;padding:5px 7px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12.5px;"></td>
      <td><select id="scCur_${idx}" style="padding:5px 6px;border-radius:6px;border:1px solid var(--border-strong);background:var(--bg);color:var(--text);font-size:12px;"><option value="KRW" ${cur==='KRW'?'selected':''}>원(KRW)</option><option value="USD" ${cur==='USD'?'selected':''}>달러($)</option></select></td>
      <td class="muted" style="font-size:11.5px;">${escapeHtml(it.name_kr || '')}</td>
    </tr>`;
  }).join('');
  const extraParts = [];
  if (scannedByokCashKrw) extraParts.push(`💵 예수금 <b>${scannedByokCashKrw.toLocaleString('ko-KR')}원</b> 함께 반영 예정`);
  if (scannedCashItems.length) extraParts.push(`💵 현금·예적금 <b>${scannedCashItems.length}건</b> 감지 (${scannedCashItems.map(c => `${escapeHtml(c.label)} ${Math.round(c.amount_krw/10000).toLocaleString()}만`).join(', ')})`);
  if (scannedInsuranceItems.length) extraParts.push(`🛡️ 보험 <b>${scannedInsuranceItems.length}건</b> 감지 (${scannedInsuranceItems.map(x => `${escapeHtml(x.name)}`).join(', ')})`);
  const extraHtml = extraParts.length ? `<div class="muted" style="font-size:11.5px;margin-top:6px;padding:6px 9px;border-radius:6px;background:var(--surface);border:1px solid var(--border);">${extraParts.join('<br>')}</div>` : '';
  const summaryCnt = `${scannedCandidates.length}종목${scannedCashItems.length ? ` · 현금 ${scannedCashItems.length}` : ''}${scannedInsuranceItems.length ? ` · 보험 ${scannedInsuranceItems.length}` : ''}`;
  box.style.display = 'block';
  box.innerHTML = `
    <div class="subcard" style="border-color:var(--up-bd);">
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
        <b style="font-size:13.5px;color:var(--text);">✨ ${summaryCnt} 인식 완료 <span class="pill" style="font-size:11px;margin-left:4px;">${escapeHtml(engineLabel)}</span></b>
        <div style="display:flex;gap:6px;">
          <button class="btn" style="padding:5px 12px;font-size:12.5px;" onclick="applyScannedHoldings()">✅ 선택 항목 한 번에 등록</button>
          <button class="btn dark" style="padding:5px 10px;font-size:12px;" onclick="document.getElementById('pfScanPreview').style.display='none'">닫기</button>
        </div>
      </div>
      ${scannedCandidates.length ? `<div class="muted" style="font-size:11.5px;margin-bottom:8px;">티커·수량·평단가·통화(원/$)를 1초 확인한 뒤 <b>[한 번에 등록]</b>을 눌러주세요. (이전 상태와 자동 Diff 비교)</div>
      <div class="tbl-wrap"><table>
        <tr><th>선택</th><th>티커</th><th>수량(주)</th><th>평단가</th><th>평단 통화</th><th>인식 종목명</th></tr>
        ${rowsHtml}
      </table></div>` : ''}
      ${extraHtml}
    </div>
  `;
}

function applyScannedHoldings() {
  if (typeof captureWealthSnapshot === 'function' && (pfState.holdings.length || (wealthLedger.cash_accounts && wealthLedger.cash_accounts.length)) && !(wealthLedger.snapshots && wealthLedger.snapshots.length)) {
    captureWealthSnapshot(true);
  }
  let added = 0;
  for (let i = 0; i < scannedCandidates.length; i++) {
    const chk = document.getElementById('scChk_' + i);
    if (!chk || !chk.checked) continue;
    const tk = normalizeTicker((document.getElementById('scTk_' + i)?.value || '').trim());
    const qty = Number(document.getElementById('scQty_' + i)?.value || 0);
    const avg = Number(document.getElementById('scAvg_' + i)?.value || 0);
    const avgCur = (document.getElementById('scCur_' + i)?.value || 'KRW').toUpperCase();
    const nameKr = (scannedCandidates[i] && scannedCandidates[i].name_kr) ? String(scannedCandidates[i].name_kr) : '';
    if (!tk || !(qty > 0) || !(avg > 0)) continue;
    const item = { ticker: tk, name_kr: nameKr, qty, avg_price: avg, avg_currency: avgCur };
    const idx = pfState.holdings.findIndex(h => h.ticker === tk);
    if (idx >= 0) {
      if (pfState.holdings[idx].thesis) item.thesis = String(pfState.holdings[idx].thesis).slice(0, 140);
      pfState.holdings[idx] = item;
    } else if (pfState.holdings.length < 30) pfState.holdings.push(item);
    added++;
  }
  let extraApplied = false;
  if (scannedByokCashKrw && scannedByokCashKrw > 0) {
    pfState.cash_krw = scannedByokCashKrw;
    const cmEl = document.getElementById('pfCashMan');
    if (cmEl) cmEl.value = Math.round(scannedByokCashKrw / 10000);
    extraApplied = true;
  }
  if (scannedCashItems.length && typeof wealthLedger === 'object') {
    for (const c of scannedCashItems) {
      const idx = wealthLedger.cash_accounts.findIndex(x => x.label === c.label);
      if (idx >= 0) wealthLedger.cash_accounts[idx].amount_krw = c.amount_krw;
      else if (wealthLedger.cash_accounts.length < 20) wealthLedger.cash_accounts.push({ label: c.label, amount_krw: c.amount_krw });
    }
    const totCash = wealthLedger.cash_accounts.reduce((a, b) => a + (Number(b.amount_krw) || 0), 0);
    if (totCash > 0) {
      pfState.cash_krw = Math.round(totCash);
      const cmEl = document.getElementById('pfCashMan');
      if (cmEl) cmEl.value = Math.round(totCash / 10000);
    }
    saveWealthLedger();
    extraApplied = true;
  }
  if (scannedInsuranceItems.length && typeof wealthLedger === 'object') {
    for (const ins of scannedInsuranceItems) {
      const idx = wealthLedger.insurances.findIndex(x => x.name === ins.name);
      if (idx >= 0) wealthLedger.insurances[idx] = { ...ins };
      else if (wealthLedger.insurances.length < 20) wealthLedger.insurances.push({ ...ins });
    }
    saveWealthLedger();
    extraApplied = true;
  }
  scannedCashItems = [];
  scannedInsuranceItems = [];
  scannedByokCashKrw = null;
  const box = document.getElementById('pfScanPreview');
  if (box) box.style.display = 'none';
  if (added > 0 || extraApplied) {
    if (typeof captureWealthSnapshot === 'function') captureWealthSnapshot(true);
    persistPortfolio();
    refreshPortfolioSandbox();
    if (typeof renderWealthSummary === 'function') renderWealthSummary();
    if (typeof renderDiffAndJournal === 'function') renderDiffAndJournal();
  }
}

function handleScreenshotDrop(e) {
  e.preventDefault();
  const dz = document.getElementById('pfDropZone');
  if (dz) dz.style.borderColor = 'var(--border-strong)';
  const files = Array.from((e.dataTransfer && e.dataTransfer.files) || []);
  if (!files.length) return;
  const csvFile = files.find(f => /\.(csv|txt)$/i.test(String(f.name || '')) || /csv|text\/plain/i.test(String(f.type || '')));
  if (csvFile) {
    handlePortfolioCsvFile(csvFile);
    return;
  }
  handleScreenshotFiles(files);
}

async function handleScreenshotFile(file) {
  return handleScreenshotFiles([file]);
}

async function handleScreenshotFiles(fileList) {
  const imgs = Array.from(fileList || []).filter(f => f && f.type && f.type.startsWith('image/')).slice(0, 5);
  if (!imgs.length) {
    alert('이미지 파일(PNG, JPG, WebP)을 최대 5장까지 올려주세요!');
    return;
  }
  const st = document.getElementById('pfScanStatus');
  if (st) st.innerHTML = `⏳ <b>AI가 계좌 스크린샷 ${imgs.length}장을 한 번에 분석 중입니다...</b> (토큰 절약 배치, 분석 후 즉시 폐기)`;
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const maxW = imgs.length > 1 ? 1080 : 1280;
    const quality = imgs.length > 1 ? 0.82 : 0.88;
    const encoded = await Promise.all(imgs.map(file => compressImageToBase64(file, maxW, 2200, quality)));
    const totalLen = encoded.reduce((acc, s) => acc + s.length, 0);

    let usedEngine = 'Gemini Vision';
    const errors = [];
    let results = [];
    let cashMerged = [];
    let insMerged = [];

    if (totalLen <= 3_500_000) {
      // v3.7.2: Single batch request sends system prompt once (~70% token & ~80% RPM savings)
      const r = await fetch(`${base}/api/parse-screenshot`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ images: encoded.map(b64 => ({ imageBase64: b64, mimeType: 'image/jpeg' })) }),
      });
      if (!r.ok) {
        errors.push('HTTP ' + r.status);
      } else {
        const j = await r.json();
        if (j && j.status === 'OK') {
          if (j.model) usedEngine = `Gemini Vision (${j.model} · 1회 배치)`;
          results = [j.holdings || []];
          if (Array.isArray(j.cash_items)) cashMerged.push(...j.cash_items);
          if (Array.isArray(j.insurance_items)) insMerged.push(...j.insurance_items);
        } else {
          errors.push((j && j.error) ? j.error : '인식 실패');
        }
      }
    } else {
      results = await Promise.all(encoded.map(async (b64) => {
        const r = await fetch(`${base}/api/parse-screenshot`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ imageBase64: b64, mimeType: 'image/jpeg' }),
        });
        if (!r.ok) { errors.push('HTTP ' + r.status); return []; }
        const j = await r.json();
        if (j && j.status === 'OK') {
          if (j.model) usedEngine = `Gemini Vision (${j.model})`;
          if (Array.isArray(j.cash_items)) cashMerged.push(...j.cash_items);
          if (Array.isArray(j.insurance_items)) insMerged.push(...j.insurance_items);
          return j.holdings || [];
        }
        errors.push((j && j.error) ? j.error : '인식 실패');
        return [];
      }));
    }

    const mergedMap = new Map();
    for (const arr of results) {
      for (const h of arr) {
        const key = normalizeTicker(h.ticker || h.name_kr || '');
        if (!key) continue;
        if (!mergedMap.has(key)) mergedMap.set(key, { ...h, ticker: key });
      }
    }
    const merged = Array.from(mergedMap.values());
    if (!merged.length && !cashMerged.length && !insMerged.length && errors.length) {
      if (st) st.innerHTML = `<span class="dn">⚠️ Gemini Vision 인식 실패 (${escapeHtml(errors[0])}) — 잠시 후 다시 시도해 주세요.</span>`;
      return;
    }
    renderScanPreview(merged, `${usedEngine} · ${imgs.length}장 병합`, { cash_items: cashMerged, insurance_items: insMerged });
    if (st) st.innerHTML = `✅ <b>${escapeHtml(usedEngine)}</b> ${imgs.length}장 분석 완료 (종목 ${merged.length} · 현금 ${cashMerged.length} · 보험 ${insMerged.length})! 확인 후 등록하세요.`;
  } catch (err) {
    if (st) st.innerHTML = '<span class="dn">⚠️ 이미지 분석 중 오류가 발생했습니다. 다시 시도해 주세요.</span>';
  }
}

// Allow Ctrl+V paste of a brokerage screenshot while on Part 5!
document.addEventListener('paste', (e) => {
  const p5 = document.querySelector('.tab-panel[data-tab="part5"]');
  if (!p5 || !p5.classList.contains('active')) return;
  const items = (e.clipboardData && e.clipboardData.items) || [];
  for (const it of items) {
    if (it.type && it.type.startsWith('image/')) {
      const f = it.getAsFile();
      if (f) { handleScreenshotFile(f); break; }
    }
  }
});

async function refreshPortfolioSandbox() {
  const tbody = document.getElementById('pfBody');
  const goalEl = document.getElementById('pfGoalBar');
  const advEl = document.getElementById('pfAiAdvice');
  const fxEl = document.getElementById('pfFxNote');
  if (!tbody || !advEl) return;

  if (!pfState.holdings || pfState.holdings.length === 0) {
    tbody.innerHTML = '<tr><td colspan="6" class="muted" style="text-align:center;">아직 등록된 종목이 없습니다. 위 입력창에서 내 보유 종목을 추가해 보세요!</td></tr>';
    if (goalEl) goalEl.innerHTML = '';
    advEl.innerHTML = '<span class="muted">🤖 종목을 1개 이상 추가하시면 오늘 시장 상황과 내 보유 종목 차트를 결합해 맞춤 AI 조언을 만들어 드립니다.</span>';
    renderPortfolioXray([], 0, window._lastUsdKrw || 1340);
    return;
  }

  tbody.innerHTML = `<tr><td colspan="6" class="muted" style="text-align:center;">⏳ ${pfState.holdings.length}개 보유 종목 실시간 시세 &amp; AI 차트 진단 중...</td></tr>`;

  // Fetch REAL live USD/KRW FX rate using 1mo range (avoids <=10 timestamp rejection!)
  let usdKrw = 1340;
  let fxLiveOk = false;
  try {
    const fxLive = await fetchLiveYahooChart('KRW=X', '1mo', '1d');
    if (fxLive && fxLive.res && fxLive.res.meta && Number.isFinite(fxLive.res.meta.regularMarketPrice)) {
      usdKrw = Number(fxLive.res.meta.regularMarketPrice);
      fxLiveOk = true;
    }
  } catch (e) {}
  window._lastUsdKrw = usdKrw;
  if (fxEl) fxEl.innerHTML = `💱 적용 환율: <b>1달러 = ${usdKrw.toLocaleString('ko-KR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}원</b> (${fxLiveOk ? 'Yahoo 실시간' : '기본값'}) · 개인정보 수집 없음`;

  const analyzed = await Promise.all(pfState.holdings.map(async (h) => {
    try {
      const live = await fetchLiveYahooChart(h.ticker, '1y', '1d');
      if (!live) return { ...h, error: '시세 조회 실패' };
      const cd = parseYahooToChartData(live.res, live.resolvedTicker);
      if (!cd.candles || cd.candles.length < 20) return { ...h, error: '데이터 부족' };
      const closes = cd.candles.map(x => x.close);
      const nowP = (live.res.meta && Number.isFinite(live.res.meta.regularMarketPrice))
        ? Number(live.res.meta.regularMarketPrice)
        : closes[closes.length - 1];
      const yhName = (live.res.meta && (live.res.meta.shortName || live.res.meta.longName)) || '';
      const rsi14 = calcRSI(closes, 14);
      const ma20 = closes.slice(-20).reduce((a, b) => a + b, 0) / 20;
      const ma200Arr = closes.slice(-Math.min(200, closes.length));
      const ma200 = ma200Arr.reduce((a, b) => a + b, 0) / ma200Arr.length;
      const isKR = (cd.ticker || h.ticker).endsWith('.KS') || (cd.ticker || h.ticker).endsWith('.KQ');
      // Auto-detect KRW avg_price for US stocks (e.g. Toss Securities KRW display mode!)
      let avgIsKrw = isKR || (String(h.avg_currency || '').toUpperCase() === 'KRW');
      if (!avgIsKrw && !isKR && h.avg_price > nowP * 20) {
        avgIsKrw = true;
      }
      const nowP_krw = isKR ? nowP : (nowP * usdKrw);
      const avgP_krw = avgIsKrw ? h.avg_price : (h.avg_price * usdKrw);
      const pnlPct = avgP_krw > 0 ? ((nowP_krw / avgP_krw) - 1) * 100 : 0;
      const valKrw = nowP_krw * h.qty;
      const costKrw = avgP_krw * h.qty;
      const pnlKrw = valKrw - costKrw;
      const atr14 = calcATR14(cd.candles, 0.04);
      const supportPrice = Math.max(nowP * 0.05, nowP - 1.5 * atr14);
      // v3.7 (#74): 20-day annualized realized volatility for Itô volatility drag calculation
      const logRets = [];
      for (let i = Math.max(1, closes.length - 20); i < closes.length; i++) {
        if (closes[i] > 0 && closes[i - 1] > 0) logRets.push(Math.log(closes[i] / closes[i - 1]));
      }
      let rv20 = 0;
      if (logRets.length >= 5) {
        const meanR = logRets.reduce((a, b) => a + b, 0) / logRets.length;
        const varR = logRets.reduce((a, b) => a + (b - meanR) * (b - meanR), 0) / Math.max(1, logRets.length - 1);
        rv20 = Math.sqrt(Math.max(0, varR) * 252);
      }
      const isLev = /(2X|3X|TQQQ|SQQQ|SOXL|SOXS|QLD|QID|SNXX|NVDL|TSLL|CONL|UPRO|SPXL|레버리지|인버스)/i.test((h.ticker || '') + ' ' + (h.name_kr || '') + ' ' + yhName);
      let risk = 50;
      if (nowP < ma200) risk += 15; else risk -= 12;
      if (nowP < ma20) risk += 10; else risk -= 8;
      if (rsi14 <= 32) risk -= 22; else if (rsi14 >= 70) risk += 12;
      risk = Math.max(15, Math.min(85, Math.round(risk)));
      // Reuse fetched live OHLCV for Watchlist Signal Radar (zero duplicate fetches!)
      try {
        const radarRow = analyzeYahooForWatchlist(live.res, live.resolvedTicker);
        if (radarRow && !radarRow.error) {
          radarRow.name_kr = h.name_kr || yhName || '';
          if (window._signalRadarCache) {
            window._signalRadarCache.set(h.ticker, radarRow);
            if (radarRow.ticker && radarRow.ticker !== h.ticker) window._signalRadarCache.set(radarRow.ticker, radarRow);
          }
        }
      } catch (_re) {}
      return { ...h, resolved: cd.ticker || h.ticker, yhName, isKR, avgIsKrw, nowP, nowP_krw, rsi14, ma20, ma200, atr14, rv20, supportPrice, isLev, pnlPct, valKrw, costKrw, pnlKrw, risk };
    } catch (e) {
      return { ...h, error: '조회 오류' };
    }
  }));

  pfLastAnalyzed = analyzed;
  renderPortfolioTableAndAdvice();
  renderRrReviewBoard(false);
  if (typeof renderSignalRadar === 'function') renderSignalRadar();
}

function renderPortfolioTableAndAdvice() {
  const tbody = document.getElementById('pfBody');
  const goalEl = document.getElementById('pfGoalBar');
  const advEl = document.getElementById('pfAiAdvice');
  if (!tbody || !advEl) return;
  updatePfSortIcons();

  const usdKrw = window._lastUsdKrw || 1340;
  const dir = pfSortDir === 'asc' ? 1 : -1;
  const getDispPlain = (it) => {
    const cleanTk = (it.ticker || '').replace(/\.(KS|KQ)$/, '');
    if (it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk) return it.name_kr;
    if (TICKER_LABELS[it.ticker]) return TICKER_LABELS[it.ticker];
    return it.yhName || it.ticker || '';
  };
  const sorted = [...pfLastAnalyzed].sort((a, b) => {
    if (a.error && !b.error) return 1;
    if (!a.error && b.error) return -1;
    if (a.error && b.error) return 0;
    if (pfSortKey === 'name') return getDispPlain(a).localeCompare(getDispPlain(b), 'ko') * dir;
    if (pfSortKey === 'qty') return ((a.qty || 0) - (b.qty || 0)) * dir;
    if (pfSortKey === 'price') return ((a.nowP_krw || 0) - (b.nowP_krw || 0)) * dir;
    if (pfSortKey === 'pnl') return ((a.pnlPct || 0) - (b.pnlPct || 0)) * dir;
    if (pfSortKey === 'risk') return ((a.risk || 0) - (b.risk || 0)) * dir;
    return ((a.valKrw || 0) - (b.valKrw || 0)) * dir;
  });

  let totalValKrw = 0, totalCostKrw = 0, levValKrw = 0;
  const adviceLines = [];
  const style = pfState.hedge_style || 'split';
  const styleLabel = STYLE_LABELS[style] || STYLE_LABELS.split;
  const customMemo = String(pfState.custom_strategy || '').trim();

  const highRatePressure = /(고금리|긴축|매파)/.test(String(BRAIN_CTX.macro_regime || '') + ' ' + String(BRAIN_CTX.macro_verdict || '') + ' ' + (BRAIN_CTX.reflection_lessons || []).join(' '));
  tbody.innerHTML = sorted.map(it => {
    const cleanTk = it.ticker.replace(/\.(KS|KQ)$/, '');
    const rawBaseName = (it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk)
      ? it.name_kr
      : (TICKER_LABELS[it.ticker] || it.yhName || cleanTk);
    const adviceName = String(rawBaseName || cleanTk).replace(/\s*\([^)]+\)$/, '').trim() || cleanTk;
    const disp = (adviceName.toUpperCase() !== cleanTk.toUpperCase())
      ? `${adviceName} <span class="muted" style="font-size:11px;">(${cleanTk})</span>`
      : cleanTk;
    const safeSym = String(it.resolved || it.ticker || '').replace(/'/g, '');
    const chip = `<button type="button" class="pf-stock-chip" onmouseenter="scheduleRrPopup('${safeSym}')" onmouseleave="cancelRrHoverTimer()" onclick="openRrPopup('${safeSym}', true)">📈 ${escapeHtml(adviceName)}</button>`;
    if (it.error) {
      return `<tr><td><b>${disp}</b></td><td colspan="4" class="dn">${it.error}</td><td><button class="btn dark" style="padding:4px 8px;" onclick="removePortfolioHolding('${it.ticker}')">✕</button></td></tr>`;
    }
    totalValKrw += it.valKrw;
    totalCostKrw += it.costKrw;
    if (it.isLev) levValKrw += it.valKrw;
    const showUsd = (pfDisplayCurrency === 'USD') && !it.isKR;
    const avgP_krw = it.avgIsKrw ? it.avg_price : (it.avg_price * usdKrw);
    const avgP_usd = it.avgIsKrw ? (it.avg_price / usdKrw) : it.avg_price;
    const fmtKrw = n => Math.round(n).toLocaleString('ko-KR') + '원';
    const fmtUsd = (n, maxD = 2) => '$' + Number(n).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: maxD });
    const avgDisp = showUsd ? fmtUsd(avgP_usd, 2) : fmtKrw(avgP_krw);
    const nowMainDisp = it.isKR ? fmtKrw(it.nowP) : (showUsd ? fmtUsd(it.nowP, 4) : fmtKrw(it.nowP_krw));
    const nowSubDisp = !it.isKR ? (showUsd ? fmtKrw(it.nowP_krw) : fmtUsd(it.nowP, 4)) : '';
    const pnlCls = it.pnlPct >= 0 ? 'up' : 'dn';
    const exactValStr = showUsd ? fmtUsd(it.valKrw / usdKrw, 2) : fmtKrw(it.valKrw);
    const exactPnlStr = showUsd
      ? (it.pnlKrw >= 0 ? '+' : '-') + fmtUsd(Math.abs(it.pnlKrw) / usdKrw, 2)
      : (it.pnlKrw >= 0 ? '+' : '') + fmtKrw(it.pnlKrw);
    const valMan = Math.round(it.valKrw / 10000);
    const fmtP = p => it.isKR ? fmtKrw(p) : fmtUsd(p, 2);
    const pnlStr = `${it.pnlPct >= 0 ? '+' : ''}${it.pnlPct.toFixed(1)}%`;
    const trim25 = Math.max(1, Math.round(it.qty * 0.25));
    const trim15 = Math.max(1, Math.round(it.qty * 0.15));
    const supTxt = fmtP(it.supportPrice || it.nowP * 0.92);
    const ma20Txt = fmtP(it.ma20);
    const invName = it.isKR ? 'KODEX 인버스(1배)' : 'PSQ/SH(1배 인버스)';
    let stTag = '<span class="tag-neu">● 중립 보유</span>';
    if (it.pnlPct <= -70) {
      stTag = '<span class="tag-dn">🚨 심층 손실(물타기금지)</span>';
      if (it.isLev) {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 레버리지 음의 복리가 누적된 극심한 손실 구간 → 추가 물타기 엄금! 지금 1~2주 분할 매매는 실익이 적으므로, 잔여 평가액(<b>${exactValStr}</b>) 정리·교체 여부만 냉정히 결정하세요.`);
      } else {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 깊은 손실 구간 → 지금 성급한 추가 물타기 금지! 20일선(<b>${ma20Txt}</b>) 종가 안착·실적 반등 확인 전까지 관망하며 신규 자금은 다른 주도주로 분산하세요.`);
      }
    } else if (it.rsi14 >= 70) {
      if (it.pnlPct >= 5) {
        stTag = '<span class="tag-neu">🔥 단기 과열(익절검토)</span>';
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): RSI <b>${it.rsi14}</b> 단기 과열 + 수익 구간 → <b>${trim15}주(약 15~20%)</b> 분할 익절로 수익 확정·현금 확보 유리.`);
      } else if (it.pnlPct >= -5) {
        stTag = '<span class="tag-neu">🔥 단기 과열(본전권)</span>';
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): RSI <b>${it.rsi14}</b> 단기 과열권에서 본전 부근 도달 → 단기 숨고르기 대비 <b>${trim15}주</b> 소량 비중 축소 또는 20일선(<b>${ma20Txt}</b>) 이탈 방어선 설정.`);
      } else {
        stTag = '<span class="tag-neu">🔥 반등 과열(추격금지)</span>';
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 손실 중이나 최근 단기 급반등으로 RSI <b>${it.rsi14}</b> 과열권${highRatePressure && it.isLev ? ' (고금리·매파 경계 구간)' : ''} → 지금 추가 물타기(추격 매수) 금지! 단기 되밀림이 나올 수 있으니 20일선(<b>${ma20Txt}</b>) 지지 확인을 기다리거나, 비중이 부담스럽다면 반등 틈타 <b>${trim15}주</b>만 리스크 축소 고려.`);
      }
    } else if (it.rsi14 <= 33) {
      stTag = '<span class="tag-up">🛡️ 과매도(투매금지)</span>';
      if (it.pnlPct >= 0) {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 수익 유지 중이나 RSI <b>${it.rsi14}</b> 단기 급락 과매도 → 공포 투매보다 20일선(<b>${ma20Txt}</b>) 반등 회복 여부 관찰.`);
      } else {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): RSI <b>${it.rsi14}</b> 과매도 바닥권 → 지금 손절하면 최저점 투매 위험! 추가 물타기 없이 20일선(<b>${ma20Txt}</b>) 기술적 반등 대기.`);
      }
    } else if (it.risk >= 60) {
      stTag = `<span class="tag-dn">⚡ 하락경계 (${it.risk}%)</span>`;
      if (it.pnlPct >= 5) {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 수익 중이나 20일선(<b>${ma20Txt}</b>) 아래 하락 전환 경계 → 수익 보존을 위해 <b>${trim25}주(약 25%)</b> 분할 익절 후 재진입 대기 참고.`);
      } else if (it.isLev && it.pnlPct <= -35) {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 레버리지 상품 깊은 손실 + 20일선(<b>${ma20Txt}</b>) 아래 약세 → 횡보만 해도 가치가 녹는 구조입니다. 물타기 중단, 반등 시마다 <b>${trim25}주</b>씩 현금·현물로 단계 전환 점검.`);
      } else if (style === 'conservative') {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 20일선(<b>${ma20Txt}</b>) 아래 약세 → <b>안정·배당형</b> 기준 추가 매수 중단, 변동성 부담이 크면 반등 시 <b>${trim25}주(약 25%)</b> 현금·배당(SCHD 등)으로 전환 고려.`);
      } else if (style === 'swing') {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 20일선(<b>${ma20Txt}</b>) 이탈 약세 → <b>단기 스윙형</b> 기준 추세 훼손 경계! <b>${supTxt}</b> 지지 실패 시 <b>${trim25}주</b> 우선 정리해 주도주로 자금 회전 고려.`);
      } else if (style === 'split') {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 20일선(<b>${ma20Txt}</b>) 아래 약세 → <b>균형·분할매매형</b> 기준 <b>${trim25}주(약 25%)</b>만 유동화해 지지선(<b>${supTxt}</b>) 재매수·평단 개선 여력 확보.`);
      } else if (style === 'inverse') {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 20일선(<b>${ma20Txt}</b>) 아래 약세 → <b>공격·성장형</b> 기준 현물 유지 + 평가액 25%(약 <b>${Math.round(valMan*0.25).toLocaleString()}만 원</b>) <b>${invName}</b> 단기 헷지.`);
      } else {
        adviceLines.push(`• ${chip} (손익 <span class="${pnlCls}">${pnlStr}</span>): 20일선(<b>${ma20Txt}</b>) 아래 약세 → <b>장기 적립형</b> 기준 성급한 물타기 중단, 20일선(<b>${ma20Txt}</b>) 종가 회복 전까지 신규 현금만 분할 대기.`);
      }
    } else if (it.nowP >= it.ma20 && it.nowP >= it.ma200) {
      stTag = '<span class="tag-up">▲ 추세 건강</span>';
    }
    const safeRawTk = String(it.ticker || '').replace(/'/g, '');
    const savedThesis = String(it.thesis || '').trim();
    const thesisPillHtml = savedThesis
      ? `<div class="pf-thesis-tag" title="${escapeHtml(savedThesis)}">📝 ${escapeHtml(savedThesis)}</div>`
      : '';
    return `
      <tr class="w-row">
        <td style="cursor:pointer;" onclick="switchTab('part3'); loadChart('${it.resolved}')"><b style="color:#38bdf8;text-decoration:underline;">${disp}</b></td>
        <td class="nw">${it.qty}주<br><span class="muted">평단 ${avgDisp}</span></td>
        <td class="nw"><b>${nowMainDisp}</b>${nowSubDisp ? `<br><span class="muted" style="font-size:11px;">${nowSubDisp}</span>` : ''}</td>
        <td class="nw"><span class="${pnlCls}">${it.pnlPct >= 0 ? '▲ +' : '▼ '}${Math.abs(it.pnlPct).toFixed(2)}%</span> <span class="muted" style="font-size:11px;">(${exactPnlStr})</span><br><b>${exactValStr}</b></td>
        <td>${stTag}<br><span class="muted">RSI ${it.rsi14} · 20일선 ${it.nowP >= it.ma20 ? '위' : '아래'}</span>${thesisPillHtml}<div style="display:flex;gap:4px;margin-top:4px;flex-wrap:wrap;"><button type="button" class="pf-mini-btn" onclick="editHoldingThesis('${safeRawTk}')">📝 근거</button><button type="button" class="pf-mini-btn" onclick="openHoldingMentor('${safeSym}')">🤖 멘토</button></div></td>
        <td><button class="btn dark" style="padding:4px 8px;" onclick="removePortfolioHolding('${it.ticker}')">✕</button></td>
      </tr>
    `;
  }).join('');

  const exactTotalVal = Math.round(totalValKrw);
  const cashMetaKrw = Math.round(Math.max(0, Number(pfState.cash_krw) || 0));
  const grandTotalVal = exactTotalVal + cashMetaKrw;
  const exactTotalPnl = Math.round(totalValKrw - totalCostKrw);
  const totalPnlPct = totalCostKrw > 0 ? ((totalValKrw / totalCostKrw) - 1) * 100 : 0;
  const totalPnlCls = totalPnlPct >= 0 ? 'up' : 'dn';
  const targetKrw = Math.max(10000, (Number(pfState.target_amount) || 5000) * 10000);
  const goalPct = Math.min(100, Math.round((grandTotalVal / targetKrw) * 10000) / 100);
  const remainKrw = Math.max(0, targetKrw - grandTotalVal);

  if (goalEl) {
    const cashNote = cashMetaKrw > 0 ? ` · 💵 현금 ${cashMetaKrw.toLocaleString('ko-KR')}원 포함 총 <b>${grandTotalVal.toLocaleString('ko-KR')}원</b>` : '';
    goalEl.innerHTML = `
      <div class="subcard" style="padding:12px 14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:6px;">
          <span style="font-size:13.5px;font-weight:700;color:var(--text);">💼 주식 평가액 <b>${exactTotalVal.toLocaleString('ko-KR')}원</b> <span class="${totalPnlCls}">(${totalPnlPct >= 0 ? '▲ +' : '▼ '}${totalPnlPct.toFixed(2)}% · ${exactTotalPnl >= 0 ? '+' : ''}${exactTotalPnl.toLocaleString('ko-KR')}원)</span>${cashNote}</span>
          <span class="pill">🎯 목표 ${(Number(pfState.target_amount)||5000).toLocaleString('ko-KR')}만 원 중 <b class="up">${goalPct.toFixed(2)}%</b> 달성 ${remainKrw > 0 ? `(남은 금액 ${remainKrw.toLocaleString('ko-KR')}원)` : '🎉 목표 달성!'}</span>
        </div>
        <div class="wtrack" style="height:9px;"><div class="wfill" style="width:${goalPct}%;background:var(--up);"></div></div>
      </div>
    `;
  }

  const levWeightPct = totalValKrw > 0 ? (levValKrw / totalValKrw) * 100 : 0;
  const memoIsCons = /(원금|안전|안정|배당|보수|방어|지키)/.test(customMemo);
  const memoIsLong = /(적립|매달|장기|존버|복리)/.test(customMemo);
  const memoIsSwing = /(단타|스윙|손절|빠르|교체|모멘텀)/.test(customMemo);
  let styleAlignHtml = '';
  if ((style === 'conservative' || memoIsCons) && levWeightPct >= 20) {
    styleAlignHtml = `<span class="dn">⚠️ 방식 충돌 주의:</span> <b>안정·원금방어</b>를 원하시지만 현재 레버리지(2X/3X) 비중이 <b>${levWeightPct.toFixed(1)}%</b>입니다. 반등 구간마다 현물·배당·현금 비중으로 점진 전환하는 것이 목표와 맞습니다.`;
  } else if (style === 'swing' || memoIsSwing) {
    styleAlignHtml = `<span class="neu">⚡ 스윙·원칙 실행:</span> 20일선 이탈 종목은 빠르게 비중을 줄이고, RSI 과열이 아닌 20일선 위 주도주로만 교체해 자금 회전율을 높이세요.`;
  } else if (style === 'cash' || memoIsLong) {
    styleAlignHtml = `<span class="up">💎 장기 적립 실행:</span> 공포 매도보다 목표 <b>${(Number(pfState.target_amount)||5000).toLocaleString('ko-KR')}만 원</b>까지 매달 일정 현금을 우량 지수·주도주에 분할 투입하는 전략이 유리합니다.`;
  } else if (style === 'inverse' && levWeightPct >= 40) {
    styleAlignHtml = `<span class="neu">🚀 고변동성 관리:</span> 레버리지 비중이 <b>${levWeightPct.toFixed(1)}%</b>로 높습니다. 횡보장 음의 복리를 피하려면 급락장 1배 인버스 단기 방어와 현금 버퍼를 함께 두세요.`;
  } else {
    styleAlignHtml = `<span class="up">✅ 원칙 점검:</span> 현재 목표 <b>${(Number(pfState.target_amount)||5000).toLocaleString('ko-KR')}만 원</b>(달성률 ${goalPct.toFixed(1)}%) 기준으로 종목별 실제 손익률과 20일선 위치를 반영해 대응하세요.`;
  }
  const memoDispHtml = customMemo ? `<div style="margin-top:4px;" class="muted">📝 내 원칙: <i>"${escapeHtml(customMemo)}"</i></div>` : '';

  const mktSummary = ORCH_CB_CNT >= 2
    ? `<span class="dn">🚨 오늘 시장 안전 점검 경고 ${ORCH_CB_CNT}개</span> — 신규 매수를 멈추고 방어에 집중하세요.`
    : (ORCH_CB_CNT === 1
      ? `<span class="neu">🟡 오늘 시장 안전 점검 경고 1개 (출렁임 주의)</span> — 신규 매수는 대기현금의 <b>${ORCH_ADJ_PCT}%</b> 이내로 천천히 분할 접근하세요.`
      : `<span class="up">🟢 오늘 시장 안전 점검 통과</span> — 대기현금의 <b>${ORCH_ADJ_PCT}%</b> 수준으로 차분히 분할 매수 가능한 환경입니다.`);

  const detailHtml = adviceLines.length > 0
    ? adviceLines.join('<br>')
    : '<span class="up">✅ 현재 보유 중인 모든 종목이 뚜렷한 붕괴나 과열 없이 안정적인 흐름입니다. 기존 계획대로 천천히 보유하세요.</span>';

  const prevDeepOut = document.getElementById('pfDeepAiOut');
  const keepDeepHtml = prevDeepOut ? prevDeepOut.innerHTML : '';

  advEl.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:8px;">
      <b style="color:var(--text);">🤖 AI 오늘의 내 계좌 종합 처방</b>
      <button class="btn" id="pfDeepAiBtn" style="padding:5px 12px;font-size:12px;" onclick="requestDeepPortfolioCoach()">✨ 내 투자방식 반영 AI 심층 처방</button>
    </div>
    <div style="margin-bottom:8px;">• <b>내 투자 방식:</b> <span class="pill" style="font-size:11.5px;padding:2px 8px;">${styleLabel}</span> &nbsp;${styleAlignHtml}${memoDispHtml}</div>
    <div style="margin-bottom:8px;">• <b>시장 환경:</b> ${mktSummary}</div>
    <div style="padding-top:8px;border-top:1px dashed var(--border);">
      <div class="muted" style="font-size:11.5px;margin-bottom:6px;">💡 종목 이름에 마우스를 올리거나 터치하면 <b>AI 추천 봉(일·주·월) + 1:2 손익비 작도 팝업</b>이 열립니다.</div>
      ${detailHtml}
    </div>
    <div id="pfDeepAiOut" style="margin-top:10px;">${keepDeepHtml}</div>
  `;
  renderPortfolioXray(sorted.filter(it => !it.error), totalValKrw, usdKrw);
  if (typeof renderWealthSummary === 'function') renderWealthSummary();
  if (typeof renderDiffAndJournal === 'function') renderDiffAndJournal();
}

// --- 8A-2. PATCH v3.6 PORTFOLIO RISK X-RAY & STRESS TEST ---
const XRAY_SECTORS = {
  'AI·반도체': '#6365ff',
  '빅테크·지수': '#21b8f3',
  '배당·가치': '#089981',
  '모빌리티·2차전지': '#f59e0b',
  '방산·전력·산업': '#ec4899',
  '채권·금·크립토': '#a855f7',
  '성장·개별주': '#94a3b8',
};

function getHoldingLeverageMult(it) {
  const cleanTk = String(it.ticker || '').toUpperCase().replace(/\.(KS|KQ)$/, '');
  const s = `${it.name_kr || ''} ${it.yhName || ''}`.toUpperCase();
  if (new Set(['TQQQ','SOXL','UPRO','SPXL','SQQQ','SOXS','TMF','LABU','BULZ','FNGU']).has(cleanTk) || /(\b3X\b|3배)/.test(s)) return 3;
  if (new Set(['QLD','QID','NVDL','TSLL','CONL','SNXX','SSO','USD']).has(cleanTk) || /(\b2X\b|2배|레버리지|인버스2X)/.test(s)) return 2;
  return 1;
}

function isInverseHolding(it) {
  const cleanTk = String(it.ticker || '').toUpperCase().replace(/\.(KS|KQ)$/, '');
  const s = `${it.name_kr || ''} ${it.yhName || ''}`.toUpperCase();
  return new Set(['SQQQ','SOXS','QID','SH','PSQ','114800','252670']).has(cleanTk) || /(인버스|\bINVERSE\b)/.test(s);
}

const XRAY_TICKER_SECTOR = {
  // AI·반도체
  NVDA:'AI·반도체', NVDL:'AI·반도체', AMD:'AI·반도체', AVGO:'AI·반도체', TSM:'AI·반도체',
  ASML:'AI·반도체', MU:'AI·반도체', INTC:'AI·반도체', QCOM:'AI·반도체', ARM:'AI·반도체',
  SOXX:'AI·반도체', SOXL:'AI·반도체', SOXS:'AI·반도체', SMH:'AI·반도체', SNXX:'AI·반도체',
  USD:'AI·반도체', GSIT:'AI·반도체', '005930':'AI·반도체', '000660':'AI·반도체', '042700':'AI·반도체',
  // 모빌리티·2차전지
  TSLA:'모빌리티·2차전지', TSLL:'모빌리티·2차전지', RIVN:'모빌리티·2차전지', LCID:'모빌리티·2차전지',
  '005380':'모빌리티·2차전지', '000270':'모빌리티·2차전지', '204320':'모빌리티·2차전지', '006400':'모빌리티·2차전지', '373220':'모빌리티·2차전지',
  // 채권·금·크립토
  TLT:'채권·금·크립토', IEF:'채권·금·크립토', SHY:'채권·금·크립토', TMF:'채권·금·크립토',
  SGOV:'채권·금·크립토', BIL:'채권·금·크립토', GLD:'채권·금·크립토', IAU:'채권·금·크립토',
  SLV:'채권·금·크립토', IBIT:'채권·금·크립토', FBTC:'채권·금·크립토', 'BTC-USD':'채권·금·크립토',
  'ETH-USD':'채권·금·크립토', BITO:'채권·금·크립토', MSTR:'채권·금·크립토', COIN:'채권·금·크립토',
  CONL:'채권·금·크립토', BTQ:'채권·금·크립토',
  // 배당·가치
  SCHD:'배당·가치', VYM:'배당·가치', JEPI:'배당·가치', JEPQ:'배당·가치', DGRO:'배당·가치',
  HDV:'배당·가치', KO:'배당·가치', PEP:'배당·가치', JNJ:'배당·가치', PG:'배당·가치',
  ABBV:'배당·가치', O:'배당·가치', 'BRK-B':'배당·가치', 'BRK.B':'배당·가치',
  '105560':'배당·가치', '055550':'배당·가치',
  // 방산·전력·산업
  LMT:'방산·전력·산업', RTX:'방산·전력·산업', NOC:'방산·전력·산업', GE:'방산·전력·산업',
  CAT:'방산·전력·산업', DE:'방산·전력·산업', ETN:'방산·전력·산업', VST:'방산·전력·산업',
  CEG:'방산·전력·산업', GEV:'방산·전력·산업', NRG:'방산·전력·산업', NEE:'방산·전력·산업',
  PWR:'방산·전력·산업', XLE:'방산·전력·산업', CVX:'방산·전력·산업', XOM:'방산·전력·산업',
  '012450':'방산·전력·산업', '034020':'방산·전력·산업', '267260':'방산·전력·산업', '329180':'방산·전력·산업',
  // 빅테크·지수
  QQQ:'빅테크·지수', QLD:'빅테크·지수', TQQQ:'빅테크·지수', SQQQ:'빅테크·지수', QID:'빅테크·지수',
  PSQ:'빅테크·지수', SPY:'빅테크·지수', VOO:'빅테크·지수', IVV:'빅테크·지수', UPRO:'빅테크·지수',
  SPXL:'빅테크·지수', SH:'빅테크·지수', VTI:'빅테크·지수', AAPL:'빅테크·지수', MSFT:'빅테크·지수',
  GOOG:'빅테크·지수', GOOGL:'빅테크·지수', AMZN:'빅테크·지수', META:'빅테크·지수', NFLX:'빅테크·지수',
  '035420':'빅테크·지수', '035720':'빅테크·지수', '069500':'빅테크·지수', '114800':'빅테크·지수', '252670':'빅테크·지수',
};

function classifyHoldingSector(it) {
  const cleanTk = String(it.ticker || '').toUpperCase().replace(/\.(KS|KQ)$/, '');
  if (XRAY_TICKER_SECTOR[cleanTk]) return XRAY_TICKER_SECTOR[cleanTk];
  const s = `${it.name_kr || ''} ${it.yhName || ''}`.toUpperCase();
  if (/(반도체|\bSEMICONDUCTOR|NVIDIA|MICRON)/.test(s)) return 'AI·반도체';
  if (/(2차전지|BATTERY|현대차|기아|만도|삼성SDI|LG에너지)/.test(s)) return '모빌리티·2차전지';
  if (/(채권|국채|TREASURY|GOLD\b|SILVER\b|BITCOIN|CRYPTO|비트코인)/.test(s)) return '채권·금·크립토';
  if (/(배당|DIVIDEND|고배당|은행|금융)/.test(s)) return '배당·가치';
  if (/(방산|전력|원전|중공업|산업|에너지|AEROSPACE|DEFENSE)/.test(s)) return '방산·전력·산업';
  if (/(NASDAQ|S&P\s*500|나스닥|코스피|KOSPI|네이버|카카오)/.test(s)) return '빅테크·지수';
  return '성장·개별주';
}

function estimateHoldingBeta(it, sector, mult) {
  const cleanTk = String(it.ticker || '').toUpperCase().replace(/\.(KS|KQ)$/, '');
  const s = `${it.name_kr || ''} ${it.yhName || ''}`.toUpperCase();
  let base = 1.15;
  if (sector === 'AI·반도체') base = 1.30;
  else if (sector === '빅테크·지수') base = 1.05;
  else if (sector === '모빌리티·2차전지') base = 1.35;
  else if (sector === '방산·전력·산업') base = 0.95;
  else if (sector === '배당·가치') base = 0.68;
  else if (sector === '성장·개별주') base = 1.40;
  else if (sector === '채권·금·크립토') {
    base = (new Set(['IBIT','FBTC','BTC-USD','ETH-USD','BITO','MSTR','COIN','CONL','BTQ']).has(cleanTk) || /(BITCOIN|CRYPTO|비트코인)/.test(s)) ? 1.65 : -0.18;
  }
  const sign = isInverseHolding(it) ? -1 : 1;
  return base * mult * sign;
}

function renderPortfolioXray(validItems, totalValKrw, usdKrw) {
  const body = document.getElementById('pfXrayBody');
  const badge = document.getElementById('pfXrayBadge');
  if (!body || !badge) return;
  if (!Array.isArray(validItems) || !validItems.length || !(totalValKrw > 0)) {
    window._xrayLastCtx = null;
    badge.className = 'pill';
    badge.textContent = '종목 대기 중';
    const _refEmpty = (typeof ORCH_ADJ_PCT === 'number' && Number.isFinite(ORCH_ADJ_PCT)) ? ORCH_ADJ_PCT : ((typeof DEPLOY_PCT === 'number') ? DEPLOY_PCT : 0);
    body.innerHTML = `<div class="subcard" id="xrayBriefingCompare" style="padding:8px 12px;margin-bottom:8px;font-size:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;border-left:3px solid var(--primary);"><span>브리핑 참고 비중 대조: 오늘 브리핑 최종 참고 비중 <b>${_refEmpty}%</b> (현금 ${Math.max(0, 100 - _refEmpty)}%)</span><span class="muted" style="font-size:11.2px;">종목 등록 시 내 위험자산 비중과 자동 비교</span></div><div class="subcard muted" style="font-size:13px;text-align:center;">위 계좌에 보유 종목을 1개 이상 추가하시면 <b>USD vs KRW 환율 노출 · 레버리지/현금 비중 · 섹터 도넛 · 나스닥 -10% / VIX 30 스트레스 테스트</b> 결과를 자동으로 계산해 드립니다.</div>`;
    return;
  }

  const fmtAmt = (krwVal) => {
    const abs = Math.abs(krwVal);
    if (pfDisplayCurrency === 'USD') {
      return '$' + Math.round(abs / Math.max(usdKrw, 1)).toLocaleString('en-US');
    }
    return Math.round(abs).toLocaleString('ko-KR') + '원';
  };

  const cashKrw = Math.max(0, Number(pfState.cash_krw) || 0);
  const grandTotalKrw = totalValKrw + cashKrw;
  const cashPct = (cashKrw / grandTotalKrw) * 100;

  let usdVal = 0, krwVal = 0;
  let spotVal = 0, lev2Val = 0, lev3Val = 0;
  let effLevNumer = 0;
  const sectorMap = new Map();
  let topStock = { name: '', pct: 0 };

  const enriched = validItems.map(it => {
    const val = Number(it.valKrw) || 0;
    const w = val / grandTotalKrw;
    const mult = getHoldingLeverageMult(it);
    const sector = classifyHoldingSector(it);
    const beta = estimateHoldingBeta(it, sector, mult);
    if (it.isKR) krwVal += val; else usdVal += val;
    if (mult === 3) lev3Val += val;
    else if (mult === 2) lev2Val += val;
    else spotVal += val;
    effLevNumer += val * mult;
    sectorMap.set(sector, (sectorMap.get(sector) || 0) + val);
    const nm = (it.name_kr || TICKER_LABELS[it.ticker] || it.yhName || it.ticker).replace(/\s*\([^)]+\)$/, '').trim();
    if (w * 100 > topStock.pct) topStock = { name: nm, pct: w * 100 };
    return { it, val, w, mult, sector, beta };
  });

  const usdPct = (usdVal / grandTotalKrw) * 100;
  const krwStockPct = (krwVal / grandTotalKrw) * 100;
  const spotPct = (spotVal / grandTotalKrw) * 100;
  const lev2Pct = (lev2Val / grandTotalKrw) * 100;
  const lev3Pct = (lev3Val / grandTotalKrw) * 100;
  const levTotPct = lev2Pct + lev3Pct;
  const effLevSum = effLevNumer / grandTotalKrw;
  const fx5ImpactPct = (usdPct / 100) * 5;

  // Sector list & HHI concentration (among invested equity/ETF slice)
  const sectors = Array.from(sectorMap.entries())
    .map(([name, val]) => ({ name, val, pct: (val / totalValKrw) * 100, color: XRAY_SECTORS[name] || '#94a3b8' }))
    .sort((a, b) => b.val - a.val);
  const hhi = Math.round(sectors.reduce((acc, s) => acc + s.pct * s.pct, 0));
  const hhiLabel = hhi >= 4500 ? '초집중 주의' : (hhi >= 2500 ? '중간 집중' : '분산 양호');
  const hhiCls = hhi >= 4500 ? 'dn' : (hhi >= 2500 ? 'neu' : 'up');
  const topSec = sectors[0] || { name: '-', pct: 0 };

  // Inline SVG Donut (r=52, circumference ~326.73)
  const r = 52;
  const circ = 2 * Math.PI * r;
  let offsetAcc = 0;
  const donutSegs = sectors.map(s => {
    const len = (s.pct / 100) * circ;
    const seg = `<circle cx="75" cy="75" r="${r}" fill="none" stroke="${s.color}" stroke-width="20" stroke-dasharray="${len.toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${(-offsetAcc).toFixed(2)}" transform="rotate(-90 75 75)" />`;
    offsetAcc += len;
    return seg;
  }).join('');
  const donutSvg = `
    <svg viewBox="0 0 150 150" style="width:148px;height:148px;display:block;margin:0 auto;">
      <circle cx="75" cy="75" r="${r}" fill="none" stroke="rgba(148,163,184,0.12)" stroke-width="20" />
      ${donutSegs}
      <text x="75" y="70" text-anchor="middle" fill="var(--text)" font-family="JetBrains Mono, monospace" font-size="18" font-weight="800">${topSec.pct.toFixed(0)}%</text>
      <text x="75" y="88" text-anchor="middle" fill="var(--text-2)" font-size="10.5">${escapeHtml(topSec.name.slice(0, 7))}</text>
    </svg>`;

  const secLegend = sectors.map(s => `
    <div style="display:grid;grid-template-columns:10px minmax(0,1fr) 44px auto;align-items:center;gap:7px;font-size:12px;margin-bottom:5px;">
      <span style="width:9px;height:9px;border-radius:3px;background:${s.color};display:inline-block;"></span>
      <span style="color:var(--text);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(s.name)}</span>
      <b style="text-align:right;font-family:'JetBrains Mono',monospace;">${s.pct.toFixed(1)}%</b>
      <span class="muted" style="text-align:right;font-size:11px;white-space:nowrap;">${fmtAmt(s.val)}</span>
    </div>`).join('');

  // Cache context for <1ms custom shock slider updates
  window._xrayLastCtx = { enriched, totalValKrw, cashKrw, grandTotalKrw, usdKrw };

  const scenarios = [
    { id: 's1', name: '나스닥 -10% 일반 조정', desc: '단기 숨고르기 · 환율 +2.5% 완충', mktDrop: -0.10, fxShift: 0.025 },
    { id: 's2', name: 'VIX 30 돌파 급락장', desc: '나스닥 -18% · 환율 +6.0% 완충', mktDrop: -0.18, fxShift: 0.06 },
    { id: 's3', name: '침체·폭락장 (VIX 40+)', desc: '나스닥 -30% · 환율 +8.0% 완충', mktDrop: -0.30, fxShift: 0.08 },
  ];
  const stressCards = scenarios.map(sc => {
    let shockVal = cashKrw;
    for (const e of enriched) {
      const rawDrop = Math.max(-0.95, Math.min(0.45, sc.mktDrop * e.beta));
      const mult = (e.it.isKR || pfDisplayCurrency === 'USD')
        ? (1 + rawDrop)
        : (1 + rawDrop) * (1 + sc.fxShift);
      shockVal += e.val * mult;
    }
    const delta = shockVal - grandTotalKrw;
    const pct = (delta / grandTotalKrw) * 100;
    const dCls = pct >= 0 ? 'up' : (pct <= -22 ? 'dn' : 'neu');
    const bdCol = pct <= -22 ? 'var(--down-bd)' : (pct <= -10 ? 'var(--warn-bd)' : 'var(--border)');
    const sgn = delta >= 0 ? '+' : '-';
    const noteParts = [];
    if (cashKrw > 0) noteParts.push(`💵 현금 ${cashPct.toFixed(0)}% 완충`);
    if (pfDisplayCurrency === 'KRW' && usdPct >= 10) noteParts.push(`💱 달러 ${usdPct.toFixed(0)}% 환율완충`);
    const cushionNote = noteParts.length ? `<div class="muted" style="font-size:10.6px;margin-top:4px;">${noteParts.join(' · ')}</div>` : '';
    return `
      <div class="subcard" style="padding:12px 13px;border-color:${bdCol};">
        <div style="font-size:12.5px;font-weight:700;color:var(--text);">${sc.name}</div>
        <div class="muted" style="font-size:10.8px;margin:2px 0 7px 0;">${sc.desc}</div>
        <div class="${dCls}" style="font-family:'JetBrains Mono',monospace;font-size:19px;font-weight:800;">${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%</div>
        <div style="font-size:12px;color:var(--text-2);margin-top:2px;">예상 손익 <b class="${dCls}">${sgn}${fmtAmt(delta)}</b></div>
        <div class="muted" style="font-size:11.2px;margin-top:2px;">예상 총잔고 ${fmtAmt(shockVal)}</div>
        ${cushionNote}
      </div>`;
  }).join('');

  if (levTotPct >= 40 || effLevSum >= 1.7 || (hhi >= 5000 && topStock.pct >= 45)) {
    badge.className = 'tag-dn';
    badge.textContent = '🔴 고위험 집중';
  } else if (levTotPct >= 20 || effLevSum >= 1.35 || hhi >= 4000 || topStock.pct >= 35) {
    badge.className = 'tag-neu';
    badge.textContent = '🟠 편중·레버리지 주의';
  } else if (hhi < 2500 && levTotPct < 10) {
    badge.className = 'tag-up';
    badge.textContent = '🛡️ 안정 분산';
  } else {
    badge.className = 'pill';
    badge.textContent = '⚖️ 적정 리스크';
  }

  const singleWarn = topStock.pct >= 35
    ? `<div style="margin-top:6px;padding:7px 10px;border-radius:7px;background:var(--warn-bg);border:1px solid var(--warn-bd);font-size:11.8px;color:var(--warn);">⚠️ 단일 종목 편중 주의: <b>${escapeHtml(topStock.name)}</b> 비중이 <b>${topStock.pct.toFixed(1)}%</b>입니다. (분산 참고 기준 30~35%)</div>`
    : '';

  // v3.7 (#74): Itô leveraged ETF volatility drag estimate: ((m-1)/(2m)) * sigma^2 * 100 (annualized sideways decay)
  const dragItems = enriched
    .filter(e => e.mult >= 2 && Number.isFinite(e.it.rv20) && e.it.rv20 > 0)
    .map(e => {
      const m = e.mult;
      const sigma = Number(e.it.rv20);
      const dragPct = Math.min(85, ((m - 1) / (2 * m)) * sigma * sigma * 100);
      const cleanTk = String(e.it.ticker || '').replace(/\.(KS|KQ)$/, '');
      return { tk: cleanTk, m, dragPct, rvPct: Math.min(200, sigma * 100) };
    })
    .sort((a, b) => b.dragPct - a.dragPct);
  const dragHtml = dragItems.length
    ? `<div class="xray-drag-box">⚡ <b>이토 변동성 잠식 (횡보 시 연 추정, −½σ²):</b> ${dragItems.slice(0, 4).map(d => `<b>${escapeHtml(d.tk)}(${d.m}X)</b> <span class="dn">-${d.dragPct.toFixed(1)}%/년</span>`).join(' · ')}<div class="muted" style="font-size:10.5px;margin-top:2px;">최근 20일 연환산 변동성 기준 — 제자리 횡보장에서도 레버리지 상품은 매일 복리 재조정으로 가치가 녹습니다.</div></div>`
    : '';

  const myRiskPct = grandTotalKrw > 0 ? (totalValKrw / grandTotalKrw) * 100 : 100;
  const refDeployPct = (typeof ORCH_ADJ_PCT === 'number' && Number.isFinite(ORCH_ADJ_PCT)) ? ORCH_ADJ_PCT : ((typeof DEPLOY_PCT === 'number') ? DEPLOY_PCT : 0);
  const riskGapPct = myRiskPct - refDeployPct;
  const riskGapCls = Math.abs(riskGapPct) <= 5 ? 'up' : (riskGapPct > 0 ? 'dn' : 'neu');
  const riskGapMsg = Math.abs(riskGapPct) <= 5
    ? `브리핑 기준과 유사 (${riskGapPct >= 0 ? '+' : ''}${riskGapPct.toFixed(1)}%p)`
    : (riskGapPct > 0 ? `브리핑 기준 대비 +${riskGapPct.toFixed(1)}%p 공격적` : `브리핑 기준 대비 현금 여유 ${Math.abs(riskGapPct).toFixed(1)}%p`);
  const briefingCompareStrip = `<div class="subcard" id="xrayBriefingCompare" style="padding:8px 12px;margin-bottom:10px;font-size:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;border-left:3px solid var(--primary);">
    <span>브리핑 참고 비중 대조: 내 위험자산 <b>${myRiskPct.toFixed(1)}%</b> vs 오늘 브리핑 <b>${refDeployPct}%</b></span>
    <span class="${riskGapCls}" style="font-weight:700;">${riskGapMsg}</span>
  </div>`;

  body.innerHTML = `
    ${briefingCompareStrip}
    <div class="xray-top-grid" style="margin-bottom:12px;">
      <div class="subcard" style="padding:13px 14px;display:flex;flex-direction:column;gap:12px;">
        <div>
          <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:12.5px;margin-bottom:5px;gap:6px;flex-wrap:wrap;">
            <b style="color:var(--text);">💱 통화 노출 (USD vs KRW)</b>
            <span class="muted" style="font-size:11.2px;">USD <b style="color:#21b8f3;">${usdPct.toFixed(1)}%</b> · KRW 주식 <b style="color:#f59e0b;">${krwStockPct.toFixed(1)}%</b>${cashKrw > 0 ? ` · 현금 <b style="color:#38bdf8;">${cashPct.toFixed(1)}%</b>` : ''}</span>
          </div>
          <div class="xray-stack-bar">
            <div style="width:${usdPct.toFixed(1)}%;background:#21b8f3;" title="USD ${usdPct.toFixed(1)}%"></div>
            <div style="width:${krwStockPct.toFixed(1)}%;background:#f59e0b;" title="KRW 주식 ${krwStockPct.toFixed(1)}%"></div>
            ${cashKrw > 0 ? `<div style="width:${cashPct.toFixed(1)}%;background:#38bdf8;" title="KRW 현금 ${cashPct.toFixed(1)}%"></div>` : ''}
          </div>
          <div class="muted" style="font-size:11.2px;margin-top:4px;">원/달러 ±5% 변동 시 총자산 대비 <b>±${fx5ImpactPct.toFixed(1)}%</b> 영향</div>
        </div>
        <div style="padding-top:10px;border-top:1px dashed var(--border);">
          <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:12.5px;margin-bottom:5px;">
            <b style="color:var(--text);">⚡ 레버리지 vs 현물${cashKrw > 0 ? ' vs 현금' : ''}</b>
            <span class="muted" style="font-size:11.2px;">실효 <b class="${effLevSum >= 1.5 ? 'dn' : (effLevSum >= 1.25 ? 'neu' : 'up')}">${effLevSum.toFixed(2)}x</b></span>
          </div>
          <div class="xray-stack-bar">
            <div style="width:${spotPct.toFixed(1)}%;background:#089981;" title="현물 ${spotPct.toFixed(1)}%"></div>
            <div style="width:${lev2Pct.toFixed(1)}%;background:#f59e0b;" title="2배 ${lev2Pct.toFixed(1)}%"></div>
            <div style="width:${lev3Pct.toFixed(1)}%;background:#f23645;" title="3배 ${lev3Pct.toFixed(1)}%"></div>
            ${cashKrw > 0 ? `<div style="width:${cashPct.toFixed(1)}%;background:#38bdf8;" title="현금 ${cashPct.toFixed(1)}%"></div>` : ''}
          </div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;font-size:11.2px;margin-top:5px;" class="muted">
            <span><span style="color:#089981;">■</span> 현물 ${spotPct.toFixed(1)}%</span>
            <span><span style="color:#f59e0b;">■</span> 2X ${lev2Pct.toFixed(1)}%</span>
            <span><span style="color:#f23645;">■</span> 3X ${lev3Pct.toFixed(1)}%</span>
            ${cashKrw > 0 ? `<span><span style="color:#38bdf8;">■</span> 현금 ${cashPct.toFixed(1)}%</span>` : ''}
          </div>
          ${dragHtml}
        </div>
        ${singleWarn}
      </div>

      <div class="subcard" style="padding:13px 14px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
          <b style="font-size:12.5px;color:var(--text);">🧩 섹터 편중도 (주식 기준)</b>
          <span class="pill" style="font-size:10.8px;padding:2px 7px;">HHI ${hhi.toLocaleString()} · <b class="${hhiCls}">${hhiLabel}</b></span>
        </div>
        <div class="xray-donut-wrap">
          ${donutSvg}
          <div>${secLegend}</div>
        </div>
      </div>
    </div>

    <div style="font-size:12.5px;font-weight:700;color:var(--text);margin:4px 0 7px 0;">🌪️ 하락장 스트레스 테스트 (총자산 기준 예상 손익 시뮬레이션)</div>
    <div class="xray-stress-grid">${stressCards}</div>
    <div class="subcard" style="margin-top:10px;padding:11px 14px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
      <div style="display:flex;align-items:center;gap:10px;flex:1;min-width:220px;">
        <b style="font-size:12.2px;color:var(--text);white-space:nowrap;">🎛️ 직접 충격:</b>
        <input id="xrayShockSlider" type="range" min="-40" max="-5" step="1" value="-15" oninput="updateCustomXrayShock(this.value)" style="flex:1;min-width:120px;accent-color:var(--primary);cursor:pointer;">
        <b id="xrayShockLbl" style="font-family:'JetBrains Mono',monospace;font-size:12.5px;color:var(--down);min-width:68px;text-align:right;">나스닥 -15%</b>
      </div>
      <div id="xrayShockOut" style="font-size:12.3px;font-family:'JetBrains Mono',monospace;color:var(--text-2);">계산 중...</div>
    </div>
    <div class="muted" style="font-size:11px;margin-top:8px;">※ 섹터별 추정 베타(AI·반도체 1.30 · 빅테크 1.05 · 배당 0.68 · 채권/금 -0.18) × 상품 레버리지 배수 기준 단순 시뮬레이션입니다. 실제 폭락장 상관계수는 달라질 수 있습니다.</div>
  `;
  updateCustomXrayShock(-15);
}

function updateCustomXrayShock(rawPct) {
  const ctx = window._xrayLastCtx;
  const lbl = document.getElementById('xrayShockLbl');
  const out = document.getElementById('xrayShockOut');
  if (!ctx || !lbl || !out) return;
  const dropPct = Math.max(-40, Math.min(-5, Number(rawPct) || -15));
  const mktDrop = dropPct / 100;
  const fxShift = Math.min(0.09, Math.abs(mktDrop) * 0.28);
  lbl.textContent = `나스닥 ${dropPct}%`;
  let shockVal = ctx.cashKrw;
  for (const e of ctx.enriched) {
    const rawDrop = Math.max(-0.95, Math.min(0.45, mktDrop * e.beta));
    const mult = (e.it.isKR || pfDisplayCurrency === 'USD')
      ? (1 + rawDrop)
      : (1 + rawDrop) * (1 + fxShift);
    shockVal += e.val * mult;
  }
  const delta = shockVal - ctx.grandTotalKrw;
  const pct = (delta / ctx.grandTotalKrw) * 100;
  const dCls = pct >= 0 ? 'up' : (pct <= -20 ? 'dn' : 'neu');
  const fmt = (v) => pfDisplayCurrency === 'USD'
    ? '$' + Math.round(Math.abs(v) / Math.max(ctx.usdKrw, 1)).toLocaleString('en-US')
    : Math.round(Math.abs(v)).toLocaleString('ko-KR') + '원';
  out.innerHTML = `<b class="${dCls}">${pct >= 0 ? '+' : ''}${pct.toFixed(1)}% (${delta >= 0 ? '+' : '-'}${fmt(delta)})</b> · 예상 잔고 <b>${fmt(shockVal)}</b>`;
}

async function requestDeepPortfolioCoach() {
  const out = document.getElementById('pfDeepAiOut');
  const btn = document.getElementById('pfDeepAiBtn');
  if (!out || !pfLastAnalyzed.length) {
    alert('먼저 보유 종목을 1개 이상 추가해 주세요.');
    return;
  }
  const valid = pfLastAnalyzed.filter(x => !x.error);
  if (!valid.length) return;
  const totalValKrw = valid.reduce((a, b) => a + (b.valKrw || 0), 0);
  const totalCostKrw = valid.reduce((a, b) => a + (b.costKrw || 0), 0);
  const totalPnlPct = totalCostKrw > 0 ? ((totalValKrw / totalCostKrw) - 1) * 100 : 0;
  const style = pfState.hedge_style || 'split';
  const styleLabel = STYLE_LABELS[style] || STYLE_LABELS.split;
  const marketNote = ORCH_CB_CNT >= 2
    ? `시장 안전 점검 경고 ${ORCH_CB_CNT}개 (매수 보류·방어 구간)`
    : (ORCH_CB_CNT === 1 ? `시장 안전 점검 경고 1개 (출렁임 주의, 대기현금 ${ORCH_ADJ_PCT}% 이내 분할)` : `시장 안전 점검 통과 (대기현금 ${ORCH_ADJ_PCT}% 분할 가능)`);

  const payload = {
    targetAmountMan: Number(pfState.target_amount) || 5000,
    totalValMan: Math.round(totalValKrw / 10000),
    totalPnlPct: Number(totalPnlPct.toFixed(2)),
    styleLabel,
    customStrategy: String(pfState.custom_strategy || '').trim(),
    marketNote,
    brainContext: (() => {
      const rb = (typeof BRAIN_CTX !== 'undefined' && BRAIN_CTX) ? BRAIN_CTX : {};
      const allN = Array.isArray(rb.narrative_feed) ? rb.narrative_feed : [];
      const hTks = new Set(valid.flatMap(it => {
        const up = String(it.ticker || '').toUpperCase();
        return [up, up.replace(/\.(KS|KQ)$/i, '')];
      }));
      const matchedN = allN.filter(it => Array.isArray(it.tickers) && it.tickers.some(t => hTks.has(t))).slice(0, 3);
      const macroN = allN.filter(it => !matchedN.includes(it) && (it.trust_level === 'official' || it.trust_level === 'consensus')).slice(0, 2);
      const out = { ...rb, narrative_items: [...matchedN, ...macroN] };
      delete out.narrative_feed;
      return out;
    })(),
    holdings: valid.map(it => {
      const cleanTk = String(it.ticker || '').replace(/\.(KS|KQ)$/, '');
      const nm = (it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk) ? it.name_kr : (TICKER_LABELS[it.ticker] || it.yhName || cleanTk);
      return {
        name: nm,
        weightPct: totalValKrw > 0 ? Number(((it.valKrw / totalValKrw) * 100).toFixed(1)) : 0,
        pnlPct: Number((it.pnlPct || 0).toFixed(1)),
        rsi14: Number((it.rsi14 || 50).toFixed(1)),
        vsMa20: it.nowP >= it.ma20 ? '위' : '아래',
        isLev: Boolean(it.isLev),
        thesis: String(it.thesis || '').trim().slice(0, 140),
      };
    }),
  };

  if (btn) { btn.disabled = true; btn.textContent = '⏳ 심층 분석 중...'; }
  out.innerHTML = `<div class="subcard" style="padding:10px 12px;border-color:var(--primary);"><span class="muted">✨ Gemini AI가 내 목표(${payload.targetAmountMan.toLocaleString()}만 원), <b>${styleLabel}</b>${payload.customStrategy ? ' + 주관식 원칙' : ''}, 보유 종목 손익률을 종합 분석하고 있습니다... (2~4초)</span></div>`;
  try {
    const cacheSig = JSON.stringify({ t: payload.targetAmountMan, v: payload.totalValMan, p: Math.round(payload.totalPnlPct), s: payload.styleLabel, c: payload.customStrategy, h: payload.holdings });
    let j = null;
    try {
      const saved = JSON.parse(sessionStorage.getItem('qcc_coach_cache_v1') || 'null');
      if (saved && saved.sig === cacheSig && Date.now() - saved.ts < 600000 && saved.data && saved.data.status === 'OK') {
        j = { ...saved.data, cached: true };
      }
    } catch (_ce) {}
    if (!j) {
      const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
      const r = await fetch(`${base}/api/portfolio-coach`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      j = await r.json();
      if (j && j.status === 'OK' && j.advice) {
        try { sessionStorage.setItem('qcc_coach_cache_v1', JSON.stringify({ sig: cacheSig, ts: Date.now(), data: j })); } catch (_se) {}
      }
    }
    if (!j || j.status !== 'OK' || !j.advice) {
      throw new Error((j && j.error) ? j.error : '응답 오류');
    }
    const a = j.advice;
    const items = (a.action_items || []).map(x => `<li style="margin-bottom:4px;">${escapeHtml(x)}</li>`).join('');
    const thChecks = Array.isArray(a.thesis_checks) ? a.thesis_checks : [];
    const thHtml = thChecks.length
      ? `<div style="margin:8px 0;padding-top:7px;border-top:1px dashed var(--border-strong);"><div style="font-size:12px;font-weight:700;color:var(--text);margin-bottom:5px;">📋 보유종목 매수 근거(Thesis) 재검증</div>${thChecks.map(t => {
          const cls = t.status === '유지' ? 'tag-up' : (t.status === '훼손' ? 'tag-dn' : 'tag-neu');
          return `<div style="font-size:12px;margin-bottom:4px;line-height:1.45;"><span class="${cls}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(t.status)}</span> <b>${escapeHtml(t.name)}</b> — ${escapeHtml(t.note)}</div>`;
        }).join('')}</div>`
      : '';
    out.innerHTML = `
      <div class="subcard" style="padding:13px 15px;border-color:var(--primary);background:var(--primary-bg);">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px;">
          <b style="color:var(--text);font-size:13.5px;">✨ AI 맞춤 심층 처방 — ${escapeHtml(a.headline || '')}</b>
          <span class="pill" style="font-size:10.5px;">${escapeHtml(j.model || 'Gemini')}${j.cached ? ' · 캐시' : ''} · 저장 안 함</span>
        </div>
        <div style="font-size:13px;color:var(--text);line-height:1.6;margin-bottom:8px;">${escapeHtml(a.goal_gap_strategy || '')}</div>
        ${items ? `<ul style="margin:0 0 8px 0;padding-left:18px;font-size:12.8px;color:var(--text);line-height:1.6;">${items}</ul>` : ''}
        ${thHtml}
        ${a.caution ? `<div style="font-size:12.2px;padding-top:7px;border-top:1px dashed var(--border-strong);" class="dn">⚠️ 주의: ${escapeHtml(a.caution)}</div>` : ''}
      </div>
    `;
  } catch (e) {
    out.innerHTML = `<div class="subcard" style="padding:10px 12px;border-color:var(--down-bd);"><span class="dn">⚠️ AI 심층 처방 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span></div>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '✨ 내 투자방식 반영 AI 심층 처방'; }
  }
}

function editHoldingThesis(tk) {
  const idx = pfState.holdings.findIndex(h => h && h.ticker === tk);
  if (idx < 0) return;
  const cur = String(pfState.holdings[idx].thesis || '');
  const next = prompt(`[${tk}] 매수 근거 1줄 메모 (빈 칸 저장 시 삭제 · 최대 140자)\n예: AI 서버 수요 성장 + 20일선 눌림 지지`, cur);
  if (next === null) return;
  const cleaned = String(next).trim().slice(0, 140);
  if (cleaned) pfState.holdings[idx].thesis = cleaned;
  else delete pfState.holdings[idx].thesis;
  const hit = pfLastAnalyzed.find(x => x && x.ticker === tk);
  if (hit) hit.thesis = cleaned;
  persistPortfolio();
  renderPortfolioTableAndAdvice();
}

function openHoldingMentor(symbol) {
  const sym = String(symbol || '').trim();
  if (!sym) return;
  pendingOpenMentorTicker = sym;
  switchTab('part3');
  loadChart(sym, null, true);
}

// --- 8C. PATCH v3.2.4 AI OPTIMAL TIMEFRAME + 1:2 RISK-REWARD POPUP ---
let rrChart = null, rrCandleSeries = null, rrBoundSeries = null;
const rrCache = new Map();
let rrCurrent = null;
let rrHoverTimer = null, rrCloseTimer = null, rrPinned = false, rrRafId = null;

function formatRrPrice(p, isKR) {
  if (p == null || !isFinite(p)) return '-';
  if (isKR) return Math.round(p).toLocaleString('ko-KR') + '원';
  return '$' + Number(p).toLocaleString('en-US', { minimumFractionDigits: Math.abs(p) < 2 ? 4 : 2, maximumFractionDigits: Math.abs(p) < 2 ? 4 : 2 });
}

function chooseOptimalRrTimeframe(it, style) {
  if (style === 'swing' || (it && (it.rsi14 >= 70 || it.rsi14 <= 33))) {
    return { tf: '1d', lbl: '일봉', reason: '단기 과열·과매도 또는 스윙 전략이라 일봉 기준 타점이 가장 정확합니다.' };
  }
  if (style === 'cash' || style === 'conservative' || (it && it.pnlPct <= -50)) {
    return { tf: '1mo', lbl: '월봉', reason: '장기 투자 방식 또는 깊은 조정 구간이라 월봉으로 큰 추세와 지지선을 보는 게 유리합니다.' };
  }
  return { tf: '1wk', lbl: '주봉', reason: '중기 추세와 지지·저항을 노이즈 없이 판단하기 좋은 주봉을 선택했습니다.' };
}

function computeRrLevels(candles, nowP) {
  const atr = calcATR14(candles, 0.05);
  const recent = candles.slice(-Math.min(20, candles.length));
  const swingLow20 = recent.reduce((m, c) => Math.min(m, c.low), nowP);
  const rawRisk = (nowP - swingLow20) > 0 ? (nowP - swingLow20) : atr * 1.4;
  const riskDist = Math.max(nowP * 0.025, Math.min(nowP * 0.30, Math.max(atr * 0.85, Math.min(atr * 2.2, rawRisk))));
  const stopPrice = Math.max(nowP * 0.05, nowP - riskDist);
  const targetPrice = nowP + riskDist * 2.0;
  return {
    stopPrice,
    targetPrice,
    riskPct: ((stopPrice / nowP) - 1) * 100,
    rewardPct: ((targetPrice / nowP) - 1) * 100,
  };
}

function scheduleRrPopup(symbol) {
  if (window.matchMedia && !window.matchMedia('(hover: hover)').matches) return;
  clearTimeout(rrCloseTimer);
  clearTimeout(rrHoverTimer);
  rrHoverTimer = setTimeout(() => openRrPopup(symbol, false), 350);
}

function cancelRrHoverTimer() {
  clearTimeout(rrHoverTimer);
}

function clearRrCloseTimer() {
  clearTimeout(rrCloseTimer);
}

function scheduleRrCloseIfHover() {
  if (rrPinned) return;
  clearTimeout(rrCloseTimer);
  rrCloseTimer = setTimeout(() => closeRrPopup(), 260);
}

function closeRrPopup() {
  clearTimeout(rrHoverTimer);
  clearTimeout(rrCloseTimer);
  rrPinned = false;
  const m = document.getElementById('rrModal');
  if (m) m.classList.remove('open');
}

function requestRrOverlay() {
  if (rrRafId) return;
  rrRafId = requestAnimationFrame(() => {
    rrRafId = null;
    renderRrOverlay();
  });
}

function renderRrOverlay() {
  const cv = document.getElementById('rrCanvas');
  const box = document.getElementById('rrChartBox');
  if (!cv || !box || !rrChart || !rrCandleSeries || !rrCurrent) return;
  const w = box.clientWidth, h = box.clientHeight;
  if (w <= 0 || h <= 0) return;
  const dpr = window.devicePixelRatio || 1;
  if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) {
    cv.width = Math.round(w * dpr);
    cv.height = Math.round(h * dpr);
    cv.style.width = w + 'px';
    cv.style.height = h + 'px';
  }
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const plotW = Math.max(20, w - 72);
  const plotH = Math.max(20, h - 24);
  const yNow = rrCandleSeries.priceToCoordinate(rrCurrent.nowP);
  const yStop = rrCandleSeries.priceToCoordinate(rrCurrent.stopPrice);
  const yTgt = rrCandleSeries.priceToCoordinate(rrCurrent.targetPrice);
  if (yNow == null || yStop == null || yTgt == null) return;

  const n = rrCurrent.candles.length;
  const lastX = rrChart.timeScale().logicalToCoordinate(n - 1);
  const xStart = lastX != null ? Math.max(plotW * 0.42, Math.min(plotW - 110, lastX - 18)) : plotW * 0.58;
  const xEnd = plotW;

  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, plotW, plotH);
  ctx.clip();

  // Reward Zone (+2R green)
  const topY = Math.min(yTgt, yNow), rewH = Math.abs(yNow - yTgt);
  ctx.fillStyle = 'rgba(8, 153, 129, 0.22)';
  ctx.fillRect(xStart, topY, xEnd - xStart, rewH);
  ctx.strokeStyle = '#089981';
  ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.moveTo(xStart, yTgt); ctx.lineTo(xEnd, yTgt); ctx.stroke();

  // Risk Zone (-1R red)
  const botTop = Math.min(yNow, yStop), riskH = Math.abs(yStop - yNow);
  ctx.fillStyle = 'rgba(242, 54, 69, 0.22)';
  ctx.fillRect(xStart, botTop, xEnd - xStart, riskH);
  ctx.strokeStyle = '#f23645';
  ctx.lineWidth = 1.6;
  ctx.beginPath(); ctx.moveTo(xStart, yStop); ctx.lineTo(xEnd, yStop); ctx.stroke();

  // Entry / Current price dashed baseline
  ctx.strokeStyle = 'rgba(245, 247, 250, 0.85)';
  ctx.lineWidth = 1.2;
  ctx.setLineDash([4, 3]);
  ctx.beginPath(); ctx.moveTo(0, yNow); ctx.lineTo(xEnd, yNow); ctx.stroke();
  ctx.setLineDash([]);

  // Clean 1:2 labels
  ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
  ctx.textBaseline = 'middle';
  ctx.fillStyle = '#089981';
  ctx.fillText(`목표 +${rrCurrent.rewardPct.toFixed(1)}% (2R)`, xStart + 6, Math.max(10, Math.min(plotH - 10, yTgt + 11)));
  ctx.fillStyle = '#f23645';
  ctx.fillText(`지지 ${rrCurrent.riskPct.toFixed(1)}% (1R)`, xStart + 6, Math.max(10, Math.min(plotH - 10, yStop - 11)));
  ctx.fillStyle = '#f5f7fa';
  ctx.fillText('1 : 2.0', xStart + 6, Math.max(12, Math.min(plotH - 12, yNow - 10)));
  ctx.restore();

  // Right-axis price pills
  const drawPill = (y, txt, bg) => {
    const py = Math.max(9, Math.min(plotH - 9, y));
    ctx.fillStyle = bg;
    ctx.fillRect(plotW + 1, py - 9, 70, 18);
    ctx.fillStyle = '#f5f7fa';
    ctx.font = 'bold 10px "JetBrains Mono", monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(txt, plotW + 36, py);
  };
  const shortPx = p => rrCurrent.isKR ? Math.round(p).toLocaleString('ko-KR') : p.toFixed(Math.abs(p) < 2 ? 4 : 2);
  drawPill(yTgt, shortPx(rrCurrent.targetPrice), '#089981');
  drawPill(yStop, shortPx(rrCurrent.stopPrice), '#f23645');
}

async function openRrPopup(symbol, pinned = true, forcedTf = null) {
  const modal = document.getElementById('rrModal');
  if (!modal) return;
  rrPinned = pinned || rrPinned;
  modal.classList.add('open');

  const it = pfLastAnalyzed.find(x => (x.resolved === symbol || x.ticker === symbol));
  const cleanTk = String(symbol || '').replace(/\.(KS|KQ)$/, '');
  const rawName = (it && it.name_kr && it.name_kr !== it.ticker && it.name_kr !== cleanTk)
    ? it.name_kr
    : (TICKER_LABELS[symbol] || (it && it.yhName) || cleanTk);
  const name = String(rawName || cleanTk).replace(/\s*\([^)]+\)$/, '').trim() || cleanTk;
  const isKR = String(symbol || '').endsWith('.KS') || String(symbol || '').endsWith('.KQ');
  const aiPick = chooseOptimalRrTimeframe(it, pfState.hedge_style || 'split');
  const tf = forcedTf || aiPick.tf;
  const tfNames = { '1d': '일봉', '1wk': '주봉', '1mo': '월봉' };

  document.getElementById('rrTitle').textContent = `${name} · 1:2 손익비 작도`;
  document.getElementById('rrAiBadge').textContent = `🤖 AI 추천: ${aiPick.lbl}`;
  const baseReason = forcedTf && forcedTf !== aiPick.tf
    ? `직접 선택: ${tfNames[tf]} (AI 기본 추천은 ${aiPick.lbl} — ${aiPick.reason})`
    : aiPick.reason;
  document.getElementById('rrReason').textContent = `${baseReason} · 🧠 거시: ${BRAIN_CTX.macro_regime} (경고 ${BRAIN_CTX.cb_count}개 · AI리그 5일상승 ${BRAIN_CTX.ace_5d_prob}%)`;
  document.querySelectorAll('#rrTfBtns .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.tf === tf));
  document.getElementById('rrStats').innerHTML = '<div class="muted" style="grid-column:1/-1;text-align:center;">⏳ 차트 불러오는 중...</div>';

  const tfMeta = {
    '1d': { range: '1y', interval: '1d' },
    '1wk': { range: '5y', interval: '1wk' },
    '1mo': { range: 'max', interval: '1mo' },
  }[tf] || { range: '5y', interval: '1wk' };

  const cacheKey = `${symbol}__${tf}`;
  let candles = rrCache.get(cacheKey);
  if (!candles) {
    try {
      let d = null;
      if (IS_VERCEL || LIVE_RELAY_BASE) {
        const live = await fetchLiveYahooChart(symbol, tfMeta.range, tfMeta.interval);
        if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
      }
      if (!d && IS_LOCAL_SERVER) {
        const r = await fetch(`${API_BASE}/api/ohlcv?ticker=${encodeURIComponent(symbol)}`);
        if (r.ok) d = await r.json();
      }
      if (!d) {
        const r = await fetch(`static_api/ohlcv_${encodeURIComponent(symbol)}.json`);
        if (r.ok) d = await r.json();
      }
      if (d && Array.isArray(d.candles) && d.candles.length > 5) {
        candles = d.candles;
        if (tf !== '1d' && candles.length > 60) {
          const dayGap = (new Date(candles[1].time) - new Date(candles[0].time)) / 86400000;
          if (dayGap <= 4) candles = aggregateCandles(candles, d.volumes || [], tf).candles;
        }
        rrCache.set(cacheKey, candles);
      }
    } catch (e) {}
  }
  if (!candles || candles.length < 5) {
    document.getElementById('rrStats').innerHTML = '<div class="dn" style="grid-column:1/-1;text-align:center;">차트 데이터를 불러오지 못했습니다.</div>';
    return;
  }

  const displayCandles = candles.slice(-Math.min(90, candles.length));
  const nowP = (it && Number.isFinite(it.nowP)) ? it.nowP : displayCandles[displayCandles.length - 1].close;
  const lv = computeRrLevels(displayCandles, nowP);
  rrCurrent = { symbol, name, tf, aiTf: aiPick.tf, candles: displayCandles, nowP, ...lv, isKR };

  const box = document.getElementById('rrChartBox');
  if (!rrChart && typeof LightweightCharts !== 'undefined') {
    const ct = getChartThemeOpts();
    rrChart = LightweightCharts.createChart(box, {
      ...ct,
      width: box.clientWidth || 600,
      height: box.clientHeight || 295,
      rightPriceScale: { borderColor: ct.rightPriceScale.borderColor, minimumWidth: 72, scaleMargins: { top: 0.1, bottom: 0.1 } },
      timeScale: { borderColor: ct.timeScale.borderColor, rightOffset: 16, barSpacing: 7 },
    });
    const isKr = document.body.classList.contains('kr-colors');
    rrCandleSeries = rrChart.addCandlestickSeries({
      upColor: isKr ? '#f04452' : '#089981',
      downColor: isKr ? '#3182f6' : '#f23645',
      borderVisible: false,
      wickUpColor: isKr ? '#f04452' : '#089981',
      wickDownColor: isKr ? '#3182f6' : '#f23645',
    });
    rrBoundSeries = rrChart.addLineSeries({
      color: 'rgba(0,0,0,0)',
      lineWidth: 1,
      priceLineVisible: false,
      lastValueVisible: false,
      crosshairMarkerVisible: false,
    });
    rrChart.timeScale().subscribeVisibleLogicalRangeChange(() => requestRrOverlay());
  } else if (rrChart) {
    rrChart.applyOptions({ ...getChartThemeOpts(), width: box.clientWidth || 600, height: box.clientHeight || 295 });
    const isKr = document.body.classList.contains('kr-colors');
    rrCandleSeries.applyOptions({
      upColor: isKr ? '#f04452' : '#089981',
      downColor: isKr ? '#3182f6' : '#f23645',
      wickUpColor: isKr ? '#f04452' : '#089981',
      wickDownColor: isKr ? '#3182f6' : '#f23645',
    });
  }
  if (rrCandleSeries) {
    rrCandleSeries.setData(displayCandles);
    const tPrev = displayCandles[Math.max(0, displayCandles.length - 2)].time;
    const tLast = displayCandles[displayCandles.length - 1].time;
    rrBoundSeries.setData([{ time: tPrev, value: lv.stopPrice }, { time: tLast, value: lv.targetPrice }]);
    rrChart.timeScale().fitContent();
  }
  document.getElementById('rrStats').innerHTML = `
    <div class="rr-stat" style="border-color:rgba(8,153,129,0.4);">
      <div class="muted" style="font-size:11px;">🟢 목표가 (2R)</div>
      <div class="up" style="font-size:14px;font-weight:800;">${formatRrPrice(lv.targetPrice, isKR)}</div>
      <div class="up" style="font-size:11px;">+${lv.rewardPct.toFixed(1)}%</div>
    </div>
    <div class="rr-stat">
      <div class="muted" style="font-size:11px;">⚪ 현재가 (기준)</div>
      <div style="font-size:14px;font-weight:800;color:var(--text);">${formatRrPrice(nowP, isKR)}</div>
      <div class="muted" style="font-size:11px;">손익비 <b>1 : 2.0</b></div>
    </div>
    <div class="rr-stat" style="border-color:rgba(242,54,69,0.4);">
      <div class="muted" style="font-size:11px;">🔴 손절·지지 (1R)</div>
      <div class="dn" style="font-size:14px;font-weight:800;">${formatRrPrice(lv.stopPrice, isKR)}</div>
      <div class="dn" style="font-size:11px;">${lv.riskPct.toFixed(1)}%</div>
    </div>
  `;
  setTimeout(requestRrOverlay, 50);
}

function switchRrTimeframe(tf) {
  if (!rrCurrent) return;
  openRrPopup(rrCurrent.symbol, true, tf);
}

function transferRrToMainChart() {
  if (!rrCurrent) return;
  const sym = rrCurrent.symbol;
  const tf = rrCurrent.tf;
  const key = getDrawKey(sym, tf);
  const lastBar = rrCurrent.candles[rrCurrent.candles.length - 1];
  const setupId = 'rr_' + Date.now();
  const rrMeta = {
    setupId,
    symbol: sym,
    name: rrCurrent.name || sym,
    tf,
    entryPrice: Number(rrCurrent.nowP),
    targetPrice: Number(rrCurrent.targetPrice),
    stopPrice: Number(rrCurrent.stopPrice),
    createdAt: new Date().toISOString().slice(0, 10),
    isKR: Boolean(rrCurrent.isKR),
  };
  const list = getDrawingsForKey(key);
  pushUndoSnapshot(key);
  list.push({
    id: setupId,
    type: 'rr',
    color: '#089981',
    p1: { time: lastBar.time, futureBars: 0, price: Number(rrCurrent.nowP) },
    p2: { time: lastBar.time, futureBars: 14, price: Number(rrCurrent.stopPrice) },
    p3: { time: lastBar.time, futureBars: 14, price: Number(rrCurrent.targetPrice) },
    rrMeta,
  });
  saveDrawingsForKey(key);
  renderRrReviewBoard(false);
  closeRrPopup();
  currentTimeframe = tf;
  document.querySelectorAll('#tfBtns .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.tf === tf));
  switchTab('part3');
  loadChart(sym, null, true);
}

// --- 8D. PATCH v3.5 MY 1:2 RISK-REWARD DRAWING AUTO-REVIEW ---
let rrReviewLoading = false;
const rrLiveEvalCache = new Map();

function collectRrSetups() {
  const seen = new Set();
  const out = [];
  Object.entries(allDrawingsMap || {}).forEach(([key, arr]) => {
    if (!Array.isArray(arr)) return;
    arr.forEach(d => {
      if (d && d.rrMeta && d.rrMeta.setupId && !seen.has(d.rrMeta.setupId)) {
        seen.add(d.rrMeta.setupId);
        out.push({ key, ...d.rrMeta });
      }
    });
  });
  out.sort((a, b) => String(b.setupId || '').localeCompare(String(a.setupId || '')));
  return out;
}

function deleteRrSetup(key, setupId) {
  if (!key || !Array.isArray(allDrawingsMap[key])) return;
  pushUndoSnapshot(key);
  allDrawingsMap[key] = allDrawingsMap[key].filter(d => {
    if (!d) return false;
    if (d.rrMeta && d.rrMeta.setupId === setupId) return false;
    if (d.rrPairId === setupId) return false;
    return true;
  });
  saveDrawingsForKey(key);
  requestDrawRender();
  renderRrReviewBoard(false);
}

function jumpToRrSetupChart(symbol, tf) {
  currentTimeframe = tf || '1d';
  document.querySelectorAll('#tfBtns .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.tf === currentTimeframe));
  switchTab('part3');
  loadChart(symbol, null, true);
}

function gradeRrSetupData(s, livePrice, postBars) {
  const entry = Number(s.entryPrice);
  const tgt = Number(s.targetPrice);
  const stp = Number(s.stopPrice);
  if (!(entry > 0 && tgt > entry && stp > 0 && stp < entry)) {
    return { status: 'open', badge: '⏳ 확인 불가', cls: 'tag-neu', retPct: 0, progPct: 50, curPrice: livePrice || entry, hitDate: '' };
  }
  let hit = null;
  let hitDate = '';
  if (Array.isArray(postBars) && postBars.length > 0) {
    for (const b of postBars) {
      if (b.high >= tgt) { hit = 'win'; hitDate = b.time || ''; break; }
      if (b.low <= stp) { hit = 'loss'; hitDate = b.time || ''; break; }
    }
  }
  const curP = (livePrice != null && Number.isFinite(Number(livePrice)) && Number(livePrice) > 0) ? Number(livePrice) : entry;
  if (!hit) {
    if (curP >= tgt) { hit = 'win'; hitDate = new Date().toISOString().slice(0, 10); }
    else if (curP <= stp) { hit = 'loss'; hitDate = new Date().toISOString().slice(0, 10); }
  }
  const retPct = ((curP / entry) - 1) * 100;
  const rSpan = tgt - stp;
  const progPct = rSpan > 0 ? Math.max(0, Math.min(100, ((curP - stp) / rSpan) * 100)) : 50;
  if (hit === 'win') {
    const tPct = ((tgt / entry) - 1) * 100;
    return { status: 'win', badge: `🎯 2R 목표 달성 (+${tPct.toFixed(1)}%)`, cls: 'tag-up', retPct, progPct: 100, curPrice: curP, hitDate };
  }
  if (hit === 'loss') {
    const sPct = ((stp / entry) - 1) * 100;
    return { status: 'loss', badge: `🛑 1R 지지 이탈 (${sPct.toFixed(1)}%)`, cls: 'tag-dn', retPct, progPct: 0, curPrice: curP, hitDate };
  }
  const toTgtPct = ((tgt / curP) - 1) * 100;
  return { status: 'open', badge: `⏳ 진행 중 (${retPct >= 0 ? '+' : ''}${retPct.toFixed(1)}% · 목표까지 +${Math.max(0, toTgtPct).toFixed(1)}%)`, cls: retPct >= 0 ? 'tag-up' : 'tag-neu', retPct, progPct, curPrice: curP, hitDate: '' };
}

async function renderRrReviewBoard(forceFetch = false) {
  const body = document.getElementById('rrReviewBody');
  const sumEl = document.getElementById('rrReviewSummary');
  if (!body || !sumEl) return;
  const setups = collectRrSetups();
  if (!setups.length) {
    sumEl.textContent = '저장된 타점 없음';
    body.innerHTML = `<span class="muted">내 계좌 종합 처방에서 종목 이름을 눌러 <b>[메인 차트에 이 1:2 작도선 옮기기]</b>를 실행하면 자동으로 복기 리스트에 등록됩니다.</span>`;
    return;
  }
  if (rrReviewLoading && !forceFetch) return;
  rrReviewLoading = true;
  const tfLabels = { '1d': '일봉', '1wk': '주봉', '1mo': '월봉' };
  try {
    const rowsData = await Promise.all(setups.map(async s => {
      const pfHit = pfLastAnalyzed.find(x => !x.error && (x.resolved === s.symbol || x.ticker === s.symbol));
      let livePrice = pfHit && Number.isFinite(pfHit.nowP) ? pfHit.nowP : null;
      let postBars = [];
      const cacheKey = `${s.symbol}__${s.createdAt}`;
      if (!forceFetch && rrLiveEvalCache.has(cacheKey)) {
        const c = rrLiveEvalCache.get(cacheKey);
        if (livePrice == null) livePrice = c.livePrice;
        postBars = c.postBars || [];
      } else if (IS_VERCEL || LIVE_RELAY_BASE || forceFetch) {
        try {
          const live = await fetchLiveYahooChart(s.symbol, '3mo', '1d');
          if (live) {
            const parsed = parseYahooToChartData(live.res, live.resolvedTicker);
            const cs = (parsed && Array.isArray(parsed.candles)) ? parsed.candles : [];
            if (cs.length) {
              livePrice = cs[cs.length - 1].close;
              postBars = cs.filter(c => c.time && s.createdAt && c.time > s.createdAt);
              rrLiveEvalCache.set(cacheKey, { livePrice, postBars });
            }
          }
        } catch (e) {}
      }
      const g = gradeRrSetupData(s, livePrice, postBars);
      return { ...s, ...g };
    }));

    const wins = rowsData.filter(x => x.status === 'win').length;
    const losses = rowsData.filter(x => x.status === 'loss').length;
    const opens = rowsData.filter(x => x.status === 'open').length;
    const closed = wins + losses;
    const winRateTxt = closed > 0 ? ` · 승률 ${Math.round((wins / closed) * 100)}% (손익분기 33.3%)` : ' · 손익분기 승률 33.3%';
    sumEl.innerHTML = `총 <b>${rowsData.length}</b>건 · <span class="up">달성 ${wins}</span> / <span class="dn">이탈 ${losses}</span> / 진행 ${opens}${winRateTxt}`;

    const trHtml = rowsData.map(r => {
      const isKR = Boolean(r.isKR || String(r.symbol || '').endsWith('.KS') || String(r.symbol || '').endsWith('.KQ'));
      const safeKey = String(r.key || '').replace(/'/g, '');
      const safeId = String(r.setupId || '').replace(/'/g, '');
      const safeSym = String(r.symbol || '').replace(/'/g, '');
      const safeTf = String(r.tf || '1d').replace(/'/g, '');
      return `
        <tr>
          <td style="cursor:pointer;" onclick="jumpToRrSetupChart('${safeSym}', '${safeTf}')">
            <b style="color:var(--primary);text-decoration:underline;">${escapeHtml(r.name || r.symbol)}</b>
            <span class="pill" style="font-size:10px;padding:1px 5px;margin-left:3px;">${tfLabels[r.tf] || r.tf}</span>
            <div class="muted" style="font-size:10.8px;">등록 ${escapeHtml(r.createdAt || '')}${r.hitDate ? ` → 판정 ${escapeHtml(r.hitDate)}` : ''}</div>
          </td>
          <td class="nw">${formatRrPrice(r.entryPrice, isKR)}</td>
          <td class="nw"><span class="up">${formatRrPrice(r.targetPrice, isKR)}</span><div class="dn" style="font-size:10.8px;">손절 ${formatRrPrice(r.stopPrice, isKR)}</div></td>
          <td class="nw"><b>${formatRrPrice(r.curPrice, isKR)}</b></td>
          <td style="min-width:155px;">
            <span class="${r.cls}" style="font-size:11px;">${r.badge}</span>
            <div style="height:5px;border-radius:99px;background:rgba(148,163,184,0.16);margin-top:5px;overflow:hidden;">
              <div style="height:100%;width:${r.progPct.toFixed(0)}%;background:${r.status === 'win' ? 'var(--up)' : (r.status === 'loss' ? 'var(--down)' : 'var(--primary)')};"></div>
            </div>
          </td>
          <td><button type="button" class="btn dark" style="padding:3px 7px;font-size:11px;" onclick="deleteRrSetup('${safeKey}', '${safeId}')" title="타점 및 차트 작도선 삭제">✕</button></td>
        </tr>`;
    }).join('');
    body.innerHTML = `<div class="swipe-hint">← 표를 좌우로 밀어보세요 →</div><div class="tbl-wrap"><table style="font-size:12.5px;"><thead><tr><th>종목 · 봉</th><th>기준가</th><th>2R 목표 / 1R 지지</th><th>현재가</th><th>자동 채점</th><th>삭제</th></tr></thead><tbody>${trHtml}</tbody></table></div>`;
  } finally {
    rrReviewLoading = false;
  }
}


// --- 8E. PATCH v3.9 READ-ONLY UNIFIED WEALTH LEDGER, CSV, SNAPSHOT DIFF, BYOK & HOLDING NEWS ---
const PF_WEALTH_KEY = 'qcc_wealth_ledger_v1';
const PF_BYOK_KEY = 'qcc_byok_broker_v1';
const PF_NEWS_CACHE_KEY = 'qcc_pf_news_cache_v1';

let wealthLedger = { cash_accounts: [], insurances: [], snapshots: [], journal: [] };

function loadWealthLedger() {
  try {
    const raw = JSON.parse(localStorage.getItem(PF_WEALTH_KEY) || 'null');
    if (raw && typeof raw === 'object') {
      wealthLedger = {
        cash_accounts: Array.isArray(raw.cash_accounts) ? raw.cash_accounts.slice(0, 20) : [],
        insurances: Array.isArray(raw.insurances) ? raw.insurances.slice(0, 20) : [],
        snapshots: Array.isArray(raw.snapshots) ? raw.snapshots.slice(-12) : [],
        journal: Array.isArray(raw.journal) ? raw.journal.slice(-40) : [],
      };
    }
  } catch (e) {}
  renderWealthSummary();
  renderDiffAndJournal();
}

function saveWealthLedger() {
  try { localStorage.setItem(PF_WEALTH_KEY, JSON.stringify(wealthLedger)); } catch (e) {}
}

function getWealthTotals() {
  const cashAccSum = (wealthLedger.cash_accounts || []).reduce((a, b) => a + (Math.max(0, Number(b.amount_krw) || 0)), 0);
  const cashTotalKrw = cashAccSum > 0 ? cashAccSum : Math.max(0, Number(pfState.cash_krw) || 0);
  const insTotalKrw = (wealthLedger.insurances || []).reduce((a, b) => a + (Math.max(0, Number(b.surrender_krw) || 0)), 0);
  const insMonthlyKrw = (wealthLedger.insurances || []).reduce((a, b) => a + (Math.max(0, Number(b.monthly_krw) || 0)), 0);
  return { cashTotalKrw, insTotalKrw, insMonthlyKrw };
}

function addCashAccount() {
  const lEl = document.getElementById('wlCashLbl');
  const aEl = document.getElementById('wlCashAmtMan');
  const label = String(lEl ? lEl.value : '').trim().slice(0, 32);
  const amtMan = Number(aEl ? aEl.value : 0);
  if (!label || !(amtMan >= 0)) {
    alert('계좌명과 금액(만원)을 입력해 주세요.');
    return;
  }
  const amount_krw = Math.round(amtMan * 10000);
  const idx = wealthLedger.cash_accounts.findIndex(x => x.label === label);
  if (idx >= 0) wealthLedger.cash_accounts[idx].amount_krw = amount_krw;
  else if (wealthLedger.cash_accounts.length < 20) wealthLedger.cash_accounts.push({ label, amount_krw });
  const totCash = wealthLedger.cash_accounts.reduce((a, b) => a + (Number(b.amount_krw) || 0), 0);
  pfState.cash_krw = Math.round(totCash);
  const cmEl = document.getElementById('pfCashMan');
  if (cmEl) cmEl.value = Math.round(totCash / 10000);
  if (lEl) lEl.value = '';
  if (aEl) aEl.value = '';
  saveWealthLedger();
  persistPortfolio();
  renderWealthSummary();
  if (pfLastAnalyzed.length) renderPortfolioTableAndAdvice();
}

function removeCashAccount(idx) {
  wealthLedger.cash_accounts.splice(idx, 1);
  if (wealthLedger.cash_accounts.length > 0) {
    const totCash = wealthLedger.cash_accounts.reduce((a, b) => a + (Number(b.amount_krw) || 0), 0);
    pfState.cash_krw = Math.round(totCash);
    const cmEl = document.getElementById('pfCashMan');
    if (cmEl) cmEl.value = Math.round(totCash / 10000);
  }
  saveWealthLedger();
  persistPortfolio();
  renderWealthSummary();
  if (pfLastAnalyzed.length) renderPortfolioTableAndAdvice();
}

function addInsuranceItem() {
  const nEl = document.getElementById('wlInsName');
  const cEl = document.getElementById('wlInsCat');
  const sEl = document.getElementById('wlInsSurMan');
  const mEl = document.getElementById('wlInsMonMan');
  const name = String(nEl ? nEl.value : '').trim().slice(0, 40);
  const category = (cEl && cEl.value === '보장성') ? '보장성' : '저축성';
  const surrender_krw = Math.max(0, Math.round((Number(sEl ? sEl.value : 0) || 0) * 10000));
  const monthly_krw = Math.max(0, Math.round((Number(mEl ? mEl.value : 0) || 0) * 10000));
  if (!name || (surrender_krw === 0 && monthly_krw === 0)) {
    alert('보험명과 해약환급금 또는 월 납입보험료(만원)를 입력해 주세요.');
    return;
  }
  const idx = wealthLedger.insurances.findIndex(x => x.name === name);
  const row = { name, category, surrender_krw, monthly_krw };
  if (idx >= 0) wealthLedger.insurances[idx] = row;
  else if (wealthLedger.insurances.length < 20) wealthLedger.insurances.push(row);
  if (nEl) nEl.value = '';
  if (sEl) sEl.value = '';
  if (mEl) mEl.value = '';
  saveWealthLedger();
  renderWealthSummary();
}

function removeInsuranceItem(idx) {
  wealthLedger.insurances.splice(idx, 1);
  saveWealthLedger();
  renderWealthSummary();
}

function renderWealthSummary() {
  const bar = document.getElementById('pfWealthSummaryBar');
  const lists = document.getElementById('pfWealthLists');
  if (!bar || !lists) return;
  const stockValKrw = pfLastAnalyzed.filter(x => !x.error).reduce((a, b) => a + (Number(b.valKrw) || 0), 0);
  const { cashTotalKrw, insTotalKrw, insMonthlyKrw } = getWealthTotals();
  const grand = stockValKrw + cashTotalKrw + insTotalKrw;
  const fmtMan = (v) => `${Math.round(v / 10000).toLocaleString('ko-KR')}만 원`;
  const pct = (v) => grand > 0 ? `${((v / grand) * 100).toFixed(1)}%` : '0%';
  bar.innerHTML = grand > 0
    ? `<b>총 파악 재산: ${fmtMan(grand)}</b> &nbsp;·&nbsp; 📈 주식 <b>${fmtMan(stockValKrw)}</b> (${pct(stockValKrw)}) &nbsp;·&nbsp; 💵 현금·예적금 <b>${fmtMan(cashTotalKrw)}</b> (${pct(cashTotalKrw)}) &nbsp;·&nbsp; 🛡️ 보험 환급금 <b>${fmtMan(insTotalKrw)}</b> (${pct(insTotalKrw)})${insMonthlyKrw > 0 ? ` <span class="muted">(월납 ${fmtMan(insMonthlyKrw)})</span>` : ''}`
    : '재산 데이터를 입력하면 주식·현금·보험 합산 현황이 표시됩니다.';

  const cashHtml = (wealthLedger.cash_accounts || []).map((c, i) =>
    `<span class="diff-chip">💵 ${escapeHtml(c.label)} <b>${fmtMan(c.amount_krw)}</b> <a href="#" style="color:var(--down);text-decoration:none;margin-left:3px;" onclick="removeCashAccount(${i});return false;">×</a></span>`
  ).join('');
  const insHtml = (wealthLedger.insurances || []).map((x, i) =>
    `<span class="diff-chip">🛡️ [${escapeHtml(x.category)}] ${escapeHtml(x.name)}${x.surrender_krw ? ` 환급 <b>${fmtMan(x.surrender_krw)}</b>` : ''}${x.monthly_krw ? ` 월 ${fmtMan(x.monthly_krw)}` : ''} <a href="#" style="color:var(--down);text-decoration:none;margin-left:3px;" onclick="removeInsuranceItem(${i});return false;">×</a></span>`
  ).join('');
  lists.innerHTML = (cashHtml || insHtml) ? `${cashHtml}${insHtml}` : '<span class="muted" style="font-size:11px;">등록된 현금 계좌·보험이 없습니다.</span>';
}

// --- Client-Side CSV Parser v5.2.4 (KakaoPay / Toss / Kiwoom hardened, Zero bytes sent to server) ---
function parseCsvLine(line) {
  const out = [];
  let cur = '', inQ = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (ch === '"') {
      if (inQ && line[i + 1] === '"') { cur += '"'; i++; continue; }
      inQ = !inQ;
      continue;
    }
    if (ch === ',' && !inQ) { out.push(cur.trim()); cur = ''; continue; }
    cur += ch;
  }
  out.push(cur.trim());
  return out;
}

function parseCsvNumber(val) {
  const cleaned = String(val ?? '').replace(/[,주원₩$%'\s]/g, '').replace(/(USD|KRW)/gi, '').trim();
  if (!cleaned) return NaN;
  const n = Number(cleaned);
  return Number.isFinite(n) ? n : NaN;
}

function cleanBrokerNameAndCode(rawTk, rawNm, rawMarket) {
  const isKosdaq = /코스닥|kosdaq|\bkq\b/i.test(String(rawMarket || ''));
  const krSuffix = isKosdaq ? '.KQ' : '.KS';
  let code = String(rawTk || '').replace(/^['"`]+|['"`]+$/g, '').trim();
  let name = String(rawNm || '').replace(/^['"`]+|['"`]+$/g, '').trim();

  // Extract 6-digit Korean code from ISIN (e.g. KR7005930003) or A005930
  const isinM = code.match(/^KR7(\d{6})\d{3}$/i);
  if (isinM) code = isinM[1] + krSuffix;
  else {
    const kr6M = code.match(/^A?(\d{6})$/i);
    if (kr6M) code = kr6M[1] + krSuffix;
  }

  // Extract embedded ticker/code inside parentheses of stock name (e.g. "엔비디아 (NVDA)", "삼성전자(005930)")
  let embedded = '';
  const parenM = name.match(/\(([A-Za-z][A-Za-z0-9.\-]{0,9}|\d{6})\)/);
  if (parenM) {
    embedded = /^\d{6}$/.test(parenM[1]) ? (parenM[1] + krSuffix) : parenM[1].toUpperCase();
  }

  // Clean common Korean broker name variants while keeping preferred-share suffix ("우")
  const cleanedName = name
    .replace(/\(([A-Za-z][A-Za-z0-9.\-]{0,9}|\d{6})\)/g, '')
    .replace(/\(주\)|㈜|주식회사|\(보통주\)|보통주식|보통주/g, '')
    .replace(/\s+/g, ' ')
    .trim();

  return { code, embedded, cleanedName, rawName: name, krSuffix };
}

function inferCsvCurrency(rawCur, rawAvg, ticker, avgNum) {
  const cStr = String(rawCur || '');
  const aStr = String(rawAvg || '');
  if (/usd|\$|달러/i.test(cStr) || aStr.includes('$') || /\busd\b/i.test(aStr)) return 'USD';
  if (/krw|원|₩/i.test(cStr) || /[원₩]|\bkrw\b/i.test(aStr)) return 'KRW';
  if (/\.(KS|KQ)$/i.test(String(ticker || ''))) return 'KRW';
  if (/^[A-Z][A-Z0-9.\-]{0,9}$/.test(String(ticker || '')) && avgNum > 0 && avgNum < 5000) return 'USD';
  return 'KRW';
}

function kstStampNow() {
  const d = new Date(Date.now() + 9 * 3600 * 1000);
  const pad = (n) => String(n).padStart(2, '0');
  return `${d.getUTCFullYear()}-${pad(d.getUTCMonth() + 1)}-${pad(d.getUTCDate())} ${pad(d.getUTCHours())}:${pad(d.getUTCMinutes())} KST`;
}

async function parsePortfolioCsvText(txt, opts = {}) {
  const resolver = typeof opts.resolver === 'function'
    ? opts.resolver
    : (typeof resolveTickerAsync === 'function' ? resolveTickerAsync : null);
  const defaultFx = Number(opts.defaultFxRate) > 500
    ? Number(opts.defaultFxRate)
    : ((typeof USDKRW_RATE !== 'undefined' && Number(USDKRW_RATE) > 500) ? Number(USDKRW_RATE) : 1450);

  const rawLines = String(txt || '').replace(/^\uFEFF/, '').split(/\r?\n/);
  const lines = rawLines.map((l, idx) => ({ rowNo: idx + 1, text: l.trim() })).filter(x => x.text.length > 0);
  if (lines.length < 2) {
    return {
      ok: false,
      error: 'CSV 행이 부족합니다. (헤더 + 1개 이상 종목 필요)',
      parsed: [],
      auditLog: [],
      meta: { lineCount: lines.length, hdrRowNo: 0, rawHeaders: lines[0] ? parseCsvLine(lines[0].text) : [], detectedCols: [] },
      stats: { totalRows: 0, matched: 0, merged: 0, dupSkipped: 0, sold: 0, failed: 0 },
    };
  }

  // KakaoPay / Toss / Kiwoom CSVs may place 1~6 metadata rows above the actual column header
  let hdrIdx = 0;
  for (let r = 0; r < Math.min(lines.length - 1, 8); r++) {
    const cand = parseCsvLine(lines[r].text).map(h => h.replace(/\s+/g, '').toLowerCase());
    const hasName = cand.some(h => /티커|종목|주식명|자산명|상품명|ticker|symbol|code|name|stock/.test(h));
    const hasQty = cand.some(h => /수량|잔고|보유수량|보유주수|주수|체결수량|qty|shares|quantity/.test(h));
    const hasAvg = cand.some(h => /평단|평균매입|매입가|매입단가|평균단가|구매단가|체결단가|체결가|단가|내평균|avg|cost|price/.test(h));
    if (hasName && hasQty && hasAvg) { hdrIdx = r; break; }
  }

  const rawHeaders = parseCsvLine(lines[hdrIdx].text);
  const hdr = rawHeaders.map(h => h.replace(/\s+/g, '').toLowerCase());
  const findCol = (re) => hdr.findIndex(h => re.test(h));
  const cTk = findCol(/티커|종목코드|단축코드|isin|ticker|symbol|code/);
  let cNm = hdr.findIndex((h, idx) => idx !== cTk && /종목명|주식명|자산명|상품명|name|stock/.test(h));
  if (cNm < 0) cNm = hdr.findIndex((h, idx) => idx !== cTk && /종목/.test(h));
  const cQty = findCol(/보유수량|보유주수|체결수량|수량|잔고|주수|qty|shares|quantity/);
  const cAvg = findCol(/평균매입|매입단가|평균단가|구매단가|체결단가|체결가|내평균|평단|매입가|단가|avg|cost|price/);
  const cCur = findCol(/통화|화폐|결제통화|currency|cur/);
  const cSide = findCol(/거래구분|매매구분|구분|유형|side|type/);
  const cFee = findCol(/수수료|매매수수료|fee|commission/);
  const cTax = findCol(/제세금|거래세|세금|tax/);
  const cFx = findCol(/환율|적용환율|fx|exchange/);
  const cRef = findCol(/주문번호|체결번호|거래번호|거래일시|체결일시|거래일자|일자|일시|order|exec|date|time/);
  const cMkt = findCol(/시장|거래소|market|exchange_code/);

  const detectedCols = [
    cTk >= 0 ? `종목코드(${rawHeaders[cTk]})` : null,
    cNm >= 0 ? `종목명(${rawHeaders[cNm]})` : null,
    cQty >= 0 ? `수량(${rawHeaders[cQty]})` : null,
    cAvg >= 0 ? `단가(${rawHeaders[cAvg]})` : null,
    cCur >= 0 ? `통화(${rawHeaders[cCur]})` : null,
    cSide >= 0 ? `구분(${rawHeaders[cSide]})` : null,
    cFee >= 0 ? `수수료(${rawHeaders[cFee]})` : null,
    cTax >= 0 ? `세금(${rawHeaders[cTax]})` : null,
    cFx >= 0 ? `환율(${rawHeaders[cFx]})` : null,
    cMkt >= 0 ? `시장(${rawHeaders[cMkt]})` : null,
  ].filter(Boolean);
  const meta = { lineCount: lines.length, hdrRowNo: lines[hdrIdx].rowNo, rawHeaders, detectedCols };

  if ((cTk < 0 && cNm < 0) || cQty < 0 || cAvg < 0) {
    const missing = [];
    if (cTk < 0 && cNm < 0) missing.push('종목명/종목코드');
    if (cQty < 0) missing.push('수량');
    if (cAvg < 0) missing.push('평단/체결단가');
    return {
      ok: false,
      error: `필수 열 누락(${missing.join(', ')}) — 감지된 헤더(#${meta.hdrRowNo}행): [${rawHeaders.join(' | ')}]`,
      parsed: [],
      auditLog: [{ rowNo: meta.hdrRowNo, status: 'FAIL', rawLine: lines[hdrIdx].text, matchedTicker: '헤더 오류', reason: `필수 열(${missing.join(', ')})을 찾지 못했습니다.` }],
      meta,
      stats: { totalRows: Math.max(0, lines.length - hdrIdx - 1), matched: 0, merged: 0, dupSkipped: 0, sold: 0, failed: 1 },
    };
  }

  const holdingsMap = new Map();
  const seenTxKeys = new Set();
  const seenExactRows = new Set();
  const isValidTickerFmt = (t) => /^(\d{6}\.(KS|KQ)|[A-Z]{1,5}([.\-][A-Z]{1,3})?)$/.test(String(t || ''));
  const auditLog = [];
  const stats = { totalRows: 0, matched: 0, merged: 0, dupSkipped: 0, sold: 0, failed: 0 };

  for (let i = hdrIdx + 1; i < lines.length; i++) {
    const { rowNo, text: rawLine } = lines[i];
    const cols = parseCsvLine(rawLine);
    // Skip summary / footer rows (합계, 총계, 소계)
    const firstCell = String(cols[0] || '').replace(/\s+/g, '');
    if (/^(합계|총계|소계|total|summary)$/i.test(firstCell)) continue;
    stats.totalRows++;

    const rawTk = cTk >= 0 ? String(cols[cTk] || '').trim() : '';
    const rawNm = cNm >= 0 ? String(cols[cNm] || '').trim() : rawTk;
    const rawMkt = cMkt >= 0 ? String(cols[cMkt] || '').trim() : '';
    const cleaned = cleanBrokerNameAndCode(rawTk, rawNm, rawMkt);

    let tk = '';
    if (cleaned.code) {
      tk = normalizeTicker(cleaned.code);
      if (/^\d{6}\.KS$/i.test(tk) && cleaned.krSuffix === '.KQ') tk = tk.replace(/\.KS$/i, '.KQ');
    }
    if (!tk || /[가-힣]/.test(tk)) {
      if (cleaned.embedded) tk = normalizeTicker(cleaned.embedded);
    }
    if (!tk || /[가-힣]/.test(tk)) {
      const candName = cleaned.cleanedName || cleaned.rawName;
      tk = normalizeTicker(candName);
      if (tk && /[가-힣]/.test(tk) && resolver) {
        try {
          const resolved = await resolver(candName);
          if (resolved) tk = resolved;
        } catch (_e) {}
      }
    }

    const qty = parseCsvNumber(cols[cQty]);
    const avgRaw = String(cols[cAvg] || '');
    const basePrice = parseCsvNumber(avgRaw);
    const fee = cFee >= 0 ? (parseCsvNumber(cols[cFee]) || 0) : 0;
    const tax = cTax >= 0 ? (parseCsvNumber(cols[cTax]) || 0) : 0;
    const rowFx = cFx >= 0 ? parseCsvNumber(cols[cFx]) : NaN;
    const fxRate = (Number.isFinite(rowFx) && rowFx > 500) ? rowFx : defaultFx;
    const sideRaw = cSide >= 0 ? String(cols[cSide] || '').trim() : '';
    const isSell = /매도|판매|출고|sell/i.test(sideRaw);
    const refRaw = cRef >= 0 ? String(cols[cRef] || '').trim() : '';

    // Strict validation with transparent failure reporting (rejects unregistered/malformed ASCII like XYZ999)
    if (!tk || /[가-힣]/.test(tk) || !isValidTickerFmt(tk)) {
      stats.failed++;
      auditLog.push({ rowNo, status: 'FAIL', rawLine, matchedTicker: tk || '미매칭', reason: `종목코드 유효성 실패 ("${rawNm || rawTk || '빈 값'}")` });
      continue;
    }
    if (!(qty > 0) || !(basePrice > 0)) {
      stats.failed++;
      auditLog.push({ rowNo, status: 'FAIL', rawLine, matchedTicker: tk, reason: `수량(${cols[cQty] || '0'}) 또는 단가(${cols[cAvg] || '0'}) 오류` });
      continue;
    }

    const curRaw = cCur >= 0 ? String(cols[cCur] || '') : '';
    const cur = inferCsvCurrency(curRaw, avgRaw, tk, basePrice);

    // Exact duplicate transaction guard (works BOTH with timestamp/orderId column AND for identical duplicate rows without one)
    if (refRaw) {
      const txKey = `${refRaw}|${isSell ? 'S' : 'B'}|${tk}|${qty}|${basePrice}|${cur}`;
      if (seenTxKeys.has(txKey)) {
        stats.dupSkipped++;
        auditLog.push({ rowNo, status: 'DUP_SKIP', rawLine, matchedTicker: tk, reason: `중복 거래 제외 (동일 기준 "${refRaw}" · ${qty}주 · ${basePrice})` });
        continue;
      }
      seenTxKeys.add(txKey);
    } else {
      const exactKey = `${isSell ? 'S' : 'B'}|${tk}|${qty}|${basePrice}|${cur}|${fee}|${tax}`;
      if (seenExactRows.has(exactKey)) {
        stats.dupSkipped++;
        auditLog.push({ rowNo, status: 'DUP_SKIP', rawLine, matchedTicker: tk, reason: `완전 동일 중복 행 제외 (${qty}주 · ${basePrice} ${cur})` });
        continue;
      }
      seenExactRows.add(exactKey);
    }

    // Effective unit price including buy fee/tax (if fee/tax is in same currency as basePrice)
    const extraCost = (!isSell && (fee + tax) > 0) ? (fee + tax) : 0;
    const effPrice = extraCost > 0 ? Number(((qty * basePrice + extraCost) / qty).toFixed(cur === 'USD' ? 4 : 2)) : basePrice;
    const displayName = (cleaned.cleanedName || cleaned.rawName || tk).slice(0, 50);

    const prev = holdingsMap.get(tk);
    if (isSell) {
      if (!prev) {
        stats.failed++;
        auditLog.push({ rowNo, status: 'FAIL', rawLine, matchedTicker: tk, reason: `매도 행 단독 등장 (기존 보유 수량 없음: -${qty}주)` });
        continue;
      }
      const remQty = Number((prev.qty - qty).toFixed(6));
      stats.sold++;
      if (remQty <= 0.00001) {
        holdingsMap.delete(tk);
        auditLog.push({ rowNo, status: 'SELL_CLOSED', rawLine, matchedTicker: tk, reason: `전량 매도 청산 (${prev.qty}주 - ${qty}주 = 0주)` });
      } else {
        prev.qty = remQty;
        auditLog.push({ rowNo, status: 'SELL_REDUCED', rawLine, matchedTicker: tk, reason: `부분 매도 반영 (잔여 ${remQty}주 · 평단 ${prev.avg_price} ${prev.avg_currency} 유지)` });
      }
      continue;
    }

    if (!prev) {
      holdingsMap.set(tk, {
        ticker: tk,
        name_kr: displayName,
        qty: Number(qty.toFixed(6)),
        avg_price: effPrice,
        avg_currency: cur,
        fee_total: extraCost,
        fills: 1,
      });
      if (extraCost > 0) {
        auditLog.push({ rowNo, status: 'FEE_ADJ', rawLine, matchedTicker: tk, reason: `수수료·세금(${extraCost} ${cur}) 반영 평단 ${basePrice}→${effPrice}` });
      }
    } else {
      // Same ticker partial fill / split buy / fractional-share merge (normalize mixed KRW/USD via FX)
      let addPrice = effPrice;
      let fxNote = '';
      if (prev.avg_currency !== cur) {
        if (prev.avg_currency === 'USD' && cur === 'KRW') {
          addPrice = Number((effPrice / fxRate).toFixed(4));
          fxNote = ` · 환율 ${fxRate} 적용(${effPrice}원→$${addPrice})`;
        } else if (prev.avg_currency === 'KRW' && cur === 'USD') {
          prev.avg_price = Number((prev.avg_price / fxRate).toFixed(4));
          prev.avg_currency = 'USD';
          fxNote = ` · 환율 ${fxRate} 적용(기존 KRW→USD 통일)`;
        }
      }
      const newQty = Number((prev.qty + qty).toFixed(6));
      const newAvg = Number((((prev.qty * prev.avg_price) + (qty * addPrice)) / newQty).toFixed(prev.avg_currency === 'USD' ? 4 : 2));
      prev.qty = newQty;
      prev.avg_price = newAvg;
      prev.fee_total = Number(((prev.fee_total || 0) + extraCost).toFixed(2));
      prev.fills = (prev.fills || 1) + 1;
      stats.merged++;
      auditLog.push({ rowNo, status: 'MERGED', rawLine, matchedTicker: tk, reason: `부분 체결/분할 합산 (${prev.fills}건 누적 ${newQty}주 · 가중평단 ${newAvg} ${prev.avg_currency}${fxNote})` });
    }
  }

  const parsed = Array.from(holdingsMap.values()).slice(0, 30);
  stats.matched = parsed.length;
  return { ok: true, error: null, parsed, auditLog, meta, stats };
}

function renderCsvAuditDetails(auditLog, forceOpen = false) {
  if (!Array.isArray(auditLog) || !auditLog.length) return '';
  return `<details ${forceOpen ? 'open' : ''} style="margin-top:6px;font-size:11px;background:var(--surface);border:1px solid var(--border);border-radius:6px;padding:6px 8px;">
    <summary style="cursor:pointer;color:var(--text-2);font-weight:600;">🔍 파싱 감사 로그 (${auditLog.length}건 — 실패·중복·합산 원본 행 확인) ▾</summary>
    <div style="margin-top:6px;display:flex;flex-direction:column;gap:4px;max-height:200px;overflow:auto;">
      ${auditLog.map(a => {
        const bCls = a.status === 'FAIL' ? 'tag-dn' : (a.status === 'DUP_SKIP' ? 'tag-neu' : 'pill');
        return `<div style="border-top:1px dashed var(--border);padding-top:4px;line-height:1.4;">
          <span class="${bCls}" style="font-size:9.8px;padding:1px 5px;">${escapeHtml(a.status)}</span>
          <b>#${a.rowNo} → ${escapeHtml(a.matchedTicker)}</b> · ${escapeHtml(a.reason)}
          <div class="muted" style="font-family:'JetBrains Mono',monospace;font-size:10.2px;word-break:break-all;">원본: ${escapeHtml(a.rawLine)}</div>
        </div>`;
      }).join('')}
    </div>
  </details>`;
}

async function processPortfolioCsvText(txt, fileName = 'upload.csv') {
  const st = document.getElementById('pfScanStatus');
  if (st) st.innerHTML = `⏳ <b>${escapeHtml(fileName)}</b> 브라우저 로컬 분석 중... (서버 전송 0B)`;
  const res = await parsePortfolioCsvText(txt);
  const meta = res.meta || { lineCount: 0, hdrRowNo: 0, detectedCols: [] };
  const colsTxt = meta.detectedCols && meta.detectedCols.length ? meta.detectedCols.join(' · ') : '인식된 필수 열 없음';
  const fileMetaLine = `<div class="muted" style="font-size:11px;margin-top:3px;">📄 <b>${escapeHtml(fileName)}</b> · 총 <b>${meta.lineCount}행</b> (헤더 #${meta.hdrRowNo || '-'}행) · 인식 열: ${escapeHtml(colsTxt)}</div>`;

  if (!res.ok) {
    renderScanPreview([], 'CSV 로컬 파싱 실패 (서버 전송 0B)');
    const detailHtml = renderCsvAuditDetails(res.auditLog, true);
    if (st) st.innerHTML = `<span class="dn">⚠️ CSV 분석 실패: ${escapeHtml(res.error)}</span>${fileMetaLine}${detailHtml}`;
    return res;
  }

  renderScanPreview(res.parsed, 'CSV 로컬 파싱 (서버 전송 0B)');
  const { matched, merged, dupSkipped, sold, failed } = res.stats;
  const extraBits = [];
  if (merged > 0) extraBits.push(`합산 ${merged}건`);
  if (sold > 0) extraBits.push(`매도 ${sold}건`);
  if (dupSkipped > 0) extraBits.push(`중복제외 ${dupSkipped}건`);
  if (failed > 0) extraBits.push(`<span class="dn">실패 ${failed}건</span>`);
  const detailHtml = renderCsvAuditDetails(res.auditLog, failed > 0);
  if (st) {
    const headMsg = matched > 0
      ? `✅ CSV <b>${matched}개 종목</b> 로컬 분석 완료${extraBits.length ? ` (${extraBits.join(' · ')})` : ''} · 서버 전송 0B! 확인 후 등록하세요.`
      : `<span class="dn">⚠️ 인식된 유효 종목이 0건입니다${extraBits.length ? ` (${extraBits.join(' · ')})` : ''}. 아래 감사 로그에서 원본 행과 실패 사유를 확인하세요.</span>`;
    st.innerHTML = `${headMsg}${fileMetaLine}${detailHtml}`;
  }
  return res;
}

async function handlePortfolioCsvFile(file) {
  const st = document.getElementById('pfScanStatus');
  const fname = (file && file.name) ? file.name : 'portfolio.csv';
  if (st) st.innerHTML = `⏳ <b>${escapeHtml(fname)}</b> 파일 읽는 중... (브라우저 로컬 · 서버 전송 0B)`;
  try {
    const buf = await file.arrayBuffer();
    let txt = '';
    try {
      txt = new TextDecoder('utf-8', { fatal: true }).decode(buf).replace(/^\uFEFF/, '');
    } catch (_utfErr) {
      try { txt = new TextDecoder('euc-kr').decode(buf).replace(/^\uFEFF/, ''); }
      catch (_eucErr) { txt = new TextDecoder('utf-8').decode(buf).replace(/^\uFEFF/, ''); }
    }
    await processPortfolioCsvText(txt, fname);
  } catch (e) {
    if (st) st.innerHTML = `<span class="dn">⚠️ CSV 읽기 실패 (${escapeHtml(fname)}): ${escapeHtml(e && e.message ? e.message : '파일 인코딩/형식을 확인해 주세요.')}</span>`;
  }
}

async function runMaskedSampleCsvTest() {
  const sampleCsv = [
    '계좌번호,****-1234-56 (마스킹 샘플)',
    '조회일시,2026-12-31 13:30 KST',
    '거래일시,거래구분,시장,종목코드,종목명,체결수량,체결단가,통화,수수료,제세금,환율',
    '2026-12-20 09:10,매수,코스피,KR7005930003,삼성전자(보통주),10,72000,KRW,100,0,1450',
    '2026-12-20 09:10,매수,코스피,KR7005930003,삼성전자(보통주),10,72000,KRW,100,0,1450',
    '2026-12-21 10:00,매수,코스피,,주식회사 SK하이닉스,5,195000,KRW,0,0,1450',
    '2026-12-21 10:15,매수,코스닥,A247540,에코프로,3,85000,KRW,0,0,1450',
    '2026-12-22 23:35,매수,미국,,엔비디아 (NVDA),2,130.00,,2.00,0,1450',
    '2026-12-23 23:40,매수,미국,NVDA,엔비디아,0.5,140.00,USD,0.50,0,1450',
    '2026-12-24 23:50,매수,미국,AAPL,애플(AAPL),1,220.00,USD,0,0,1450',
    '2026-12-25 23:55,매수,미국,AAPL,애플,1,319000원,KRW,0,0,1450',
    '2026-12-26 23:59,매도,미국,NVDA,엔비디아,0.5,145.00,USD,0,0,1450',
    '2026-12-27 10:00,매도,코스닥,247540,에코프로,3,90000,KRW,0,0,1450',
    '2026-12-28 11:00,매수,코스피,,미등록가짜종목XYZ999,2,10000,KRW,0,0,1450',
    '2026-12-28 11:05,매수,미국,TSLA,테슬라,0,250.00,USD,0,0,1450',
    '2026-12-28 11:10,매도,미국,MSFT,마이크로소프트,1,430.00,USD,0,0,1450',
    '합계,,,,,25,,,,,,',
  ].join('\n');
  await processPortfolioCsvText(sampleCsv, 'masked_kakaopay_toss_sample.csv');
}

// --- Snapshot Diff & Direct-Investment Reflection Journal (failure_journal 2nd axis) ---
function computeWealthDiff(prevSnap, nextSnap) {
  if (!prevSnap || !nextSnap) return [];
  const diffs = [];
  const pMap = new Map((prevSnap.holdings || []).map(h => [h.ticker, h]));
  const nMap = new Map((nextSnap.holdings || []).map(h => [h.ticker, h]));
  const fmtAvg = (val, cur) => (String(cur || '').toUpperCase() === 'USD' ? `$${Number(val).toFixed(2)}` : `${Math.round(Number(val)).toLocaleString('ko-KR')}원`);
  for (const [tk, nh] of nMap.entries()) {
    const ph = pMap.get(tk);
    const label = nh.name_kr || tk;
    const nCur = (nh.avg_currency || (/\.(KS|KQ)$/i.test(tk) ? 'KRW' : 'USD')).toUpperCase();
    const pCur = ph ? (ph.avg_currency || nCur).toUpperCase() : nCur;
    if (!ph) {
      diffs.push(`🟢 신규 편입: ${label} ${Number(Number(nh.qty).toFixed(4))}주`);
    } else {
      const dq = nh.qty - ph.qty;
      if (Math.abs(dq) >= 0.0001) {
        diffs.push(dq > 0 ? `▲ 추가 매수: ${label} +${Number(dq.toFixed(4))}주` : `▼ 부분 축소: ${label} ${Number(dq.toFixed(4))}주`);
      }
      if (pCur === nCur && ph.avg_price > 0 && Math.abs(nh.avg_price - ph.avg_price) / ph.avg_price >= 0.005) {
        diffs.push(`⚖️ 평단 변동: ${label} ${fmtAvg(ph.avg_price, pCur)}→${fmtAvg(nh.avg_price, nCur)}`);
      }
    }
  }
  for (const [tk, ph] of pMap.entries()) {
    if (!nMap.has(tk)) diffs.push(`⚪ 전량 청산: ${ph.name_kr || tk} (${Number(Number(ph.qty).toFixed(4))}주)`);
  }
  const dc = (Number(nextSnap.cash_krw) || 0) - (Number(prevSnap.cash_krw) || 0);
  if (Math.abs(dc) >= 10000) {
    diffs.push(`💵 현금 변동: ${dc > 0 ? '+' : ''}${Math.round(dc / 10000).toLocaleString('ko-KR')}만 원`);
  }
  const di = (Number(nextSnap.ins_krw) || 0) - (Number(prevSnap.ins_krw) || 0);
  if (Math.abs(di) >= 10000) {
    diffs.push(`🛡️ 보험 환급 변동: ${di > 0 ? '+' : ''}${Math.round(di / 10000).toLocaleString('ko-KR')}만 원`);
  }
  return diffs;
}

function captureWealthSnapshot(autoFromScan = false) {
  const { cashTotalKrw, insTotalKrw } = getWealthTotals();
  const snap = {
    ts: kstStampNow(),
    holdings: (pfState.holdings || []).map(h => ({
      ticker: h.ticker,
      name_kr: h.name_kr || h.ticker,
      qty: Number(h.qty) || 0,
      avg_price: Number(h.avg_price) || 0,
      avg_currency: (h.avg_currency || (/\.(KS|KQ)$/i.test(String(h.ticker || '')) ? 'KRW' : 'USD')).toUpperCase(),
    })),
    cash_krw: Math.round(cashTotalKrw),
    ins_krw: Math.round(insTotalKrw),
    regime: (typeof BRAIN_CTX !== 'undefined' && BRAIN_CTX.macro_regime) ? BRAIN_CTX.macro_regime : '',
  };
  const prev = wealthLedger.snapshots.length ? wealthLedger.snapshots[wealthLedger.snapshots.length - 1] : null;
  const diffs = prev ? computeWealthDiff(prev, snap) : [];
  if (autoFromScan && prev && diffs.length === 0) return;
  wealthLedger.snapshots.push(snap);
  if (wealthLedger.snapshots.length > 12) wealthLedger.snapshots = wealthLedger.snapshots.slice(-12);
  if (diffs.length > 0) {
    wealthLedger.journal.push({
      ts: snap.ts,
      kind: 'DIFF',
      regime: snap.regime,
      note: diffs.slice(0, 5).join(' · '),
    });
    if (wealthLedger.journal.length > 40) wealthLedger.journal = wealthLedger.journal.slice(-40);
  }
  saveWealthLedger();
  renderDiffAndJournal();
}

function saveManualJournalEntry() {
  const el = document.getElementById('pfJournalNote');
  const note = String(el ? el.value : '').trim().slice(0, 160);
  if (!note) return;
  wealthLedger.journal.push({
    ts: kstStampNow(),
    kind: 'NOTE',
    regime: (typeof BRAIN_CTX !== 'undefined' && BRAIN_CTX.macro_regime) ? BRAIN_CTX.macro_regime : '',
    note,
  });
  if (wealthLedger.journal.length > 40) wealthLedger.journal = wealthLedger.journal.slice(-40);
  if (el) el.value = '';
  saveWealthLedger();
  renderDiffAndJournal();
}

function deleteJournalEntry(idx) {
  wealthLedger.journal.splice(idx, 1);
  saveWealthLedger();
  renderDiffAndJournal();
}

function renderDiffAndJournal() {
  const diffEl = document.getElementById('pfDiffOut');
  const jEl = document.getElementById('pfJournalList');
  if (diffEl) {
    const snaps = wealthLedger.snapshots || [];
    if (snaps.length >= 2) {
      const diffs = computeWealthDiff(snaps[snaps.length - 2], snaps[snaps.length - 1]);
      diffEl.innerHTML = diffs.length
        ? `최근 비교 (${escapeHtml(snaps[snaps.length - 2].ts)} → ${escapeHtml(snaps[snaps.length - 1].ts)}):<br>${diffs.map(d => `<span class="diff-chip">${escapeHtml(d)}</span>`).join('')}`
        : `최근 스냅샷(${escapeHtml(snaps[snaps.length - 1].ts)}) 기준 이전과 변동 없음`;
    } else if (snaps.length === 1) {
      diffEl.textContent = `기준 스냅샷 1건 저장됨 (${snaps[0].ts}) — 다음 변경/스캔 시 변화가 자동 비교됩니다.`;
    } else {
      diffEl.textContent = '스캔/등록 후 자동 또는 수동으로 스냅샷을 남기면 수량·평단·현금 변화가 감지됩니다.';
    }
  }
  if (jEl) {
    const rows = (wealthLedger.journal || []).slice(-6).reverse();
    jEl.innerHTML = rows.length
      ? rows.map((r, rIdx) => {
          const origIdx = wealthLedger.journal.length - 1 - rIdx;
          const badge = r.kind === 'DIFF' ? 'tag-neu' : 'pill';
          return `<div style="font-size:11.2px;margin-top:4px;display:flex;justify-content:space-between;gap:6px;align-items:flex-start;">
            <span><span class="${badge}" style="font-size:9.8px;padding:1px 5px;">${r.kind === 'DIFF' ? '변화' : '복기'}</span> <span class="muted">${escapeHtml(r.ts)}${r.regime ? ` · ${escapeHtml(r.regime)}` : ''}</span> ${escapeHtml(r.note)}</span>
            <a href="#" style="color:var(--muted);text-decoration:none;" onclick="deleteJournalEntry(${origIdx});return false;">×</a>
          </div>`;
        }).join('')
      : '<span class="muted" style="font-size:10.8px;">아직 복기 기록이 없습니다.</span>';
  }
}

// --- Adapter B: Read-Only BYOK Broker Client (LocalStorage only, never sent to Supabase) ---
function loadByokInputs() {
  try {
    const saved = JSON.parse(localStorage.getItem(PF_BYOK_KEY) || 'null');
    if (!saved) return;
    if (document.getElementById('byokBroker')) document.getElementById('byokBroker').value = saved.broker || 'kis';
    if (document.getElementById('byokMode')) document.getElementById('byokMode').value = saved.mode || 'real';
    if (document.getElementById('byokAccNo')) document.getElementById('byokAccNo').value = saved.accountNo || '';
    if (document.getElementById('byokAppKey')) document.getElementById('byokAppKey').value = saved.appKey || '';
    if (document.getElementById('byokAppSecret')) document.getElementById('byokAppSecret').value = saved.appSecret || '';
  } catch (e) {}
}

function clearByokKeys() {
  try { localStorage.removeItem(PF_BYOK_KEY); } catch (e) {}
  ['byokAppKey', 'byokAppSecret', 'byokAccNo'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
  });
  const st = document.getElementById('byokStatus');
  if (st) st.textContent = '로컬에 저장된 API 키를 완전히 삭제했습니다.';
}

async function syncFromByokBroker() {
  const broker = document.getElementById('byokBroker')?.value || 'kis';
  const mode = document.getElementById('byokMode')?.value || 'real';
  const accRaw = String(document.getElementById('byokAccNo')?.value || '').trim();
  const appKey = String(document.getElementById('byokAppKey')?.value || '').trim();
  const appSecret = String(document.getElementById('byokAppSecret')?.value || '').trim();
  const st = document.getElementById('byokStatus');
  if (!appKey || !appSecret) {
    if (st) st.innerHTML = '<span class="dn">조회전용 App Key / Secret Key를 입력해 주세요.</span>';
    return;
  }
  const [accNoPart, prdtPart] = accRaw.split('-');
  const accountNo = String(accNoPart || '').replace(/[^0-9]/g, '').slice(0, 8);
  const accountPrdtCd = String(prdtPart || '01').replace(/[^0-9]/g, '').slice(0, 2) || '01';
  try {
    localStorage.setItem(PF_BYOK_KEY, JSON.stringify({ broker, mode, accountNo: accRaw, appKey, appSecret }));
  } catch (e) {}
  if (st) st.textContent = '⏳ 조회전용 잔고를 불러오는 중... (키 서버 미저장)';
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/broker-proxy`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ broker, mode, appKey, appSecret, accountNo, accountPrdtCd, market: 'all' }),
    });
    const j = await r.json();
    if (!j || j.status !== 'OK') {
      if (st) st.innerHTML = `<span class="dn">⚠️ ${escapeHtml((j && j.error) || '잔고 조회 실패')}</span>`;
      return;
    }
    const label = broker === 'kiwoom' ? '키움 조회전용 API' : '한투(KIS) 조회전용 API';
    renderScanPreview(j.holdings || [], label, { byok_cash_krw: Number(j.cash_krw) || 0 });
    if (st) st.innerHTML = `<span class="up">✅ ${escapeHtml(j.note || '조회 완료')}</span>`;
  } catch (e) {
    if (st) st.innerHTML = '<span class="dn">⚠️ 네트워크 오류: 잠시 후 다시 시도해 주세요.</span>';
  }
}

// --- AES-GCM-256 Encrypted Backup / Restore (Zero central key storage) ---
function bytesToB64(u8) {
  let s = '';
  for (let i = 0; i < u8.length; i++) s += String.fromCharCode(u8[i]);
  return btoa(s);
}
function b64ToBytes(b64) {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
async function deriveAesKey(passphrase, salt) {
  const baseKey = await crypto.subtle.importKey('raw', new TextEncoder().encode(passphrase), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'PBKDF2', salt, iterations: 100000, hash: 'SHA-256' }, baseKey, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}

async function exportEncryptedWealthBackup() {
  if (!window.crypto || !crypto.subtle) {
    alert('이 브라우저에서는 암호화 백업을 지원하지 않습니다 (HTTPS 환경 필요).');
    return;
  }
  const pw = prompt('백업 파일 암호화 비밀번호를 입력해 주세요 (최소 6자 · 분실 시 복구 불가):');
  if (!pw || pw.length < 6) { alert('비밀번호는 최소 6자 이상이어야 합니다.'); return; }
  const incByok = confirm('브라우저에 저장된 조회전용 API 키(BYOK)도 암호화해 함께 백업할까요?');
  const payload = {
    version: 'v3.9',
    exported_at: new Date().toISOString(),
    pfState,
    wealthLedger,
    byok: incByok ? JSON.parse(localStorage.getItem(PF_BYOK_KEY) || 'null') : null,
  };
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const key = await deriveAesKey(pw, salt);
  const cipher = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, new TextEncoder().encode(JSON.stringify(payload))));
  const envelope = { alg: 'AES-GCM-256+PBKDF2', salt: bytesToB64(salt), iv: bytesToB64(iv), data: bytesToB64(cipher) };
  const blob = new Blob([JSON.stringify(envelope, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `quant_wealth_backup_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}

async function importEncryptedWealthBackup(file) {
  try {
    const envelope = JSON.parse(await file.text());
    if (!envelope || !envelope.salt || !envelope.iv || !envelope.data) {
      alert('유효한 암호화 백업 파일이 아닙니다.');
      return;
    }
    const pw = prompt('백업 파일 복호화 비밀번호를 입력해 주세요:');
    if (!pw) return;
    const key = await deriveAesKey(pw, b64ToBytes(envelope.salt));
    const plainBuf = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b64ToBytes(envelope.iv) }, key, b64ToBytes(envelope.data));
    const parsed = JSON.parse(new TextDecoder().decode(plainBuf));
    if (parsed.pfState && typeof parsed.pfState === 'object') {
      pfState = { ...pfState, ...parsed.pfState };
      applyPortfolioInputs();
      persistPortfolio();
    }
    if (parsed.wealthLedger && typeof parsed.wealthLedger === 'object') {
      wealthLedger = {
        cash_accounts: Array.isArray(parsed.wealthLedger.cash_accounts) ? parsed.wealthLedger.cash_accounts : [],
        insurances: Array.isArray(parsed.wealthLedger.insurances) ? parsed.wealthLedger.insurances : [],
        snapshots: Array.isArray(parsed.wealthLedger.snapshots) ? parsed.wealthLedger.snapshots : [],
        journal: Array.isArray(parsed.wealthLedger.journal) ? parsed.wealthLedger.journal : [],
      };
      saveWealthLedger();
    }
    if (parsed.byok && typeof parsed.byok === 'object') {
      localStorage.setItem(PF_BYOK_KEY, JSON.stringify(parsed.byok));
      loadByokInputs();
    }
    renderWealthSummary();
    renderDiffAndJournal();
    refreshPortfolioSandbox();
    alert('암호화 백업 복원이 완료되었습니다!');
  } catch (e) {
    alert('복호화 실패: 비밀번호가 다르거나 파일이 손상되었습니다.');
  }
}

// --- Integrated Portfolio Holdings News AI Assistant (#1) ---
async function loadPortfolioHoldingNews(force = false) {
  const out = document.getElementById('pfHoldingNewsOut');
  const btn = document.getElementById('btnPfHoldingNews');
  if (!out) return;
  const srcList = pfLastAnalyzed.filter(x => !x.error).length ? pfLastAnalyzed.filter(x => !x.error) : (pfState.holdings || []);
  if (!srcList.length) {
    out.innerHTML = '<span class="muted">먼저 보유 종목을 1개 이상 등록해 주세요.</span>';
    return;
  }
  const holdingsPayload = srcList.slice(0, 8).map(h => ({
    ticker: h.resolved || h.ticker,
    name_kr: h.name_kr || h.ticker,
  }));
  const sig = holdingsPayload.map(x => String(x.ticker || '').toUpperCase()).sort().join(',');
  let j = null;
  if (!force) {
    try {
      const saved = JSON.parse(sessionStorage.getItem(PF_NEWS_CACHE_KEY) || 'null');
      if (saved && saved.sig === sig && Date.now() - saved.ts < 900000 && saved.data && saved.data.status === 'OK') {
        j = { ...saved.data, cached: true };
      }
    } catch (_e) {}
  }
  if (btn) { btn.disabled = true; btn.textContent = '⏳ 요약 중...'; }
  out.innerHTML = '<span class="muted">⏳ 보유종목 최근 뉴스를 모아 쉽게 요약하는 중입니다...</span>';
  try {
    if (!j) {
      const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
      const r = await fetch(`${base}/api/holding-news`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ holdings: holdingsPayload, force: Boolean(force) }),
      });
      j = await r.json();
      if (j && j.status === 'OK' && j.translated) {
        try { sessionStorage.setItem(PF_NEWS_CACHE_KEY, JSON.stringify({ sig, ts: Date.now(), data: j })); } catch (_se) {}
      }
    }
    if (!j || j.status !== 'OK') throw new Error((j && j.error) || '뉴스 조회 오류');
    const biasMap = {
      bullish: '<span class="tag-up" style="font-size:10px;padding:1px 5px;">▲ 우호</span>',
      bearish: '<span class="tag-dn" style="font-size:10px;padding:1px 5px;">▼ 경계</span>',
      mixed: '<span class="tag-neu" style="font-size:10px;padding:1px 5px;">⚖️ 혼조</span>',
      neutral: '<span class="pill" style="font-size:10px;padding:1px 5px;">● 참고</span>',
    };
    const listHtml = (j.items || []).map(it => {
      const safeTk = String(it.ticker || '').replace(/'/g, '');
      const titleTxt = it.title_ko ? `${escapeHtml(it.title_ko)} <span class="muted" style="font-size:10.8px;">(${escapeHtml(it.title)})</span>` : escapeHtml(it.title);
      const linkHtml = it.link ? `<a href="${escapeHtml(it.link)}" target="_blank" rel="noopener noreferrer" style="color:var(--text);text-decoration:none;">${titleTxt} ↗</a>` : titleTxt;
      return `<div class="pf-news-item">
        <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
          <button type="button" class="pf-mini-btn" style="font-weight:700;color:var(--primary);" onclick="openHoldingMentor('${safeTk}')">${escapeHtml(it.name || it.ticker)}</button>
          ${biasMap[it.impact_bias] || biasMap.neutral}
          <span style="font-size:12px;">${linkHtml}</span>
        </div>
        ${it.impact_note ? `<div class="muted" style="font-size:11px;margin-top:2px;">→ ${escapeHtml(it.impact_note)}</div>` : ''}
      </div>`;
    }).join('');
    out.innerHTML = `<div style="font-size:12.4px;color:var(--text);margin-bottom:6px;font-weight:600;">🌤️ ${escapeHtml(j.portfolio_brief || '')}${j.cached ? ' <span class="muted" style="font-size:10.5px;">· 캐시</span>' : ''}</div>${listHtml || '<span class="muted">표시할 최근 뉴스가 없습니다.</span>'}`;
  } catch (e) {
    out.innerHTML = `<span class="dn">⚠️ 보유종목 뉴스 요약 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '↻ 보유종목 뉴스 요약'; }
  }
}
