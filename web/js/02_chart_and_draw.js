// --- 1. INTERACTIVE TRADINGVIEW PRO CHART (DARK PRO + 4-COLOR MACD + RSI-ADAPTIVE T3) ---
let chart = null, candleSeries = null, volSeries = null, ma5Series = null, ma20Series = null, ma60Series = null, ma200Series = null;
let bbUpperSeries = null, bbMidSeries = null, bbLowerSeries = null;
let avwapMidSeries = null, avwapUpperSeries = null, avwapLowerSeries = null;
let t3MainSeries = null, t3SigSeries = null, t3LowerSeries = null, t3CloudSeries = null;
let rsiChart = null, rsiSeries = null;
let macdChart = null, macdLineSeries = null, macdSigSeries = null, macdHistSeries = null;
let lastLoadedCandles = [], lastLoadedVolumes = [], lastLoadedT3Map = new Map(), lastLoadedT3Markers = [];
let cachedAutoSR = [];
let lastMaSnapshot = { ma5: null, ma20: null, ma60: null, ma200: null };
let lastBollingerVolRegime = '';
let lastChartSnapshot = null;
let lastMentorTicker = '';
let pendingOpenMentorTicker = '';
let currentChartTicker = 'QQQ';
let currentTimeframe = '1d';
let showMaLines = localStorage.getItem('qcc_ind_ma') !== '0';
let showT3Lines = localStorage.getItem('qcc_ind_t3') !== '0';
let showRsiPane = localStorage.getItem('qcc_ind_rsi') !== '0';
let showMacdPane = localStorage.getItem('qcc_ind_macd') !== '0';
let showVpvr = localStorage.getItem('qcc_ind_vpvr') === '1';
let showAvwap = localStorage.getItem('qcc_ind_avwap') === '1';
let showAutoSR = localStorage.getItem('qcc_ind_sr') === '1';
let showBB = localStorage.getItem('qcc_ind_bb') === '1';
let cleanSwingMode = localStorage.getItem('qcc_ind_clean_swing') === '1';
let isSyncingCharts = false;

function initChart() {
  const container = document.getElementById('chartContainer');
  if (typeof LightweightCharts === 'undefined') {
    document.getElementById('chartStatus').textContent = '차트 라이브러리 로딩 실패 (인터넷 연결 확인)';
    return;
  }
  const ct = getChartThemeOpts();
  const baseOpts = {
    layout: ct.layout,
    grid: ct.grid,
    crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
    rightPriceScale: { borderColor: ct.rightPriceScale.borderColor, minimumWidth: 72, alignLabels: true, scaleMargins: { top: 0.08, bottom: 0.26 } },
    timeScale: { borderColor: ct.timeScale.borderColor, rightOffset: 10, barSpacing: 8 },
  };
  chart = LightweightCharts.createChart(container, {
    ...baseOpts,
    width: container.clientWidth,
    height: container.clientHeight || 480,
  });
  const isKrInit = document.body.classList.contains('kr-colors');
  candleSeries = chart.addCandlestickSeries({
    upColor: isKrInit ? '#f04452' : '#089981',
    downColor: isKrInit ? '#3182f6' : '#f23645',
    borderVisible: false,
    wickUpColor: isKrInit ? '#f04452' : '#089981',
    wickDownColor: isKrInit ? '#3182f6' : '#f23645',
  });
  volSeries = chart.addHistogramSeries({
    priceFormat: { type: 'volume' },
    priceScaleId: '',
  });
  volSeries.priceScale().applyOptions({ scaleMargins: { top: 0.79, bottom: 0.0 } });
  ma5Series = chart.addLineSeries({ color: '#e2e8f0', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, visible: false });
  // v3.9.6: normal-mode MA values live in #maLegLabel legend; axis badges hidden to avoid collisions
  ma20Series = chart.addLineSeries({ color: '#e2b93b', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: false, visible: showMaLines });
  ma60Series = chart.addLineSeries({ color: '#5b9bd5', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: false, visible: showMaLines });
  ma200Series = chart.addLineSeries({ color: '#d96b83', lineWidth: 1.8, priceLineVisible: false, lastValueVisible: false, visible: showMaLines });
  // v3.8 Bollinger Bands (20, 2σ) — #5 healthy pullback / selloff / weak bounce filter
  bbUpperSeries = chart.addLineSeries({ color: 'rgba(148,163,184,0.65)', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, visible: showBB });
  bbMidSeries = chart.addLineSeries({ color: 'rgba(250,204,21,0.55)', lineWidth: 1, lineStyle: 1, priceLineVisible: false, lastValueVisible: false, visible: showBB });
  bbLowerSeries = chart.addLineSeries({ color: 'rgba(148,163,184,0.65)', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, visible: showBB });
  // v4.7.1 Rolling AVWAP ±1σ bands (#70)
  avwapMidSeries = chart.addLineSeries({ color: '#38bdf8', lineWidth: 1.5, lineStyle: 0, priceLineVisible: false, lastValueVisible: false, visible: showAvwap });
  avwapUpperSeries = chart.addLineSeries({ color: 'rgba(56,189,248,0.45)', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, visible: showAvwap });
  avwapLowerSeries = chart.addLineSeries({ color: 'rgba(56,189,248,0.45)', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, visible: showAvwap });

  // RSI-Adaptive T3 [ChartPrime] overlay series (exact #21b8f3 / #fd761b / translucent cyan cloud)
  t3CloudSeries = chart.addAreaSeries({
    topColor: 'rgba(33, 201, 243, 0.08)',
    bottomColor: 'rgba(33, 201, 243, 0.00)',
    lineColor: 'rgba(33, 201, 243, 0.45)',
    lineWidth: 1,
    lineStyle: 1,
    priceLineVisible: false,
    lastValueVisible: false,
    crosshairMarkerVisible: false,
    autoscaleInfoProvider: () => null,
    visible: showT3Lines,
  });
  t3LowerSeries = chart.addLineSeries({ color: 'rgba(33,201,243,0.45)', lineWidth: 1, lineStyle: 1, priceLineVisible: false, lastValueVisible: false, visible: showT3Lines });
  t3SigSeries = chart.addLineSeries({ color: '#21b8f3', lineWidth: 1.2, priceLineVisible: false, lastValueVisible: false, visible: showT3Lines });
  t3MainSeries = chart.addLineSeries({ color: '#21b8f3', lineWidth: 1.7, priceLineVisible: false, visible: showT3Lines });

  // RSI(14) Synchronized Sub-Chart (exact right-axis alignment minimumWidth: 72)
  const rsiEl = document.getElementById('rsiContainer');
  if (rsiEl) {
    rsiChart = LightweightCharts.createChart(rsiEl, {
      ...baseOpts,
      rightPriceScale: { borderColor: 'rgba(148,163,184,0.14)', minimumWidth: 72, scaleMargins: { top: 0.14, bottom: 0.14 } },
      timeScale: { borderColor: 'rgba(148,163,184,0.14)', visible: false, rightOffset: 10 },
      width: rsiEl.clientWidth || container.clientWidth,
      height: rsiEl.clientHeight || 115,
    });
    rsiSeries = rsiChart.addLineSeries({ color: '#9c7cf4', lineWidth: 1.7, priceLineVisible: false });
    rsiSeries.createPriceLine({ price: 70, color: 'rgba(239,83,80,0.5)', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '70' });
    rsiSeries.createPriceLine({ price: 30, color: 'rgba(38,166,154,0.5)', lineWidth: 1, lineStyle: 2, axisLabelVisible: true, title: '30' });
  }

  // MACD(12,26,9) Synchronized Sub-Chart (4-Color Momentum Histogram + exact right-axis alignment)
  const macdEl = document.getElementById('macdContainer');
  if (macdEl) {
    macdChart = LightweightCharts.createChart(macdEl, {
      ...baseOpts,
      rightPriceScale: { borderColor: 'rgba(148,163,184,0.14)', minimumWidth: 72, scaleMargins: { top: 0.16, bottom: 0.14 } },
      timeScale: { borderColor: 'rgba(148,163,184,0.14)', visible: true, rightOffset: 10 },
      width: macdEl.clientWidth || container.clientWidth,
      height: macdEl.clientHeight || 142,
    });
    macdHistSeries = macdChart.addHistogramSeries({ priceLineVisible: false, lastValueVisible: false });
    macdLineSeries = macdChart.addLineSeries({ color: '#2962ff', lineWidth: 1.6, priceLineVisible: false });
    macdSigSeries = macdChart.addLineSeries({ color: '#ff6d00', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: false });
    macdLineSeries.createPriceLine({ price: 0, color: 'rgba(120,123,134,0.5)', lineWidth: 1, lineStyle: 2, axisLabelVisible: false, title: 'Zero' });
  }

  // TradingView-style Live OHLCV + Adaptive T3 HUD on hover
  chart.subscribeCrosshairMove((param) => {
    const hud = document.getElementById('chartHud');
    if (!hud || !lastLoadedCandles.length) return;
    let bar = null;
    if (param && param.time && param.seriesData) {
      bar = param.seriesData.get(candleSeries);
    }
    if (!bar) bar = lastLoadedCandles[lastLoadedCandles.length - 1];
    if (!bar) return;
    const chg = bar.open ? ((bar.close - bar.open) / bar.open) * 100 : 0;
    const cls = chg >= 0 ? 'up' : 'dn';
    const t3v = lastLoadedT3Map.get(bar.time);
    const t3Txt = t3v != null ? ` &nbsp;·&nbsp; <span style="color:#21b8f3;">T3 ${t3v}</span>` : '';
    hud.innerHTML = `<b>${currentChartTicker}</b> <span class="muted">${bar.time}</span> &nbsp; 시 <b>${bar.open}</b> 고 <b>${bar.high}</b> 저 <b>${bar.low}</b> 종 <span class="${cls}">${bar.close} (${chg >= 0 ? '+' : ''}${chg.toFixed(2)}%)</span>${t3Txt}`;
  });

  // Apply persisted toggle UI states
  const syncBtnState = (id, on) => { const b = document.getElementById(id); if (b) b.classList.toggle('active', on); };
  syncBtnState('btnRsi', showRsiPane);
  syncBtnState('btnMacd', showMacdPane);
  syncBtnState('btnVpvr', showVpvr);
  syncBtnState('btnAutoSR', showAutoSR);
  syncBtnState('btnToggleBB', showBB);
  syncBtnState('btnToggleAvwap', showAvwap);
  syncBtnState('btnCleanSwing', cleanSwingMode);
  const eyeMa = document.getElementById('eyeMa'); if (eyeMa) eyeMa.classList.toggle('off', !showMaLines);
  const maLr = document.getElementById('maLegRow'); if (maLr) maLr.classList.toggle('tv-leg-off', !showMaLines);
  const eyeT3 = document.getElementById('eyeT3'); if (eyeT3) eyeT3.classList.toggle('off', !showT3Lines);
  const t3Lr = document.getElementById('t3LegRow'); if (t3Lr) t3Lr.classList.toggle('tv-leg-off', !showT3Lines);
  const t3Fb = document.getElementById('t3FloatBox'); if (t3Fb) t3Fb.style.display = showT3Lines ? 'block' : 'none';
  const rw = document.getElementById('rsiWrap'); if (rw) rw.style.display = showRsiPane ? 'block' : 'none';
  const mw = document.getElementById('macdWrap'); if (mw) mw.style.display = showMacdPane ? 'block' : 'none';
  syncTimeAxisVisibility();
  applyCleanSwingVisuals(false);

  // Sync zoom & pan from main chart -> RSI & MACD + redraw drawing canvas
  chart.timeScale().subscribeVisibleLogicalRangeChange((range) => {
    if (isSyncingCharts || !range) return;
    isSyncingCharts = true;
    try {
      if (rsiChart) rsiChart.timeScale().setVisibleLogicalRange(range);
      if (macdChart) macdChart.timeScale().setVisibleLogicalRange(range);
    } catch (e) {}
    isSyncingCharts = false;
    requestDrawRender();
  });

  initDrawingEngine();
  window.addEventListener('resize', resizeAllCharts);
  // v3.9.9: Auto-sync lightweight-charts + RSI/MACD + drawCanvas whenever #chartContainer resizes (tab switch, 1920px expand, sidebar toggle)
  if (typeof ResizeObserver !== 'undefined' && !container._chartRO) {
    let roRaf = 0;
    const ro = new ResizeObserver(() => {
      if (roRaf) cancelAnimationFrame(roRaf);
      roRaf = requestAnimationFrame(() => { roRaf = 0; resizeAllCharts(); });
    });
    ro.observe(container);
    container._chartRO = ro;
  }
  requestAnimationFrame(resizeAllCharts);
}

function syncTimeAxisVisibility() {
  if (chart) chart.timeScale().applyOptions({ visible: !showRsiPane && !showMacdPane });
  if (rsiChart) rsiChart.timeScale().applyOptions({ visible: showRsiPane && !showMacdPane });
  if (macdChart) macdChart.timeScale().applyOptions({ visible: showMacdPane });
}

let _lastChartWidth = 0;
function resizeAllCharts() {
  const c = document.getElementById('chartContainer');
  if (!c) return;
  const w = Math.round(c.getBoundingClientRect().width || c.clientWidth || 0);
  if (w <= 0) return;
  const widthChanged = Math.abs(w - _lastChartWidth) > 20;
  _lastChartWidth = w;
  if (chart) chart.applyOptions({ width: w, height: c.clientHeight || 530 });
  const rEl = document.getElementById('rsiContainer');
  if (rsiChart && rEl && showRsiPane) rsiChart.applyOptions({ width: w, height: rEl.clientHeight || 115 });
  const mEl = document.getElementById('macdContainer');
  if (macdChart && mEl && showMacdPane) macdChart.applyOptions({ width: w, height: mEl.clientHeight || 142 });
  // v3.9.10: Re-fit time scale when container width jumps (e.g. 672px -> 1092px on tab switch) so candles fill 100% left-to-right
  if (widthChanged && chart && typeof lastLoadedCandles !== 'undefined' && lastLoadedCandles.length) {
    chart.timeScale().fitContent();
    const vr = chart.timeScale().getVisibleLogicalRange();
    if (vr) {
      if (rsiChart) rsiChart.timeScale().setVisibleLogicalRange(vr);
      if (macdChart) macdChart.timeScale().setVisibleLogicalRange(vr);
    }
  }
  requestDrawRender();
}

function setTimeframe(tf, btnEl) {
  currentTimeframe = tf;
  document.querySelectorAll('#tfBtns .tf-btn').forEach(b => b.classList.remove('active'));
  if (btnEl) btnEl.classList.add('active');
  loadChart(currentChartTicker, null, true);
}

function applyCleanSwingVisuals(triggerResize = true) {
  const bCs = document.getElementById('btnCleanSwing');
  if (bCs) bCs.classList.toggle('active', cleanSwingMode);
  const fmtV = (v) => (v != null && isFinite(v)) ? ` ${formatChartPrice(v)}` : '';
  const maLbl = document.getElementById('maLegLabel');
  const t3Lr = document.getElementById('t3LegRow');
  const t3Fb = document.getElementById('t3FloatBox');
  const t3Lb = document.getElementById('t3LenBadge');
  const eyeMa = document.getElementById('eyeMa');
  const maLr = document.getElementById('maLegRow');
  if (cleanSwingMode) {
    if (ma5Series) ma5Series.applyOptions({ visible: true, lineWidth: 1, lastValueVisible: true });
    if (ma20Series) ma20Series.applyOptions({ visible: true, lineWidth: 2, lastValueVisible: true });
    if (ma60Series) ma60Series.applyOptions({ visible: true, lineWidth: 3, lastValueVisible: true });
    if (ma200Series) ma200Series.applyOptions({ visible: false, lastValueVisible: false });
    [t3MainSeries, t3SigSeries, t3CloudSeries, t3LowerSeries].forEach(s => { if (s) s.applyOptions({ visible: false }); });
    if (t3MainSeries) t3MainSeries.setMarkers([]);
    if (t3Lr) t3Lr.classList.add('tv-leg-off');
    if (t3Fb) t3Fb.style.display = 'none';
    if (t3Lb) t3Lb.style.display = 'none';
    if (eyeMa) eyeMa.classList.remove('off');
    if (maLr) maLr.classList.remove('tv-leg-off');
    if (maLbl) {
      maLbl.innerHTML = `<span style="font-weight:700;color:var(--primary);">클린 스윙</span> <span style="color:#e2e8f0;">5${fmtV(lastMaSnapshot.ma5)}</span> <span style="color:#e2b93b;">20${fmtV(lastMaSnapshot.ma20)}</span> <span style="color:#5b9bd5;">60${fmtV(lastMaSnapshot.ma60)}</span>`;
    }
  } else {
    if (ma5Series) ma5Series.applyOptions({ visible: false, lastValueVisible: false });
    // v3.9.6: normal-mode MA values live in #maLegLabel legend; axis badges hidden to avoid collisions
    if (ma20Series) ma20Series.applyOptions({ visible: showMaLines, lineWidth: 1.4, lastValueVisible: false });
    if (ma60Series) ma60Series.applyOptions({ visible: showMaLines, lineWidth: 1.4, lastValueVisible: false });
    if (ma200Series) ma200Series.applyOptions({ visible: showMaLines, lineWidth: 1.8, lastValueVisible: false });
    [t3MainSeries, t3SigSeries, t3CloudSeries, t3LowerSeries].forEach(s => { if (s) s.applyOptions({ visible: showT3Lines }); });
    if (t3MainSeries) t3MainSeries.setMarkers(showT3Lines ? lastLoadedT3Markers : []);
    if (t3Lr) t3Lr.classList.toggle('tv-leg-off', !showT3Lines);
    if (t3Fb) t3Fb.style.display = showT3Lines ? 'block' : 'none';
    if (t3Lb) t3Lb.style.display = showT3Lines ? 'inline-block' : 'none';
    if (eyeMa) eyeMa.classList.toggle('off', !showMaLines);
    if (maLr) maLr.classList.toggle('tv-leg-off', !showMaLines);
    if (maLbl) {
      maLbl.innerHTML = `<span style="font-weight:700;">MA</span> <span style="color:#e2b93b;">20${fmtV(lastMaSnapshot.ma20)}</span> <span style="color:#5b9bd5;">60${fmtV(lastMaSnapshot.ma60)}</span> <span style="color:#d96b83;">200${fmtV(lastMaSnapshot.ma200)}</span>`;
    }
  }
  if (triggerResize) setTimeout(resizeAllCharts, 30);
}

function computeBollingerData(candles, period = 20, mult = 2.0) {
  const upper = [], mid = [], lower = [];
  if (!candles || candles.length < period) return { upper, mid, lower };
  for (let i = period - 1; i < candles.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += candles[j].close;
    const mean = sum / period;
    let sq = 0;
    for (let j = i - period + 1; j <= i; j++) { const d = candles[j].close - mean; sq += d * d; }
    const sd = Math.sqrt(sq / period);
    const t = candles[i].time;
    upper.push({ time: t, value: Number((mean + mult * sd).toFixed(4)) });
    mid.push({ time: t, value: Number(mean.toFixed(4)) });
    lower.push({ time: t, value: Number((mean - mult * sd).toFixed(4)) });
  }
  return { upper, mid, lower };
}

function classifyBollingerVolRegime(candles, volumes, bbMidArr) {
  if (!candles || candles.length < 22 || !bbMidArr || !bbMidArr.length) return '중립 (밴드 내 흐름)';
  const last = candles[candles.length - 1];
  const midVal = bbMidArr[bbMidArr.length - 1].value;
  const vArr = (volumes || []).map(x => (x && x.value) || 0);
  const vWin = vArr.slice(-21, -1);
  const vAvg = vWin.length ? vWin.reduce((a, b) => a + b, 0) / vWin.length : 0;
  const vLast = vArr.length ? vArr[vArr.length - 1] : 0;
  const vRatio = vAvg > 0 ? vLast / vAvg : 1.0;
  if (last.close >= midVal && last.close > last.open && vRatio >= 1.15) return '건강한 눌림 돌파';
  if (last.close < midVal && last.close < last.open && vRatio >= 1.15) return '매도 출하 (진입 주의)';
  if (last.close < midVal && last.close >= last.open && vRatio < 0.90) return '약한 반등 저항';
  return '중립 (밴드 내 흐름)';
}

function toggleBollingerVol() {
  showBB = !showBB;
  try { localStorage.setItem('qcc_ind_bb', showBB ? '1' : '0'); } catch (e) {}
  const b = document.getElementById('btnToggleBB');
  if (b) b.classList.toggle('active', showBB);
  [bbUpperSeries, bbMidSeries, bbLowerSeries].forEach(s => { if (s) s.applyOptions({ visible: showBB }); });
  if (lastLoadedCandles.length) {
    const bbEl = document.getElementById('chartSwingStrip');
    if (bbEl) {
      const existing = bbEl.querySelector('.bb-regime-chip');
      if (existing) existing.remove();
      if (showBB && lastBollingerVolRegime) {
        const cls = lastBollingerVolRegime.includes('건강한') ? 'tag-up' : (lastBollingerVolRegime.includes('출하') ? 'tag-dn' : 'tag-neu');
        bbEl.insertAdjacentHTML('beforeend', `<span class="swing-step bb-regime-chip"><b>BB+거래량</b> <span class="${cls}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(lastBollingerVolRegime)}</span></span>`);
      }
    }
  }
  requestDrawRender();
}

function toggleAvwapBands() {
  showAvwap = !showAvwap;
  try { localStorage.setItem('qcc_ind_avwap', showAvwap ? '1' : '0'); } catch (e) {}
  const b = document.getElementById('btnToggleAvwap');
  if (b) b.classList.toggle('active', showAvwap);
  [avwapMidSeries, avwapUpperSeries, avwapLowerSeries].forEach(s => { if (s) s.applyOptions({ visible: showAvwap }); });
}

function toggleCleanSwingMode() {
  cleanSwingMode = !cleanSwingMode;
  try { localStorage.setItem('qcc_ind_clean_swing', cleanSwingMode ? '1' : '0'); } catch (e) {}
  applyCleanSwingVisuals(true);
  requestDrawRender();
}

function toggleIndicator(which) {
  if (which === 'ma') {
    if (cleanSwingMode) { cleanSwingMode = false; try { localStorage.setItem('qcc_ind_clean_swing', '0'); } catch (e) {} }
    showMaLines = !showMaLines;
    try { localStorage.setItem('qcc_ind_ma', showMaLines ? '1' : '0'); } catch (e) {}
    applyCleanSwingVisuals(true);
    return;
  } else if (which === 't3') {
    if (cleanSwingMode) { cleanSwingMode = false; try { localStorage.setItem('qcc_ind_clean_swing', '0'); } catch (e) {} }
    showT3Lines = !showT3Lines;
    try { localStorage.setItem('qcc_ind_t3', showT3Lines ? '1' : '0'); } catch (e) {}
    const et = document.getElementById('eyeT3'); if (et) et.classList.toggle('off', !showT3Lines);
    applyCleanSwingVisuals(true);
    return;
  } else if (which === 'rsi') {
    showRsiPane = !showRsiPane;
    try { localStorage.setItem('qcc_ind_rsi', showRsiPane ? '1' : '0'); } catch (e) {}
    const w = document.getElementById('rsiWrap');
    const b = document.getElementById('btnRsi');
    if (w) w.style.display = showRsiPane ? 'block' : 'none';
    if (b) b.classList.toggle('active', showRsiPane);
    syncTimeAxisVisibility();
  } else if (which === 'macd') {
    showMacdPane = !showMacdPane;
    try { localStorage.setItem('qcc_ind_macd', showMacdPane ? '1' : '0'); } catch (e) {}
    const w = document.getElementById('macdWrap');
    const b = document.getElementById('btnMacd');
    if (w) w.style.display = showMacdPane ? 'block' : 'none';
    if (b) b.classList.toggle('active', showMacdPane);
    syncTimeAxisVisibility();
  } else if (which === 'vpvr') {
    showVpvr = !showVpvr;
    try { localStorage.setItem('qcc_ind_vpvr', showVpvr ? '1' : '0'); } catch (e) {}
    const b = document.getElementById('btnVpvr');
    if (b) b.classList.toggle('active', showVpvr);
    requestDrawRender();
    return;
  } else if (which === 'sr') {
    showAutoSR = !showAutoSR;
    try { localStorage.setItem('qcc_ind_sr', showAutoSR ? '1' : '0'); } catch (e) {}
    const b = document.getElementById('btnAutoSR');
    if (b) b.classList.toggle('active', showAutoSR);
    requestDrawRender();
    return;
  }
  setTimeout(resizeAllCharts, 40);
}

function updateChartAICommentary(ticker, tf, candles, volumes, rsiData, macdData, t3Data) {
  const sumEl = document.getElementById('chartAiSummary');
  const detEl = document.getElementById('chartAiDetail');
  if (!sumEl || !detEl || !candles || candles.length < 15) return;

  const tfInfo = {
    '1d': { name: '일봉', horizon: '단기 · 며칠~2주', barWord: '오늘' },
    '1wk': { name: '주봉', horizon: '중기 · 1~3개월', barWord: '이번 주' },
    '1mo': { name: '월봉', horizon: '장기 · 6개월~수년', barWord: '이번 달' },
  }[tf] || { name: '일봉', horizon: '단기', barWord: '최근' };

  const last = candles[candles.length - 1];
  const prev = candles[candles.length - 2] || last;
  const retPct = prev.close ? ((last.close / prev.close) - 1) * 100 : 0;
  const retCls = retPct >= 0 ? 'up' : 'dn';

  // Volume ratio vs 20-bar average
  const vArr = (volumes || []).map(x => x.value || 0);
  const vWin = vArr.slice(-21, -1);
  const vAvg = vWin.length ? vWin.reduce((a, b) => a + b, 0) / vWin.length : 0;
  const vLast = vArr.length ? vArr[vArr.length - 1] : 0;
  const vRatio = vAvg > 0 ? vLast / vAvg : 1.0;

  // RSI
  let rsiVal = 50;
  for (let i = rsiData.length - 1; i >= 0; i--) {
    if (rsiData[i] && rsiData[i].value != null) { rsiVal = rsiData[i].value; break; }
  }

  // Adaptive T3 trend
  const t3Last = t3Data.main && t3Data.main.length ? t3Data.main[t3Data.main.length - 1] : null;
  const t3Bull = t3Last ? (t3Last.color === '#21b8f3') : (retPct >= 0);
  const aboveT3 = t3Last ? (last.close >= t3Last.value) : true;

  // MACD 4-color state
  const hVals = (macdData.hist || []).filter(x => x && x.value != null).map(x => x.value);
  const hNow = hVals.length ? hVals[hVals.length - 1] : 0;
  const hPrev = hVals.length >= 2 ? hVals[hVals.length - 2] : hNow;
  let macdState = '중립', macdCls = 'neu', macdHint = '방향 탐색 중';
  if (hPrev <= 0 && hNow > 0) { macdState = '0선 상향돌파'; macdCls = 'up'; macdHint = '상승 전환 신호 발생'; }
  else if (hPrev >= 0 && hNow < 0) { macdState = '0선 하향돌파'; macdCls = 'dn'; macdHint = '하락 전환 경계'; }
  else if (hNow >= 0 && hNow > hPrev) { macdState = '상승 가속(청록)'; macdCls = 'up'; macdHint = '매수 힘이 커지는 구간'; }
  else if (hNow >= 0 && hNow <= hPrev) { macdState = '상승 둔화(민트)'; macdCls = 'neu'; macdHint = '단기 숨고르기·고점 주의'; }
  else if (hNow < 0 && hNow > hPrev) { macdState = '하락 소진(분홍)'; macdCls = 'up'; macdHint = '매도 힘 빠지며 바닥 다지기'; }
  else { macdState = '하락 가속(빨강)'; macdCls = 'dn'; macdHint = '하락 압력이 커지는 구간'; }

  // Plain-Korean 1-line synthesis tailored to Daily/Weekly/Monthly!
  let oneLine = '';
  if (t3Bull && aboveT3 && hNow >= 0) {
    oneLine = rsiVal >= 70
      ? `<span class="up">강한 상승 추세</span>이나 RSI(${rsiVal.toFixed(0)})가 <span class="dn">과열권</span>이라 추격 매수보다 눌림목 대기가 유리해요.`
      : `추세(T3)와 MACD 모두 <span class="up">건강한 상승 흐름</span>이에요. ${vRatio >= 1.1 ? '거래량도 탄탄히 받쳐주고 있습니다.' : '다만 거래량이 차분해 분할 접근이 좋습니다.'}`;
  } else if (!t3Bull && hNow < 0 && hNow > hPrev) {
    oneLine = `추세(T3)는 아직 <span class="dn">조정 구간</span>이지만, MACD가 <span class="up">하락 소진(분홍)</span>으로 돌아서며 바닥을 다지는 중이에요.`;
  } else if (!t3Bull && !aboveT3) {
    oneLine = rsiVal <= 33
      ? `<span class="dn">약세 하락 구간</span>이나 RSI(${rsiVal.toFixed(0)})가 <span class="up">과매도 바닥권</span>이라 성급한 투매는 주의하세요.`
      : `추세(T3)와 가격이 모두 <span class="dn">하락 우세 구간</span>입니다. 서둘러 잡기보다 반등 확인 후 천천히 접근하세요.`;
  } else if (t3Bull && !aboveT3) {
    oneLine = `큰 추세(T3)는 <span class="up">상승</span>이지만 현재 가격이 T3 아래로 눌린 <span class="neu">조정·되돌림 구간</span>이에요. 지지 여부를 지켜보세요.`;
  } else {
    oneLine = `<span class="neu">방향 탐색(혼조) 구간</span>이에요. ${macdHint} 흐름을 확인하며 분할 대응이 안전합니다.`;
  }

  const candleDesc = retPct >= 1.5 ? '강한 양봉 상승' : (retPct > 0 ? '완만한 양봉' : (retPct <= -1.5 ? '강한 음봉 압력' : '소폭 조정 음봉'));
  const volDesc = vRatio >= 1.4 ? `<span class="up">${vRatio.toFixed(2)}배 (활발한 수급)</span>` : (vRatio <= 0.75 ? `<span class="neu">${vRatio.toFixed(2)}배 (거래 한산·힘 약함)</span>` : `<b>${vRatio.toFixed(2)}배 (평소 수준)</b>`);
  const rsiDesc = rsiVal >= 70 ? `<span class="dn">${rsiVal.toFixed(1)} (과열 주의)</span>` : (rsiVal <= 32 ? `<span class="up">${rsiVal.toFixed(1)} (과매도 바닥권)</span>` : `<b>${rsiVal.toFixed(1)} (보통)</b>`);

  let brainCrossNote = '';
  if (BRAIN_CTX.cb_count >= 2) {
    brainCrossNote = `<span class="dn">🚨 거시 경보 ${BRAIN_CTX.cb_count}개 — 흔들림 주의 구간</span>`;
  } else if (BRAIN_CTX.cb_count === 1 || BRAIN_CTX.trap_prob >= 40) {
    brainCrossNote = `<span class="neu">⚠️ 통합 두뇌 주의(함정 ${BRAIN_CTX.trap_prob}%) — 지지 확인 우선 자리</span>`;
  } else if (BRAIN_CTX.ace_5d_prob >= 56) {
    brainCrossNote = `<span class="up">☀️ 통합 두뇌 우호(5일상승 ${BRAIN_CTX.ace_5d_prob}%)</span>`;
  } else {
    brainCrossNote = `<span class="muted">🧠 통합 두뇌 참고(5일상승 ${BRAIN_CTX.ace_5d_prob}%)</span>`;
  }
  if (BRAIN_CTX.zbt_state === 'TRIGGERED') {
    brainCrossNote += ` <span class="up">· ⚡ ZBT 강세 초입</span>`;
  } else if (BRAIN_CTX.zbt_state === 'ARMED') {
    brainCrossNote += ` <span class="neu">· ⚡ ZBT 임박 관찰</span>`;
  }

  sumEl.innerHTML = `<span style="display:inline-flex;flex-wrap:wrap;align-items:center;gap:4px 10px;"><span>🤖 <b>AI ${tfInfo.name}(${tfInfo.horizon}) 해설:</b> ${oneLine}</span><span style="white-space:nowrap;">${brainCrossNote}</span></span>`;
  // v3.9.1 Deterministic swing enrichments (#36~37, #70 daily candle, #74 volatility drag 1x/2x/3x)
  const atr14Val = calcATR14(candles, 0.04);
  const alignScoreVal = (typeof calcAlignmentScore === 'function')
    ? calcAlignmentScore(last.close, lastMaSnapshot.ma5, lastMaSnapshot.ma20, lastMaSnapshot.ma60, lastMaSnapshot.ma200)
    : null;
  const candlePatternVal = (typeof detectDailyCandlePattern === 'function')
    ? detectDailyCandlePattern(candles)
    : null;
  let _pfHoldMetaForDrag = null;
  if (typeof pfLastAnalyzed !== 'undefined' && Array.isArray(pfLastAnalyzed)) {
    const _hit = pfLastAnalyzed.find(x => x && !x.error && (x.resolved === ticker || x.ticker === ticker));
    if (_hit) _pfHoldMetaForDrag = { isLev: Boolean(_hit.isLev) };
  }
  const volDragVal = (typeof calcVolatilityDragProfile === 'function')
    ? calcVolatilityDragProfile(ticker, candles, _pfHoldMetaForDrag)
    : null;
  const scenarioProbVal = (typeof calcScenarioProbabilities === 'function')
    ? calcScenarioProbabilities({
        price: last.close,
        atr14: atr14Val,
        align: alignScoreVal,
        rsi14: rsiVal,
        t3Bull,
        aboveT3,
        hNow,
        hPrev,
        brain: BRAIN_CTX,
      })
    : null;
  if (typeof renderChartMarketConditionBar === 'function') renderChartMarketConditionBar();

  // v3.7 Deterministic 3-step swing strip: BIAS -> SETUP -> ACTION + v3.9.1 enrichments
  const stripEl = document.getElementById('chartSwingStrip');
  if (stripEl) {
    const m5 = lastMaSnapshot.ma5, m20 = lastMaSnapshot.ma20, m60 = lastMaSnapshot.ma60;
    const isBullAlign = (m5 != null && m20 != null && m60 != null) ? (m5 >= m20 && m20 >= m60) : (t3Bull && aboveT3);
    const isBearAlign = (m5 != null && m20 != null && m60 != null) ? (m5 < m20 && m20 < m60) : (!t3Bull && !aboveT3);
    const biasTxt = isBullAlign ? '상승 우위' : (isBearAlign ? '하락 경계' : '혼조·중립');
    const biasCls = isBullAlign ? 'tag-up' : (isBearAlign ? 'tag-dn' : 'tag-neu');
    let setupTxt = '방향 탐색';
    if (rsiVal <= 32) setupTxt = '과매도 반등 탐색';
    else if (rsiVal >= 70) setupTxt = '단기 과열·이격 확대';
    else if (isBullAlign && m20 != null && Math.abs((last.close / m20) - 1) <= 0.03) setupTxt = '5·20 정배열 눌림목';
    else if (vRatio >= 1.5 && retPct > 0) setupTxt = `거래량 ${vRatio.toFixed(1)}x 동반 돌파`;
    else if (isBearAlign) setupTxt = '이평 역배열 약세';
    else if (hPrev <= 0 && hNow > 0) setupTxt = 'MACD 0선 상향 전환';
    let actionTxt = '⛅ 애매한 자리 · 지켜보기', actionCls = 'pill';
    if (BRAIN_CTX.cb_count >= 2) { actionTxt = '🚨 거시 경보 · 흔들림 주의'; actionCls = 'tag-dn'; }
    else if (rsiVal >= 70) { actionTxt = '🔥 단기 과열 · 흔들림 주의'; actionCls = 'tag-neu'; }
    else if (rsiVal <= 32) { actionTxt = '🌧️ 과매도 구간 · 지지 확인'; actionCls = 'tag-up'; }
    else if (isBullAlign && hNow >= 0) { actionTxt = '☀️ 흐름 좋음 · 관심 자리'; actionCls = 'tag-up'; }
    else if (isBearAlign) { actionTxt = '🌧️ 하락 압력 · 방어 점검'; actionCls = 'tag-dn'; }
    const bbTag = (showBB && lastBollingerVolRegime)
      ? `<span class="swing-step bb-regime-chip"><b>BB+거래량</b> <span class="${lastBollingerVolRegime.includes('건강한') ? 'tag-up' : (lastBollingerVolRegime.includes('출하') ? 'tag-dn' : 'tag-neu')}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(lastBollingerVolRegime)}</span></span>`
      : '';
    const alignTag = alignScoreVal
      ? `<span class="swing-step" title="단기 ${alignScoreVal.short} / 중기 ${alignScoreVal.mid} / 장기 ${alignScoreVal.long}"><b>정배열</b> <span class="${alignScoreVal.badgeCls}" style="font-size:10.5px;padding:1px 6px;">${alignScoreVal.total}점</span></span>`
      : '';
    const candleTag = candlePatternVal
      ? `<span class="swing-step" title="${escapeHtml(candlePatternVal.plainKr)}"><b>캔들</b> <span class="${candlePatternVal.tone === 'up' ? 'tag-up' : (candlePatternVal.tone === 'dn' ? 'tag-dn' : 'tag-neu')}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(candlePatternVal.name)}</span></span>`
      : '';
    const probTag = scenarioProbVal
      ? `<span class="swing-step prob-pill" title="정량 지표 조합 참고 추정치 (예측 보장 아님)"><b>참고</b> <span class="up">상 ${scenarioProbVal.up}%</span> · <span class="muted">횡 ${scenarioProbVal.flat}%</span> · <span class="dn">하 ${scenarioProbVal.dn}%</span></span>`
      : '';
    const dragTag = volDragVal
      ? `<span class="swing-step" title="${escapeHtml(volDragVal.plainKr)}"><b>드래그(${volDragVal.leverageL}x)</b> <span class="${volDragVal.tone === 'up' ? 'up' : (volDragVal.tone === 'dn' ? 'dn' : 'neu')}" style="font-size:10.8px;">연 ${volDragVal.annualDragPct.toFixed(1)}%</span></span>`
      : '';
    const tsMomVal = (typeof calcTsMomentum6Stage === 'function') ? calcTsMomentum6Stage(candles, 20) : null;
    const tsMomTag = tsMomVal
      ? `<span class="swing-step" title="${escapeHtml(tsMomVal.detail)} (Z=${tsMomVal.zNow} vs 5봉전 ${tsMomVal.zPrev5})"><b>TS모멘텀</b> <span class="${tsMomVal.tone === 'up' ? 'tag-up' : (tsMomVal.tone === 'dn' ? 'tag-dn' : 'tag-neu')}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(tsMomVal.stage)} (${tsMomVal.zNow >= 0 ? '+' : ''}${tsMomVal.zNow})</span></span>`
      : '';
    const isIntra = currentTimeframe === '5m' || currentTimeframe === '15m';
    const avwapVal = (typeof calcAvwapBounce4Stage === 'function') ? calcAvwapBounce4Stage(candles, volumes, 20, isIntra) : null;
    const avwapTag = avwapVal
      ? `<span class="swing-step" title="${escapeHtml(avwapVal.detail)} (AVWAP ${avwapVal.avwap} · ${avwapVal.zDist >= 0 ? '+' : ''}${avwapVal.zDist}σ)"><b>AVWAP</b> <span class="${avwapVal.tone === 'up' ? 'tag-up' : (avwapVal.tone === 'dn' ? 'tag-dn' : 'tag-neu')}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(avwapVal.label)}</span></span>`
      : '';
    const cons3Val = (typeof calcSwing3AxisConsensus === 'function') ? calcSwing3AxisConsensus(candles, volumes, isIntra) : null;
    const cons3Tag = cons3Val
      ? `<span class="swing-step" title="${escapeHtml(cons3Val.tooltip)}"><b>3축합의</b> <span class="${cons3Val.tone === 'up' ? 'tag-up' : (cons3Val.tone === 'dn' ? 'tag-dn' : 'tag-neu')}" style="font-size:10.5px;padding:1px 6px;">${escapeHtml(cons3Val.label)}</span> <span class="muted" style="font-size:10.3px;">(${escapeHtml(cons3Val.detail)})</span></span>`
      : '';
    const tpBtn = scenarioProbVal
      ? `<button type="button" class="tv-icon-btn" style="height:22px;font-size:10.4px;padding:0 7px;border-color:var(--up);color:var(--up);" onclick="applyQuickTpLinesToChart()" title="ATR 기반 참고 손절·TP1·TP2 선을 차트에 바로 긋습니다">TP1·TP2 선 긋기</button>`
      : '';
    stripEl.innerHTML = `<span class="swing-step"><b>추세</b> <span class="${biasCls}" style="font-size:10.5px;padding:1px 6px;">${biasTxt}</span></span><span class="muted">→</span><span class="swing-step"><b>자리</b> ${setupTxt}</span><span class="muted">→</span><span class="swing-step"><b>구간</b> <span class="${actionCls}" style="font-size:10.5px;padding:1px 6px;">${actionTxt}</span></span>${cons3Tag}${tsMomTag}${avwapTag}${candleTag}${probTag}${dragTag}${tpBtn}${bbTag}`;
  }
  // Store deterministic quant snapshot for Stock AI Mentor (shared ATR-14 helper)
  let vpvrPocVal = null;
  if (candles.length >= 10 && volumes && volumes.length) {
    const vSlice = candles.slice(-Math.min(120, candles.length));
    const volSlice = volumes.slice(-vSlice.length);
    let minP = Infinity, maxP = -Infinity;
    vSlice.forEach(b => { if (b.low < minP) minP = b.low; if (b.high > maxP) maxP = b.high; });
    if (maxP > minP) {
      const bins = new Array(28).fill(0);
      const step = (maxP - minP) / 28;
      for (let i = 0; i < vSlice.length; i++) {
        const b = vSlice[i], v = (volSlice[i] && volSlice[i].value) || 0;
        const idx = Math.max(0, Math.min(27, Math.floor((((b.high + b.low + b.close) / 3) - minP) / step)));
        bins[idx] += v;
      }
      let pocI = 0;
      for (let i = 1; i < 28; i++) if (bins[i] > bins[pocI]) pocI = i;
      vpvrPocVal = Number((minP + (pocI + 0.5) * step).toFixed(4));
    }
  }
  const _tsMomSnap = (typeof calcTsMomentum6Stage === 'function') ? calcTsMomentum6Stage(candles, 20) : null;
  const _isIntraSnap = currentTimeframe === '5m' || currentTimeframe === '15m';
  const _avwapSnap = (typeof calcAvwapBounce4Stage === 'function') ? calcAvwapBounce4Stage(candles, volumes, 20, _isIntraSnap) : null;
  const _cons3Snap = (typeof calcSwing3AxisConsensus === 'function') ? calcSwing3AxisConsensus(candles, volumes, _isIntraSnap) : null;
  lastChartSnapshot = {
    ticker,
    tf,
    swing3Axis: _cons3Snap,
    price: Number(last.close),
    retPct: Number(retPct.toFixed(2)),
    tsMomentum: _tsMomSnap,
    avwapBounce: _avwapSnap,
    ma5: lastMaSnapshot.ma5 != null ? Number(lastMaSnapshot.ma5.toFixed(4)) : null,
    ma20: lastMaSnapshot.ma20 != null ? Number(lastMaSnapshot.ma20.toFixed(4)) : null,
    ma60: lastMaSnapshot.ma60 != null ? Number(lastMaSnapshot.ma60.toFixed(4)) : null,
    ma200: lastMaSnapshot.ma200 != null ? Number(lastMaSnapshot.ma200.toFixed(4)) : null,
    rsi14: Number(rsiVal.toFixed(1)),
    macdState,
    t3Trend: t3Bull ? '상승(시안)' : '하락(주황)',
    aboveT3: Boolean(aboveT3),
    volRatio: Number(vRatio.toFixed(2)),
    atr14: Number(atr14Val.toFixed(4)),
    vpvrPoc: vpvrPocVal,
    bollingerVolRegime: lastBollingerVolRegime || '',
    candlePattern: candlePatternVal,
    alignScore: alignScoreVal,
    scenarioProb: scenarioProbVal,
    volDrag: volDragVal,
    srLevels: (cachedAutoSR || []).map(s => ({ kind: s.label || s.kind || '', price: Number(s.price) })).slice(0, 6),
  };
  detEl.innerHTML = `
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">① 캔들(${candlePatternVal ? escapeHtml(candlePatternVal.name) : '-'}) · Adaptive T3</div>
      <div>${tfInfo.barWord} <span class="${retCls}">${retPct >= 0 ? '▲ +' : '▼ '}${Math.abs(retPct).toFixed(2)}%</span> (${candleDesc})</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${candlePatternVal ? escapeHtml(candlePatternVal.plainKr) : ''} T3 추세: <span class="${t3Bull ? 'up' : 'dn'}">${t3Bull ? '상승(시안)' : '하락(주황)'}</span></div>
    </div>
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">② 거래량 · 정배열 체력</div>
      <div>20봉 평균 대비 ${volDesc}${alignScoreVal ? ` · 정배열 <b>${alignScoreVal.total}점</b>` : ''}</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${alignScoreVal ? `단기 ${alignScoreVal.short} · 중기 ${alignScoreVal.mid} · 장기 ${alignScoreVal.long} / ` : ''}${vRatio >= 1.2 ? '자금이 실린 움직임' : '거래 한산 · 흔들림 주의'}</div>
    </div>
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">③ RSI · MACD · 변동성 드래그</div>
      <div>RSI ${rsiDesc} · MACD <span class="${macdCls}">${macdState}</span></div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${volDragVal ? escapeHtml(volDragVal.plainKr) : `${macdHint} (Adaptive Len ${t3Data.lastLen || '-'})`}</div>
    </div>
    <div class="chart-ai-item" style="border-color:rgba(133,134,255,0.28);">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">④ 통합 AI 두뇌 교차 검증 (Gen ${BRAIN_CTX.evo_gen})</div>
      <div>${brainCrossNote}</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">거시: <b>${escapeHtml(BRAIN_CTX.macro_regime)}</b> · 오답보정 ${BRAIN_CTX.confidence_factor_pct}%${BRAIN_CTX.zbt_ema10 != null ? ` · ZBT ${Number(BRAIN_CTX.zbt_ema10).toFixed(3)}` : ''}${(BRAIN_CTX.yen_carry && BRAIN_CTX.yen_carry.score != null) ? ` · 엔캐리 <b>${BRAIN_CTX.yen_carry.score}/100</b> (${escapeHtml(BRAIN_CTX.yen_carry.level_kr || '안정')})` : ''}${(BRAIN_CTX.spx_eps && BRAIN_CTX.spx_eps.pe_ratio != null) ? ` · S&amp;P PER <b>${BRAIN_CTX.spx_eps.pe_ratio}x</b>${BRAIN_CTX.spx_eps.status_kr ? ` (${escapeHtml(BRAIN_CTX.spx_eps.status_kr)})` : ''}` : ''}</div>
      ${(() => {
        const _nf = Array.isArray(BRAIN_CTX.narrative_feed) ? BRAIN_CTX.narrative_feed : [];
        const _uTk = String(ticker || '').toUpperCase();
        const _bTk = _uTk.replace(/\.(KS|KQ)$/i, '');
        const _mHit = _nf.filter(it => Array.isArray(it.tickers) && it.tickers.some(t => t === _uTk || t === _bTk)).slice(0, 1);
        const _pick = _mHit.length ? _mHit[0] : _nf.find(it => it.trust_level === 'official' || it.trust_level === 'consensus');
        if (!_pick) return '';
        const _scope = _mHit.length ? '종목 일치' : '거시 참고';
        const _gCls = _pick.trust_level === 'official' ? 'tag-up' : (_pick.trust_level === 'consensus' ? 'tag-neu' : 'tag-dn');
        const _rum = _pick.trust_level === 'rumor' ? ' (비중 미반영 · 차트 대조 참고)' : '';
        return `<div style="margin-top:4px;padding-top:4px;border-top:1px dashed var(--border);font-size:11px;line-height:1.4;"><b>노이즈게이트 (${_scope}):</b> <span class="${_gCls}" style="font-size:9.8px;padding:0 5px;">${escapeHtml(_pick.trust_label || '참고')}</span> <span class="muted">[${escapeHtml(_pick.channel || _pick.source_type || '피드')} · ${escapeHtml(_pick.timestamp || '최근')}]</span> ${escapeHtml(_pick.title || '')}<span class="muted">${_rum}</span></div>`;
      })()}
    </div>
  `;
}

let _chartLoadSeq = 0;
let myAvgPriceLine = null;
const STOCK_MEMO_STORAGE_KEY = 'qcc_stock_memos_v1';
const _stockSummaryCache = new Map();

function _normMemoTicker(tk) {
  return String(tk || '').trim().toUpperCase();
}

function loadChartStockMemo(sym) {
  const inp = document.getElementById('chartStockMemoInp');
  const saved = document.getElementById('ssMemoSaved');
  if (saved) saved.textContent = '';
  if (!inp) return;
  try {
    const raw = localStorage.getItem(STOCK_MEMO_STORAGE_KEY);
    const map = raw ? JSON.parse(raw) : {};
    const k = _normMemoTicker(sym);
    inp.value = (map && typeof map === 'object' && map[k]) ? String(map[k]) : '';
  } catch (e) {
    inp.value = '';
  }
}

function saveChartStockMemo() {
  const inp = document.getElementById('chartStockMemoInp');
  const saved = document.getElementById('ssMemoSaved');
  const k = _normMemoTicker(currentChartTicker);
  if (!inp || !k) return;
  const txt = inp.value.trim();
  try {
    const raw = localStorage.getItem(STOCK_MEMO_STORAGE_KEY);
    const map = (raw ? JSON.parse(raw) : {}) || {};
    if (txt) map[k] = txt;
    else delete map[k];
    localStorage.setItem(STOCK_MEMO_STORAGE_KEY, JSON.stringify(map));
    if (saved) {
      saved.textContent = txt ? '저장됨' : '삭제됨';
      setTimeout(() => { if (saved) saved.textContent = ''; }, 2000);
    }
  } catch (e) {}
}

function updateChartAvgPriceLine(resolvedSym, lastClose) {
  if (myAvgPriceLine && candleSeries) {
    try { candleSeries.removePriceLine(myAvgPriceLine); } catch (e) {}
    myAvgPriceLine = null;
  }
  const badge = document.getElementById('ssAvgBadge');
  if (badge) { badge.style.display = 'none'; badge.textContent = ''; }
  if (!candleSeries || typeof pfState === 'undefined' || !pfState || !Array.isArray(pfState.holdings)) return;
  const upSym = _normMemoTicker(resolvedSym);
  const bareSym = upSym.replace(/\.(KS|KQ)$/, '');
  const hit = pfState.holdings.find(h => {
    if (!h || !h.ticker) return false;
    const ht = _normMemoTicker(h.ticker);
    return ht === upSym || ht.replace(/\.(KS|KQ)$/, '') === bareSym;
  });
  if (!hit) return;
  const avgPx = Number(hit.avg_price || 0);
  if (!Number.isFinite(avgPx) || avgPx <= 0) return;
  const isKr = upSym.endsWith('.KS') || upSym.endsWith('.KQ');
  const pnlPct = (Number.isFinite(lastClose) && lastClose > 0) ? ((lastClose / avgPx) - 1) * 100 : null;
  const pxStr = isKr ? `${Math.round(avgPx).toLocaleString('ko-KR')}원` : `$${avgPx.toFixed(2)}`;
  const pnlStr = pnlPct != null ? ` (${pnlPct >= 0 ? '+' : ''}${pnlPct.toFixed(1)}%)` : '';
  const lineClr = pnlPct == null ? '#38bdf8' : (pnlPct >= 0 ? '#10b981' : '#f59e0b');
  try {
    myAvgPriceLine = candleSeries.createPriceLine({
      price: avgPx,
      color: lineClr,
      lineWidth: 2,
      lineStyle: 2,
      axisLabelVisible: true,
      title: `내 평단 ${pxStr}${pnlStr}`,
    });
  } catch (e) {}
  if (badge) {
    badge.style.display = 'inline-flex';
    badge.className = 'ss-avg-badge ' + (pnlPct == null ? '' : (pnlPct >= 0 ? 'up' : 'dn'));
    badge.textContent = `내 평단 ${pxStr}${pnlStr}`;
  }
}

function _fmtCapVal(v, currency) {
  if (!Number.isFinite(v) || v <= 0) return '—';
  if (currency === 'KRW') {
    const jo = v / 1e12;
    if (jo >= 1) return `${jo.toFixed(1)}조원`;
    return `${Math.round(v / 1e8).toLocaleString('ko-KR')}억원`;
  }
  if (v >= 1e12) return `$${(v / 1e12).toFixed(2)}T`;
  if (v >= 1e9) return `$${(v / 1e9).toFixed(1)}B`;
  if (v >= 1e6) return `$${(v / 1e6).toFixed(0)}M`;
  return `$${Math.round(v).toLocaleString('en-US')}`;
}

const _FALLBACK_THEME_MAP = {
  '005930': ['반도체·HBM'], '000660': ['반도체·HBM'], '042700': ['반도체·HBM'],
  '267260': ['전력·원전·변압기'], '298040': ['전력·원전·변압기'], '034020': ['전력·원전·변압기'],
  '012450': ['방산·우주항공'], '064350': ['방산·우주항공'], '079550': ['방산·우주항공'],
  '009540': ['조선·해양'], '042660': ['조선·해양'], '010140': ['조선·해양'],
  '005380': ['자동차·로봇'], '000270': ['자동차·로봇'], '277810': ['자동차·로봇'],
  '207940': ['바이오·신약'], '196170': ['바이오·신약'], '068270': ['바이오·신약'],
  '373220': ['2차전지·ESS'], '006400': ['2차전지·ESS'], '247540': ['2차전지·ESS'],
  'NVDA': ['AI·반도체'], 'AMD': ['AI·반도체'], 'AVGO': ['AI·반도체'], 'TSM': ['AI·반도체'], 'SOXX': ['AI·반도체'], 'SOXL': ['AI·반도체'],
  'MSFT': ['빅테크·클라우드'], 'AAPL': ['빅테크·클라우드'], 'GOOGL': ['빅테크·클라우드'], 'AMZN': ['빅테크·클라우드'], 'META': ['빅테크·클라우드'], 'QQQ': ['빅테크·클라우드'],
  'TSLA': ['자율주행·로봇'], 'PLTR': ['AI·국방소프트웨어'], 'LMT': ['미국 방산·우주'], 'RTX': ['미국 방산·우주'],
  'VST': ['AI 전력·원전'], 'CEG': ['AI 전력·원전'], 'LLY': ['글로벌 바이오'], 'XLE': ['에너지·원유'],
};

function _findRelatedThemesForTicker(sym) {
  const up = _normMemoTicker(sym);
  const bare = up.replace(/\.(KS|KQ)$/, '');
  const hits = [];
  if (typeof themeFlowData !== 'undefined' && themeFlowData) {
    const scan = (arr, mkt) => {
      if (!Array.isArray(arr)) return;
      for (const t of arr) {
        const stocks = [...(t.leaders || []), ...(t.laggards || []), ...(t.top_stocks || []), ...(t.stocks || [])];
        if (t.etf) stocks.push(t.etf);
        if (t.ticker) stocks.push(t.ticker);
        const matched = stocks.some(s => {
          const stk = _normMemoTicker(typeof s === 'string' ? s : (s && (s.ticker || s.code || '')));
          return stk && (stk === up || stk.replace(/\.(KS|KQ)$/, '') === bare);
        });
        if (matched && t.name && !hits.some(x => x.name === t.name)) {
          hits.push({ name: String(t.name), market: mkt });
        }
      }
    };
    scan(themeFlowData.kr_themes, 'kr');
    scan(themeFlowData.us_themes, 'us');
  }
  if (!hits.length) {
    const fb = _FALLBACK_THEME_MAP[up] || _FALLBACK_THEME_MAP[bare] || [];
    fb.forEach(n => hits.push({ name: n, market: bare === up ? 'us' : 'kr' }));
  }
  return hits.slice(0, 4);
}

async function loadChartStockSummary(resolvedSym, candles) {
  const grid = document.getElementById('ssGrid');
  const titleEl = document.getElementById('ssTitle');
  if (!grid) return;
  const up = _normMemoTicker(resolvedSym);
  if (titleEl) titleEl.textContent = `📋 ${up} 원스크린 요약`;

  // Fallback 52w range from loaded candles
  const tail = Array.isArray(candles) ? candles.slice(-252) : [];
  let cLow = null, cHigh = null, cNow = null;
  if (tail.length) {
    cLow = Math.min(...tail.map(c => Number(c.low)).filter(Number.isFinite));
    cHigh = Math.max(...tail.map(c => Number(c.high)).filter(Number.isFinite));
    cNow = Number(tail[tail.length - 1].close);
  }

  let data = null;
  const cached = _stockSummaryCache.get(up);
  if (cached && (Date.now() - cached.ts) < 300000) {
    data = cached.data;
  } else if (IS_VERCEL || LIVE_RELAY_BASE) {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    try {
      const r = await fetch(`${base}/api/chart?action=summary&ticker=${encodeURIComponent(up)}`);
      if (r.ok) {
        data = await r.json();
        _stockSummaryCache.set(up, { ts: Date.now(), data });
      }
    } catch (e) {}
  }

  const cur = (data && data.currency) || ((up.endsWith('.KS') || up.endsWith('.KQ')) ? 'KRW' : 'USD');
  const lo52 = (data && Number.isFinite(data.fiftyTwoWeekLow)) ? data.fiftyTwoWeekLow : cLow;
  const hi52 = (data && Number.isFinite(data.fiftyTwoWeekHigh)) ? data.fiftyTwoWeekHigh : cHigh;
  const nowPx = (data && Number.isFinite(data.regularMarketPrice)) ? data.regularMarketPrice : cNow;
  let pos52 = null;
  if (Number.isFinite(lo52) && Number.isFinite(hi52) && hi52 > lo52 && Number.isFinite(nowPx)) {
    pos52 = Math.max(0, Math.min(100, ((nowPx - lo52) / (hi52 - lo52)) * 100));
  }
  const fmtPx = (v) => !Number.isFinite(v) ? '—' : (cur === 'KRW' ? Math.round(v).toLocaleString('ko-KR') : v.toFixed(2));
  const capStr = data ? _fmtCapVal(data.marketCap, cur) : null;
  const valItems = [];
  if (capStr && capStr !== '—') valItems.push(`<span>시총 <b>${capStr}</b></span>`);
  if (data && Number.isFinite(data.trailingPE) && data.trailingPE > 0) {
    valItems.push(`<span title="Yahoo Finance 직전 12개월 실적 기준(Trailing PER)">PER <b>${data.trailingPE.toFixed(1)}x</b></span>`);
  } else if (data && Number.isFinite(data.forwardPE) && data.forwardPE > 0) {
    valItems.push(`<span title="Yahoo Finance 추정 선행 PER (실적 기준 PER 미제공)">선행PER <b>${data.forwardPE.toFixed(1)}x</b></span>`);
  }
  if (data && Number.isFinite(data.priceToBook) && data.priceToBook > 0) {
    valItems.push(`<span title="Yahoo Finance PBR">PBR <b>${data.priceToBook.toFixed(2)}x</b></span>`);
  }
  if (data && Number.isFinite(data.returnOnEquity)) {
    valItems.push(`<span title="Yahoo Finance 자기자본이익률(ROE)">ROE <b>${(data.returnOnEquity * 100).toFixed(1)}%</b></span>`);
  }
  if (data && Number.isFinite(data.dividendYield) && data.dividendYield > 0) {
    valItems.push(`<span title="Yahoo Finance 직전 연간 배당수익률">배당 <b>${(data.dividendYield * 100).toFixed(2)}%</b></span>`);
  }
  const isEtf = data && String(data.quoteType || '').toUpperCase() === 'ETF';
  const valRowHtml = valItems.length
    ? valItems.join('')
    : `<span class="muted">${isEtf ? 'ETF · 지수 추종 상품' : 'Yahoo 밸류 지표 미제공'}</span>`;

  // Quarterly revenue & net income mini bars (honest netIncome, zero fake operatingIncome)
  const qList = (data && Array.isArray(data.quarterly)) ? data.quarterly : [];
  let qHtml = '';
  if (qList.length > 0) {
    const maxRev = Math.max(...qList.map(q => Math.abs(Number(q.revenue || 0))), 1);
    const bars = qList.map(q => {
      const rPct = Math.max(8, Math.round((Math.abs(Number(q.revenue || 0)) / maxRev) * 100));
      const nVal = Number(q.netIncome);
      const nPct = Number.isFinite(nVal) ? Math.max(6, Math.round((Math.abs(nVal) / maxRev) * 100)) : 0;
      const nCls = Number.isFinite(nVal) && nVal < 0 ? 'dn' : 'up';
      const tip = `${q.date} 매출 ${_fmtCapVal(q.revenue, cur)} · 순이익 ${Number.isFinite(nVal) ? _fmtCapVal(Math.abs(nVal), cur) + (nVal < 0 ? ' 적자' : '') : '미제공'}`;
      const lbl = String(q.date || '').replace(/^20/, '').replace('20', '');
      return `<div class="ss-q-col" title="${tip}"><div class="ss-q-pair"><span class="ss-bar-rev" style="height:${rPct}%;"></span><span class="ss-bar-op ${nCls}" style="height:${nPct}%;"></span></div><span class="ss-q-lbl">${lbl}</span></div>`;
    }).join('');
    qHtml = `<div class="ss-box"><div class="ss-k">분기 매출·순이익 <span class="muted" style="font-weight:400;">(최근 ${qList.length}Q · Yahoo)</span></div><div class="ss-q-bars">${bars}</div></div>`;
  } else {
    qHtml = `<div class="ss-box"><div class="ss-k">분기 실적</div><div class="muted" style="font-size:11px;margin-top:4px;">${isEtf ? 'ETF · 지수 상품 (기업 재무제표 해당 없음)' : '공식 분기 재무 데이터 미제공'}</div></div>`;
  }

  // Related themes
  const relThemes = _findRelatedThemesForTicker(up);
  const themeChips = relThemes.length
    ? relThemes.map(t => `<button type="button" class="theme-chip" style="padding:1px 7px;font-size:10.5px;" onclick="switchTab('part5')">${t.name}</button>`).join(' ')
    : '<span class="muted" style="font-size:11px;">매칭 테마 없음</span>';

  grid.innerHTML = `
    <div class="ss-box">
      <div class="ss-k">시가총액 · 핵심 밸류 <span class="muted" style="font-weight:400;">(Yahoo 기준)</span></div>
      <div class="ss-v-row">${valRowHtml}</div>
    </div>
    <div class="ss-box">
      <div class="ss-k">52주 가격 위치 ${pos52 != null ? `<b style="color:var(--primary);">${pos52.toFixed(0)}%</b>` : ''}</div>
      <div class="ss-52w-wrap">
        <span class="muted">${fmtPx(lo52)}</span>
        <div class="ss-52w-track"><span class="ss-52w-dot" style="left:${pos52 != null ? pos52.toFixed(1) : 50}%;"></span></div>
        <span class="muted">${fmtPx(hi52)}</span>
      </div>
    </div>
    ${qHtml}
    <div class="ss-box">
      <div class="ss-k">관련 테마</div>
      <div style="display:flex;gap:4px;flex-wrap:wrap;margin-top:4px;">${themeChips}</div>
    </div>
  `;
}

async function loadChart(ticker, btnEl, keepScroll = false, isAutoInit = false) {
  // v5.7.4: While inside 2-Stock Duel tab, clicking a top ticker button keeps Left(A) fixed and fills Right(B)
  const _cmpPane = document.getElementById('chartSubCompare');
  if (btnEl && _cmpPane && _cmpPane.style.display !== 'none' && typeof applyTopTickerInCompare === 'function') {
    document.querySelectorAll('#chartBtns button').forEach(b => b.classList.remove('active'));
    btnEl.classList.add('active');
    applyTopTickerInCompare(ticker);
    return;
  }
  if (!isAutoInit) window._userPickedChart = true;
  if (!chart) initChart();
  const reqId = ++_chartLoadSeq;
  currentChartTicker = ticker;
  const _preSym = document.getElementById('tvSymInput');
  if (_preSym) _preSym.value = ticker;
  if (typeof syncChartSubInputs === 'function') syncChartSubInputs(ticker);
  if (btnEl) {
    document.querySelectorAll('#chartBtns button').forEach(b => b.classList.remove('active'));
    btnEl.classList.add('active');
  } else {
    const _upTk = String(ticker || '').toUpperCase();
    document.querySelectorAll('#chartBtns button').forEach(b => {
      const oc = String(b.getAttribute('onclick') || '');
      const m = oc.match(/loadChart\(['"]([^'"]+)['"]/);
      b.classList.toggle('active', Boolean(m && m[1].toUpperCase() === _upTk));
    });
  }
  const tfMeta = {
    '5m': { label: '5분봉 (5일 · VWAP)', range: '5d', interval: '5m', intraday: true },
    '15m': { label: '15분봉 (5일 · VWAP)', range: '5d', interval: '15m', intraday: true },
    '1d': { label: '일봉 (2년)', range: '2y', interval: '1d', intraday: false },
    '1wk': { label: '주봉 (5년)', range: '5y', interval: '1wk', intraday: false },
    '1mo': { label: '월봉 (장기)', range: 'max', interval: '1mo', intraday: false },
  }[currentTimeframe] || { label: '일봉 (2년)', range: '2y', interval: '1d', intraday: false };
  document.getElementById('chartTitle').textContent = `📊 ${ticker} ${tfMeta.label} 캔들차트`;
  document.getElementById('chartStatus').textContent = '⏳ 차트 불러오는 중...';
  try {
    let d = null;
    if (IS_VERCEL || LIVE_RELAY_BASE) {
      const live = await fetchLiveYahooChart(ticker, tfMeta.range, tfMeta.interval);
      if (reqId !== _chartLoadSeq) return;
      if (live) d = parseYahooToChartData(live.res, live.resolvedTicker, !!tfMeta.intraday);
    }
    if (!d && !tfMeta.intraday && IS_LOCAL_SERVER) {
      const r = await fetch(`${API_BASE}/api/ohlcv?ticker=${encodeURIComponent(ticker)}`);
      if (reqId !== _chartLoadSeq) return;
      if (r.ok) d = await r.json();
    }
    if (!d && !tfMeta.intraday) {
      const r = await fetch(`static_api/ohlcv_${encodeURIComponent(ticker)}.json`);
      if (reqId !== _chartLoadSeq) return;
      if (!r.ok) throw new Error('HTTP ' + r.status);
      d = await r.json();
    }
    if (reqId !== _chartLoadSeq) return;
    if (!d) throw new Error('분봉 데이터를 불러오지 못했습니다. (장외 시간 또는 지원 불가 티커)');
    if (d.error) throw new Error(d.error);

    let candles = d.candles, volumes = d.volumes;
    if (!tfMeta.intraday && currentTimeframe !== '1d' && candles.length > 60) {
      const d0 = new Date(candles[0].time), d1 = new Date(candles[1].time);
      const dayGap = (d1 - d0) / 86400000;
      if (dayGap <= 4) {
        const agg = aggregateCandles(candles, volumes, currentTimeframe);
        candles = agg.candles;
        volumes = agg.volumes;
      }
    }
    const tsOpts = { timeScale: { timeVisible: !!tfMeta.intraday, secondsVisible: false } };
    if (chart) chart.applyOptions(tsOpts);
    if (rsiChart) rsiChart.applyOptions(tsOpts);
    if (macdChart) macdChart.applyOptions(tsOpts);
    const ma5 = calcMA(candles, 5);
    const ma20 = calcMA(candles, 20);
    const ma60 = calcMA(candles, 60);
    const ma200 = calcMA(candles, 200);
    const lastMa = (arr) => (arr && arr.length && arr[arr.length - 1].value != null) ? Number(arr[arr.length - 1].value) : null;
    lastMaSnapshot = { ma5: lastMa(ma5), ma20: lastMa(ma20), ma60: lastMa(ma60), ma200: lastMa(ma200) };
    const rsiData = calcRSISeries(candles, 14);
    const macdData = calcMACDSeries(candles, 12, 26, 9);
    const t3Data = calcRSIAdaptiveT3(candles, 14, 5, 50, 0.7, 100);

    lastLoadedCandles = candles;
    lastLoadedVolumes = volumes || [];
    cachedAutoSR = computeAutoSRLevels(candles);
    lastLoadedT3Map = new Map(t3Data.main.map(x => [x.time, x.value]));
    lastLoadedT3Markers = t3Data.markers || [];
    candleTimeToIdx = new Map(candles.map((c, i) => [c.time, i]));
    candleSeries.setData(candles);
    volSeries.setData(volumes);
    if (ma5Series) ma5Series.setData(ma5);
    ma20Series.setData(ma20);
    ma60Series.setData(ma60);
    ma200Series.setData(ma200);
    const bbData = computeBollingerData(candles, 20, 2.0);
    if (bbUpperSeries) bbUpperSeries.setData(bbData.upper);
    if (bbMidSeries) bbMidSeries.setData(bbData.mid);
    if (bbLowerSeries) bbLowerSeries.setData(bbData.lower);
    lastBollingerVolRegime = classifyBollingerVolRegime(candles, volumes, bbData.mid);
    [bbUpperSeries, bbMidSeries, bbLowerSeries].forEach(s => { if (s) s.applyOptions({ visible: showBB }); });
    const avBand = (typeof computeAvwapBandSeries === 'function') ? computeAvwapBandSeries(candles, volumes, 20, !!tfMeta.intraday) : { mid: [], upper: [], lower: [] };
    if (avwapMidSeries) avwapMidSeries.setData(avBand.mid);
    if (avwapUpperSeries) avwapUpperSeries.setData(avBand.upper);
    if (avwapLowerSeries) avwapLowerSeries.setData(avBand.lower);
    const avVisible = tfMeta.intraday ? true : showAvwap;
    [avwapMidSeries, avwapUpperSeries, avwapLowerSeries].forEach(s => { if (s) s.applyOptions({ visible: avVisible }); });
    const btnAv = document.getElementById('btnToggleAvwap');
    if (btnAv) {
      btnAv.classList.toggle('active', avVisible);
      btnAv.textContent = tfMeta.intraday ? 'VWAP' : 'AVWAP';
    }
    if (t3MainSeries) {
      t3MainSeries.setData(t3Data.main);
      t3MainSeries.setMarkers((showT3Lines && !cleanSwingMode) ? lastLoadedT3Markers : []);
      t3SigSeries.setData(t3Data.sig);
      if (t3CloudSeries) t3CloudSeries.setData(t3Data.upper);
      t3LowerSeries.setData(t3Data.lower);
    }
    applyCleanSwingVisuals(false);
    const symInp = document.getElementById('tvSymInput');
    if (symInp) symInp.value = d.ticker || ticker;
    document.querySelectorAll('.tv-wl-item').forEach(el => el.classList.toggle('active', el.dataset.ticker === (d.ticker || ticker)));
    const hud = document.getElementById('chartHud');
    if (hud && candles.length) {
      const lb0 = candles[candles.length - 1];
      const chg0 = lb0.open ? ((lb0.close - lb0.open) / lb0.open) * 100 : 0;
      const cls0 = chg0 >= 0 ? 'up' : 'dn';
      const t3v0 = lastLoadedT3Map.get(lb0.time);
      hud.innerHTML = `<b>${d.ticker}</b> <span class="muted">${lb0.time}</span> &nbsp; 시 <b>${lb0.open}</b> 고 <b>${lb0.high}</b> 저 <b>${lb0.low}</b> 종 <span class="${cls0}">${lb0.close} (${chg0 >= 0 ? '+' : ''}${chg0.toFixed(2)}%)</span>${t3v0 != null ? ` &nbsp;·&nbsp; <span style="color:#21b8f3;">T3 ${t3v0}</span>` : ''}`;
      const t3lv = document.getElementById('t3LegVal');
      if (t3lv) t3lv.textContent = t3v0 != null ? String(t3v0) : '-';
      updateTvSelectedCard(d.ticker || ticker, candles, volumes, rsiData, t3Data);
    }
    const lb = document.getElementById('t3LenBadge');
    const lVal = t3Data.lastLen != null ? t3Data.lastLen : '-';
    if (lb) lb.textContent = `Len: ${lVal}`;
    const fl = document.getElementById('t3FloatLen');
    if (fl) fl.textContent = String(lVal);
    if (rsiSeries) rsiSeries.setData(rsiData);
    if (macdLineSeries && macdSigSeries && macdHistSeries) {
      macdLineSeries.setData(macdData.macd);
      macdSigSeries.setData(macdData.signal);
      macdHistSeries.setData(macdData.hist);
      const ml = document.getElementById('macdLbl');
      if (ml) ml.innerHTML = `📊 <b>MACD(12, 26, 9)</b> · <span style="color:#26a69a;">■가속</span> <span style="color:#b2dfdb;">■둔화</span> / <span style="color:#ff5252;">■하락가속</span> <span style="color:#ffcdd2;">■하락소진</span> ${macdData.alertTxt || ''}`;
    }
    updateChartAICommentary(d.ticker || ticker, currentTimeframe, candles, volumes, rsiData, macdData, t3Data);
    chart.timeScale().fitContent();
    const vr = chart.timeScale().getVisibleLogicalRange();
    if (vr) {
      if (rsiChart) rsiChart.timeScale().setVisibleLogicalRange(vr);
      if (macdChart) macdChart.timeScale().setVisibleLogicalRange(vr);
    }
    activeDrawDraft = null;
    selectedDrawingId = null;
    updateDrawSelectionBar();
    updateDrawSyncBadge();
    requestDrawRender();
    refreshAllCompareOverlays();
    document.getElementById('chartStatus').textContent = `✅ ${d.ticker} ${tfMeta.label} (${candles.length}봉)`;
    updateRadarStepperUI();
    const resolvedSym = d.ticker || ticker;
    const lastClosePx = candles.length ? Number(candles[candles.length - 1].close) : null;
    updateChartAvgPriceLine(resolvedSym, lastClosePx);
    loadChartStockMemo(resolvedSym);
    loadChartStockSummary(resolvedSym, candles);
    if (lastMentorTicker !== resolvedSym) {
      lastMentorTicker = resolvedSym;
      const mOut = document.getElementById('chartMentorOut');
      if (mOut) { mOut.style.display = 'none'; mOut.innerHTML = ''; }
      const mInp = document.getElementById('mentorThesisInp');
      if (mInp && typeof pfState !== 'undefined' && Array.isArray(pfState.holdings)) {
        const pfHit = pfState.holdings.find(h => h && (h.ticker === resolvedSym || h.ticker === ticker));
        mInp.value = pfHit && pfHit.thesis ? String(pfHit.thesis) : '';
      }
    }
    if (pendingOpenMentorTicker && (pendingOpenMentorTicker === resolvedSym || pendingOpenMentorTicker === ticker)) {
      pendingOpenMentorTicker = '';
      setTimeout(() => {
        const box = document.getElementById('chartMentorBox');
        if (box) box.scrollIntoView({ behavior: 'smooth', block: 'center' });
        requestChartSwingMentor(true);
      }, 120);
    }
    if (!btnEl && !keepScroll) document.getElementById('chartContainer').scrollIntoView({ behavior: 'smooth', block: 'center' });
  } catch (err) {
    document.getElementById('chartStatus').innerHTML = IS_LOCAL_SERVER || IS_VERCEL || LIVE_RELAY_BASE
      ? '<span style="color:#ef5350;">⚠️ 해당 티커의 차트 데이터를 찾지 못했습니다. 티커 철자를 확인해 주세요.</span>'
      : '<span style="color:#e5a93c;">ℹ️ 정적 공유 모드에서는 기본 26종목 차트가 지원됩니다.</span>';
  }
}

