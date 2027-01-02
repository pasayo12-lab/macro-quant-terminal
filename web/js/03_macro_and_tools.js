// --- 2. ACCOUNT CALCULATOR ---
const CALC_KEY_PREFIX = 'qcc_calc_v2_';

function loadSaved() {
  ['preset','curSchd','curQld','curCash'].forEach(id => {
    const v = localStorage.getItem(CALC_KEY_PREFIX + id);
    const el = document.getElementById(id);
    if (el && v !== null) el.value = v;
  });
}

function fillCalcExample() {
  const sEl = document.getElementById('curSchd');
  const qEl = document.getElementById('curQld');
  const cEl = document.getElementById('curCash');
  if (sEl) sEl.value = '500';
  if (qEl) qEl.value = '500';
  if (cEl) cEl.value = '300';
  calcAction(false);
}

function clearCalcInputs() {
  ['curSchd','curQld','curCash'].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.value = '';
    try { localStorage.removeItem(CALC_KEY_PREFIX + id); } catch (e) {}
  });
  calcAction(false);
}

function calcAction(saveToStorage = true) {
  const preset = document.getElementById('preset').value;
  const effDeployPct = (typeof ORCH_ADJ_PCT === 'number' && Number.isFinite(ORCH_ADJ_PCT)) ? ORCH_ADJ_PCT : DEPLOY_PCT;
  let ws, wq, wc, presetDesc;
  if (preset === 'TODAY') {
    const riskFrac = Math.max(0, Math.min(100, effDeployPct)) / 100;
    ws = riskFrac * 0.4;
    wq = riskFrac * 0.6;
    wc = 1 - riskFrac;
    presetDesc = `오늘 브리핑 참고 비중 연동 (${effDeployPct}% 위험 · ${100 - effDeployPct}% 현금)`;
  } else {
    [ws, wq, wc] = preset.split(',').map(x => Number(x) / 100);
    presetDesc = `고정 예시 비율 (${Math.round(ws * 100)}/${Math.round(wq * 100)}/${Math.round(wc * 100)})`;
  }
  const schd = Number(document.getElementById('curSchd').value) || 0;
  const qld = Number(document.getElementById('curQld').value) || 0;
  const cash = Number(document.getElementById('curCash').value) || 0;
  if (saveToStorage) {
    ['preset','curSchd','curQld','curCash'].forEach(id => {
      try { localStorage.setItem(CALC_KEY_PREFIX + id, document.getElementById(id).value); } catch (e) {}
    });
  }

  const tot = schd + qld + cash;
  if (tot <= 0) {
    document.getElementById('calcOut').innerHTML = `<span class="muted">보유 금액을 입력하거나 위 <b>[예시 금액 체험]</b> 버튼을 누르면 이번 주 리밸런싱·대기현금 배분을 바로 계산해 드립니다. (현재 브리핑 최종 참고 비중: <b>${effDeployPct}%</b>)</span>`;
    return;
  }
  const curRiskPct = ((schd + qld) / tot) * 100;
  const riskGap = curRiskPct - effDeployPct;
  const gapCls = Math.abs(riskGap) <= 5 ? 'up' : (riskGap > 0 ? 'dn' : 'neu');
  const gapTxt = Math.abs(riskGap) <= 5
    ? `브리핑 기준과 유사 (${riskGap >= 0 ? '+' : ''}${riskGap.toFixed(1)}%p)`
    : (riskGap > 0 ? `브리핑 대비 위험 비중 +${riskGap.toFixed(1)}%p 높음` : `브리핑 대비 여유 현금 ${Math.abs(riskGap).toFixed(1)}%p`);
  const diffS = Math.round(tot * ws - schd);
  const diffQ = Math.round(tot * wq - qld);
  const tgtC = tot * wc;
  const deployAmt = Math.round(tgtC * (effDeployPct / 100));
  const keepCash = Math.round(tgtC - deployAmt);
  const fmt = n => `<span class="${n >= 0 ? 'up' : 'dn'}">${n >= 0 ? '▲ +' : '▼ '}${Math.abs(n).toLocaleString()}만 원</span>`;

  document.getElementById('calcOut').innerHTML = `
    <div style="font-size:12px;margin-bottom:6px;padding:5px 8px;border-radius:6px;background:var(--surface);border:1px solid var(--border);">
      <b>내 위험자산 비중 ${curRiskPct.toFixed(1)}%</b> vs <b>오늘 브리핑 참고 비중 ${effDeployPct}%</b> · <span class="${gapCls}">${gapTxt}</span> <span class="muted">(${presetDesc})</span>
    </div>
    <b>총 자산: ${tot.toLocaleString()}만 원</b><br>
    • <b>기본 바벨 리밸런싱:</b> SCHD ${fmt(diffS)} &nbsp;|&nbsp; QLD ${fmt(diffQ)}<br>
    • <b>대기현금 주머니 (목표 ${Math.round(tgtC).toLocaleString()}만 원):</b>
      상단 AI 종합 참고 비중 기준 <span class="up">분할 참고 투입 ${deployAmt.toLocaleString()}만 원 (${effDeployPct}%)</span> / <b>현금 유지 ${keepCash.toLocaleString()}만 원</b>
  `;
}

// --- 3. PERSISTENT WATCHLIST (WORKS ON BOTH LOCAL & GITHUB PAGES WEB) ---
const DEFAULT_WATCHLIST = ['SPY', 'QQQ', 'SOXX', '005930.KS', '000660.KS', 'SCHD'];
const WL_STORAGE_KEY = 'qcc_watchlist_v2';
const TICKER_LABELS = {
  'SPY': 'S&P 500 (SPY)', 'QQQ': '나스닥100 (QQQ)', 'SOXX': '반도체 ETF (SOXX)',
  '005930.KS': '삼성전자 (005930)', '000660.KS': 'SK하이닉스 (000660)', 'SCHD': '슈드 배당 (SCHD)',
  '035420.KS': '네이버 (035420)', '005380.KS': '현대차 (005380)',
  '204320.KS': 'HL만도 (204320)', '006400.KS': '삼성SDI (006400)', '035720.KS': '카카오 (035720)',
  'QLD': '나스닥 2배 (QLD)', 'TQQQ': '나스닥 3배 (TQQQ)', 'SOXL': '반도체 3배 (SOXL)',
  'TSLA': '테슬라 (TSLA)', 'NVDA': '엔비디아 (NVDA)', 'AAPL': '애플 (AAPL)', 'MSFT': '마이크로소프트 (MSFT)',
  'GSIT': 'GSI 테크놀로지 (GSIT)', 'BTQ': 'BTQ 테크놀로지스 (BTQ)', 'DVLT': 'Datavault AI (DVLT)',
  'OPEN': '오픈도어 테크놀로지스 (OPEN)', 'RAM': 'RAM (RAM)',
  'TLT': '미국 장기채 (TLT)', 'GLD': '금 ETF (GLD)', 'IBIT': '비트코인 ETF (IBIT)'
};
const TICKER_ALIASES = {
  'S&P': 'SPY', 'S&P500': 'SPY', 'SP500': 'SPY', '나스닥': 'QQQ', '반도체': 'SOXX', '슈드': 'SCHD',
  '삼성전자': '005930.KS', '삼성': '005930.KS', '삼전': '005930.KS', '하닉': '000660.KS', '하이닉스': '000660.KS', '현차': '005380.KS', '삼성전기': '009150.KS', '삼성SDI': '006400.KS', '삼성바이오로직스': '207940.KS', '삼바': '207940.KS', '삼성물산': '028260.KS', '삼성중공업': '010140.KS',
  'SK하이닉스': '000660.KS', 'SK 하이닉스': '000660.KS', 'LG에너지솔루션': '373220.KS', '엘엔솔': '373220.KS', 'LG전자': '066570.KS',
  '네이버': '035420.KS', '카카오': '035720.KS', '현대차': '005380.KS', '기아': '000270.KS', '셀트리온': '068270.KS',
  '한화에어로스페이스': '012450.KS', '한화에어로': '012450.KS', '두산에너빌리티': '034020.KS', '두빌': '034020.KS', 'HD현대중공업': '329180.KS', 'KB금융': '105560.KS',
  '에코프로비엠': '247540.KQ', '에코프로': '086520.KQ', '알테오젠': '196170.KQ', 'HLB': '028300.KQ', '레인보우로보틱스': '277810.KQ',
  '엔비디아': 'NVDA', '테슬라': 'TSLA', '애플': 'AAPL', '마이크론': 'MU', 'TSMC': 'TSM', '아이온큐': 'IONQ', '리얼티인컴': 'O',
  '마소': 'MSFT', '마이크로소프트': 'MSFT', '구글': 'GOOGL', '알파벳': 'GOOGL', '아마존': 'AMZN', '메타': 'META', '브로드컴': 'AVGO', '팔란티어': 'PLTR', 'AMD': 'AMD'
};
const CANONICAL_STOCK_NAMES = {
  '005930.KS': '삼성전자', '000660.KS': 'SK하이닉스', '005380.KS': '현대차', '009150.KS': '삼성전기',
  '006400.KS': '삼성SDI', '207940.KS': '삼성바이오로직스', '028260.KS': '삼성물산', '010140.KS': '삼성중공업',
  '373220.KS': 'LG에너지솔루션', '066570.KS': 'LG전자', '035420.KS': '네이버', '035720.KS': '카카오',
  '000270.KS': '기아', '068270.KS': '셀트리온', '012450.KS': '한화에어로스페이스', '034020.KS': '두산에너빌리티',
  '329180.KS': 'HD현대중공업', '105560.KS': 'KB금융', '204320.KS': 'HL만도',
  '247540.KQ': '에코프로비엠', '086520.KQ': '에코프로', '196170.KQ': '알테오젠', '028300.KQ': 'HLB', '277810.KQ': '레인보우로보틱스',
  'SPY': 'S&P 500 ETF', 'QQQ': '나스닥100 ETF', 'SOXX': '반도체 ETF', 'SCHD': '슈드 배당 ETF',
  'QLD': '나스닥 2배 ETF', 'TQQQ': '나스닥 3배 ETF', 'SOXL': '반도체 3배 ETF', 'TLT': '미국 장기채 ETF', 'GLD': '금 ETF', 'IBIT': '비트코인 ETF',
  'NVDA': '엔비디아', 'TSLA': '테슬라', 'AAPL': '애플', 'MSFT': '마이크로소프트', 'GOOGL': '알파벳 (구글)',
  'AMZN': '아마존', 'META': '메타', 'AVGO': '브로드컴', 'PLTR': '팔란티어', 'AMD': 'AMD',
  'MU': '마이크론', 'TSM': 'TSMC', 'IONQ': '아이온큐', 'O': '리얼티인컴', 'OPEN': '오픈도어 테크놀로지스'
};
const _KR_CHOSUNG = ['ㄱ','ㄲ','ㄴ','ㄷ','ㄸ','ㄹ','ㅁ','ㅂ','ㅃ','ㅅ','ㅆ','ㅇ','ㅈ','ㅉ','ㅊ','ㅋ','ㅌ','ㅍ','ㅎ'];
function _toChosung(str) {
  let out = '';
  for (const ch of String(str || '')) {
    const code = ch.charCodeAt(0);
    if (code >= 0xAC00 && code <= 0xD7A3) out += _KR_CHOSUNG[Math.floor((code - 0xAC00) / 588)];
    else if (code >= 0x3131 && code <= 0x314E) out += ch;
  }
  return out;
}
function _canonicalStockName(tk, fallback) {
  const up = String(tk || '').toUpperCase();
  if (CANONICAL_STOCK_NAMES[up]) return CANONICAL_STOCK_NAMES[up];
  if (TICKER_LABELS[up]) return String(TICKER_LABELS[up]).replace(/\s*\([^)]+\)\s*$/, '').trim();
  return fallback || up;
}

function normalizeTicker(raw) {
  const s = raw.trim();
  if (!s) return '';
  const up = s.toUpperCase();
  if (TICKER_ALIASES[s]) return TICKER_ALIASES[s];
  if (TICKER_ALIASES[up]) return TICKER_ALIASES[up];
  return /^\d{6}$/.test(up) ? up + '.KS' : up;
}

// --- v4.1.1 Korean & Global Live Stock Autocomplete Dropdown + Async Resolver ---
const STOCK_SEARCH_CACHE = new Map();

function getLocalStockSuggestions(q) {
  const raw = String(q || '').trim();
  const s = raw.toLowerCase();
  if (!s) return [];
  const isCho = /^[ㄱ-ㅎ]+$/.test(raw);
  const seen = new Set();
  const out = [];
  const add = (ticker) => {
    const tk = String(ticker || '').toUpperCase();
    if (!tk || seen.has(tk)) return;
    seen.add(tk);
    const isKr = tk.endsWith('.KS') || tk.endsWith('.KQ');
    out.push({
      ticker: tk,
      code: tk.replace(/\.(KS|KQ)$/, ''),
      name: _canonicalStockName(tk),
      market: tk.endsWith('.KQ') ? 'KOSDAQ' : (tk.endsWith('.KS') ? 'KOSPI' : 'US'),
      nation: isKr ? 'KR' : 'US',
    });
  };
  for (const [tk, cname] of Object.entries(CANONICAL_STOCK_NAMES)) {
    const cLow = cname.toLowerCase();
    if (tk.toLowerCase().includes(s) || cLow.includes(s) || (isCho && _toChosung(cname).includes(raw))) {
      add(tk);
    }
  }
  for (const [alias, tk] of Object.entries(TICKER_ALIASES)) {
    if (alias.toLowerCase().includes(s) || tk.toLowerCase().includes(s) || (isCho && _toChosung(alias).includes(raw))) {
      add(tk);
    }
  }
  for (const [tk, lbl] of Object.entries(TICKER_LABELS)) {
    if (tk.toLowerCase().includes(s) || String(lbl).toLowerCase().includes(s) || (isCho && _toChosung(lbl).includes(raw))) {
      add(tk);
    }
  }
  return out.slice(0, 8);
}

async function fetchStockSuggestions(q) {
  const key = String(q || '').trim();
  if (!key) return [];
  if (STOCK_SEARCH_CACHE.has(key)) return STOCK_SEARCH_CACHE.get(key);
  const local = getLocalStockSuggestions(key);
  try {
    const res = await fetch(`/api/chart?action=search&q=${encodeURIComponent(key)}`);
    if (!res.ok) return local;
    const data = await res.json();
    const remote = Array.isArray(data.items) ? data.items : [];
    const seen = new Set();
    const merged = [];
    for (const it of [...remote, ...local]) {
      const tk = String(it.ticker || '').toUpperCase();
      if (!tk || seen.has(tk)) continue;
      seen.add(tk);
      if (it.name && !TICKER_LABELS[tk]) TICKER_LABELS[tk] = it.name;
      merged.push(it);
      if (merged.length >= 10) break;
    }
    STOCK_SEARCH_CACHE.set(key, merged);
    return merged;
  } catch (e) {
    return local;
  }
}

async function resolveTickerAsync(raw) {
  const s = String(raw || '').trim();
  if (!s) return '';
  const direct = normalizeTicker(s);
  if (/^[A-Z0-9.\-^=]{1,20}$/.test(direct)) return direct;
  const items = await fetchStockSuggestions(s);
  if (items && items.length > 0) {
    const top = items[0];
    if (top.name && !TICKER_LABELS[top.ticker]) TICKER_LABELS[top.ticker] = top.name;
    return top.ticker;
  }
  return direct;
}

function attachStockAutocomplete(inputId, onSelect) {
  const inp = document.getElementById(inputId);
  if (!inp || inp.dataset.acBound === '1') return;
  inp.dataset.acBound = '1';
  inp.setAttribute('autocomplete', 'off');

  const menu = document.createElement('div');
  menu.className = 'ac-dropdown';
  menu.setAttribute('role', 'listbox');
  menu.style.display = 'none';
  document.body.appendChild(menu);

  let items = [];
  let activeIdx = -1;
  let timer = null;
  let reqSeq = 0;

  const positionMenu = () => {
    const rect = inp.getBoundingClientRect();
    const w = Math.max(rect.width, 250);
    const maxLeft = Math.max(8, window.innerWidth - w - 8);
    menu.style.left = `${Math.min(rect.left, maxLeft)}px`;
    menu.style.top = `${rect.bottom + 4}px`;
    menu.style.width = `${Math.min(w, window.innerWidth - 16)}px`;
  };

  const hideMenu = () => {
    menu.style.display = 'none';
    activeIdx = -1;
  };

  const pickItem = (it) => {
    if (!it) return;
    if (it.name && !TICKER_LABELS[it.ticker]) TICKER_LABELS[it.ticker] = it.name;
    hideMenu();
    onSelect(it, inp);
  };

  const renderMenu = () => {
    if (!items.length) {
      hideMenu();
      return;
    }
    positionMenu();
    menu.innerHTML = items.map((it, idx) => {
      const mkt = escapeHtml(it.market || (it.nation === 'KR' ? 'KRX' : 'US'));
      return `<div class="ac-item${idx === activeIdx ? ' active' : ''}" data-idx="${idx}" role="option">
        <div class="ac-item-main">
          <span class="ac-item-name">${escapeHtml(it.name || it.ticker)}</span>
          <span class="ac-item-code">${escapeHtml(it.code || it.ticker)}</span>
        </div>
        <span class="ac-item-mkt">${mkt}</span>
      </div>`;
    }).join('');
    menu.style.display = 'block';
  };

  menu.addEventListener('mousedown', (ev) => {
    const row = ev.target.closest('.ac-item');
    if (!row) return;
    ev.preventDefault();
    const idx = parseInt(row.dataset.idx, 10);
    if (!Number.isNaN(idx) && items[idx]) pickItem(items[idx]);
  });

  const triggerQuery = () => {
    const q = inp.value.trim();
    if (!q) { items = []; hideMenu(); return; }
    const local = getLocalStockSuggestions(q);
    if (local.length) {
      items = local;
      activeIdx = -1;
      renderMenu();
    }
    clearTimeout(timer);
    const mySeq = ++reqSeq;
    timer = setTimeout(async () => {
      const fetched = await fetchStockSuggestions(q);
      if (mySeq !== reqSeq || document.activeElement !== inp) return;
      items = fetched;
      activeIdx = -1;
      renderMenu();
    }, 180);
  };

  inp.addEventListener('input', triggerQuery);
  inp.addEventListener('focus', () => { if (inp.value.trim()) triggerQuery(); });
  inp.addEventListener('blur', () => setTimeout(hideMenu, 140));
  inp.addEventListener('keydown', (ev) => {
    if (menu.style.display === 'none' || !items.length) return;
    if (ev.key === 'ArrowDown') {
      ev.preventDefault();
      activeIdx = (activeIdx + 1) % items.length;
      renderMenu();
    } else if (ev.key === 'ArrowUp') {
      ev.preventDefault();
      activeIdx = (activeIdx - 1 + items.length) % items.length;
      renderMenu();
    } else if (ev.key === 'Escape') {
      hideMenu();
    } else if (ev.key === 'Enter') {
      if (activeIdx >= 0 && items[activeIdx]) {
        ev.preventDefault();
        ev.stopImmediatePropagation();
        pickItem(items[activeIdx]);
      } else {
        hideMenu();
      }
    }
  }, true);

  window.addEventListener('resize', () => { if (menu.style.display !== 'none') positionMenu(); });
  window.addEventListener('scroll', () => { if (menu.style.display !== 'none') positionMenu(); }, true);
}

function initStockAutocompletes() {
  attachStockAutocomplete('globalSearchInp', (it, inp) => {
    inp.value = '';
    switchTab('part3');
    loadChart(it.ticker, null, true);
  });
  attachStockAutocomplete('tvSymInput', (it, inp) => {
    inp.value = it.ticker;
    loadChart(it.ticker, null, true);
  });
  attachStockAutocomplete('tvWlInput', (it, inp) => {
    const list = getWatchlist();
    if (!list.includes(it.ticker) && list.length < 20) {
      list.push(it.ticker);
      persistWatchlistChange(list);
    }
    inp.value = '';
    refreshWatchlist();
    loadChart(it.ticker, null, true);
  });
  attachStockAutocomplete('customTicker', (it, inp) => {
    const list = getWatchlist();
    if (!list.includes(it.ticker) && list.length < 20) {
      list.push(it.ticker);
      persistWatchlistChange(list);
    }
    inp.value = '';
    refreshWatchlist();
  });
  // v5.7.5: Attach autocomplete dropdown to ALL remaining ticker search inputs across Chart/Duel/Research/Account
  ['cmpTickerA', 'cmpTickerB', 'earnTickerInp', 'dcfTickerInp', 'pfAddTicker', 'hedgeTicker'].forEach((id) => {
    attachStockAutocomplete(id, (it, inp) => {
      inp.value = it.ticker;
      if (id === 'cmpTickerB' && typeof _clearCompareTopBtnHighlightIfMismatch === 'function') {
        _clearCompareTopBtnHighlightIfMismatch(it.ticker);
      }
    });
  });
}

function getWatchlist() {
  try {
    const saved = JSON.parse(localStorage.getItem(WL_STORAGE_KEY) || 'null');
    if (Array.isArray(saved) && saved.length > 0) return saved;
  } catch (e) {}
  return [...DEFAULT_WATCHLIST];
}

let wlCloudTimer = null;
function persistWatchlistChange(list) {
  try { localStorage.setItem(WL_STORAGE_KEY, JSON.stringify(list)); } catch (e) {}
  if (sbClient && sbUser) {
    clearTimeout(wlCloudTimer);
    wlCloudTimer = setTimeout(() => persistPortfolio(), 400);
  }
}

function quickAdd(tk) {
  const list = getWatchlist();
  if (!list.includes(tk) && list.length < 20) {
    list.push(tk);
    persistWatchlistChange(list);
  }
  refreshWatchlist();
}

function resetWatchlist() {
  persistWatchlistChange([...DEFAULT_WATCHLIST]);
  refreshWatchlist();
}

async function addToWatchlist() {
  const inp = document.getElementById('customTicker');
  const raw = inp.value.trim();
  if (!raw) return;
  const list = getWatchlist();
  const parts = raw.split(',').map(s => s.trim()).filter(Boolean);
  for (const part of parts) {
    const norm = await resolveTickerAsync(part);
    if (norm && !list.includes(norm) && list.length < 20) list.push(norm);
  }
  persistWatchlistChange(list);
  inp.value = '';
  refreshWatchlist();
}

function removeFromWatchlist(tk) {
  persistWatchlistChange(getWatchlist().filter(x => x !== tk));
  refreshWatchlist();
}

async function refreshWatchlist() {
  const list = getWatchlist();
  const st = document.getElementById('customStatus');
  const tbody = document.getElementById('watchBody');
  if (list.length === 0) {
    tbody.innerHTML = '<tr><td colspan="8" class="muted" style="text-align:center;">와치리스트가 비어 있습니다. 위 입력창이나 빠른 추가 버튼으로 종목을 넣어보세요!</td></tr>';
    st.innerHTML = '';
    return;
  }
  st.innerHTML = `⏳ 와치리스트 ${list.length}개 종목 불러오는 중...`;
  try {
    let rows = [];
    if (IS_LOCAL_SERVER) {
      const resp = await fetch(`${API_BASE}/api/analyze?ticker=${encodeURIComponent(list.join(','))}`);
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const data = await resp.json();
      rows = data.results || [];
      st.innerHTML = `✅ ${rows.length}개 종목 실시간 분석 완료 (종목명 클릭 시 바로 위 캔들차트가 열립니다!)`;
    } else if (IS_VERCEL || LIVE_RELAY_BASE) {
      // Live ALL-ticker mode via Vercel Serverless Yahoo Relay!
      let catalog = {};
      try {
        const cResp = await fetch(`static_api/watchlist.json`);
        if (cResp.ok) {
          const cData = await cResp.json();
          (cData.results || []).forEach(item => { if (item.ticker) catalog[item.ticker] = item; });
        }
      } catch (e) {}
      rows = await Promise.all(list.map(async tk => {
        try {
          const live = await fetchLiveYahooChart(tk);
          if (live) return analyzeYahooForWatchlist(live.res, live.resolvedTicker);
        } catch (e) {}
        if (catalog[tk]) return catalog[tk];
        return { ticker: tk, error: '해당 티커를 찾지 못했습니다. (미국 티커 또는 한국 6자리 코드 확인)' };
      }));
      st.innerHTML = `✅ 실시간 웹 모드: 전 세계 모든 티커 무제한 조회 가능 (${rows.length}개 표시 중)`;
    } else {
      const resp = await fetch(`static_api/watchlist.json`);
      if (!resp.ok) throw new Error('HTTP ' + resp.status);
      const data = await resp.json();
      const catalog = {};
      (data.results || []).forEach(item => { if (item.ticker) catalog[item.ticker] = item; });
      rows = list.map(tk => catalog[tk] || {
        ticker: tk,
        error: '웹 공유 모드 기본 26개 인기 종목 외 티커입니다 (Vercel 실시간 웹 또는 내 PC 버전에서 전 세계 모든 티커 조회 가능)'
      });
      st.innerHTML = `✅ 웹 공유 모드: 내 와치리스트 ${list.length}개 표시 중 (인기 26종목 자유 추가·삭제 & 차트 지원!)`;
    }
    window._lastWatchlistRows = rows;
    tbody.innerHTML = rows.map(r => {
      const tk = r.ticker || '';
      const dispName = TICKER_LABELS[tk] || tk;
      if (r.error) {
        return `<tr class="w-row" draggable="true" data-ticker="${escapeHtml(tk)}"><td><span class="wl-grip" title="드래그하여 순서 변경">⋮⋮</span><b>${dispName}</b></td><td colspan="6" style="color:#facc15;font-size:12.5px;">${r.error}</td><td><button class="btn dark" style="padding:4px 8px;" onclick="removeFromWatchlist('${tk}')">✕</button></td></tr>`;
      }
      const d = r.daily, w = r.weekly;
      const dCls = d.ret_pct >= 0 ? 'up' : 'dn';
      const wCls = w.ret_pct >= 0 ? 'up' : 'dn';
      const m20Cls = d.vs_ma20_pct >= 0 ? 'up' : 'dn';
      const m200Cls = d.vs_ma200_pct >= 0 ? 'up' : 'dn';
      const scCls = r.timing_score >= 65 ? 'up' : (r.timing_score <= 45 ? 'dn' : 'neu');
      const priceTxt = (tk.endsWith('.KS') || tk.endsWith('.KQ')) ? Number(r.close).toLocaleString() + '원' : '$' + r.close;
      return `
        <tr class="w-row" draggable="true" data-ticker="${escapeHtml(tk)}">
          <td style="cursor:pointer;" onclick="loadChart('${tk}')"><span class="wl-grip" title="드래그하여 순서 변경" onclick="event.stopPropagation()">⋮⋮</span><b style="font-size:14.5px;color:#38bdf8;text-decoration:underline;">${dispName}</b><br><span class="muted" style="padding-left:18px;">${r.last_date}</span></td>
          <td><b>${priceTxt}</b></td>
          <td class="${scCls}" style="font-size:15.5px;">${r.timing_score}점</td>
          <td><span class="badge-sm" style="background:${r.verdict_color};margin:0;">${r.verdict}</span></td>
          <td><span class="${dCls}">${Number(d.ret_pct) >= 0 ? '▲ +' : '▼ '}${Math.abs(Number(d.ret_pct)).toFixed(2)}%</span> · Vol <b>${d.vol_ratio}x</b> · RSI ${d.rsi14} <span class="muted" style="font-size:10px;">(실시간)</span><br><span class="muted">${d.pattern}</span></td>
          <td><span class="${wCls}">${Number(w.ret_pct) >= 0 ? '▲ +' : '▼ '}${Math.abs(Number(w.ret_pct)).toFixed(2)}%</span> · Vol <b>${w.vol_ratio}x</b> · RSI ${w.rsi14} <span class="muted" style="font-size:10px;">(실시간)</span><br><span class="muted">20일 <span class="${m20Cls}">${d.vs_ma20_pct >= 0 ? '+' : ''}${d.vs_ma20_pct}%</span> / 200일 <span class="${m200Cls}">${d.vs_ma200_pct >= 0 ? '+' : ''}${d.vs_ma200_pct}%</span></span></td>
          <td>낙폭 <span class="dn">${r.dd52_pct}%</span><br><span class="muted">변동성 ${r.vol20_pct}%</span></td>
          <td><button class="btn dark" style="padding:4px 8px;" onclick="removeFromWatchlist('${tk}')">✕</button></td>
        </tr>
      `;
    }).join('');
    bindWatchlistDragSort(tbody);
    rows.forEach(r => {
      if (r && r.ticker && !r.error) {
        ensureRowSignals(r);
        if (r.signals) window._signalRadarCache.set(r.ticker, r);
      }
    });
    renderTvSidebarWatchlist(rows);
    renderSignalRadar();
  } catch (err) {
    st.innerHTML = '<span style="color:#f87171;">⚠️ 실시간 분석 서버가 꺼져 있습니다. <b>나만의_퀀트_상황실_열기.bat</b>을 더블클릭해서 열어주세요!</span>';
  }
}

// --- v4.1.3 Watchlist Table Drag-and-Drop Reorder (0ms local + Supabase cloud sync) ---
function bindWatchlistDragSort(tbody) {
  if (!tbody || tbody.dataset.dndBound === '1') return;
  tbody.dataset.dndBound = '1';
  let dragRow = null;

  const clearIndicators = () => {
    tbody.querySelectorAll('tr.wl-drop-above, tr.wl-drop-below').forEach(el => {
      el.classList.remove('wl-drop-above', 'wl-drop-below');
    });
  };

  tbody.addEventListener('dragstart', (ev) => {
    const tr = ev.target.closest('tr[data-ticker]');
    if (!tr) return;
    dragRow = tr;
    tr.classList.add('wl-dragging');
    try {
      ev.dataTransfer.effectAllowed = 'move';
      ev.dataTransfer.setData('text/plain', tr.dataset.ticker || '');
    } catch (e) {}
  });

  tbody.addEventListener('dragover', (ev) => {
    if (!dragRow) return;
    const target = ev.target.closest('tr[data-ticker]');
    if (!target || target === dragRow) return;
    ev.preventDefault();
    if (ev.dataTransfer) ev.dataTransfer.dropEffect = 'move';
    clearIndicators();
    const rect = target.getBoundingClientRect();
    const isTopHalf = (ev.clientY - rect.top) < rect.height / 2;
    target.classList.add(isTopHalf ? 'wl-drop-above' : 'wl-drop-below');
  });

  tbody.addEventListener('dragleave', (ev) => {
    const target = ev.target.closest('tr[data-ticker]');
    if (target) target.classList.remove('wl-drop-above', 'wl-drop-below');
  });

  tbody.addEventListener('drop', (ev) => {
    if (!dragRow) return;
    const target = ev.target.closest('tr[data-ticker]');
    ev.preventDefault();
    if (target && target !== dragRow) {
      const rect = target.getBoundingClientRect();
      const isTopHalf = (ev.clientY - rect.top) < rect.height / 2;
      if (isTopHalf) tbody.insertBefore(dragRow, target);
      else tbody.insertBefore(dragRow, target.nextSibling);

      const newOrder = Array.from(tbody.querySelectorAll('tr[data-ticker]'))
        .map(el => el.dataset.ticker)
        .filter(Boolean);
      if (newOrder.length > 0) {
        persistWatchlistChange(newOrder);
        if (Array.isArray(window._lastWatchlistRows)) {
          const byTk = new Map(window._lastWatchlistRows.map(r => [r.ticker, r]));
          const reordered = newOrder.map(tk => byTk.get(tk)).filter(Boolean);
          window._lastWatchlistRows = reordered;
          if (typeof renderTvSidebarWatchlist === 'function') renderTvSidebarWatchlist(reordered);
        }
      }
    }
    clearIndicators();
  });

  tbody.addEventListener('dragend', () => {
    if (dragRow) dragRow.classList.remove('wl-dragging');
    dragRow = null;
    clearIndicators();
  });
}

// --- v4.4.0 Morning Scan (#67) Local Decision Toggle (관심/보류/패스 — zero server storage) ---
const MORNING_DEC_KEY = 'qcc_morning_dec_v1';
function setMorningDecision(ticker, choice, btnEl) {
  try {
    const today = (typeof US_MARKET_CLOSE_DATE !== 'undefined' && US_MARKET_CLOSE_DATE) ? US_MARKET_CLOSE_DATE : 'today';
    const raw = JSON.parse(localStorage.getItem(MORNING_DEC_KEY) || '{}');
    const store = (raw && raw.date === today) ? raw : { date: today, map: {} };
    store.map[ticker] = store.map[ticker] === choice ? '' : choice;
    localStorage.setItem(MORNING_DEC_KEY, JSON.stringify(store));
    document.querySelectorAll(`[data-mdec-tk="${ticker}"]`).forEach(cell => {
      cell.querySelectorAll('button[data-mdec]').forEach(b => {
        b.classList.toggle('active', b.dataset.mdec === store.map[ticker]);
      });
    });
  } catch (e) {}
}
function hydrateMorningDecisions() {
  try {
    const today = (typeof US_MARKET_CLOSE_DATE !== 'undefined' && US_MARKET_CLOSE_DATE) ? US_MARKET_CLOSE_DATE : 'today';
    const raw = JSON.parse(localStorage.getItem(MORNING_DEC_KEY) || '{}');
    if (!raw || raw.date !== today || !raw.map) return;
    Object.entries(raw.map).forEach(([tk, ch]) => {
      if (!ch) return;
      document.querySelectorAll(`[data-mdec-tk="${tk}"]`).forEach(cell => {
        cell.querySelectorAll('button[data-mdec]').forEach(b => b.classList.toggle('active', b.dataset.mdec === ch));
      });
    });
  } catch (e) {}
}

// --- 3B. PATCH v3.6 WATCHLIST & PORTFOLIO MULTI-SIGNAL RADAR ---
window._signalRadarCache = new Map();
let radarFilter = 'signals';
let radarSort = 'signal';
let radarScanning = false;

function switchChartExplorerTab(tab) {
  const mode = tab === 'radar' ? 'radar' : 'watchlist';
  document.querySelectorAll('#chartExplorerTabs .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.exptab === mode));
  const wPane = document.getElementById('chartExpWatchPane');
  const rPane = document.getElementById('chartExpRadarPane');
  if (wPane) wPane.style.display = mode === 'watchlist' ? 'block' : 'none';
  if (rPane) rPane.style.display = mode === 'radar' ? 'block' : 'none';
  if (mode === 'radar' && typeof scanAllRadarSymbols === 'function') scanAllRadarSymbols(false);
}

function switchAccountSubTab(sub) {
  const valid = ['xray', 'news_rr', 'hedge', 'calc'].includes(sub) ? sub : 'xray';
  document.querySelectorAll('#accountSubNav .chart-subbtn').forEach(b => b.classList.toggle('active', b.dataset.asub === valid));
  ['xray', 'news_rr', 'hedge', 'calc'].forEach(k => {
    const el = document.getElementById(`accSub_${k}`);
    if (el) el.style.display = k === valid ? 'block' : 'none';
  });
}

function switchLeagueSubTab(sub) {
  const valid = ['league', 'futures', 'history'].includes(sub) ? sub : 'league';
  document.querySelectorAll('#leagueSubNav .chart-subbtn').forEach(b => b.classList.toggle('active', b.dataset.lsub === valid));
  ['league', 'futures', 'history'].forEach(k => {
    const el = document.getElementById(`leagueSub_${k}`);
    if (el) el.style.display = k === valid ? 'block' : 'none';
  });
}

function switchLeagueView(view) {
  const mode = view === 'byfinger' ? 'byfinger' : 'rank';
  document.querySelectorAll('#leagueViewToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.lview === mode));
  const rPane = document.getElementById('leagueRankPane');
  const bPane = document.getElementById('leagueByFingerPane');
  if (rPane) rPane.style.display = mode === 'rank' ? 'block' : 'none';
  if (bPane) bPane.style.display = mode === 'byfinger' ? 'block' : 'none';
}

function fillHedgeFromPortfolio() {
  if (typeof portfolioHoldings === 'undefined' || !Array.isArray(portfolioHoldings) || !portfolioHoldings.length) {
    alert('먼저 위 내 계좌에 보유 종목을 1개 이상 추가해 주세요.');
    return;
  }
  const h = portfolioHoldings[0];
  const tk = document.getElementById('hedgeTicker');
  const avg = document.getElementById('hedgeAvg');
  const qty = document.getElementById('hedgeQty');
  if (tk) tk.value = h.ticker || '';
  if (avg) avg.value = h.avgPrice || '';
  if (qty) qty.value = h.qty || '';
  if (typeof runHedgeCoach === 'function') runHedgeCoach();
}

function syncCashToCalc() {
  const pfCash = document.getElementById('pfCashMan');
  const curCash = document.getElementById('curCash');
  const val = pfCash ? String(pfCash.value || '').trim() : '';
  if (!val) {
    alert('위 내 계좌의 보유 대기현금(만 원)을 먼저 입력해 주세요.');
    return;
  }
  if (curCash) curCash.value = val;
  if (typeof calcAction === 'function') calcAction(true);
}

function jumpToRadarCard() {
  switchTab('part3');
  setTimeout(() => {
    const exp = document.getElementById('chartExplorerCard');
    if (exp) exp.open = true;
    switchChartExplorerTab('radar');
    if (exp) exp.scrollIntoView({ behavior: 'smooth', block: 'start' });
    scanAllRadarSymbols(false);
  }, 80);
}

function setRadarFilter(f) {
  radarFilter = f || 'signals';
  renderSignalRadar();
}

function setRadarSort(s) {
  radarSort = s || 'signal';
  renderSignalRadar();
}

async function scanAllRadarSymbols(force = false) {
  if (radarScanning) return;
  const wl = getWatchlist();
  const pfHoldings = (typeof pfState !== 'undefined' && pfState && Array.isArray(pfState.holdings)) ? pfState.holdings : [];
  const nameMap = new Map();
  pfHoldings.forEach(h => { if (h && h.ticker && h.name_kr) nameMap.set(h.ticker, h.name_kr); });

  const allSet = new Set([...wl, ...pfHoldings.map(h => h.ticker).filter(Boolean)]);
  const targets = Array.from(allSet).slice(0, 24);
  const needFetch = targets.filter(tk => {
    if (force) return true;
    const hit = window._signalRadarCache.get(tk);
    return !hit || !hit.signals;
  });

  if (!needFetch.length || !(IS_VERCEL || LIVE_RELAY_BASE)) {
    renderSignalRadar();
    return;
  }

  radarScanning = true;
  const stEl = document.getElementById('radarStatus');
  if (stEl) stEl.textContent = `⏳ 관심·보유종목 ${needFetch.length}개 멀티 시그널 스캔 중...`;
  try {
    for (let i = 0; i < needFetch.length; i += 4) {
      const batch = needFetch.slice(i, i + 4);
      await Promise.all(batch.map(async tk => {
        try {
          const live = await fetchLiveYahooChart(tk, '1y', '1d');
          if (!live) return;
          const row = analyzeYahooForWatchlist(live.res, live.resolvedTicker);
          if (row && !row.error) {
            if (nameMap.has(tk)) row.name_kr = nameMap.get(tk);
            else if (live.res.meta && (live.res.meta.shortName || live.res.meta.longName)) {
              row.name_kr = row.name_kr || '';
            }
            window._signalRadarCache.set(tk, row);
            if (row.ticker !== tk) window._signalRadarCache.set(row.ticker, row);
          }
        } catch (e) {}
      }));
      renderSignalRadar();
    }
  } finally {
    radarScanning = false;
    renderSignalRadar();
  }
}

function ensureRowSignals(r) {
  if (!r || r.error) return r;
  if (r.signals && Array.isArray(r.signals.badges)) return r;
  const d = r.daily || {};
  const rsi = Number(d.rsi14);
  const vr = Number(d.vol_ratio);
  const badges = [];
  const rsi_os = Number.isFinite(rsi) && rsi <= 32;
  const rsi_ob = Number.isFinite(rsi) && rsi >= 70;
  const vol_surge = Number.isFinite(vr) && vr >= 1.5;
  if (rsi_os) badges.push({ id: 'rsi_os', label: `RSI ${rsi} 과매도`, cls: 'tag-up', prio: 3 });
  if (rsi_ob) badges.push({ id: 'rsi_ob', label: `RSI ${rsi} 과열`, cls: 'tag-dn', prio: 3 });
  if (vol_surge) badges.push({ id: 'vol_surge', label: `🔥 거래량 ${vr.toFixed(1)}x`, cls: 'tag-neu', prio: 2 });
  r.signals = { rsi_os, rsi_ob, t3_flip: false, t3_flip_dir: null, t3_trend: (Number(d.vs_ma20_pct) || 0) >= 0 ? 'up' : 'dn', macd_cross: false, macd_cross_dir: null, vol_surge, badges, score: badges.reduce((s, b) => s + b.prio, 0) };
  return r;
}

function renderSignalRadar() {
  const wlList = getWatchlist();
  const wlSet = new Set(wlList);
  const pfHoldings = (typeof pfState !== 'undefined' && pfState && Array.isArray(pfState.holdings)) ? pfState.holdings : [];
  const pfSet = new Set(pfHoldings.map(h => h.ticker).filter(Boolean));
  const pfNameMap = new Map();
  pfHoldings.forEach(h => { if (h && h.ticker && h.name_kr) pfNameMap.set(h.ticker, h.name_kr); });

  // Deduplicate by resolved ticker
  const byTicker = new Map();
  const allRequested = new Set([...wlList, ...pfSet]);
  allRequested.forEach(tk => {
    const row = window._signalRadarCache.get(tk);
    if (!row || row.error) return;
    ensureRowSignals(row);
    if (!row.signals) return;
    const key = row.ticker || tk;
    const prev = byTicker.get(key);
    const inWl = wlSet.has(tk) || wlSet.has(key);
    const inPf = pfSet.has(tk) || pfSet.has(key);
    const srcLabel = (inWl && inPf) ? '보유·관심' : (inPf ? '보유' : '관심');
    if (!prev) {
      byTicker.set(key, {
        ...row,
        srcLabel,
        displayName: (row.name_kr || pfNameMap.get(tk) || pfNameMap.get(key) || (TICKER_LABELS[key] || key)).replace(/\s*\([^)]+\)$/, '').trim(),
      });
    } else if (prev.srcLabel !== srcLabel) {
      prev.srcLabel = '보유·관심';
    }
  });

  const rows = Array.from(byTicker.values());
  const sigRows = rows.filter(r => r.signals.badges.length > 0);
  const osCnt = rows.filter(r => r.signals.rsi_os).length;
  const obCnt = rows.filter(r => r.signals.rsi_ob).length;
  const t3Cnt = rows.filter(r => r.signals.t3_flip).length;
  const macdCnt = rows.filter(r => r.signals.macd_cross).length;
  const volCnt = rows.filter(r => r.signals.vol_surge).length;

  // 1) Compact Briefing Strip (PART 1)
  const bStrip = document.getElementById('briefingRadarStrip');
  if (bStrip) {
    if (!rows.length) {
      bStrip.innerHTML = `<span class="muted">📡 내 관심·보유종목 시그널 레이더 확인 중...</span>`;
    } else if (sigRows.length > 0) {
      const topSig = [...sigRows].sort((a, b) => (b.signals.score - a.signals.score) || (Math.abs(b.daily.ret_pct) - Math.abs(a.daily.ret_pct))).slice(0, 4);
      const chips = topSig.map(r => {
        const topB = [...r.signals.badges].sort((a, b) => b.prio - a.prio)[0];
        const safeTk = String(r.ticker || '').replace(/'/g, '');
        return `<button type="button" class="theme-chip" onclick="switchTab('part3'); loadChart('${safeTk}', null, false);"><b>${escapeHtml(r.displayName)}</b> <span class="${topB.cls}" style="font-size:10.3px;padding:1px 5px;">${escapeHtml(topB.label)}</span></button>`;
      }).join('');
      bStrip.innerHTML = `<div class="mini-strip-chips"><span style="font-weight:700;color:var(--text);">📡 내 종목 시그널 레이더 (${sigRows.length}건):</span>${chips}<button type="button" class="tv-icon-btn" style="height:24px;font-size:11px;padding:0 8px;" onclick="jumpToRadarCard()">전체 스캐너 →</button></div>`;
    } else {
      bStrip.innerHTML = `<div class="mini-strip-chips"><span class="muted">📡 내 종목 시그널 레이더: 스캔된 <b>${rows.length}</b>개 종목 모두 특이 과열/전환 없음 (안정)</span><button type="button" class="tv-icon-btn" style="height:24px;font-size:11px;padding:0 8px;" onclick="jumpToRadarCard()">스캐너 열기 →</button></div>`;
    }
  }

  // 2) Full Scanner Card (PART 3)
  const barEl = document.getElementById('radarFilterBar');
  const gridEl = document.getElementById('radarGrid');
  const stEl = document.getElementById('radarStatus');
  if (!gridEl) return;

  if (barEl) {
    const fItems = [
      ['signals', `⚡ 시그널 발생 (${sigRows.length})`],
      ['all', `전체 (${rows.length})`],
      ['rsi_os', `RSI 과매도 (${osCnt})`],
      ['rsi_ob', `RSI 과열 (${obCnt})`],
      ['t3_flip', `T3 추세전환 (${t3Cnt})`],
      ['macd_cross', `MACD 0선 (${macdCnt})`],
      ['vol_surge', `거래량 1.5x+ (${volCnt})`],
    ];
    barEl.innerHTML = fItems.map(([k, lbl]) =>
      `<button type="button" class="radar-fbtn ${radarFilter === k ? 'active' : ''}" onclick="setRadarFilter('${k}')">${lbl}</button>`
    ).join('');
  }

  const sortSel = document.getElementById('radarSortSel');
  if (sortSel && sortSel.value !== radarSort) sortSel.value = radarSort;

  if (stEl && !radarScanning) {
    let baseMsg = rows.length
      ? `✅ 총 ${rows.length}개 종목 스캔 완료 (시그널 감지 ${sigRows.length}개 · 관심 ${wlList.length} + 보유 ${pfHoldings.length})`
      : '스캔할 종목을 불러오는 중입니다...';
    if (typeof BRAIN_CTX !== 'undefined' && BRAIN_CTX) {
      if (BRAIN_CTX.cb_count >= 2) {
        stEl.innerHTML = `${escapeHtml(baseMsg)} &nbsp;·&nbsp; <span class="dn">🚨 거시 서킷브레이커 ${BRAIN_CTX.cb_count}개 발동 — 돌파·상승 시그널 추격 매수 주의</span>`;
      } else if (BRAIN_CTX.cb_count === 1 || BRAIN_CTX.trap_prob >= 40) {
        stEl.innerHTML = `${escapeHtml(baseMsg)} &nbsp;·&nbsp; <span class="neu">⚠️ 거시 주의 구간(함정 ${BRAIN_CTX.trap_prob}%) — 분할 접근 참고</span>`;
      } else {
        stEl.textContent = baseMsg;
      }
    } else {
      stEl.textContent = baseMsg;
    }
  }

  let filtered = rows;
  if (radarFilter === 'signals') filtered = sigRows;
  else if (radarFilter === 'rsi_os') filtered = rows.filter(r => r.signals.rsi_os);
  else if (radarFilter === 'rsi_ob') filtered = rows.filter(r => r.signals.rsi_ob);
  else if (radarFilter === 't3_flip') filtered = rows.filter(r => r.signals.t3_flip);
  else if (radarFilter === 'macd_cross') filtered = rows.filter(r => r.signals.macd_cross);
  else if (radarFilter === 'vol_surge') filtered = rows.filter(r => r.signals.vol_surge);

  filtered = [...filtered].sort((a, b) => {
    if (radarSort === 'score') return (b.timing_score - a.timing_score) || (b.signals.score - a.signals.score);
    if (radarSort === 'ret') return (Math.abs(b.daily.ret_pct) - Math.abs(a.daily.ret_pct));
    if (radarSort === 'vol') return (b.daily.vol_ratio - a.daily.vol_ratio);
    return (b.signals.score - a.signals.score) || (b.timing_score - a.timing_score);
  });

  if (!rows.length) {
    gridEl.innerHTML = `<div class="subcard muted" style="grid-column:1/-1;text-align:center;">⏳ 관심종목 및 내 계좌 보유종목 데이터를 모으는 중입니다...</div>`;
    return;
  }

  if (!filtered.length) {
    gridEl.innerHTML = `<div class="subcard" style="grid-column:1/-1;text-align:center;font-size:13px;">
      <span class="muted">현재 스캔된 <b>${rows.length}</b>개 종목 중 해당 조건의 시그널 발생 종목이 없습니다.</span>
      ${radarFilter === 'signals' ? `<div style="margin-top:8px;"><button type="button" class="btn dark" style="padding:5px 12px;font-size:12px;" onclick="setRadarFilter('all')">전체 ${rows.length}종목 상태 보기</button></div>` : ''}
    </div>`;
    return;
  }

  gridEl.innerHTML = filtered.map(r => {
    const tk = String(r.ticker || '');
    const safeTk = tk.replace(/'/g, '');
    const isKr = tk.endsWith('.KS') || tk.endsWith('.KQ');
    const cleanTk = tk.replace(/\.(KS|KQ)$/, '');
    const pxTxt = isKr ? `${Math.round(r.close).toLocaleString('ko-KR')}원` : `$${Number(r.close).toFixed(Math.abs(r.close) < 2 ? 4 : 2)}`;
    const rCls = r.daily.ret_pct >= 0 ? 'up' : 'dn';
    const scCls = r.timing_score >= 65 ? 'up' : (r.timing_score <= 45 ? 'dn' : 'neu');
    const badgesHtml = r.signals.badges.length
      ? r.signals.badges.map(b => `<span class="${b.cls}" style="font-size:10.8px;padding:2px 7px;">${escapeHtml(b.label)}</span>`).join('')
      : `<span class="muted" style="font-size:11.6px;">특이 시그널 없음 · RSI ${r.daily.rsi14} · Vol ${r.daily.vol_ratio}x · T3 ${r.signals.t3_trend === 'up' ? '상승' : '하락'}</span>`;
    return `
      <div class="radar-item">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:8px;">
          <div style="min-width:0;">
            <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
              <b style="font-size:13.5px;color:var(--text);">${escapeHtml(r.displayName)}</b>
              <span class="pill" style="font-size:10px;padding:1px 5px;">${r.srcLabel}</span>
            </div>
            <div class="muted" style="font-size:11px;font-family:'JetBrains Mono',monospace;">${escapeHtml(cleanTk)}</div>
          </div>
          <div style="text-align:right;white-space:nowrap;">
            <div style="font-family:'JetBrains Mono',monospace;font-size:13px;font-weight:700;color:var(--text);">${pxTxt}</div>
            <div class="${rCls}" style="font-size:11.5px;">${Number(r.daily.ret_pct) >= 0 ? '▲ +' : '▼ '}${Math.abs(Number(r.daily.ret_pct)).toFixed(2)}%</div>
          </div>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:5px;margin:9px 0;">${badgesHtml}</div>
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin-top:auto;padding-top:8px;border-top:1px dashed var(--border);">
          <span class="pill" style="font-size:10.8px;padding:2px 7px;">타이밍 <b class="${scCls}">${r.timing_score}점</b></span>
          <div style="display:flex;gap:5px;">
            <button type="button" class="tv-icon-btn" style="height:26px;font-size:11px;padding:0 8px;" onclick="switchTab('part3'); loadChart('${safeTk}', null, false);">📈 차트</button>
            <button type="button" class="tv-icon-btn" style="height:26px;font-size:11px;padding:0 8px;" onclick="openRrPopup('${safeTk}', true);">📐 1:2 RR</button>
          </div>
        </div>
      </div>`;
  }).join('');
  if (typeof updateRadarStepperUI === 'function') updateRadarStepperUI();
}

// --- 4. PATCH v1.2 LIVE 5-MINUTE EDGE-CACHED AUTO-REFRESH (MACRO + POLYMARKET) ---
const MACRO_HELP_JS = {
  "VIX 공포지수": "월가 공포 온도계 (낮을수록 평온)",
  "하이일드 신용스프레드": "부실기업 대출 가산금리 (낮을수록 안전)",
  "달러 인덱스": "미국 달러의 힘 (낮을수록 증시 우호)",
  "미국 10년물 금리": "전 세계 금리의 기준 (낮을수록 기술주 호재)",
  "미국채 2년물 선물": "연준 기준금리 선행 지표 (가격↑ = 금리인하 기대)",
  "S&P500 선물": "24시간 거래되는 미국 증시 대표 선물",
  "구리 선물": "실물 경기 온도계 (오를수록 경기 호황)",
  "WTI 원유": "국제 유가·물가 압력 (안정적일수록 좋음)",
  "금 선물": "위기·인플레 피난처 (안전자산 선호도)",
  "은 선물": "귀금속 + 태양광·산업재 동반 온도계",
  "옥수수 선물": "식량·사료 물가 선행 (급등 시 인플레 압력)",
  "대두 선물": "글로벌 곡물·무역(미중 관세) 민감 지표"
};
const MACRO_GUIDE_JS = {
  "VIX 공포지수": "• <b>20 미만:</b> 🟢 평온 (상승장 유리)<br>• <b>20~30:</b> 🟡 긴장 (출렁임 주의)<br>• <b>30~40:</b> 🟠 공포 (급락·방어 구간)<br>• <b>40 이상:</b> 🚨 극단적 공포 (역사적 바닥 세일 찬스!)",
  "하이일드 신용스프레드": "• <b>4.0 미만:</b> 🟢 기업 부도위험 낮음 (주식 호재)<br>• <b>4.0~6.0:</b> 🟡 경기 둔화 경계<br>• <b>6.0 이상:</b> 🔴 기업 줄도산 공포 (방어 필수)",
  "달러 인덱스": "• <b>100 미만:</b> 🟢 약달러 (글로벌 자금 주식 유입)<br>• <b>100~105:</b> 🟡 보통 구간<br>• <b>105 이상:</b> 🟠 강달러 (증시 부담)",
  "미국 10년물 금리": "• <b>4.0% 미만:</b> 🟢 저금리 (나스닥·반도체 호재)<br>• <b>4.0~4.5%:</b> 🟡 적정 구간<br>• <b>4.5~5.0%:</b> 🟠 고금리 부담<br>• <b>5.0% 이상:</b> 🔴 채권으로 자금 이탈, 기술주 압박",
  "미국채 2년물 선물": "• <b>가격 상승(+):</b> 🟢 2년물 금리 하락 = 연준 금리 인하 기대 (증시 호재)<br>• <b>가격 하락(-):</b> 🟠 2년물 금리 상승 = 연준 긴축 부담",
  "S&P500 선물": "• <b>상승 추세(+):</b> 🟢 글로벌 야간·선물 매수세 유입<br>• <b>하락 추세(-):</b> 🟠 선물 시장 위험회피 심리",
  "구리 선물": "• <b>상승 추세:</b> 🟢 실물 경기·AI 데이터센터 호황 신호<br>• <b>급락 추세:</b> 🔴 실물 경기 침체 우려 신호",
  "WTI 원유": "• <b>$60~$80:</b> 🟢 물가·경기 안정 구간<br>• <b>$90 이상:</b> 🔴 물가 자극 → 금리 인하 막힘<br>• <b>$55 이하:</b> 🟠 경기 침체 공포",
  "금 선물": "• <b>주식과 동반 상승:</b> 🟢 유동성 장세<br>• <b>주식 하락 + 금 급등:</b> 🟠 위기 안전자산 피난 신호",
  "은 선물": "• <b>금과 동반 상승:</b> 🟢 유동성·산업 수요 활발<br>• <b>급락:</b> 🟠 산업 경기 둔화 신호",
  "옥수수 선물": "• <b>안정 흐름:</b> 🟢 식료품 물가(CPI) 안정<br>• <b>단기 +5% 급등:</b> 🟠 공급망·기후 인플레 압력 경계",
  "대두 선물": "• <b>안정 흐름:</b> 🟢 글로벌 곡물·무역 흐름 원활<br>• <b>급등/급락:</b> 🟠 미중 무역·식량 물가 변동성 신호"
};
const POLY_GUIDE_JS = {
  "연준/금리": "연준(미국 중앙은행) 금리 결정 베팅입니다. <b>금리 인하 확률이 높을수록 주식 호재</b>, <b>인상·동결 확률이 높으면 주가에 부담</b>입니다.",
  "거시/지정학": "전쟁·해상 물류·경기침체 베팅입니다. <b>갈등 해소·침체 회피가 높으면 호재</b>, <b>긴장 지속이면 유가·증시 부담</b> 신호입니다.",
  "금융/AI": "AI 기업 부도·신용 강등 베팅입니다. <b>부도 확률이 낮으면 AI·반도체 투자 심리가 건강함</b>을 뜻합니다.",
  "크립토 위험선호": "비트코인은 글로벌 위험자산 선호 온도계입니다. <b>상승 베팅이 몰릴수록 나스닥·레버리지 심리도 강해집니다.</b>"
};

function macroBadgeJS(name, val, c20) {
  if (name === "VIX 공포지수") return val >= 40 ? "🚨 극단 공포(바닥찬스)" : val >= 30 ? "🔴 공포 구간" : val >= 20 ? "🟡 긴장 구간" : "🟢 평온(정상)";
  if (name === "하이일드 신용스프레드") return val >= 6 ? "🔴 신용경색 경계" : val >= 4 ? "🟡 슬슬 경계" : "🟢 기업 안전";
  if (name === "달러 인덱스") return val >= 105 ? "🟠 강달러(부담)" : val < 100 ? "🟢 약달러(호재)" : "🟡 보통 구간";
  if (name === "미국 10년물 금리") return val >= 5 ? "🔴 고금리 압박" : val >= 4.5 ? "🟠 금리 부담" : val < 4 ? "🟢 저금리 호재" : "🟡 적정 구간";
  if (name === "미국채 2년물 선물") return c20 >= 0 ? "🟢 완화 기대" : "🟠 긴축 경계";
  if (name === "S&P500 선물") return c20 >= 0 ? "🟢 상승 흐름" : "🟠 약세 흐름";
  if (name === "구리 선물") return c20 >= 0 ? "🟢 경기 회복세" : "🟠 경기 둔화세";
  if (name === "WTI 원유") return val >= 90 ? "🔴 물가 부담" : val <= 55 ? "🟠 침체 우려" : "🟢 안정 구간";
  if (name === "금 선물") return c20 >= 2 ? "🟡 안전자산 강세" : "🟢 안정 흐름";
  if (name === "은 선물") return c20 >= 0 ? "🟢 산업·금속 강세" : "🟠 금속 조정";
  if (name === "옥수수 선물" || name === "대두 선물") return c20 >= 5 ? "🟠 식량물가 자극" : "🟢 안정 구간";
  return "🟡 참고";
}

async function refreshLiveMacroAndPoly(manual = false) {
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!base && !IS_VERCEL) return;
  const btn = document.getElementById('liveRefreshBtn');
  if (btn && manual) btn.innerHTML = '<span class="btn-lbl-long">⏳ 갱신 중...</span><span class="btn-lbl-short">⏳</span>';
  try {
    const [mResp, pResp] = await Promise.all([
      fetch(`${base}/api/macro`).catch(() => null),
      fetch(`${base}/api/polymarket`).catch(() => null),
    ]);

    if (mResp && mResp.ok) {
      const md = await mResp.json();
      if (md && md.macro_pulse) {
        const tapeEl = document.getElementById('macroTape');
        const gridEl = document.getElementById('macroPulseGrid');
        const metaEl = document.getElementById('liveSyncMeta');
        const tapeArr = [`<span class='tape-item muted' style='font-size:11px;'>[실시간 · 괄호는 5일 변화]</span>`], cardArr = [];
        for (const [k, v] of Object.entries(md.macro_pulse)) {
          if (!v || v.now == null || v.chg_5d_pct == null || v.chg_20d_pct == null || v.status === 'FAILED') {
            tapeArr.push(`<span class='tape-item'><b>${k}</b> <span style='color:#f87171;'>❌ 수집실패</span></span>`);
            cardArr.push(`<div class="subcard" style="border-color:#b91c1c;background:#251419;"><div class="muted">${k}</div><div style="font-size:16px;font-weight:bold;color:#f87171;margin:6px 0;">❌ 수집 실패</div><div class="src-tag warn">${v ? v.source : '응답 없음'}<br>🕒 ${md.fetched_at}</div></div>`);
          } else {
            const c5 = Number(v.chg_5d_pct), c20 = Number(v.chg_20d_pct);
            const c5Cls = c5 >= 0 ? 'up' : 'dn';
            const c20Cls = c20 >= 0 ? 'up' : 'dn';
            const arr5 = c5 >= 0 ? '▲ +' : '▼ ', arr20 = c20 >= 0 ? '▲ +' : '▼ ';
            const abs5 = Math.abs(c5).toFixed(2), abs20 = Math.abs(c20).toFixed(2);
            tapeArr.push(`<span class='tape-item'><b>${k}</b> ${v.now} (<span class='${c5Cls}'>${arr5}${abs5}</span>)</span>`);
            const badge = macroBadgeJS(k, Number(v.now), c20);
            const srcCls = v.status === 'FALLBACK' ? 'src-tag warn' : 'src-tag';
            cardArr.push(`
              <div class="subcard">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:4px;flex-wrap:wrap;">
                  <span class="muted" style="font-weight:600;color:#cbd5e1;">${k}</span>
                  <span style="font-size:11px;padding:2px 6px;border-radius:999px;background:rgba(30,41,59,0.9);border:1px solid rgba(148,163,184,0.2);">${badge}</span>
                </div>
                <div class="kpi-num" style="margin:6px 0 4px 0;color:#fff;">${v.now}</div>
                <div style="font-size:12px;">5일 <span class="${c5Cls}">${arr5}${abs5}</span> <span class="muted">/</span> 20일 <span class="${c20Cls}">${arr20}${abs20}</span></div>
                <div class="muted" style="font-size:11.5px;margin-top:4px;">${MACRO_HELP_JS[k] || ''}</div>
                <details class="mini-help"><summary>ℹ️ 숫자 기준 보기 ▾</summary><div class="mini-help-body">${MACRO_GUIDE_JS[k] || ''}</div></details>
                <div class="${srcCls}">📡 ${String(v.source || '').replace('DX-Y.NYB', '<span class="nw">DX-Y.NYB</span>')}<br>🕒 ${v.fetched_at}</div>
              </div>`);
          }
        }
        const tapeTrackEl = document.getElementById('macroTapeTrack');
        if (tapeTrackEl) {
          const oneSet = tapeArr.join('');
          tapeTrackEl.innerHTML = oneSet + oneSet;
        } else if (tapeEl) {
          tapeEl.innerHTML = tapeArr.join('');
        }
        if (gridEl) gridEl.innerHTML = cardArr.join('');
        if (metaEl) {
          const shortTs = String(md.fetched_at || '').replace(/^\d{4}-/, '');
          metaEl.innerHTML = `🟢 <b>${shortTs}</b>`;
          metaEl.title = `실시간 시세: ${md.fetched_at} · AI 기준: ${US_MARKET_CLOSE_DATE}`;
        }
        // v4.7.2: Unify Hero Card VIX & US 10Y KPIs with live /api/macro so hero, marquee, and macro grid always match
        const liveVix = md.macro_pulse["VIX 공포지수"];
        if (liveVix && liveVix.now != null && liveVix.status !== 'FAILED') {
          const vNum = Number(liveVix.now);
          const vEl = document.getElementById('heroKpiVixVal');
          const vSub = document.getElementById('heroKpiVixSub');
          if (vEl && Number.isFinite(vNum)) {
            vEl.textContent = vNum.toFixed(2);
            vEl.title = `Yahoo 실시간 (${md.fetched_at || ''})`;
          }
          if (vSub && Number.isFinite(vNum)) {
            vSub.textContent = vNum >= 30 ? '공포 확대' : (vNum >= 20 ? '경계' : '평온');
            vSub.className = 'hero-v2-kpi-sub ' + (vNum >= 30 ? 'dn' : (vNum >= 20 ? 'neu' : 'muted'));
          }
        }
        const liveUs10y = md.macro_pulse["미국 10년물 금리"];
        if (liveUs10y && liveUs10y.now != null && liveUs10y.status !== 'FAILED') {
          const yNum = Number(liveUs10y.now);
          const yEl = document.getElementById('heroKpiUs10yVal');
          const ySub = document.getElementById('heroKpiUs10ySub');
          if (yEl && Number.isFinite(yNum)) {
            yEl.textContent = yNum.toFixed(2) + '%';
            yEl.title = `Yahoo 실시간 ^TNX (${md.fetched_at || ''})`;
          }
          if (ySub && Number.isFinite(yNum)) {
            ySub.textContent = yNum >= 4.5 ? '고금리 압박' : (yNum >= 3.5 ? '중립 금리' : '완화 구간');
            ySub.className = 'hero-v2-kpi-sub ' + (yNum >= 4.5 ? 'dn' : (yNum >= 3.5 ? 'muted' : 'up'));
          }
        }
      }
      // v5.8.0 Sprint 1 (eSignal DNA): Live Pre-market Leading Proxy Strip (ES=F, NQ=F, EWY, KRW=X, GC=F, CL=F)
      if (Array.isArray(md.premarket_strip) && md.premarket_strip.length > 0) {
        const pmItemsEl = document.getElementById('premarketItems');
        const pmTsEl = document.getElementById('premarketTs');
        if (pmItemsEl) {
          pmItemsEl.innerHTML = md.premarket_strip.map((it) => {
            const safeLbl = String(it.label || '');
            const safeDesc = String(it.desc || '').replace(/"/g, '&quot;');
            const safeTk = String(it.ticker || '').replace(/'/g, "\\'");
            if (!it || it.status === 'FAILED' || it.now == null) {
              return `<span class="pm-chip muted" title="${safeDesc}"><b>${safeLbl}</b> —</span>`;
            }
            const c1 = it.chg_1d_pct != null ? Number(it.chg_1d_pct) : null;
            const cls = c1 == null ? 'muted' : (c1 > 0 ? 'up' : (c1 < 0 ? 'dn' : 'muted'));
            const sign = c1 == null ? '' : (c1 > 0 ? '+' : '');
            const chgTxt = c1 == null ? '' : ` <span class="${cls}">${sign}${c1.toFixed(2)}%</span>`;
            const valTxt = Number(it.now) >= 1000
              ? Number(it.now).toLocaleString('en-US', { maximumFractionDigits: 1 })
              : Number(it.now).toFixed(2);
            return `<button type="button" class="pm-chip" title="${safeDesc} (${it.ticker}) · 클릭 시 차트 보기" onclick="openThemeStockChart('${safeTk}')"><span class="pm-lbl">${safeLbl}</span> <span class="pm-val">${valTxt}</span>${chgTxt}</button>`;
          }).join('');
        }
        if (pmTsEl && md.fetched_at) {
          pmTsEl.textContent = String(md.fetched_at).replace(/^\d{4}-/, '');
          pmTsEl.title = `Yahoo 공식 시세 기반 선행 대리 지표 (${md.fetched_at})`;
        }
      }
    }

    if (pResp && pResp.ok) {
      const pd = await pResp.json();
      if (pd && pd.status === 'OK' && Array.isArray(pd.top_markets) && pd.top_markets.length > 0) {
        const probEl = document.getElementById('polyProbVal');
        const riskEl = document.getElementById('polyRiskVal');
        const sumEl = document.getElementById('polySummaryTxt');
        const gridEl = document.getElementById('polyCardsGrid');
        const srcEl = document.getElementById('polySrcLine');
        if (probEl) {
          probEl.textContent = pd.gambler_up_prob_pct + '%';
          probEl.className = pd.gambler_up_prob_pct >= 54 ? 'up' : (pd.gambler_up_prob_pct <= 46 ? 'dn' : 'neu');
        }
        if (riskEl) riskEl.textContent = pd.risk_on_score_0_100 + ' / 100';
        if (sumEl) sumEl.textContent = pd.summary_kr || '';
        if (srcEl) srcEl.innerHTML = `📡 출처: ${pd.source} &nbsp;|&nbsp; 🕒 수집시각: ${pd.fetched_at}`;
        if (gridEl) {
          const _trPolyOut = (lbl) => {
            const raw = String(lbl || '').trim();
            const low = raw.toLowerCase();
            if (!raw) return '';
            if (low === 'yes') return '예 (Yes)';
            if (low === 'no') return '아니오 (No)';
            if (low === 'no change' || low === 'hold' || low === 'pause') return '금리 동결';
            if (low === 'cut' || low === 'rate cut') return '금리 인하';
            if (low === 'hike' || low === 'rate hike') return '금리 인상';
            const mDec = low.match(/^(\d+)(\+?)\s*bps?\s*(decrease|cut|lower|reduction)$/);
            if (mDec) return `${mDec[1]}bp${mDec[2]} 인하`;
            const mInc = low.match(/^(\d+)(\+?)\s*bps?\s*(increase|hike|raise)$/);
            if (mInc) return `${mInc[1]}bp${mInc[2]} 인상`;
            if (low.includes('no change')) return '금리 동결';
            return raw;
          };
          const _koMap = (typeof POLY_KO_MAP !== 'undefined' && POLY_KO_MAP) ? POLY_KO_MAP : {};
          gridEl.innerHTML = pd.top_markets.map(pm => {
            const tCls = pm.sentiment_tilt > 0.05 ? 'up' : (pm.sentiment_tilt < -0.05 ? 'dn' : 'neu');
            const badge = pm.sentiment_tilt > 0.05 ? "<span class='tag-up'>▲ 주식 호재</span>" : (pm.sentiment_tilt < -0.05 ? "<span class='tag-dn'>▼ 주식 경계</span>" : "<span class='tag-neu'>● 중립 참고</span>");
            const volK = '$' + Math.round(pm.volume_24h_usd / 1000).toLocaleString() + 'K';
            const ngBadge = pm.volume_24h_usd >= 500000
              ? '<span class="ng-badge ng-consensus">🟡 시장 기대</span>'
              : '<span class="ng-badge ng-rumor">🔴 얇은 호가</span>';
            const gTxt = POLY_GUIDE_JS[pm.category] || '실제 현금이 걸린 글로벌 예측 시장 실시간 확률입니다.';
            const origTitle = String(pm.title || '').trim();
            const normKey = origTitle.replace(/\s+/g, ' ').toLowerCase();
            const koTitle = String(pm.title_ko || _koMap[normKey] || '').trim();
            const dispTitle = koTitle || origTitle;
            const pmUrl = pm.slug ? `https://polymarket.com/event/${pm.slug}` : '';
            const origBtn = (koTitle && koTitle !== origTitle && /[A-Za-z]{4,}/.test(origTitle))
              ? ` <button type="button" class="orig-chip" data-orig="${escapeHtml(origTitle)}" data-orig-url="${escapeHtml(pmUrl)}" onclick="showOrigPopover(this)">원문</button>`
              : '';
            const outKo = String(pm.lead_outcome_ko || _trPolyOut(pm.lead_outcome) || pm.lead_outcome || '');
            return `
              <div class="subcard">
                <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:5px;gap:4px;flex-wrap:wrap;">
                  <span class="pill" style="font-size:11px;">${pm.category} ${badge}</span>
                  <div style="display:flex;align-items:center;gap:4px;">${ngBadge}<span class="muted">24h ${volK}</span></div>
                </div>
                <div style="font-size:13.2px;font-weight:bold;color:var(--text);margin-bottom:6px;line-height:1.4;">${escapeHtml(dispTitle)}${origBtn}</div>
                <div class="${tCls}" style="font-size:14.5px;margin-bottom:4px;">▶ 유력: ${escapeHtml(outKo)} (${pm.lead_prob_pct}%)</div>
                <div class="muted" style="font-size:12px;margin-bottom:6px;">${pm.interp_kr}</div>
                <details class="mini-help"><summary>ℹ️ 이게 주식에 무슨 뜻? ▾</summary><div class="mini-help-body">${gTxt}</div></details>
              </div>`;
          }).join('');
        }
      }
    }
  } catch (e) {}
  if (btn) btn.innerHTML = '<span class="btn-lbl-long">🔄 실시간 갱신</span><span class="btn-lbl-short">🔄</span>';
}

// --- 5. PATCH v1.7 VISITOR COUNTER & AI LOSS-RECOVERY SPLIT-HEDGE COACH ---
async function loadVisitCounter() {
  const el = document.getElementById('visitBadge');
  if (!el) return;
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!base && !IS_VERCEL) { el.style.display = 'none'; return; }
  const counted = sessionStorage.getItem('qcc_visit_counted');
  const mode = counted ? 'get' : 'hit';
  try {
    const r = await fetch(`${base}/api/visits?mode=${mode}`);
    if (r.ok) {
      const d = await r.json();
      if (d && d.ok && d.total != null) {
        sessionStorage.setItem('qcc_visit_counted', '1');
        el.textContent = `👁️ 오늘 ${Number(d.today || 1).toLocaleString()} · 누적 ${Number(d.total).toLocaleString()}`;
        return;
      }
    }
  } catch (e) {}
  el.style.display = 'none';
}

function loadHedgeSaved() {
  ['hedgeTicker', 'hedgeAvg', 'hedgeQty'].forEach(id => {
    const v = localStorage.getItem('qcc_' + id);
    if (v !== null && document.getElementById(id)) document.getElementById(id).value = v;
  });
}

async function runHedgeCoach() {
  const rawTk = (document.getElementById('hedgeTicker').value || '').trim();
  const avgP = Number(document.getElementById('hedgeAvg').value);
  const qty = Number(document.getElementById('hedgeQty').value);
  const out = document.getElementById('hedgeOut');
  if (!rawTk || !(avgP > 0) || !(qty > 0)) {
    out.innerHTML = '<span style="color:#f59e0b;">⚠️ 종목명(예: NVDA, 삼성전자), 평균 매수가, 보유 수량을 모두 입력해 주세요.</span>';
    return;
  }
  localStorage.setItem('qcc_hedgeTicker', rawTk);
  localStorage.setItem('qcc_hedgeAvg', String(avgP));
  localStorage.setItem('qcc_hedgeQty', String(qty));

  const normTk = normalizeTicker(rawTk);
  out.innerHTML = `⏳ <b>${normTk}</b> 실시간 1년 차트를 불러와 추가 하락 위험도와 분할 헷징 지지선을 계산 중...`;

  try {
    let cd = null;
    if (IS_LOCAL_SERVER) {
      const r = await fetch(`${API_BASE}/api/ohlcv?ticker=${encodeURIComponent(normTk)}`);
      if (r.ok) cd = await r.json();
    } else {
      const live = await fetchLiveYahooChart(normTk);
      if (live) cd = parseYahooToChartData(live.res, live.resolvedTicker);
    }
    if (!cd || !cd.candles || cd.candles.length < 30) {
      out.innerHTML = `<span style="color:#ef4444;">❌ <b>${normTk}</b>의 실시간 시세를 찾지 못했습니다. 미국 티커(예: NVDA) 또는 한국 6자리 코드(예: 005930)를 확인해 주세요.</span>`;
      return;
    }

    const c = cd.candles;
    const closes = c.map(x => x.close);
    const highs = c.map(x => x.high);
    const lows = c.map(x => x.low);
    const nowP = closes[closes.length - 1];
    const isKR = (cd.ticker || normTk).endsWith('.KS') || (cd.ticker || normTk).endsWith('.KQ');
    const fmtP = p => isKR ? Math.round(p).toLocaleString() + '원' : '$' + Number(p).toFixed(2);

    const pnlPct = ((nowP / avgP) - 1) * 100;
    const needUpPct = pnlPct < 0 ? ((avgP / nowP) - 1) * 100 : 0;
    const rsi14 = calcRSI(closes, 14);
    const ma20 = closes.slice(-20).reduce((a, b) => a + b, 0) / 20;
    const ma60 = closes.slice(-Math.min(60, closes.length)).reduce((a, b) => a + b, 0) / Math.min(60, closes.length);
    const ma200 = closes.slice(-Math.min(200, closes.length)).reduce((a, b) => a + b, 0) / Math.min(200, closes.length);
    const vs20 = ((nowP / ma20) - 1) * 100;
    const vs60 = ((nowP / ma60) - 1) * 100;
    const vs200 = ((nowP / ma200) - 1) * 100;

    // 14-day ATR (shared helper) for realistic support re-entry zones
    const atr14 = calcATR14(c, 0.04);
    const atrPct = (atr14 / nowP) * 100;

    // Downside Risk Score (0~100): higher = stronger downtrend risk, lower = oversold bounce likely
    let risk = 50;
    if (vs200 < 0) risk += 15; else risk -= 12;
    if (vs60 < 0) risk += 10; else risk -= 8;
    if (vs20 < -2) risk += 8; else if (vs20 > 2) risk -= 6;
    if (ma20 < ma60) risk += 7; else risk -= 6;
    if (rsi14 <= 32) risk -= 24;       // Oversold brake! Selling here risks selling at the bottom
    else if (rsi14 <= 40) risk -= 8;
    else if (rsi14 >= 68) risk += 10;  // Bounce resistance
    risk = Math.max(15, Math.min(85, Math.round(risk)));
    const bounceProb = 100 - risk;

    // Support re-entry prices (1st support = -2.2 ATR or -7%, 2nd support = -4.0 ATR or -14%)
    const drop1 = Math.max(0.06, Math.min(0.12, (atrPct * 2.2) / 100));
    const drop2 = Math.max(0.12, Math.min(0.22, (atrPct * 4.0) / 100));
    const sup1 = nowP * (1 - drop1);
    const sup2 = nowP * (1 - drop2);
    const rebuyAvg = (sup1 + sup2) / 2;

    // Split-hedge math (30% trim -> rebuy at avg of sup1 & sup2)
    const trimFrac = risk >= 60 ? 0.30 : 0.20;
    const trimQty = Math.max(1, Math.round(qty * trimFrac));
    const cashFreed = trimQty * nowP;
    const rebuyQty = cashFreed / rebuyAvg;
    const extraShares = Math.max(0, rebuyQty - trimQty);
    const newTotalQty = (qty - trimQty) + rebuyQty;
    const newAvgP = (qty * avgP) / newTotalQty; // same original invested cost spread over more shares!

    let verdictTitle = '', verdictColor = '#f59e0b', actionHtml = '';
    if (rsi14 <= 33) {
      verdictTitle = '🛡️ 바닥 투매 주의 — 지금은 팔지 말고 반등 대기가 유리합니다';
      verdictColor = '#22c55e';
      actionHtml = `
        • <b>AI 진단:</b> 현재 RSI가 <b>${rsi14}</b>로 이미 단기 과매도(너무 많이 빠진 자리)입니다. 지금 겁나서 팔면 <b>최저점에 던지고 바로 반등 구경할 위험</b>이 큽니다.<br>
        • <b>참고 대응:</b> 당장 손절 대신 보유 유지 → 단기 반등으로 <b>20일선(${fmtP(ma20)})</b> 부근까지 올라올 때 부담되는 비중의 20% 정도만 덜어내는 편이 훨씬 안전합니다.
      `;
    } else if (risk >= 60) {
      verdictTitle = `⚡ 하락 추세 경계 (추가 하락 위험 ${risk}%) — 전량 매도 금지, 30% 분할 헷징 고려`;
      verdictColor = '#ef4444';
      actionHtml = `
        • <b>AI 진단:</b> 20일선(${vs20.toFixed(1)}%)·60일선(${vs60.toFixed(1)}%)·200일선(${vs200.toFixed(1)}%) 대비 약세 흐름이라 추가 하락 위험이 높습니다.<br>
        • <b>안전한 분할 헷징 시나리오 (전량 손절 절대 금지!):</b><br>
          &nbsp;&nbsp;1) 보유 <b>${qty}주 중 ${trimQty}주(약 30%)</b>만 지금 현금화 (확보 현금 약 <b>${fmtP(cashFreed)}</b>)<br>
          &nbsp;&nbsp;2) 만약 더 빠지면 → <b>1차 지지선 ${fmtP(sup1)} (-${(drop1*100).toFixed(0)}%)</b>에 절반 재매수, <b>2차 지지선 ${fmtP(sup2)} (-${(drop2*100).toFixed(0)}%)</b>에 나머지 재매수<br>
          &nbsp;&nbsp;3) <b>기대 효과:</b> 추가 돈을 안 넣어도 보유 수량이 <b>+${extraShares.toFixed(1)}주</b> 늘어나고, 내 평단가가 <b>${fmtP(avgP)} → ${fmtP(newAvgP)}</b>로 낮아집니다! (반대로 바로 반등해도 나머지 70% 물량이 수익 회복에 참여)
      `;
    } else {
      verdictTitle = `⚖️ 중립·방향성 탐색 (하락 위험 ${risk}% / 반등 ${bounceProb}%) — 성급한 손절보다 기준선 대기`;
      verdictColor = '#f59e0b';
      actionHtml = `
        • <b>AI 진단:</b> 뚜렷한 붕괴도, 극단적 과매도도 아닌 숨 고르기 구간입니다. 지금 성급하게 팔면 수수료·세금만 내고 방향을 놓치기 쉽습니다.<br>
        • <b>대응 기준선:</b> <b>20일선(${fmtP(ma20)})</b> 위로 안착하면 보유 유지 / 반대로 <b>1차 지지선(${fmtP(sup1)})</b>이 깨질 때만 <b>${trimQty}주(20%)</b> 부분 방어 현금화 후 <b>${fmtP(sup2)}</b> 부근 재매수를 검토하세요.
      `;
    }

    // Option B (v2.1 M3FT Dynamic Inverse Beta Hedge): keep 100% spot shares, offset downside with 1x inverse ETF
    const curVal = qty * nowP;
    const invEtf = isKR ? 'KODEX 인버스 (114800 · 1배)' : 'PSQ (나스닥 1배 인버스) 또는 SH (S&P 1배 인버스)';
    const dynHedgeRatio = risk >= 60 ? Math.min(0.45, Math.max(0.25, risk / 180)) : (risk >= 45 ? 0.20 : 0.0);
    const dynHedgeAmt = curVal * dynHedgeRatio;
    const optionBHtml = dynHedgeRatio > 0
      ? `<div style="margin-top:10px;padding:10px 12px;border-radius:8px;background:rgba(255,255,255,0.03);border:1px solid var(--border);">
           <b>🛡️ [옵션 B · M3FT 동적 인버스 베타 헷징] 현물을 팔기 싫을 때:</b><br>
           • 보유 중인 <b>${cd.ticker || normTk} ${qty}주</b>를 1주도 팔지 않고 그대로 유지하면서,<br>
           • 현재 평가액(<b>${fmtP(curVal)}</b>)의 <b>약 ${Math.round(dynHedgeRatio*100)}% (약 ${fmtP(dynHedgeAmt)})</b> 규모로 <b>${invEtf}</b>를 별도 단기 방어용으로 매수해 시장 하락분(베타)을 부분 상쇄합니다.<br>
           <span class="muted">• 20일선(${fmtP(ma20)}) 회복 시 인버스만 정리! (※ 레버리지 인버스 2~3배는 음의 복리 위험이 커 1배 인버스 중심 참고)</span>
         </div>`
      : `<div style="margin-top:10px;padding:9px 12px;border-radius:8px;background:rgba(255,255,255,0.03);border:1px solid var(--border);font-size:12.5px;color:var(--text-2);">
           🛡️ <b>[옵션 B · 동적 인버스 헷징]:</b> 현재 하락 위험(${risk}%)이 낮거나 과매도 구간이므로 <b>인버스 헷지 필요 비중 0%</b> (불필요한 헷지 비용 절약)
         </div>`;

    const pnlCls = pnlPct >= 0 ? 'up' : 'dn';
    out.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
        <b style="font-size:15.5px;color:${verdictColor};">${verdictTitle}</b>
        <span class="pill">${cd.ticker || normTk} 현재가 <b>${fmtP(nowP)}</b></span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
        <span class="pill">현재 손익률: <span class="${pnlCls}">${pnlPct >= 0 ? '▲ +' : '▼ '}${Math.abs(pnlPct).toFixed(1)}%</span></span>
        <span class="pill">본전 필요 상승률: <span class="up">+${needUpPct.toFixed(1)}%</span></span>
        <span class="pill">추가 하락 위험도: <span class="dn">${risk}%</span></span>
        <span class="pill">과매도 반등 가능성: <span class="up">${bounceProb}%</span></span>
        <span class="pill">RSI(14): <b>${rsi14}</b></span>
      </div>
      <div style="margin-bottom:8px;">${actionHtml}</div>
      ${optionBHtml}
      <div class="src-tag" style="color:var(--text-3);">
        ⚠️ <b>중요 안전 안내:</b> 어떤 AI도 단기 저점을 100% 맞출 수 없습니다. 한 번에 전량 매도·재매수(올인)는 반등 시 손실만 확정할 위험이 크므로, 반드시 <b>분할 대응(옵션 A) 또는 1배 인버스 부분 헷징(옵션 B) 참고용</b>으로만 활용해 주세요.
      </div>
    `;
  } catch (err) {
    out.innerHTML = '<span style="color:#ef4444;">⚠️ 시세 조회 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.</span>';
  }
}

// --- 6. PATCH v1.8 TABBED APP SWITCHER & LINKS MODAL ---
function switchMacroSubTab(subId, fromHash = false) {
  const target = subId || 'core';
  document.querySelectorAll('#macroSubNav .chart-subbtn').forEach(b => {
    b.classList.toggle('active', b.dataset.msub === target);
  });
  document.querySelectorAll('.macro-subpane').forEach(p => {
    p.classList.toggle('active', target === 'all' || p.dataset.msub === target);
  });
  try { sessionStorage.setItem('qcc_macro_subtab', target); } catch (e) {}
  if (!fromHash && window.location.hash.startsWith('#macro')) {
    const nextH = target === 'core' ? '#macro' : `#macro/${target}`;
    if (window.location.hash !== nextH) {
      try { history.pushState(null, '', nextH); } catch (e) {}
    }
  }
}

const TAB_HASH_MAP = {
  part1: 'briefing',
  part6: 'themes',
  part3: 'chart',
  part5: 'account',
  part2: 'macro',
  part4: 'league',
  all: 'all',
};
const HASH_TAB_MAP = Object.fromEntries(Object.entries(TAB_HASH_MAP).map(([k, v]) => [v, k]));

function parseHashRoute() {
  const raw = String(window.location.hash || '').replace(/^#/, '').trim().toLowerCase();
  const [mainSlug, subSlug] = raw.split('/');
  return { tabId: HASH_TAB_MAP[mainSlug] || null, subSlug: subSlug || null };
}

function tabIdFromHash() {
  return parseHashRoute().tabId;
}

window.addEventListener('hashchange', () => {
  const { tabId, subSlug } = parseHashRoute();
  if (tabId) {
    switchTab(tabId, true);
    if (tabId === 'part2') switchMacroSubTab(subSlug || 'core', true);
  }
});

window._allFullStack = false;

function toggleDataHealthPopover(force) {
  const pop = document.getElementById('dataHealthPopover');
  if (!pop) return;
  const next = typeof force === 'boolean' ? force : !pop.classList.contains('open');
  pop.classList.toggle('open', next);
}

function toggleAllFullStack() {
  window._allFullStack = !window._allFullStack;
  const btn = document.getElementById('btnToggleAllStack');
  if (btn) btn.textContent = window._allFullStack ? '목차만 보기' : '전체 펼쳐보기';
  switchTab('all', true);
}

function openFullMorningScan() {
  const d = document.getElementById('briefMoreDrawer');
  if (d) d.open = true;
  const m = document.getElementById('morningScanCard');
  if (m) m.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function switchTab(tabId, fromHash = false) {
  document.body.classList.toggle('tab-part3', tabId === 'part3');
  const panels = document.querySelectorAll('.tab-panel');
  panels.forEach(p => {
    if (tabId === 'all') {
      const show = (p.dataset.tab === 'all') || !!window._allFullStack;
      p.classList.toggle('active', show);
    } else if (p.dataset.tab === tabId) {
      p.classList.add('active');
    } else {
      p.classList.remove('active');
    }
  });
  document.querySelectorAll('.tab-btn').forEach(b => {
    if (b.dataset.tab === tabId) b.classList.add('tab-active');
    else b.classList.remove('tab-active');
  });
  try { sessionStorage.setItem('qcc_active_tab', tabId); } catch (e) {}
  if (!fromHash && TAB_HASH_MAP[tabId]) {
    let nextHash = '#' + TAB_HASH_MAP[tabId];
    if (tabId === 'part2') {
      const savedSub = sessionStorage.getItem('qcc_macro_subtab') || 'core';
      if (savedSub && savedSub !== 'core') nextHash = `#macro/${savedSub}`;
    }
    if (window.location.hash !== nextHash) {
      try { history.pushState(null, '', nextHash); } catch (e) { window.location.hash = nextHash; }
    }
  }
  document.documentElement.scrollTop = 0;
  document.body.scrollTop = 0;
  window.scrollTo({ top: 0, behavior: 'instant' });
  requestAnimationFrame(() => { window.scrollTo(0, 0); });
  if (tabId === 'part3' || (tabId === 'all' && window._allFullStack)) {
    if (window._lazyDone && !window._lazyDone.chart) {
      window._lazyDone.chart = true;
      loadChart(currentChartTicker || 'QQQ', null, false, true);
    }
    if (window._lazyDone && !window._lazyDone.watchlist) {
      window._lazyDone.watchlist = true;
      refreshWatchlist();
    }
    setTimeout(() => {
      resizeAllCharts();
      if (chart) chart.timeScale().fitContent();
      if (rsiChart) rsiChart.timeScale().fitContent();
      if (macdChart) macdChart.timeScale().fitContent();
    }, 60);
    if (typeof scanAllRadarSymbols === 'function') scanAllRadarSymbols(false);
  }
  if (tabId === 'part5' || (tabId === 'all' && window._allFullStack)) {
    if (window._lazyDone && !window._lazyDone.portfolio) {
      window._lazyDone.portfolio = true;
      refreshPortfolioSandbox();
    }
  }
  if (tabId === 'part6' || (tabId === 'all' && window._allFullStack)) {
    if (!themeFlowData) loadThemeMoneyFlow(false);
  }
}

function toggleLinksModal(open) {
  const m = document.getElementById('linksModal');
  if (m) m.classList.toggle('open', !!open);
}

function toggleOrchModal(open) {
  const m = document.getElementById('orchModal');
  if (m) m.classList.toggle('open', !!open);
}

document.addEventListener('click', (e) => {
  const pop = document.getElementById('dataHealthPopover');
  const chip = document.getElementById('dataHealthChip');
  if (pop && pop.classList.contains('open') && !pop.contains(e.target) && !(chip && chip.contains(e.target))) {
    pop.classList.remove('open');
  }
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    toggleLinksModal(false);
    toggleOrchModal(false);
    toggleDataHealthPopover(false);
    closeRrPopup();
    if (typeof toggleGlossaryModal === 'function') toggleGlossaryModal(false);
    if (typeof closeGlossaryPopover === 'function') closeGlossaryPopover();
  }
});

function _getMyNoiseGateTickers() {
  const wl = typeof getWatchlist === 'function' ? getWatchlist() : [];
  const pf = (typeof pfState !== 'undefined' && pfState && Array.isArray(pfState.holdings)) ? pfState.holdings : [];
  const set = new Set();
  [...wl, ...pf.map(h => h && h.ticker)].forEach(raw => {
    const s = String(raw || '').trim().toUpperCase();
    if (!s) return;
    set.add(s);
    if (s.endsWith('.KS') || s.endsWith('.KQ')) set.add(s.slice(0, -3));
  });
  return set;
}

function filterMorningScan(mode) {
  const card = document.getElementById('morningScanCard');
  if (!card) return;
  const m = mode || 'all';
  card.querySelectorAll('.ms-filter-btn').forEach(b => b.classList.toggle('active', b.dataset.msf === m));
  card.querySelectorAll('tr.ms-row').forEach(tr => {
    const vol = Number(tr.dataset.msVol || 0);
    const rsi = Number(tr.dataset.msRsi || 50);
    const ret = Number(tr.dataset.msRet || 0);
    const tone = String(tr.dataset.msTone || 'neu');
    let show = true;
    if (m === 'vol') show = vol >= 1.5;
    else if (m === 'oversold') show = rsi <= 38 || ret <= -2.0;
    else if (m === 'bull') show = tone === 'up' || ret >= 1.5;
    tr.style.display = show ? '' : 'none';
  });
}

function filterNoiseGate(level) {
  const card = document.getElementById('noiseGateCard');
  if (!card) return;
  const lv = level || 'all';
  card.querySelectorAll('.ng-filter-btn').forEach(b => b.classList.toggle('active', b.dataset.ngf === lv));
  const mySet = lv === 'my' ? _getMyNoiseGateTickers() : null;
  let shownCnt = 0;
  card.querySelectorAll('.ng-item').forEach(el => {
    let show = false;
    if (lv === 'all') {
      show = true;
    } else if (lv === 'my') {
      const tks = String(el.dataset.ngTickers || '').split(',').map(s => s.trim().toUpperCase()).filter(Boolean);
      show = tks.some(t => mySet.has(t) || ((t.endsWith('.KS') || t.endsWith('.KQ')) && mySet.has(t.slice(0, -3))));
    } else {
      show = el.dataset.ngLevel === lv;
    }
    el.style.display = show ? 'block' : 'none';
    if (show) shownCnt++;
  });
  const myBtn = document.getElementById('ngMyFilterBtn');
  if (myBtn && lv === 'my') myBtn.textContent = `내 종목 ${shownCnt}`;
  const emptyEl = document.getElementById('ngEmptyMsg');
  if (emptyEl) emptyEl.style.display = shownCnt === 0 ? 'block' : 'none';
}

async function loadLiveBreakingNews() {
  const el = document.getElementById('liveNewsStrip');
  if (!el) return;
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!base && !IS_VERCEL) { el.style.display = 'none'; return; }
  try {
    const r = await fetch(`${base}/api/news`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const d = await r.json();
    if (!d || d.status !== 'OK' || !Array.isArray(d.items) || d.items.length === 0) {
      el.innerHTML = `<span class="muted">⚠️ 실시간 속보 피드 일시 지연 (${d ? d.fetched_at : ''})</span>`;
      return;
    }
    const summaryTxt = d.shock_count > 0
      ? `⚡ 실시간 미국 속보 ${d.items.length}건 (충격 키워드 ${d.shock_count}건 · ${d.fetched_at}) 보기 ▾`
      : `📰 실시간 미국 증시 속보 ${d.items.length}건 (${d.fetched_at}) 보기 ▾`;
    const rows = d.items.map((it, idx) => {
      const tagClr = it.is_shock ? '#e5a93c' : 'var(--text-2)';
      const koHtml = it.title_ko
        ? ` <span style="color:var(--text);font-weight:600;">(${escapeHtml(it.title_ko)})</span>`
        : '';
      const safeTitle = escapeHtml(it.title || '');
      const innerTitle = `${safeTitle}${koHtml}`;
      const titleHtml = it.link
        ? `<a href="${it.link}" target="_blank" rel="noopener noreferrer" style="color:var(--text-2);text-decoration:none;">${innerTitle} ↗</a>`
        : innerTitle;
      const biasMap = {
        bullish: '<span class="tag-up" style="font-size:10.5px;">▲ 호재</span>',
        bearish: '<span class="tag-dn" style="font-size:10.5px;">▼ 악재</span>',
        mixed: '<span class="tag-neu" style="font-size:10.5px;">⚖️ 혼조</span>',
        neutral: '<span class="pill" style="font-size:10.2px;padding:1px 6px;">● 중립</span>',
      };
      const impactHtml = it.impact_note
        ? `<div style="margin-top:3px;padding-left:2px;font-size:11.8px;line-height:1.45;">${biasMap[it.impact_bias] || biasMap.neutral}<span class="muted" style="margin-left:5px;">${escapeHtml(it.impact_note)}</span></div>`
        : '';
      const ngCls = it.trust_level === 'official' ? 'ng-official' : (it.trust_level === 'rumor' ? 'ng-rumor' : 'ng-consensus');
      const ngHtml = it.trust_label
        ? `<span class="ng-badge ${ngCls}" style="margin-right:5px;">${escapeHtml(it.trust_label)}</span>`
        : '';
      const sepStyle = idx < d.items.length - 1 ? 'margin-bottom:8px;padding-bottom:7px;border-bottom:1px dashed var(--border);' : 'margin-bottom:2px;';
      return `<div style="${sepStyle}line-height:1.45;">${ngHtml}<span style="color:${tagClr};font-weight:600;margin-right:6px;">[${escapeHtml(it.tag || '속보')}]</span>${titleHtml}${impactHtml}</div>`;
    }).join('');
    el.innerHTML = `<details class="mini-help" style="margin-top:0;"><summary style="color:${d.shock_count > 0 ? '#e5a93c' : 'var(--text-2)'};">${summaryTxt}</summary><div class="mini-help-body">${rows}</div></details>`;
  } catch (e) {
    el.innerHTML = '<span class="muted">⚠️ 실시간 속보 피드 연결 지연</span>';
  }
}

function applyColorScheme(mode) {
  const isKr = (mode === 'kr');
  document.body.classList.toggle('kr-colors', isKr);
  const btn = document.getElementById('colorModeBtn');
  if (btn) {
    btn.innerHTML = isKr
      ? '<span class="btn-lbl-long">🎨 <span class="up">빨강↑</span>/<span class="dn">파랑↓</span></span><span class="btn-lbl-short"><span class="up">▲</span><span class="dn">▼</span></span>'
      : '<span class="btn-lbl-long">🎨 <span class="up">초록↑</span>/<span class="dn">빨강↓</span></span><span class="btn-lbl-short"><span class="up">▲</span><span class="dn">▼</span></span>';
  }
  if (candleSeries) {
    const u = isKr ? '#f04452' : '#089981';
    const d = isKr ? '#3182f6' : '#f23645';
    candleSeries.applyOptions({ upColor: u, downColor: d, wickUpColor: u, wickDownColor: d });
  }
}

function toggleColorScheme() {
  const next = document.body.classList.contains('kr-colors') ? 'us' : 'kr';
  try { localStorage.setItem('qcc_color_mode', next); } catch (e) {}
  applyColorScheme(next);
}

// --- 7. PATCH v2.7.2 SEAMLESS INTERACTIVE LED TICKER MARQUEE (MOUSE + TOUCH DRAG) ---
function initTickerMarquee() {
  const el = document.getElementById('macroTape');
  if (!el) return;
  let paused = false;
  let isDown = false;
  let startX = 0;
  let startScroll = 0;
  let resumeTimer = null;
  let acc = 0;
  let rafId = null;

  const ensureRun = () => {
    if (rafId == null && !paused && !isDown && document.visibilityState === 'visible') {
      rafId = requestAnimationFrame(step);
    }
  };

  const pauseBriefly = (ms = 1200) => {
    paused = true;
    clearTimeout(resumeTimer);
    resumeTimer = setTimeout(() => {
      if (!isDown) {
        paused = false;
        ensureRun();
      }
    }, ms);
  };

  el.addEventListener('mouseenter', () => { paused = true; clearTimeout(resumeTimer); });
  el.addEventListener('mouseleave', () => { isDown = false; el.classList.remove('dragging'); paused = false; ensureRun(); });

  // Mouse drag
  el.addEventListener('mousedown', (e) => {
    isDown = true;
    paused = true;
    el.classList.add('dragging');
    startX = e.pageX;
    startScroll = el.scrollLeft;
  });
  window.addEventListener('mouseup', () => {
    if (!isDown) return;
    isDown = false;
    el.classList.remove('dragging');
    pauseBriefly(900);
  });
  window.addEventListener('mousemove', (e) => {
    if (!isDown) return;
    e.preventDefault();
    const walk = (e.pageX - startX) * 1.2;
    el.scrollLeft = startScroll - walk;
    const half = el.scrollWidth / 2;
    if (half > 0) {
      if (el.scrollLeft >= half) { el.scrollLeft -= half; startScroll -= half; }
      else if (el.scrollLeft <= 0) { el.scrollLeft += half; startScroll += half; }
    }
  });

  // Wheel horizontal scrub
  el.addEventListener('wheel', (e) => {
    if (Math.abs(e.deltaY) > Math.abs(e.deltaX)) {
      e.preventDefault();
      el.scrollLeft += e.deltaY * 0.8;
      pauseBriefly(1200);
    }
  }, { passive: false });

  // Touch drag (native smooth scroll + auto pause/resume)
  el.addEventListener('touchstart', () => { paused = true; clearTimeout(resumeTimer); }, { passive: true });
  el.addEventListener('touchend', () => { pauseBriefly(1400); }, { passive: true });

  // Power-saving LED glide: stops scheduling rAF when paused, dragging, or hidden
  function step() {
    rafId = null;
    if (paused || isDown || document.visibilityState !== 'visible') return;
    const half = el.scrollWidth / 2;
    if (half > 50) {
      acc += 0.55;
      if (acc >= 1) {
        const move = Math.floor(acc);
        acc -= move;
        el.scrollLeft += move;
        if (el.scrollLeft >= half) el.scrollLeft -= half;
      }
    }
    rafId = requestAnimationFrame(step);
  }
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') ensureRun();
  });
  ensureRun();
}

// --- 8. PATCH v3.6 MACRO ECONOMIC CALENDAR & EVENT RISK COUNTDOWN ---
const CAL_FALLBACK_RAW = [
  ['FOMC', '2027-01-27', 14, 0, 3, 'FOMC 금리 결정', false],
  ['FOMC', '2027-03-17', 14, 0, 3, 'FOMC 금리 결정 · 점도표', true],
  ['FOMC', '2027-04-28', 14, 0, 3, 'FOMC 금리 결정', false],
  ['FOMC', '2027-06-09', 14, 0, 3, 'FOMC 금리 결정 · 점도표', true],
  ['FOMC', '2027-07-28', 14, 0, 3, 'FOMC 금리 결정', false],
  ['FOMC', '2027-09-15', 14, 0, 3, 'FOMC 금리 결정 · 점도표', true],
  ['FOMC', '2027-10-27', 14, 0, 2, 'FOMC 전략회의 (금리결정 없음)', false],
  ['FOMC', '2027-11-17', 14, 0, 3, 'FOMC 금리 결정 · 점도표', true],
  ['FOMC', '2028-01-26', 14, 0, 3, 'FOMC 금리 결정', false],
  ['NFP', '2027-01-08', 8, 30, 3, '미국 고용지표 (NFP · 12월분)', false],
  ['NFP', '2027-02-05', 8, 30, 3, '미국 고용지표 (NFP · 1월분)', false],
  ['NFP', '2027-03-05', 8, 30, 3, '미국 고용지표 (NFP · 2월분)', false],
  ['NFP', '2027-04-02', 8, 30, 3, '미국 고용지표 (NFP · 3월분)', false],
  ['NFP', '2027-05-07', 8, 30, 3, '미국 고용지표 (NFP · 4월분)', false],
  ['NFP', '2027-06-04', 8, 30, 3, '미국 고용지표 (NFP · 5월분)', false],
  ['CPI', '2027-01-13', 8, 30, 3, '미국 소비자물가 (CPI · 12월분)', false],
  ['CPI', '2027-02-11', 8, 30, 3, '미국 소비자물가 (CPI · 1월분)', false],
  ['CPI', '2027-03-10', 8, 30, 3, '미국 소비자물가 (CPI · 2월분)', false],
  ['CPI', '2027-04-13', 8, 30, 3, '미국 소비자물가 (CPI · 3월분)', false],
  ['CPI', '2027-05-12', 8, 30, 3, '미국 소비자물가 (CPI · 4월분)', false],
  ['CPI', '2027-06-10', 8, 30, 3, '미국 소비자물가 (CPI · 5월분)', false],
  ['PCE', '2027-01-28', 8, 30, 3, '연준 선호 물가 (PCE · 12월분)', false],
  ['PCE', '2027-02-25', 8, 30, 3, '연준 선호 물가 (PCE · 1월분)', false],
  ['PCE', '2027-03-31', 8, 30, 3, '연준 선호 물가 (PCE · 2월분)', false],
  ['PCE', '2027-04-29', 8, 30, 3, '연준 선호 물가 (PCE · 3월분)', false],
  ['PCE', '2027-05-27', 8, 30, 3, '연준 선호 물가 (PCE · 4월분)', false],
  ['PCE', '2027-06-25', 8, 30, 3, '연준 선호 물가 (PCE · 5월분)', false],
  ['EARN', '2027-01-28', 16, 5, 3, '마이크로소프트 (MSFT) 실적발표', false, 'MSFT', 'EPS 예상 $4.85 · 매출 $96.7B'],
  ['EARN', '2027-01-28', 16, 5, 3, '메타 (META) 실적발표', false, 'META', 'EPS 예상 $8.72 · 매출 $75.2B'],
  ['EARN', '2027-01-28', 16, 5, 2, '테슬라 (TSLA) 실적발표', false, 'TSLA', 'EPS 예상 $0.50 · 매출 $29.1B'],
  ['EARN', '2027-01-29', 16, 5, 3, '애플 (AAPL) 실적발표', false, 'AAPL', 'EPS 예상 $2.92 · 매출 $156.6B'],
  ['EARN', '2027-02-04', 16, 5, 3, '알파벳/구글 (GOOGL) 실적발표', false, 'GOOGL', 'EPS 예상 $3.25 · 매출 $142.3B'],
  ['EARN', '2027-02-05', 16, 5, 3, '아마존 (AMZN) 실적발표', false, 'AMZN', 'EPS 예상 $2.49 · 매출 $245.0B'],
  ['EARN', '2027-02-25', 16, 5, 3, '엔비디아 (NVDA) 실적발표', false, 'NVDA', 'EPS 예상 $2.87 · 매출 $130.4B'],
];
const CAL_GUIDES_LOCAL = {
  FOMC: '금리 인하·비둘기파 발언 시 나스닥·반도체 호재 / 매파·동결 강화 시 단기 변동성 급등',
  CPI: '예상치 하회 시 금리 인하 기대↑(증시 호재) / 상회 시 국채금리 급등·기술주 부담',
  PCE: '연준이 가장 중시하는 근원 물가 지표 — 예상 하회 시 안도 랠리, 상회 시 긴축 경계',
  NFP: '적당한 고용(골디락스)이 최선 — 과열은 금리 부담, 급냉(실업률↑)은 침체 공포 유발',
  EARN: '실적·가이던스 동시 상회 시 나스닥·섹터 동반 강세 / 장 마감 직후 갭 변동성 주의',
};
const CAL_DUAL_LENS_LOCAL = {
  FOMC: {
    policy_lens: '성명서 문구 변화 · 점도표 중위값 · 파월 기자회견 매파/비둘기파 톤 (한은 워싱턴주재원 요약 참고)',
    market_lens: '미 2년·10년물 국채금리 반응 · 달러(DXY) · 월가 IB 컨센서스 평가 (한은 뉴욕사무소 리포트 참고)',
  },
  CPI: {
    policy_lens: '근원 서비스·주거비 둔화 여부와 연준 물가 목표(2%) 복귀 경로 재확인',
    market_lens: '헤드라인 vs 컨센서스 서프라이즈 폭 · 금리 선물(FedWatch) 인하 확률 변화',
  },
  PCE: {
    policy_lens: '연준 선호 근원 PCE가 정책금리 인하/동결 근거로 쓰이는 뉘앙스 점검',
    market_lens: '발표 직후 국채금리·나스닥 선물 반응 및 다음 FOMC 경로 반영 변화',
  },
  NFP: {
    policy_lens: '실업률(Sahm Rule)·임금 상승률이 연준 이중책무(물가/고용) 균형에 주는 신호',
    market_lens: '고용 과열 vs 급냉 해석 — 주식·채권 동조/역조 움직임과 침체 우려 변화',
  },
};

let macroCalData = null;
let macroCalFilter = 'ALL';

function buildLocalFallbackCalendar() {
  const nthSun = (y, m0, n) => 1 + ((7 - new Date(Date.UTC(y, m0, 1)).getUTCDay()) % 7) + (n - 1) * 7;
  const isDst = (y, m1, d) => {
    const md = m1 * 100 + d;
    return md >= 300 + nthSun(y, 2, 2) && md < 1100 + nthSun(y, 10, 1);
  };
  const nowMs = Date.now();
  const events = CAL_FALLBACK_RAW.map(([type, dt, h, m, impact, title, has_sep, ticker, est]) => {
    const [y, mo, d] = dt.split('-').map(Number);
    const utcMs = Date.UTC(y, mo - 1, d, h + (isDst(y, mo, d) ? 4 : 5), m, 0);
    const kd = new Date(utcMs + 9 * 3600 * 1000);
    const dow = ['일', '월', '화', '수', '목', '금', '토'][kd.getUTCDay()];
    const kstLabel = `${String(kd.getUTCMonth() + 1).padStart(2, '0')}/${String(kd.getUTCDate()).padStart(2, '0')}(${dow}) ${String(kd.getUTCHours()).padStart(2, '0')}:${String(kd.getUTCMinutes()).padStart(2, '0')} KST`;
    return { id: `${type}_${ticker || 'MACRO'}_${dt}`, type, ticker: ticker || null, title, date_et: dt, kst_label: kstLabel, utc_ms: utcMs, impact, has_sep, prev_actual: est || null, guide_kr: CAL_GUIDES_LOCAL[type], policy_lens: (CAL_DUAL_LENS_LOCAL[type] || {}).policy_lens || null, market_lens: (CAL_DUAL_LENS_LOCAL[type] || {}).market_lens || null };
  }).filter(e => e.utc_ms > nowMs).sort((a, b) => a.utc_ms - b.utc_ms).slice(0, 24);
  return { status: 'OK', source: 'Fed · BLS · BEA 공식 2027 일정 (로컬 내장)', fetched_at: '', events };
}

function calcKstDDay(utcMs) {
  const kstNow = new Date(Date.now() + 9 * 3600 * 1000);
  const kstEvt = new Date(utcMs + 9 * 3600 * 1000);
  const dayNow = Date.UTC(kstNow.getUTCFullYear(), kstNow.getUTCMonth(), kstNow.getUTCDate());
  const dayEvt = Date.UTC(kstEvt.getUTCFullYear(), kstEvt.getUTCMonth(), kstEvt.getUTCDate());
  return Math.round((dayEvt - dayNow) / 86400000);
}

function jumpToCalendarCard() {
  switchTab('part2');
  setTimeout(() => {
    const el = document.getElementById('macroCalCard');
    if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, 80);
}

function setMacroCalFilter(type) {
  macroCalFilter = type || 'ALL';
  document.querySelectorAll('#macroCalFilter .radar-fbtn').forEach(b => b.classList.toggle('active', b.dataset.cal === macroCalFilter));
  if (macroCalData) renderMacroCalendar();
}

async function loadMacroCalendar(force = false) {
  if (macroCalData && !force) { renderMacroCalendar(); return; }
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  try {
    if (base || IS_VERCEL) {
      const r = await fetch(`${base}/api/calendar`);
      if (r.ok) {
        const j = await r.json();
        if (j && j.status === 'OK' && Array.isArray(j.events) && j.events.length) {
          macroCalData = j;
          renderMacroCalendar();
          return;
        }
      }
    }
  } catch (e) {}
  macroCalData = buildLocalFallbackCalendar();
  renderMacroCalendar();
}

function renderMacroCalendar() {
  if (!macroCalData || !Array.isArray(macroCalData.events)) return;
  const nowMs = Date.now();
  const allEv = macroCalData.events;
  const futureEv = allEv.filter(e => Number(e.utc_ms) > nowMs);
  const highSoon = futureEv.find(e => e.impact === 3);
  const nearD = highSoon ? calcKstDDay(highSoon.utc_ms) : 99;

  // 0) Hero Card Next Event Strip (v4.5.0 Muse Spec · v5.2.3 strict future-only guard)
  const heroNeTxt = document.getElementById('heroNextEventTxt');
  if (heroNeTxt) {
    const nextEv = futureEv[0] || null;
    if (nextEv) {
      const dd = calcKstDDay(nextEv.utc_ms);
      const dTxt = dd <= 0 ? 'D-Day' : `D-${dd}`;
      const dCls = dd <= 2 ? 'dn' : (dd <= 7 ? 'neu' : 'up');
      const shortDate = String(nextEv.kst_label || '');
      heroNeTxt.innerHTML = `<b style="color:var(--text);">${escapeHtml(nextEv.title || nextEv.type)}</b> <span class="${dCls}" style="font-family:'JetBrains Mono',monospace;margin:0 4px;">${dTxt}</span> <span class="muted">${escapeHtml(shortDate)}</span>`;
    } else {
      heroNeTxt.textContent = '예정된 주요 거시 이벤트 없음';
    }
  }

  // 1) Compact Briefing Strip (PART 1 — strictly upcoming events only)
  const miniEl = document.getElementById('macroCalMiniStrip');
  if (miniEl) {
    const top3 = futureEv.slice(0, 3);
    const chips = top3.length
      ? top3.map(e => {
          const dd = calcKstDDay(e.utc_ms);
          const dTxt = dd <= 0 ? 'D-Day!' : `D-${dd}`;
          const dCls = dd <= 2 ? 'tag-dn' : (dd <= 7 ? 'tag-neu' : 'pill');
          const shortDate = String(e.kst_label || '').slice(0, 5);
          const chipType = e.type === 'FOMC_MIN' ? 'FOMC 의사록' : e.type;
          return `<button type="button" class="theme-chip" onclick="jumpToCalendarCard()"><b>${escapeHtml(chipType)}</b> <span class="${dCls}" style="font-size:10.2px;padding:1px 5px;">${dTxt}</span> <span class="muted" style="font-size:10.8px;">${shortDate}</span></button>`;
        }).join('')
      : `<span class="muted" style="font-size:11.5px;">예정된 일정 없음</span>`;
    miniEl.innerHTML = `<div class="mini-strip-chips"><span style="font-weight:700;color:var(--text);">📅 다가오는 거시 이벤트:</span>${chips}<button type="button" class="tv-icon-btn" style="height:24px;font-size:11px;padding:0 8px;" onclick="jumpToCalendarCard()">캘린더 보기 →</button></div>`;
  }

  // 2) Full Calendar Card (PART 2)
  const stEl = document.getElementById('macroCalStatus');
  if (stEl) {
    const hsTypeLbl = highSoon ? (highSoon.type === 'FOMC_MIN' ? 'FOMC 의사록' : highSoon.type) : '';
    if (!highSoon) {
      stEl.className = 'tag-up';
      stEl.textContent = '🟢 예정된 초고충격 일정 없음';
    } else if (nearD <= 2) {
      stEl.className = 'tag-dn';
      stEl.textContent = `🚨 초고충격 임박 (${hsTypeLbl} ${nearD <= 0 ? 'D-Day' : 'D-' + nearD})`;
    } else if (nearD <= 7) {
      stEl.className = 'tag-neu';
      stEl.textContent = `🟡 이벤트 경계 (${hsTypeLbl} D-${nearD})`;
    } else {
      stEl.className = 'tag-up';
      stEl.textContent = `🟢 이벤트 여유 (다음 ${hsTypeLbl} D-${nearD})`;
    }
  }

  const listEl = document.getElementById('macroCalList');
  if (!listEl) return;
  const filtered = macroCalFilter === 'ALL'
    ? futureEv
    : futureEv.filter(e => e.type === macroCalFilter || (macroCalFilter === 'FOMC' && e.type === 'FOMC_MIN'));
  const shown = filtered.slice(0, (macroCalFilter === 'ALL' || macroCalFilter === 'EARN') ? 8 : 6);
  if (!shown.length) {
    listEl.innerHTML = `<div class="subcard muted" style="grid-column:1/-1;text-align:center;">선택한 유형의 예정된 일정이 없습니다.</div>`;
  } else {
    listEl.innerHTML = shown.map(e => {
      const isEnded = Number(e.utc_ms) <= nowMs;
      const dd = calcKstDDay(e.utc_ms);
      const dTxt = isEnded ? '종료' : (dd <= 0 ? '🔥 오늘 발표' : `D-${dd}`);
      const dCls = isEnded ? 'pill muted' : ((dd >= 0 && dd <= 2) ? 'tag-dn' : ((dd > 2 && dd <= 7) ? 'tag-neu' : 'tag-up'));
      const stars = '★'.repeat(e.impact || 2) + '☆'.repeat(Math.max(0, 3 - (e.impact || 2)));
      const isEarn = e.type === 'EARN';
      const typeLbl = isEarn ? '실적' : (e.type === 'FOMC_MIN' ? 'FOMC 의사록' : e.type);
      const actVal = e.actual ? escapeHtml(e.actual) : (isEnded ? '확인 중' : '발표 전');
      const estRaw = e.estimate || e.consensus || (isEarn ? e.prev_actual : '');
      const prevRaw = (!isEarn && e.prev_actual) ? e.prev_actual : (e.previous || '');
      const prevHtml = estRaw
        ? `<div class="cal-3col"><div><span class="muted">실제</span><b>${actVal}</b></div><div><span class="muted">예상</span><b>${escapeHtml(estRaw)}</b></div><div><span class="muted">이전</span><b>${prevRaw ? escapeHtml(prevRaw) : '—'}</b></div></div>`
        : `<div class="cal-3col cal-2col"><div><span class="muted">실제</span><b>${actVal}</b></div><div><span class="muted">직전 실측</span><b>${prevRaw ? escapeHtml(prevRaw) : '—'}</b></div></div>`;
      const chartBtnHtml = (isEarn && e.ticker)
        ? `<button type="button" class="tv-icon-btn" style="height:24px;font-size:10.8px;padding:0 7px;" onclick="switchTab('part3'); loadChart('${String(e.ticker).replace(/'/g, '')}', null, false);">📈 차트</button>`
        : '';
      const pLens = e.policy_lens || (CAL_DUAL_LENS_LOCAL[e.type] || {}).policy_lens || '';
      const mLens = e.market_lens || (CAL_DUAL_LENS_LOCAL[e.type] || {}).market_lens || '';
      const dualLensHtml = (!isEarn && (pLens || mLens))
        ? `<details class="mini-help" style="margin-top:6px;"><summary>🏛️ 정책 뉘앙스 vs 🏦 시장·IB 반응 보기 ▾</summary><div class="cal-dual-lens"><div class="cal-lens-box"><b>🏛️ 정책 원문·뉘앙스 (워싱턴)</b><div class="muted" style="margin-top:2px;">${escapeHtml(pLens)}</div></div><div class="cal-lens-box"><b>🏦 시장·IB 반응 (뉴욕)</b><div class="muted" style="margin-top:2px;">${escapeHtml(mLens)}</div></div></div></details>`
        : '';
      return `
        <div class="cal-item">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:5px;">
            <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
              <span class="pill" style="font-size:10.5px;padding:1px 6px;font-weight:700;color:${isEarn ? '#f59e0b' : 'var(--primary)'};border-color:${isEarn ? '#f59e0b' : 'var(--primary)'};">${escapeHtml(typeLbl)}</span>
              <b style="font-size:13.5px;color:var(--text);">${escapeHtml(e.title)}</b>
            </div>
            <div style="display:flex;align-items:center;gap:5px;">
              ${chartBtnHtml}
              <span class="${dCls}" style="font-size:10.8px;padding:2px 7px;">${dTxt}</span>
            </div>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;font-size:11.5px;color:var(--text-2);font-family:'JetBrains Mono',monospace;">
            <span>🕒 ${escapeHtml(e.kst_label)}</span>
            <span style="color:#f59e0b;letter-spacing:1px;">${stars}</span>
          </div>
          ${prevHtml}
          <div class="muted" style="font-size:11.6px;margin-top:6px;padding-top:6px;border-top:1px dashed var(--border);line-height:1.45;">${escapeHtml(e.guide_kr || '')}</div>
          ${dualLensHtml}
        </div>`;
    }).join('');
  }

  const srcEl = document.getElementById('macroCalSrc');
  if (srcEl) {
    srcEl.innerHTML = `📡 출처: ${escapeHtml(macroCalData.source || 'Fed · BLS · BEA 공식 일정')}${macroCalData.fetched_at ? ` &nbsp;|&nbsp; 🕒 ${escapeHtml(macroCalData.fetched_at)}` : ''} &nbsp;|&nbsp; <a href="https://www.bok.or.kr/portal/bbs/B0000249/list.do?menuNo=200765" target="_blank" style="color:var(--primary);text-decoration:none;">한은 국외사무소(워싱턴·뉴욕) ↗</a> · <a href="https://snapshot.bok.or.kr/" target="_blank" style="color:var(--primary);text-decoration:none;">한은 스냅샷 ↗</a>`;
  }
}

