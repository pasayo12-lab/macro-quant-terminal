function getChartThemeOpts() {
  const isDark = document.body.classList.contains('dark-theme');
  return {
    layout: {
      background: { color: isDark ? '#000000' : '#f4f6fa' },
      textColor: isDark ? '#9dadbc' : '#475660',
      attributionLogo: false,
    },
    grid: {
      vertLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(15,23,42,0.05)' },
      horzLines: { color: isDark ? 'rgba(255,255,255,0.04)' : 'rgba(15,23,42,0.05)' },
    },
    rightPriceScale: { borderColor: isDark ? 'rgba(255,255,255,0.10)' : 'rgba(15,23,42,0.10)' },
    timeScale: { borderColor: isDark ? 'rgba(255,255,255,0.10)' : 'rgba(15,23,42,0.10)' },
  };
}

function applyThemeMode(mode) {
  const isDark = (mode === 'dark');
  document.body.classList.toggle('dark-theme', isDark);
  const lbl = document.getElementById('themeLbl');
  const mob = document.getElementById('themeToggleMobile');
  const ico = document.getElementById('themeIco');
  if (lbl) lbl.textContent = isDark ? '라이트' : '다크';
  if (mob) mob.textContent = isDark ? '☀️' : '🌙';
  if (ico) ico.innerHTML = isDark
    ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>'
    : '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>';
  const opts = getChartThemeOpts();
  if (chart) chart.applyOptions(opts);
  if (rsiChart) rsiChart.applyOptions(opts);
  if (macdChart) macdChart.applyOptions(opts);
  requestDrawRender();
}

function toggleThemeMode() {
  const next = document.body.classList.contains('dark-theme') ? 'light' : 'dark';
  try { localStorage.setItem('qcc_theme_mode_v2', next); } catch (e) {}
  applyThemeMode(next);
}

async function runGlobalTickerSearch() {
  const inp = document.getElementById('globalSearchInp');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  const norm = await resolveTickerAsync(raw);
  if (!norm) return;
  if (inp) inp.value = '';
  switchTab('part3');
  loadChart(norm, null, true);
}

// --- 9. PATCH v3.9.2 (v3.9-C) KR & US THEME MONEY FLOW / EVOLUTION / QUANT SCAN ---
let themeFlowData = null;
let themeMarketFilter = 'kr';
let themeKrPeriod = '5d';
let themeViewMode = 'card';

function setThemeViewMode(mode) {
  themeViewMode = mode === 'heatmap' ? 'heatmap' : 'card';
  document.querySelectorAll('#themeViewToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.vm === themeViewMode));
  if (themeFlowData) renderThemeMoneyFlow(themeFlowData);
}

function _hmTileColor(ret) {
  const v = Number(ret) || 0;
  const a = Math.min(0.62, 0.14 + Math.abs(v) * 0.08);
  if (v > 0.1) return `rgba(16, 185, 129, ${a.toFixed(2)})`;
  if (v < -0.1) return `rgba(239, 68, 68, ${a.toFixed(2)})`;
  return 'rgba(100, 116, 139, 0.22)';
}
let themeLoading = false;
let themeCleanMode = (() => { try { return localStorage.getItem('qcc_theme_clean_v1') === '1'; } catch (e) { return false; } })();
let themeQuantSubTab = 'leaders';
let themePins = (() => { try { const a = JSON.parse(localStorage.getItem('qcc_theme_pins_v1') || '[]'); return Array.isArray(a) ? a : []; } catch (e) { return []; } })();
const themeAiCache = new Map();

function fmtEok(v) {
  if (v == null || !Number.isFinite(Number(v))) return '-';
  const n = Math.round(Number(v));
  const cls = n > 0 ? 'up' : (n < 0 ? 'dn' : 'neu');
  const sgn = n > 0 ? '+' : '';
  return `<span class="${cls}">${sgn}${n.toLocaleString('ko-KR')}억</span>`;
}

function renderMiniSparklineSvg(vals, strokeColor) {
  const arr = Array.isArray(vals) ? vals.map(Number).filter(n => Number.isFinite(n) && n > 0) : [];
  if (arr.length < 2) return '';
  const mn = Math.min(...arr);
  const mx = Math.max(...arr);
  const span = Math.max(mx - mn, mn * 0.002, 1e-6);
  const w = 68, h = 22, pad = 2;
  const pts = arr.map((v, i) => {
    const x = ((i / (arr.length - 1)) * (w - pad * 2) + pad).toFixed(1);
    const y = (h - pad - ((v - mn) / span) * (h - pad * 2)).toFixed(1);
    return `${x},${y}`;
  }).join(' ');
  const col = strokeColor || (arr[arr.length - 1] >= arr[0] ? 'var(--up)' : 'var(--down)');
  return `<svg class="theme-spark" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" aria-hidden="true"><polyline fill="none" stroke="${col}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" points="${pts}"/></svg>`;
}

function roleBadgeHtml(role) {
  if (role === 'leader') return '<span class="role-badge role-leader">👑 대장</span>';
  if (role === 'direct') return '<span class="role-badge role-direct">🎯 직접</span>';
  return '<span class="role-badge role-benefit">🔗 수혜</span>';
}

function toggleThemeCleanMode() {
  themeCleanMode = !themeCleanMode;
  try { localStorage.setItem('qcc_theme_clean_v1', themeCleanMode ? '1' : '0'); } catch (e) {}
  applyThemeCleanModeUi();
}

function applyThemeCleanModeUi() {
  const card = document.getElementById('themeFlowCard');
  if (card) card.classList.toggle('theme-clean-mode', themeCleanMode);
  const btn = document.getElementById('btnThemeCleanMode');
  if (btn) {
    btn.classList.toggle('active', themeCleanMode);
    btn.textContent = themeCleanMode ? '🧹 클린모드 ON' : '🧹 클린모드';
  }
}

function setThemeQuantSubTab(tab) {
  themeQuantSubTab = tab === 'top30' ? 'top30' : 'leaders';
  if (themeFlowData) renderThemeQuantScan(themeFlowData);
}

function exportThemeBoardJson() {
  if (!themeFlowData) {
    alert('먼저 테마 수급 데이터를 불러온 뒤 내보내기를 눌러주세요.');
    return;
  }
  const payload = {
    schema: 'macro_quant_theme_snapshot_v1',
    exported_at: new Date().toISOString(),
    pins: themePins,
    clean_mode: themeCleanMode,
    data: themeFlowData,
  };
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = `quant_themes_${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}

function triggerThemeBoardImport() {
  const inp = document.getElementById('themeImportInput');
  if (inp) { inp.value = ''; inp.click(); }
}

function handleThemeBoardImport(fileInput) {
  const file = fileInput && fileInput.files && fileInput.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    try {
      const parsed = JSON.parse(String(reader.result || '{}'));
      const d = parsed && parsed.data ? parsed.data : parsed;
      if (!d || (!Array.isArray(d.kr_themes) && !Array.isArray(d.us_themes))) {
        throw new Error('올바른 테마 JSON 형식이 아닙니다.');
      }
      if (Array.isArray(parsed.pins)) {
        themePins = parsed.pins.slice(0, 20);
        try { localStorage.setItem('qcc_theme_pins_v1', JSON.stringify(themePins)); } catch (e) {}
      }
      themeFlowData = { status: 'OK', ...d };
      renderThemeMoneyFlow(themeFlowData);
      const ftr = document.getElementById('themeSrcFooter');
      if (ftr) ftr.innerHTML = `📥 로컬 JSON 스냅샷 불러오기 완료 (${escapeHtml(file.name)}) · 최신 실시간 조회는 새로고침 버튼을 눌러주세요`;
    } catch (e) {
      alert('JSON 가져오기 실패: ' + (e.message || '파일 형식 확인'));
    }
  };
  reader.readAsText(file, 'utf-8');
}

function openDuelFromTheme(a, b) {
  switchTab('part3');
  if (typeof jumpFromSkillToCompare === 'function') {
    jumpFromSkillToCompare(a, b);
  }
}

async function requestThemeAiExplain(market, idx) {
  if (!themeFlowData) return;
  const list = market === 'us' ? themeFlowData.us_themes : themeFlowData.kr_themes;
  const theme = Array.isArray(list) ? list[idx] : null;
  const outEl = document.getElementById(`themeAiOut_${market}_${idx}`);
  if (!theme || !outEl) return;

  const depth = (typeof getDepthMode === 'function') ? getDepthMode() : 'beginner';
  const cacheKey = `${market}|${theme.name}|${depth}|${theme.strength_score ?? theme.flow_score ?? 0}`;
  outEl.style.display = 'block';

  const renderBox = (j) => {
    const modeLbl = j.mode === 'ai' ? 'AI 해설' : '정량 규칙 해설';
    outEl.innerHTML = `
      <div class="theme-ai-box">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:4px;">
          <b style="color:var(--primary);font-size:11.6px;">${escapeHtml(j.weather_badge || '⛅ 순환 점검')}</b>
          <span class="muted" style="font-size:10.2px;">${modeLbl} · ${depth === 'pro' ? '실전' : '입문'}</span>
        </div>
        <div style="font-size:11.9px;color:var(--text);line-height:1.45;">${escapeHtml(j.summary || '')}</div>
        ${j.leader_note ? `<div style="font-size:11.4px;color:var(--text-2);margin-top:3px;line-height:1.4;">${escapeHtml(j.leader_note)}</div>` : ''}
        ${j.risk_note ? `<div class="muted" style="font-size:11px;margin-top:3px;line-height:1.4;">⚠️ ${escapeHtml(j.risk_note)}</div>` : ''}
      </div>`;
  };

  if (themeAiCache.has(cacheKey)) {
    renderBox(themeAiCache.get(cacheKey));
    return;
  }

  outEl.innerHTML = '<div class="theme-ai-box muted" style="font-size:11.5px;">⏳ 테마 흐름·대장주 해설 생성 중...</div>';
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/themes`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'explain', market, theme, depth }),
    });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    if (!j || j.status !== 'OK') throw new Error(j.error || '해설 오류');
    themeAiCache.set(cacheKey, j);
    renderBox(j);
  } catch (e) {
    outEl.innerHTML = `<div class="theme-ai-box dn" style="font-size:11.4px;">⚠️ 해설 요청 실패 (${escapeHtml(e.message || '지연')})</div>`;
  }
}

function setThemeMarketFilter(mkt) {
  themeMarketFilter = mkt;
  document.querySelectorAll('#themeMktToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.mkt === mkt));
  const krS = document.getElementById('krThemesSection');
  const usS = document.getElementById('usThemesSection');
  if (krS) krS.style.display = (mkt === 'all' || mkt === 'kr') ? 'block' : 'none';
  if (usS) usS.style.display = (mkt === 'all' || mkt === 'us') ? 'block' : 'none';
}

function setThemeKrPeriod(p) {
  themeKrPeriod = p === '1d' ? '1d' : '5d';
  document.querySelectorAll('#themeKrPeriod .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.p === themeKrPeriod));
  if (themeFlowData) renderThemeMoneyFlow(themeFlowData);
}

function getThemeMacroRegimeBadge(themeName, etfOrCode = '') {
  const b = (typeof BRAIN_CTX !== 'undefined' && BRAIN_CTX) ? BRAIN_CTX : {};
  const reg = String(b.macro_regime || '거시 탐색');
  const cb = Number(b.cb_count || 0);
  const nm = `${themeName || ''} ${etfOrCode || ''}`.toLowerCase();
  const isCyclical = /반도체|ai|전력|원전|방산|조선|산업|에너지|원자재|금융|은행|자동차|로봇|smh|xle|xli|xlf|xlk|botz|ita/.test(nm);
  const isRateSensitive = /2차전지|배터리|바이오|제약|헬스|클린|신재생|리츠|태양광|xbi|tan|icln|lit|vnq/.test(nm);
  const isDefensive = /배당|유틸|필수소비|금|채권|방어|schd|xlu|xlp|gld|tlt/.test(nm);

  let label = '체제 중립';
  let cls = 'pill';
  if (cb >= 2 || /침체|스태그|위기|하락/.test(reg)) {
    if (isDefensive) { label = '체제 우호'; cls = 'tag-up'; }
    else if (isCyclical || isRateSensitive) { label = '체제 역풍'; cls = 'tag-dn'; }
  } else if (/리플레이션|회복|확장|골디락스|성장/.test(reg)) {
    if (isCyclical) { label = '체제 우호'; cls = 'tag-up'; }
    else if (isRateSensitive) { label = '금리 역풍'; cls = 'tag-dn'; }
  } else if (/긴축|고금리/.test(reg)) {
    if (isDefensive) { label = '체제 우호'; cls = 'tag-up'; }
    else if (isRateSensitive) { label = '금리 역풍'; cls = 'tag-dn'; }
  }
  return `<span class="${cls}" style="padding:1px 6px;font-size:10.2px;" title="오늘 거시 체제 [${escapeHtml(reg)}] 기준">${label}</span>`;
}

function openThemeStockChart(ticker) {
  if (typeof currentChartTicker !== 'undefined') currentChartTicker = ticker;
  switchTab('part3');
  loadChart(ticker, null, true);
}

async function loadThemeMoneyFlow(force = false) {
  if (themeLoading) return;
  if (themeFlowData && !force) {
    renderThemeMoneyFlow(themeFlowData);
    return;
  }
  themeLoading = true;
  const ftr = document.getElementById('themeSrcFooter');
  if (ftr) ftr.textContent = '⏳ 한·미 실시간 테마 수급을 불러오는 중입니다...';
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/themes`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const d = await r.json();
    if (!d || d.status !== 'OK') throw new Error('응답 오류');
    themeFlowData = d;
    renderThemeMoneyFlow(d);
  } catch (err) {
    if (ftr) ftr.innerHTML = `<span class="dn">⚠️ 실시간 테마 수급 조회 실패 (${escapeHtml(err.message || '지연')}) — 잠시 후 새로고침해 주세요.</span>`;
  } finally {
    themeLoading = false;
  }
}

function renderThemeQuantScan(d) {
  const box = document.getElementById('themeQuantScanBox');
  if (!box) return;
  const isLeaders = themeQuantSubTab !== 'top30';
  const lvl = Array.isArray(d.leader_vs_laggard) ? d.leader_vs_laggard : [];
  const top30 = Array.isArray(d.kr_top30_turnover) ? d.kr_top30_turnover : [];

  let bodyHtml = '';
  if (isLeaders) {
    if (!lvl.length) {
      bodyHtml = '<div class="muted" style="font-size:12px;">선도주 vs 후발주 비교 데이터가 아직 없습니다.</div>';
    } else {
      bodyHtml = `<div class="theme-quant-grid">${lvl.map(row => {
        const lRet = row.leader && row.leader.ret_5d_pct != null ? `${row.leader.ret_5d_pct >= 0 ? '+' : ''}${row.leader.ret_5d_pct}%` : '-';
        const gRet = row.laggard && row.laggard.ret_5d_pct != null ? `${row.laggard.ret_5d_pct >= 0 ? '+' : ''}${row.laggard.ret_5d_pct}%` : '-';
        const mktTag = row.market === 'us' ? '🇺🇸' : '🇰🇷';
        const lTk = (row.leader && row.leader.ticker) || '';
        const gTk = (row.laggard && row.laggard.ticker) || '';
        const spreadTxt = row.spread_5d_pct != null ? `<span class="pill" style="font-size:10.5px;padding:1px 6px;">격차 ${row.spread_5d_pct >= 0 ? '+' : ''}${row.spread_5d_pct}%p</span>` : '';
        return `
          <div class="subcard" style="padding:10px 11px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
              <b style="font-size:12.5px;color:var(--text);">${mktTag} ${row.icon || ''} ${escapeHtml(row.theme_name)}</b>
              <div style="display:flex;gap:4px;align-items:center;">${spreadTxt}<span class="pill" style="font-size:10.5px;padding:1px 6px;">강도 ${row.strength_score ?? '-'}</span></div>
            </div>
            <div style="display:flex;justify-content:space-between;gap:8px;font-size:11.6px;margin-bottom:6px;">
              <span>👑 <b>${escapeHtml((row.leader && row.leader.name) || '-')}</b> <span class="up">${lRet}</span></span>
              <span class="muted">vs</span>
              <span>🔗 <b>${escapeHtml((row.laggard && row.laggard.name) || '-')}</b> <span class="muted">${gRet}</span></span>
            </div>
            <div class="muted" style="font-size:11px;margin-bottom:6px;">${escapeHtml(row.note_kr || '')}</div>
            ${lTk && gTk ? `<button type="button" class="radar-fbtn" onclick="openDuelFromTheme('${lTk}', '${gTk}')">⚖️ 2종목 맞대결 열기</button>` : ''}
          </div>`;
      }).join('')}</div>`;
    }
  } else {
    if (!top30.length) {
      bodyHtml = '<div class="muted" style="font-size:12px;">네이버 거래대금 상위 데이터를 일시 수신하지 못했습니다 (새로고침 재시도).</div>';
    } else {
      const rows = top30.map((s, idx) => {
        const cCls = s.change_rate >= 0 ? 'up' : 'dn';
        const pxTxt = s.close > 0 ? `${Number(s.close).toLocaleString('ko-KR')}원` : '-';
        const tvTxt = s.turnover_eok != null ? `${Number(s.turnover_eok).toLocaleString('ko-KR')}억` : '-';
        return `<tr class="w-row" style="cursor:pointer;" onclick="openThemeStockChart('${s.ticker}')"><td class="nw">${idx + 1}</td><td class="nw"><b style="color:var(--primary);">${escapeHtml(s.name)}</b></td><td class="nw">${pxTxt}</td><td class="nw ${cCls}">${s.change_rate >= 0 ? '+' : ''}${Number(s.change_rate).toFixed(2)}%</td><td class="nw"><b>${tvTxt}</b></td></tr>`;
      }).join('');
      bodyHtml = `
        <div class="tbl-wrap" style="max-height:320px;overflow:auto;">
          <table style="font-size:11.8px;">
            <tr><th class="nw">#</th><th class="nw">종목명 (클릭 시 차트)</th><th class="nw">현재가</th><th class="nw">등락률</th><th class="nw">거래대금</th></tr>
            ${rows}
          </table>
        </div>`;
    }
  }

  box.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:9px;">
      <b style="font-size:13.2px;color:var(--text);">🔎 정량 1차 스캔 — 선도주·후발주 &amp; 거래대금 Top 30</b>
      <div class="tf-group">
        <button type="button" class="tf-btn ${isLeaders ? 'active' : ''}" onclick="setThemeQuantSubTab('leaders')">Top 선도 vs 후발</button>
        <button type="button" class="tf-btn ${!isLeaders ? 'active' : ''}" onclick="setThemeQuantSubTab('top30')">거래대금 Top 30 (${top30.length})</button>
      </div>
    </div>
    ${bodyHtml}`;
}

function renderThemeMoneyFlow(d) {
  applyThemeCleanModeUi();
  setThemeMarketFilter(themeMarketFilter);
  const fmtBizDate = (s) => /^\d{8}$/.test(String(s || '')) ? `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}` : String(s || '');
  const isPro = (typeof getDepthMode === 'function') ? getDepthMode() === 'pro' : false;

  // KR Market KOSPI / KOSDAQ Investor Cards
  const mBox = document.getElementById('krMarketFlowBox');
  if (mBox && d.kr_market) {
    const renderMktCard = (title, obj) => {
      if (!obj || obj.status !== 'OK') return `<div class="subcard"><b style="color:var(--text);">${title}</b> <span class="dn">수급 조회 실패</span></div>`;
      return `
        <div class="subcard" style="padding:12px 14px;">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;">
            <b style="font-size:13.5px;color:var(--text);">${title}</b>
            <span class="muted" style="font-size:11px;">${escapeHtml(fmtBizDate(obj.bizdate))} 기준</span>
          </div>
          <div style="display:flex;justify-content:space-between;gap:8px;flex-wrap:wrap;font-size:12.5px;">
            <span>외국인 ${fmtEok(obj.foreign)}</span>
            <span>기관 ${fmtEok(obj.inst)}</span>
            <span>개인 ${fmtEok(obj.retail)}</span>
          </div>
        </div>`;
    };
    mBox.innerHTML = renderMktCard('코스피 (KOSPI)', d.kr_market.kospi) + renderMktCard('코스닥 (KOSDAQ)', d.kr_market.kosdaq);
  }

  // KR 8 Themes Grid (with Strength Score, Sparkline, Turnover, Breadth, 3D Persistence, Roles & AI button)
  const krGrid = document.getElementById('krThemesGrid');
  if (krGrid && Array.isArray(d.kr_themes)) {
    const is1d = themeKrPeriod === '1d';
    const sortedKr = [...d.kr_themes].sort((a, b) => (b.strength_score ?? -1) - (a.strength_score ?? -1));
    krGrid.className = themeViewMode === 'heatmap' ? 'theme-heatmap-grid' : 'theme-grid';
    if (themeViewMode === 'heatmap') {
      krGrid.innerHTML = sortedKr.map((t, idx) => {
        if (t.status !== 'OK') return `<div class="hm-tile muted"><b>${t.icon} ${escapeHtml(t.name)}</b><div>조회 실패</div></div>`;
        const ret = is1d ? t.ret_1d_pct : t.ret_5d_pct;
        const score = t.strength_score ?? 50;
        const leader = (t.stocks && t.stocks[0]) ? t.stocks[0] : null;
        const spanCls = idx < 2 ? 'hm-tile hm-big' : 'hm-tile';
        const onclk = leader ? `onclick="openThemeStockChart('${leader.ticker}')"` : '';
        return `<button type="button" class="${spanCls}" style="background:${_hmTileColor(ret)};" ${onclk} title="${escapeHtml(t.name)} · 강도 ${score} · 클릭 시 대장주 차트 이동">
          <div class="hm-name">${t.icon} ${escapeHtml(t.name)}</div>
          <div class="hm-ret">${ret >= 0 ? '+' : ''}${Number(ret).toFixed(2)}%</div>
          <div class="hm-meta">강도 ${score}${leader ? ` · ${escapeHtml(leader.name)}` : ''}</div>
        </button>`;
      }).join('');
    } else {
    krGrid.innerHTML = sortedKr.map((t, idx) => {
      if (t.status !== 'OK') return `<div class="theme-card"><b>${t.icon} ${escapeHtml(t.name)}</b><div class="dn" style="font-size:12px;margin-top:6px;">수급 조회 실패</div></div>`;
      const f = is1d ? t.foreign_1d : t.foreign_5d;
      const inst = is1d ? t.inst_1d : t.inst_5d;
      const r = is1d ? t.retail_1d : t.retail_5d;
      const ret = is1d ? t.ret_1d_pct : t.ret_5d_pct;
      const verd = is1d ? t.verdict_1d : t.verdict_5d;
      const score = t.strength_score ?? 50;
      const sCol = score >= 62 ? 'var(--up)' : (score <= 42 ? 'var(--down)' : 'var(--warn)');
      const sparkSvg = renderMiniSparklineSvg(t.spark_5d, ret >= 0 ? 'var(--up)' : 'var(--down)');
      const tvTxt = t.total_turnover_eok != null ? `거래대금 ${Number(t.total_turnover_eok).toLocaleString('ko-KR')}억` : '';
      const persTxt = t.persistence_3d != null ? `3일 지속 ${t.persistence_3d}/3` : '';
      const bfTxt = (t.rise_count != null && t.fall_count != null) ? `▲${t.rise_count}/▼${t.fall_count}` : '';
      const maxAbs = Math.max(10, Math.abs(f), Math.abs(inst), Math.abs(r));
      const barRow = (lbl, val) => {
        const w = Math.min(100, Math.round((Math.abs(val) / maxAbs) * 100));
        const bg = val >= 0 ? 'var(--up)' : 'var(--down)';
        return `<div class="flow-bar-row"><span class="muted">${lbl}</span><div class="flow-bar-track"><div class="flow-bar-fill" style="width:${w}%;background:${bg};"></div></div><div style="text-align:right;">${fmtEok(val)}</div></div>`;
      };
      const origIdx = d.kr_themes.indexOf(t);
      const chips = (t.stocks || []).map(s => {
        const sr = is1d ? s.ret_1d_pct : s.ret_5d_pct;
        const rHtml = (sr != null && !s.error) ? `<span class="${sr >= 0 ? 'up' : 'dn'}" style="font-size:10.8px;">${sr >= 0 ? '+' : ''}${sr.toFixed(1)}%</span>` : '';
        return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${s.ticker}')">${roleBadgeHtml(s.role)} ${escapeHtml(s.name)} ${rHtml}</button>`;
      }).join('');
      const retCls = ret >= 0 ? 'up' : 'dn';
      return `
        <div class="theme-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
            <div>
              <b style="font-size:14px;color:var(--text);">${t.icon} ${escapeHtml(t.name)} <span class="${retCls}" style="font-size:12px;">${ret >= 0 ? '▲ +' : '▼ '}${Math.abs(ret).toFixed(2)}%</span></b>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:3px;font-size:10.8px;">
                <span class="pill" style="padding:1px 6px;color:${sCol};border-color:${sCol};font-weight:700;">강도 ${score}</span>
                ${getThemeMacroRegimeBadge(t.name)}
                ${bfTxt ? `<span class="muted">${bfTxt}</span>` : ''}
                ${persTxt ? `<span class="muted">${persTxt}</span>` : ''}
                ${(isPro || !themeCleanMode) && tvTxt ? `<span class="muted">${tvTxt}</span>` : ''}
              </div>
            </div>
            <div style="display:flex;flex-direction:column;align-items:flex-end;gap:3px;">
              <span class="${verd.cls}" style="font-size:10.8px;">${verd.label}</span>
              ${sparkSvg}
            </div>
          </div>
          <div class="theme-detail-bars">
            ${barRow('외국인', f)}
            ${barRow('기관', inst)}
            ${barRow('개인', r)}
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:8px;padding-top:8px;border-top:1px dashed var(--border);">${chips}</div>
          <div style="display:flex;justify-content:flex-end;margin-top:6px;">
            <button type="button" class="radar-fbtn" style="padding:2px 8px;font-size:10.8px;" onclick="requestThemeAiExplain('kr', ${origIdx >= 0 ? origIdx : idx})">✨ AI 쉬운 해설</button>
          </div>
          <div id="themeAiOut_kr_${origIdx >= 0 ? origIdx : idx}" style="display:none;margin-top:6px;"></div>
        </div>`;
    }).join('');
    }
  }

  // Naver Live Surging Themes TOP 8 (clickable constituent stocks drawer)
  const hotEl = document.getElementById('krHotStrip');
  if (hotEl) {
    if (Array.isArray(d.kr_hot_themes) && d.kr_hot_themes.length) {
      hotEl.innerHTML = d.kr_hot_themes.map((g, idx) => {
        const cCls = g.change_rate >= 0 ? 'up' : 'dn';
        const safeName = escapeHtml(g.name).replace(/'/g, '');
        const noVal = Number(g.no) || 0;
        return `<button type="button" class="theme-chip" data-themeno="${noVal}" onclick="openHotThemeStocks(${noVal}, '${safeName}')"><b>${idx + 1}.</b> ${escapeHtml(g.name)} <span class="${cCls}">${g.change_rate >= 0 ? '+' : ''}${g.change_rate.toFixed(2)}%</span> <span class="muted" style="font-size:10.5px;">(상승 ${g.rise_count}/${g.total_count})</span></button>`;
      }).join('');
    } else {
      hotEl.innerHTML = '<span class="muted" style="font-size:12px;">실시간 급등 테마 일시 지연</span>';
    }
  }

  // US 8 Themes Money Flow Grid
  const spyRef = document.getElementById('usSpyRefTxt');
  if (spyRef && d.spy_5d_pct != null) {
    const sCls = d.spy_5d_pct >= 0 ? 'up' : 'dn';
    spyRef.innerHTML = `기준 S&amp;P500(SPY) 5일 <span class="${sCls}">${d.spy_5d_pct >= 0 ? '+' : ''}${d.spy_5d_pct}%</span> 대비 상대강도 + 거래량 급증률`;
  }
  const usGrid = document.getElementById('usThemesGrid');
  if (usGrid && Array.isArray(d.us_themes)) {
    usGrid.className = themeViewMode === 'heatmap' ? 'theme-heatmap-grid' : 'theme-grid';
    if (themeViewMode === 'heatmap') {
      const sortedUs = [...d.us_themes].sort((a, b) => (b.flow_score ?? -1) - (a.flow_score ?? -1));
      usGrid.innerHTML = sortedUs.map((t, idx) => {
        if (t.status !== 'OK') return `<div class="hm-tile muted"><b>${t.icon} ${escapeHtml(t.name)}</b><div>조회 실패</div></div>`;
        const ret = t.ret_5d_pct ?? 0;
        const spanCls = idx < 2 ? 'hm-tile hm-big' : 'hm-tile';
        return `<button type="button" class="${spanCls}" style="background:${_hmTileColor(ret)};" onclick="openThemeStockChart('${t.etf}')" title="${escapeHtml(t.name)} (${t.etf}) · 강도 ${t.flow_score} · 클릭 시 차트 이동">
          <div class="hm-name">${t.icon} ${escapeHtml(t.name)} <span style="opacity:0.75;font-size:10.5px;">${t.etf}</span></div>
          <div class="hm-ret">${ret >= 0 ? '+' : ''}${Number(ret).toFixed(2)}%</div>
          <div class="hm-meta">강도 ${t.flow_score} · RS ${t.rs_vs_spy_5d >= 0 ? '+' : ''}${t.rs_vs_spy_5d}%p</div>
        </button>`;
      }).join('');
    } else {
    usGrid.innerHTML = d.us_themes.map((t, idx) => {
      if (t.status !== 'OK') return `<div class="theme-card"><b>${t.icon} ${escapeHtml(t.name)} (${t.etf})</b><div class="dn" style="font-size:12px;margin-top:6px;">조회 실패</div></div>`;
      const fCol = t.flow_score >= 60 ? 'var(--up)' : (t.flow_score <= 42 ? 'var(--down)' : 'var(--warn)');
      const sparkSvg = renderMiniSparklineSvg(t.spark_10d, t.ret_5d_pct >= 0 ? 'var(--up)' : 'var(--down)');
      const chips = (t.stocks || []).map(s => {
        const lblHtml = s.name === s.ticker ? escapeHtml(s.ticker) : `${escapeHtml(s.name)} <span class="muted" style="font-size:10.2px;">${s.ticker}</span>`;
        return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${s.ticker}')">${roleBadgeHtml(s.role)} ${lblHtml}</button>`;
      }).join('');
      const r5Cls = t.ret_5d_pct >= 0 ? 'up' : 'dn';
      const r20Cls = t.ret_20d_pct >= 0 ? 'up' : 'dn';
      const rsCls = t.rs_vs_spy_5d >= 0 ? 'up' : 'dn';
      const tvTxt = t.turnover_1d_musd != null ? `거래대금 $${Number(t.turnover_1d_musd).toLocaleString('en-US')}M` : '';
      const persTxt = t.persistence_3d != null ? `3일 지속 ${t.persistence_3d}/3` : '';
      return `
        <div class="theme-card">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
            <div>
              <b style="font-size:14px;color:var(--text);">${t.icon} ${escapeHtml(t.name)} <span class="muted" style="font-size:11px;">(${t.etf})</span></b>
              <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:3px;font-size:10.8px;">
                <span class="pill" style="padding:1px 6px;color:${fCol};border-color:${fCol};font-weight:700;">강도 ${t.flow_score}</span>
                ${getThemeMacroRegimeBadge(t.name, t.etf)}
                ${persTxt ? `<span class="muted">${persTxt}</span>` : ''}
                ${(isPro || !themeCleanMode) && tvTxt ? `<span class="muted">${tvTxt}</span>` : ''}
              </div>
            </div>
            <div style="display:flex;flex-direction:column;align-items:flex-end;gap:3px;">
              <span class="${t.verdict.cls}" style="font-size:10.8px;">${t.verdict.label}</span>
              ${sparkSvg}
            </div>
          </div>
          <div class="theme-detail-bars">
            <div class="flow-bar-track" style="height:7px;margin-bottom:7px;"><div class="flow-bar-fill" style="width:${t.flow_score}%;background:${fCol};"></div></div>
            <div style="display:flex;gap:9px;flex-wrap:wrap;font-size:11.5px;margin-bottom:7px;">
              <span>5일 <span class="${r5Cls}">${t.ret_5d_pct >= 0 ? '+' : ''}${t.ret_5d_pct}%</span></span>
              <span>20일 <span class="${r20Cls}">${t.ret_20d_pct >= 0 ? '+' : ''}${t.ret_20d_pct}%</span></span>
              <span>상대강도 <span class="${rsCls}">${t.rs_vs_spy_5d >= 0 ? '+' : ''}${t.rs_vs_spy_5d}%p</span></span>
              <span>거래량 <b>${t.vol_ratio_20d}x</b></span>
            </div>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:5px;padding-top:8px;border-top:1px dashed var(--border);">
            <button type="button" class="theme-chip" style="border-color:var(--primary);color:var(--primary);" onclick="openThemeStockChart('${t.etf}')">📊 ${t.etf}</button>
            ${chips}
          </div>
          <div style="display:flex;justify-content:flex-end;margin-top:6px;">
            <button type="button" class="radar-fbtn" style="padding:2px 8px;font-size:10.8px;" onclick="requestThemeAiExplain('us', ${idx})">✨ AI 쉬운 해설</button>
          </div>
          <div id="themeAiOut_us_${idx}" style="display:none;margin-top:6px;"></div>
        </div>`;
    }).join('');
    }
  }

  renderThemeQuantScan(d);

  const ftr = document.getElementById('themeSrcFooter');
  if (ftr) {
    ftr.innerHTML = `📡 출처: ${escapeHtml((d.sources && d.sources.kr) || '네이버 금융')} &amp; ${escapeHtml((d.sources && d.sources.us) || 'Yahoo Finance')} &nbsp;|&nbsp; 🕒 조회시각: ${escapeHtml(d.fetched_at || '')}`;
  }
}

const hotThemeStockCache = new Map();
async function openHotThemeStocks(themeNo, themeName) {
  const drawer = document.getElementById('krHotStocksDrawer');
  if (!drawer) return;
  document.querySelectorAll('#krHotStrip .theme-chip').forEach(b => b.style.borderColor = (Number(b.dataset.themeno) === Number(themeNo) && themeNo > 0) ? 'var(--primary)' : '');
  drawer.style.display = 'block';
  if (!themeNo) {
    drawer.innerHTML = `<div class="muted" style="font-size:12px;">이 테마의 구성 종목 코드를 찾지 못했습니다.</div>`;
    return;
  }
  const renderList = (stocks) => {
    const chips = (stocks || []).map(s => {
      const cCls = s.change_rate >= 0 ? 'up' : 'dn';
      const pxTxt = s.close > 0 ? `${Number(s.close).toLocaleString('ko-KR')}원` : '';
      return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${s.ticker}')">${roleBadgeHtml(s.role)} ${escapeHtml(s.name)} <span class="muted" style="font-size:10.5px;">${pxTxt}</span> <span class="${cCls}" style="font-size:11px;">${s.change_rate >= 0 ? '+' : ''}${Number(s.change_rate).toFixed(2)}%</span></button>`;
    }).join('');
    drawer.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px;">
        <b style="font-size:12.5px;color:var(--text);">🔥 ${escapeHtml(themeName)} 구성 종목 (클릭 시 차트 이동)</b>
        <button type="button" class="tv-icon-btn" style="height:22px;padding:0 7px;font-size:11px;" onclick="document.getElementById('krHotStocksDrawer').style.display='none'">✕</button>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px;">${chips || '<span class="muted" style="font-size:12px;">표시할 종목이 없습니다.</span>'}</div>
    `;
  };
  if (hotThemeStockCache.has(themeNo)) {
    renderList(hotThemeStockCache.get(themeNo));
    return;
  }
  drawer.innerHTML = `<span class="muted" style="font-size:12px;">⏳ <b>${escapeHtml(themeName)}</b> 구성 종목 불러오는 중...</span>`;
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/themes?themeNo=${encodeURIComponent(themeNo)}`);
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const j = await r.json();
    if (!j || j.status !== 'OK') throw new Error('응답 오류');
    hotThemeStockCache.set(themeNo, j.stocks || []);
    renderList(j.stocks || []);
  } catch (e) {
    drawer.innerHTML = `<span class="dn" style="font-size:12px;">⚠️ 구성 종목 조회 실패 (${escapeHtml(e.message || '지연')})</span>`;
  }
}

// v3.7.2: Lazy tab hydration (fast initial boot on active tab, defer off-tab calls to idle)
window._lazyDone = { chart: false, watchlist: false, portfolio: false };
applyThemeMode(localStorage.getItem('qcc_theme_mode_v2') || 'dark');
applyColorScheme(localStorage.getItem('qcc_color_mode') || 'us');
if (typeof initGlossaryAndDepth === 'function') initGlossaryAndDepth();
if (typeof initStockAutocompletes === 'function') initStockAutocompletes();
if (typeof hydrateMorningDecisions === 'function') hydrateMorningDecisions();
initTickerMarquee();
loadLocalPortfolio();
document.querySelectorAll('#pfCurToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.cur === pfDisplayCurrency));
const _bootRoute = (typeof parseHashRoute === 'function') ? parseHashRoute() : { tabId: null, subSlug: null };
const initTab = _bootRoute.tabId || sessionStorage.getItem('qcc_active_tab') || 'part1';
initSupabaseAuth();
loadSaved();
calcAction(false);
loadHedgeSaved();
loadVisitCounter();
loadLiveBreakingNews();
loadMacroCalendar(false);
refreshLiveMacroAndPoly(false);
switchTab(initTab, Boolean(_bootRoute.tabId));
if (initTab === 'part2' && _bootRoute.subSlug && typeof switchMacroSubTab === 'function') {
  switchMacroSubTab(_bootRoute.subSlug, true);
}

// Defer non-active tab data (Briefing mini radar strip & RR board) until idle
const _runDeferredBoot = () => {
  if (!window._lazyDone.watchlist) {
    window._lazyDone.watchlist = true;
    refreshWatchlist();
  }
  if (!window._lazyDone.portfolio) {
    window._lazyDone.portfolio = true;
    refreshPortfolioSandbox();
  }
  renderRrReviewBoard(false);
};
if (typeof requestIdleCallback === 'function') {
  requestIdleCallback(_runDeferredBoot, { timeout: 1800 });
} else {
  setTimeout(_runDeferredBoot, 1400);
}
// Auto-refresh every 5 minutes ONLY while user is actively viewing the tab!
setInterval(() => {
  if (document.visibilityState === 'visible') {
    refreshLiveMacroAndPoly(false);
    loadLiveBreakingNews();
  }
}, 300000);
