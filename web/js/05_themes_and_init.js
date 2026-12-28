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

function runGlobalTickerSearch() {
  const inp = document.getElementById('globalSearchInp');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  const norm = normalizeTicker(raw);
  if (inp) inp.value = '';
  switchTab('part3');
  loadChart(norm);
}

// --- 9. PATCH v3.4 KR & US THEME MONEY FLOW / SUPPLY-DEMAND BOARD ---
let themeFlowData = null;
let themeMarketFilter = 'all';
let themeKrPeriod = '5d';
let themeLoading = false;

function fmtEok(v) {
  if (v == null || !Number.isFinite(Number(v))) return '-';
  const n = Math.round(Number(v));
  const cls = n > 0 ? 'up' : (n < 0 ? 'dn' : 'neu');
  const sgn = n > 0 ? '+' : '';
  return `<span class="${cls}">${sgn}${n.toLocaleString('ko-KR')}억</span>`;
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

function openThemeStockChart(ticker) {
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

function renderThemeMoneyFlow(d) {
  const fmtBizDate = (s) => /^\d{8}$/.test(String(s || '')) ? `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}` : String(s || '');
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

  // KR 8 Themes Grid
  const krGrid = document.getElementById('krThemesGrid');
  if (krGrid && Array.isArray(d.kr_themes)) {
    const is1d = themeKrPeriod === '1d';
    const sortedKr = [...d.kr_themes].sort((a, b) => ((is1d ? b.smart_1d : b.smart_5d) ?? -1e9) - ((is1d ? a.smart_1d : a.smart_5d) ?? -1e9));
    krGrid.innerHTML = sortedKr.map(t => {
      if (t.status !== 'OK') return `<div class="theme-card"><b>${t.icon} ${escapeHtml(t.name)}</b><div class="dn" style="font-size:12px;margin-top:6px;">수급 조회 실패</div></div>`;
      const f = is1d ? t.foreign_1d : t.foreign_5d;
      const inst = is1d ? t.inst_1d : t.inst_5d;
      const r = is1d ? t.retail_1d : t.retail_5d;
      const ret = is1d ? t.ret_1d_pct : t.ret_5d_pct;
      const verd = is1d ? t.verdict_1d : t.verdict_5d;
      const maxAbs = Math.max(10, Math.abs(f), Math.abs(inst), Math.abs(r));
      const barRow = (lbl, val) => {
        const w = Math.min(100, Math.round((Math.abs(val) / maxAbs) * 100));
        const bg = val >= 0 ? 'var(--up)' : 'var(--down)';
        return `<div class="flow-bar-row"><span class="muted">${lbl}</span><div class="flow-bar-track"><div class="flow-bar-fill" style="width:${w}%;background:${bg};"></div></div><div style="text-align:right;">${fmtEok(val)}</div></div>`;
      };
      const chips = (t.stocks || []).map(s => {
        const sr = is1d ? s.ret_1d_pct : s.ret_5d_pct;
        const rHtml = (sr != null && !s.error) ? `<span class="${sr >= 0 ? 'up' : 'dn'}" style="font-size:11px;">${sr >= 0 ? '+' : ''}${sr.toFixed(1)}%</span>` : '';
        return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${s.ticker}')">${escapeHtml(s.name)} ${rHtml}</button>`;
      }).join('');
      const retCls = ret >= 0 ? 'up' : 'dn';
      return `
        <div class="theme-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <b style="font-size:14px;color:var(--text);">${t.icon} ${escapeHtml(t.name)} <span class="${retCls}" style="font-size:12px;">${ret >= 0 ? '▲ +' : '▼ '}${ret.toFixed(2)}%</span></b>
            <span class="${verd.cls}" style="font-size:11px;">${verd.label}</span>
          </div>
          ${barRow('외국인', f)}
          ${barRow('기관', inst)}
          ${barRow('개인', r)}
          <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:9px;padding-top:8px;border-top:1px dashed var(--border);">${chips}</div>
        </div>`;
    }).join('');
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
    usGrid.innerHTML = d.us_themes.map(t => {
      if (t.status !== 'OK') return `<div class="theme-card"><b>${t.icon} ${escapeHtml(t.name)} (${t.etf})</b><div class="dn" style="font-size:12px;margin-top:6px;">조회 실패</div></div>`;
      const fCol = t.flow_score >= 60 ? 'var(--up)' : (t.flow_score <= 42 ? 'var(--down)' : 'var(--warn)');
      const chips = (t.stocks || []).map(s => {
        const lblHtml = s.name === s.ticker ? escapeHtml(s.ticker) : `${escapeHtml(s.name)} <span class="muted" style="font-size:10.5px;">${s.ticker}</span>`;
        return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${s.ticker}')">${lblHtml}</button>`;
      }).join('');
      const r5Cls = t.ret_5d_pct >= 0 ? 'up' : 'dn';
      const r20Cls = t.ret_20d_pct >= 0 ? 'up' : 'dn';
      const rsCls = t.rs_vs_spy_5d >= 0 ? 'up' : 'dn';
      return `
        <div class="theme-card">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:6px;">
            <b style="font-size:14px;color:var(--text);">${t.icon} ${escapeHtml(t.name)} <span class="muted" style="font-size:11px;">(${t.etf})</span></b>
            <span class="${t.verdict.cls}" style="font-size:11px;">${t.verdict.label}</span>
          </div>
          <div style="display:flex;justify-content:space-between;align-items:baseline;font-size:12px;margin-bottom:4px;">
            <span class="muted">자금 유입 강도</span>
            <b style="font-family:'JetBrains Mono',monospace;color:${fCol};">${t.flow_score} / 100</b>
          </div>
          <div class="flow-bar-track" style="height:8px;margin-bottom:8px;"><div class="flow-bar-fill" style="width:${t.flow_score}%;background:${fCol};"></div></div>
          <div style="display:flex;gap:10px;flex-wrap:wrap;font-size:11.6px;margin-bottom:8px;">
            <span>5일 <span class="${r5Cls}">${t.ret_5d_pct >= 0 ? '+' : ''}${t.ret_5d_pct}%</span></span>
            <span>20일 <span class="${r20Cls}">${t.ret_20d_pct >= 0 ? '+' : ''}${t.ret_20d_pct}%</span></span>
            <span>상대강도 <span class="${rsCls}">${t.rs_vs_spy_5d >= 0 ? '+' : ''}${t.rs_vs_spy_5d}%p</span></span>
            <span>거래량 <b>${t.vol_ratio_20d}x</b></span>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:6px;padding-top:8px;border-top:1px dashed var(--border);">
            <button type="button" class="theme-chip" style="border-color:var(--primary);color:var(--primary);" onclick="openThemeStockChart('${t.etf}')">📊 ${t.etf}</button>
            ${chips}
          </div>
        </div>`;
    }).join('');
  }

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
      return `<button type="button" class="theme-chip" onclick="openThemeStockChart('${s.ticker}')">${escapeHtml(s.name)} <span class="muted" style="font-size:10.5px;">${pxTxt}</span> <span class="${cCls}" style="font-size:11px;">${s.change_rate >= 0 ? '+' : ''}${Number(s.change_rate).toFixed(2)}%</span></button>`;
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
initTickerMarquee();
loadLocalPortfolio();
document.querySelectorAll('#pfCurToggle .tf-btn').forEach(b => b.classList.toggle('active', b.dataset.cur === pfDisplayCurrency));
const initTab = sessionStorage.getItem('qcc_active_tab') || 'part1';
initSupabaseAuth();
loadSaved();
calcAction();
loadHedgeSaved();
loadVisitCounter();
loadLiveBreakingNews();
loadMacroCalendar(false);
refreshLiveMacroAndPoly(false);
switchTab(initTab);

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
