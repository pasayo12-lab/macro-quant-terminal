// --- 1. INTERACTIVE TRADINGVIEW PRO CHART (DARK PRO + 4-COLOR MACD + RSI-ADAPTIVE T3) ---
let chart = null, candleSeries = null, volSeries = null, ma5Series = null, ma20Series = null, ma60Series = null, ma200Series = null;
let bbUpperSeries = null, bbMidSeries = null, bbLowerSeries = null;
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
    rightPriceScale: { borderColor: ct.rightPriceScale.borderColor, minimumWidth: 72, scaleMargins: { top: 0.08, bottom: 0.26 } },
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
  ma5Series = chart.addLineSeries({ title: 'MA5', color: '#e2e8f0', lineWidth: 1, priceLineVisible: false, lastValueVisible: false, visible: false });
  ma20Series = chart.addLineSeries({ title: 'MA20', color: '#e2b93b', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: true, visible: showMaLines });
  ma60Series = chart.addLineSeries({ title: 'MA60', color: '#5b9bd5', lineWidth: 1.4, priceLineVisible: false, lastValueVisible: true, visible: showMaLines });
  ma200Series = chart.addLineSeries({ title: 'MA200', color: '#d96b83', lineWidth: 1.8, priceLineVisible: false, lastValueVisible: true, visible: showMaLines });
  // v3.8 Bollinger Bands (20, 2σ) — #5 healthy pullback / selloff / weak bounce filter
  bbUpperSeries = chart.addLineSeries({ title: 'BB+', color: 'rgba(148,163,184,0.65)', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, visible: showBB });
  bbMidSeries = chart.addLineSeries({ title: 'BB20', color: 'rgba(250,204,21,0.55)', lineWidth: 1, lineStyle: 1, priceLineVisible: false, lastValueVisible: false, visible: showBB });
  bbLowerSeries = chart.addLineSeries({ title: 'BB-', color: 'rgba(148,163,184,0.65)', lineWidth: 1, lineStyle: 2, priceLineVisible: false, lastValueVisible: false, visible: showBB });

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
}

function syncTimeAxisVisibility() {
  if (chart) chart.timeScale().applyOptions({ visible: !showRsiPane && !showMacdPane });
  if (rsiChart) rsiChart.timeScale().applyOptions({ visible: showRsiPane && !showMacdPane });
  if (macdChart) macdChart.timeScale().applyOptions({ visible: showMacdPane });
}

function resizeAllCharts() {
  const c = document.getElementById('chartContainer');
  if (!c || c.clientWidth <= 0) return;
  const w = c.clientWidth;
  if (chart) chart.applyOptions({ width: w, height: c.clientHeight || 530 });
  const rEl = document.getElementById('rsiContainer');
  if (rsiChart && rEl && showRsiPane) rsiChart.applyOptions({ width: w, height: rEl.clientHeight || 115 });
  const mEl = document.getElementById('macdContainer');
  if (macdChart && mEl && showMacdPane) macdChart.applyOptions({ width: w, height: mEl.clientHeight || 142 });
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
    if (ma20Series) ma20Series.applyOptions({ visible: showMaLines, lineWidth: 1.4, lastValueVisible: showMaLines });
    if (ma60Series) ma60Series.applyOptions({ visible: showMaLines, lineWidth: 1.4, lastValueVisible: showMaLines });
    if (ma200Series) ma200Series.applyOptions({ visible: showMaLines, lineWidth: 1.8, lastValueVisible: showMaLines });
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
    const tpBtn = scenarioProbVal
      ? `<button type="button" class="tv-icon-btn" style="height:22px;font-size:10.4px;padding:0 7px;border-color:var(--up);color:var(--up);" onclick="applyQuickTpLinesToChart()" title="ATR 기반 참고 손절·TP1·TP2 선을 차트에 바로 긋습니다">📐 TP1·TP2 선 긋기</button>`
      : '';
    stripEl.innerHTML = `<span class="swing-step"><b>BIAS</b> <span class="${biasCls}" style="font-size:10.5px;padding:1px 6px;">${biasTxt}</span></span><span class="muted">→</span><span class="swing-step"><b>SETUP</b> ${setupTxt}</span><span class="muted">→</span><span class="swing-step"><b>ACTION</b> <span class="${actionCls}" style="font-size:10.5px;padding:1px 6px;">${actionTxt}</span></span>${alignTag}${candleTag}${probTag}${dragTag}${tpBtn}${bbTag}`;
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
  lastChartSnapshot = {
    ticker,
    tf,
    price: Number(last.close),
    retPct: Number(retPct.toFixed(2)),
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
      <div>${tfInfo.barWord} <span class="${retCls}">${retPct >= 0 ? '▲ +' : '▼ '}${retPct.toFixed(2)}%</span> (${candleDesc})</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${candlePatternVal ? escapeHtml(candlePatternVal.plainKr) : ''} T3 추세: <span class="${t3Bull ? 'up' : 'dn'}">${t3Bull ? '상승(시안)' : '하락(주황)'}</span></div>
    </div>
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">② 거래량 · 정배열 체력</div>
      <div>20봉 평균 대비 ${volDesc}${alignScoreVal ? ` · 정배열 <b>${alignScoreVal.total}점</b>` : ''}</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${alignScoreVal ? `단기 ${alignScoreVal.short} · 중기 ${alignScoreVal.mid} · 장기 ${alignScoreVal.long} / ` : ''}${vRatio >= 1.2 ? '자금이 실린 움직임' : '거래 한산 · 흔들림 주의'}</div>
    </div>
    <div class="chart-ai-item">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">③ RSI · MACD · 변동성 드래그(#74)</div>
      <div>RSI ${rsiDesc} · MACD <span class="${macdCls}">${macdState}</span></div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">${volDragVal ? escapeHtml(volDragVal.plainKr) : `${macdHint} (Adaptive Len ${t3Data.lastLen || '-'})`}</div>
    </div>
    <div class="chart-ai-item" style="border-color:rgba(133,134,255,0.28);">
      <div style="font-weight:700;color:var(--text);margin-bottom:3px;">④ 통합 AI 두뇌 교차 검증 (Gen ${BRAIN_CTX.evo_gen})</div>
      <div>${brainCrossNote}</div>
      <div class="muted" style="font-size:11.5px;margin-top:2px;">거시: <b>${escapeHtml(BRAIN_CTX.macro_regime)}</b> · 오답보정 ${BRAIN_CTX.confidence_factor_pct}%${BRAIN_CTX.zbt_ema10 != null ? ` · ZBT ${Number(BRAIN_CTX.zbt_ema10).toFixed(3)}` : ''}</div>
    </div>
  `;
}

async function loadChart(ticker, btnEl, keepScroll = false) {
  if (!chart) initChart();
  currentChartTicker = ticker;
  if (btnEl) {
    document.querySelectorAll('#chartBtns button').forEach(b => b.classList.remove('active'));
    btnEl.classList.add('active');
  }
  const tfMeta = {
    '1d': { label: '일봉 (2년)', range: '2y', interval: '1d' },
    '1wk': { label: '주봉 (5년)', range: '5y', interval: '1wk' },
    '1mo': { label: '월봉 (장기)', range: 'max', interval: '1mo' },
  }[currentTimeframe] || { label: '일봉 (2년)', range: '2y', interval: '1d' };
  document.getElementById('chartTitle').textContent = `📊 ${ticker} ${tfMeta.label} 캔들차트`;
  document.getElementById('chartStatus').textContent = '⏳ 차트 불러오는 중...';
  try {
    let d = null;
    if (IS_VERCEL || LIVE_RELAY_BASE) {
      const live = await fetchLiveYahooChart(ticker, tfMeta.range, tfMeta.interval);
      if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
    }
    if (!d && IS_LOCAL_SERVER) {
      const r = await fetch(`${API_BASE}/api/ohlcv?ticker=${encodeURIComponent(ticker)}`);
      if (r.ok) d = await r.json();
    }
    if (!d) {
      const r = await fetch(`static_api/ohlcv_${encodeURIComponent(ticker)}.json`);
      if (!r.ok) throw new Error('HTTP ' + r.status);
      d = await r.json();
    }
    if (d.error) throw new Error(d.error);

    let candles = d.candles, volumes = d.volumes;
    if (currentTimeframe !== '1d' && candles.length > 60) {
      const d0 = new Date(candles[0].time), d1 = new Date(candles[1].time);
      const dayGap = (d1 - d0) / 86400000;
      if (dayGap <= 4) {
        const agg = aggregateCandles(candles, volumes, currentTimeframe);
        candles = agg.candles;
        volumes = agg.volumes;
      }
    }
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

// --- 1B. PATCH v3.2 TRADINGVIEW PRO DRAWING ENGINE + COMPARE OVERLAYS + SUPABASE SYNC ---
const DRAW_STORAGE_KEY = 'qcc_chart_drawings_v1';
const DRAW_PALETTE = ['#21b8f3', '#facc15', '#26a69a', '#ef5350', '#a855f7', '#e8edf5'];
const CMP_PALETTE = ['#f59e0b', '#a855f7', '#10b981', '#ec4899', '#38bdf8'];
const FIB_LEVELS = [
  { r: 0, col: '#94a3b8', fill: 'rgba(148,163,184,0.06)' },
  { r: 0.236, col: '#ef5350', fill: 'rgba(239,83,80,0.06)' },
  { r: 0.382, col: '#f59e0b', fill: 'rgba(245,158,11,0.07)' },
  { r: 0.5, col: '#26a69a', fill: 'rgba(38,166,154,0.08)' },
  { r: 0.618, col: '#21b8f3', fill: 'rgba(33,184,243,0.09)' },
  { r: 0.786, col: '#6365ff', fill: 'rgba(99,101,255,0.07)' },
  { r: 1, col: '#94a3b8', fill: 'rgba(148,163,184,0.04)' },
];
const DRAW_TOOL_NAMES = {
  select: '선택', trend: '추세선', ray: '연장선', hline: '수평선',
  fib: '피보나치', rect: '박스', text: '메모', measure: '측정자', rr: '1:2 손익비'
};

let candleTimeToIdx = new Map();
let allDrawingsMap = {};
try {
  const parsedDraw = JSON.parse(localStorage.getItem(DRAW_STORAGE_KEY) || '{}');
  if (parsedDraw && typeof parsedDraw === 'object') allDrawingsMap = parsedDraw;
} catch (e) {}
let drawUndoStack = {};
let drawRedoStack = {};
let drawTool = 'select';
let drawColorIdx = 0;
let drawColor = DRAW_PALETTE[0];
let magnetEnabled = localStorage.getItem('qcc_draw_magnet') !== '0';
let drawingsVisible = true;
let activeDrawDraft = null;
let selectedDrawingId = null;
let drawHoverCoord = null;
let drawHoverPoint = null;
let drawHoverSnap = false;
let draggingHandle = null; // { id, part: 'p1'|'p2' }
let drawRafId = null;
let drawCloudTimer = null;
let drawEngineInitialized = false;
let compareSeriesMap = new Map();

function getDrawKey(tk = currentChartTicker, tf = currentTimeframe) { return `${tk}__${tf}`; }
function getDrawingsForKey(key = getDrawKey()) {
  if (!Array.isArray(allDrawingsMap[key])) allDrawingsMap[key] = [];
  return allDrawingsMap[key];
}
function formatChartPrice(p) {
  if (p == null || !isFinite(p)) return '';
  if (String(currentChartTicker).endsWith('.KS') || String(currentChartTicker).endsWith('.KQ')) {
    return Math.round(p).toLocaleString('ko-KR');
  }
  return Math.abs(p) < 2 ? p.toFixed(4) : p.toFixed(2);
}
function hexToRgba(hex, alpha) {
  const h = String(hex || '#21b8f3').replace('#', '');
  const full = h.length === 3 ? h.split('').map(x => x + x).join('') : h;
  const n = parseInt(full, 16);
  const r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
  return `rgba(${r},${g},${b},${alpha})`;
}

function pushUndoSnapshot(key) {
  if (!drawUndoStack[key]) drawUndoStack[key] = [];
  drawUndoStack[key].push(JSON.stringify(getDrawingsForKey(key)));
  if (drawUndoStack[key].length > 30) drawUndoStack[key].shift();
  drawRedoStack[key] = [];
}

function updateDrawSyncBadge(statusOverride) {
  const badge = document.getElementById('drawSyncBadge');
  if (!badge) return;
  const cnt = getDrawingsForKey().length;
  const cntTxt = cnt > 0 ? ` (${cnt}개)` : '';
  if (statusOverride) {
    badge.innerHTML = statusOverride;
    return;
  }
  if (sbClient && sbUser) {
    badge.innerHTML = `☁️ <span class="up">클라우드 동기화</span>${cntTxt}`;
  } else {
    badge.innerHTML = `💾 로컬 저장${cntTxt}`;
  }
}

function saveDrawingsForKey(key = getDrawKey()) {
  try { localStorage.setItem(DRAW_STORAGE_KEY, JSON.stringify(allDrawingsMap)); } catch (e) {}
  updateDrawSyncBadge();
  if (sbClient && sbUser) {
    const [symbol, timeframe] = key.split('__');
    const payload = getDrawingsForKey(key);
    clearTimeout(drawCloudTimer);
    drawCloudTimer = setTimeout(async () => {
      try {
        const { error } = await sbClient.from('user_chart_drawings').upsert({
          user_id: sbUser.id,
          symbol,
          timeframe,
          drawings: payload,
          updated_at: new Date().toISOString(),
        }, { onConflict: 'user_id,symbol,timeframe' });
        if (!error) updateDrawSyncBadge(`☁️ <span class="up">클라우드 저장됨</span>${payload.length ? ` (${payload.length}개)` : ''}`);
        else updateDrawSyncBadge('⚠️ 동기화 지연 (로컬 보관)');
      } catch (e) {
        updateDrawSyncBadge('⚠️ 동기화 지연 (로컬 보관)');
      }
    }, 450);
  }
}

async function syncDrawingsFromSupabase() {
  if (!sbClient || !sbUser) { updateDrawSyncBadge(); return; }
  try {
    const { data, error } = await sbClient
      .from('user_chart_drawings')
      .select('symbol, timeframe, drawings')
      .eq('user_id', sbUser.id);
    if (error) return;
    const cloudKeys = new Set();
    if (Array.isArray(data)) {
      data.forEach(row => {
        const k = `${row.symbol}__${row.timeframe}`;
        cloudKeys.add(k);
        if (Array.isArray(row.drawings)) allDrawingsMap[k] = row.drawings;
      });
    }
    // Upload local-only drawings created before login so nothing is lost
    const localUpserts = [];
    Object.keys(allDrawingsMap).forEach(k => {
      if (!cloudKeys.has(k) && Array.isArray(allDrawingsMap[k]) && allDrawingsMap[k].length > 0) {
        const [symbol, timeframe] = k.split('__');
        if (symbol && timeframe) {
          localUpserts.push({
            user_id: sbUser.id,
            symbol,
            timeframe,
            drawings: allDrawingsMap[k],
            updated_at: new Date().toISOString(),
          });
        }
      }
    });
    if (localUpserts.length > 0) {
      await sbClient.from('user_chart_drawings').upsert(localUpserts, { onConflict: 'user_id,symbol,timeframe' });
    }
    try { localStorage.setItem(DRAW_STORAGE_KEY, JSON.stringify(allDrawingsMap)); } catch (e) {}
    updateDrawSyncBadge();
    requestDrawRender();
    renderRrReviewBoard(false);
  } catch (e) {}
}

function setDrawTool(tool) {
  drawTool = tool;
  activeDrawDraft = null;
  document.querySelectorAll('#drawRail [data-tool]').forEach(b => b.classList.toggle('active', b.dataset.tool === tool));
  const cv = document.getElementById('drawCanvas');
  if (cv) {
    cv.classList.toggle('drawing-active', tool !== 'select');
    if (tool !== 'select') cv.classList.remove('hover-handle');
  }
  if (tool !== 'select') {
    selectedDrawingId = null;
    updateDrawSelectionBar();
  }
  requestDrawRender();
}

function cycleDrawColor() {
  drawColorIdx = (drawColorIdx + 1) % DRAW_PALETTE.length;
  drawColor = DRAW_PALETTE[drawColorIdx];
  const dot = document.getElementById('drawColorDot');
  if (dot) dot.style.background = drawColor;
  if (selectedDrawingId) recolorSelectedDrawing(drawColor);
}

function toggleMagnetMode() {
  magnetEnabled = !magnetEnabled;
  try { localStorage.setItem('qcc_draw_magnet', magnetEnabled ? '1' : '0'); } catch (e) {}
  const b = document.getElementById('btnMagnet');
  if (b) b.classList.toggle('magnet-on', magnetEnabled);
}

function toggleDrawVisibility() {
  drawingsVisible = !drawingsVisible;
  const b = document.getElementById('btnHideDraw');
  if (b) b.style.opacity = drawingsVisible ? '1' : '0.4';
  requestDrawRender();
}

function undoDrawing() {
  const key = getDrawKey();
  const stack = drawUndoStack[key];
  if (!stack || !stack.length) return;
  if (!drawRedoStack[key]) drawRedoStack[key] = [];
  drawRedoStack[key].push(JSON.stringify(getDrawingsForKey(key)));
  allDrawingsMap[key] = JSON.parse(stack.pop());
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}

function redoDrawing() {
  const key = getDrawKey();
  const stack = drawRedoStack[key];
  if (!stack || !stack.length) return;
  if (!drawUndoStack[key]) drawUndoStack[key] = [];
  drawUndoStack[key].push(JSON.stringify(getDrawingsForKey(key)));
  allDrawingsMap[key] = JSON.parse(stack.pop());
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}

function clearCurrentDrawings() {
  const key = getDrawKey();
  const list = getDrawingsForKey(key);
  if (!list.length) return;
  if (!confirm(`${currentChartTicker} (${currentTimeframe})의 작도 ${list.length}개를 모두 삭제할까요?`)) return;
  pushUndoSnapshot(key);
  allDrawingsMap[key] = [];
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
}

function updateDrawSelectionBar() {
  const bar = document.getElementById('drawSelBar');
  const lbl = document.getElementById('drawSelLbl');
  if (!bar) return;
  if (!selectedDrawingId) { bar.classList.remove('open'); return; }
  const d = getDrawingsForKey().find(x => x.id === selectedDrawingId);
  if (!d) { selectedDrawingId = null; bar.classList.remove('open'); return; }
  if (lbl) lbl.textContent = DRAW_TOOL_NAMES[d.type] || '작도';
  bar.classList.add('open');
}

function recolorSelectedDrawing(hex) {
  if (!selectedDrawingId) return;
  const key = getDrawKey();
  const d = getDrawingsForKey(key).find(x => x.id === selectedDrawingId);
  if (!d) return;
  pushUndoSnapshot(key);
  d.color = hex;
  saveDrawingsForKey(key);
  requestDrawRender();
}

function deleteSelectedDrawing() {
  if (!selectedDrawingId) return;
  const key = getDrawKey();
  const prev = getDrawingsForKey(key).find(x => x.id === selectedDrawingId);
  pushUndoSnapshot(key);
  allDrawingsMap[key] = getDrawingsForKey(key).filter(x => x.id !== selectedDrawingId);
  selectedDrawingId = null;
  updateDrawSelectionBar();
  saveDrawingsForKey(key);
  requestDrawRender();
  if (prev && prev.rrMeta && typeof renderRrReviewBoard === 'function') renderRrReviewBoard(false);
}

function resolvePointLogical(pt) {
  if (!pt || !lastLoadedCandles.length) return 0;
  let idx = candleTimeToIdx.get(pt.time);
  if (idx == null) {
    // Binary search nearest candle date
    let lo = 0, hi = lastLoadedCandles.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (lastLoadedCandles[mid].time < pt.time) lo = mid + 1;
      else hi = mid;
    }
    idx = lo;
  }
  return idx + (Number(pt.futureBars) || 0);
}

function pointToCoord(pt) {
  if (!chart || !candleSeries || !pt || !lastLoadedCandles.length) return null;
  let x = null;
  const logical = resolvePointLogical(pt);
  if (!pt.futureBars) {
    try { x = chart.timeScale().timeToCoordinate(pt.time); } catch (e) {}
  }
  if (x == null) x = chart.timeScale().logicalToCoordinate(logical);
  const y = candleSeries.priceToCoordinate(pt.price);
  if (x == null || y == null) return null;
  return { x, y, logical };
}

function coordToPoint(x, y, applyMagnet = true) {
  if (!chart || !candleSeries || !lastLoadedCandles.length) return null;
  const rawLog = chart.timeScale().coordinateToLogical(x);
  let price = candleSeries.coordinateToPrice(y);
  if (rawLog == null || price == null) return null;
  const n = lastLoadedCandles.length;
  const bi = Math.round(rawLog);
  let time, futureBars = 0, snapped = false, snapKind = '', snapX = x, snapY = y;
  if (magnetEnabled && applyMagnet && n > 0) {
    const lo = Math.max(0, bi - 2);
    const hi = Math.min(n - 1, bi + 2);
    let bestScore = 56, bestBar = null, bestVal = price, bestKind = '', bestBx = x, bestCy = y;
    for (let i = lo; i <= hi; i++) {
      const bar = lastLoadedCandles[i];
      let bx = null;
      try { bx = chart.timeScale().timeToCoordinate(bar.time); } catch (e) {}
      if (bx == null) bx = chart.timeScale().logicalToCoordinate(i);
      if (bx == null || Math.abs(bx - x) > 26) continue;
      const verts = [
        { k: 'H', v: bar.high, w: 0.78 },
        { k: 'L', v: bar.low, w: 0.78 },
        { k: 'O', v: bar.open, w: 1.0 },
        { k: 'C', v: bar.close, w: 1.0 },
      ];
      for (const item of verts) {
        const cy = candleSeries.priceToCoordinate(item.v);
        if (cy == null) continue;
        const sc = Math.hypot(bx - x, cy - y) * item.w;
        if (sc < bestScore) {
          bestScore = sc;
          bestBar = bar;
          bestVal = item.v;
          bestKind = item.k;
          bestBx = bx;
          bestCy = cy;
        }
      }
    }
    if (bestBar) {
      return {
        time: bestBar.time,
        futureBars: 0,
        price: Number(bestVal),
        snapped: true,
        snapKind: bestKind,
        snapX: bestBx,
        snapY: bestCy,
      };
    }
  }
  if (bi >= 0 && bi < n) {
    time = lastLoadedCandles[bi].time;
  } else if (bi >= n) {
    time = lastLoadedCandles[n - 1].time;
    futureBars = bi - (n - 1);
  } else {
    time = lastLoadedCandles[0].time;
    futureBars = bi;
  }
  return { time, futureBars, price: Number(price), snapped, snapKind, snapX, snapY };
}

function distPointToSeg(px, py, x1, y1, x2, y2) {
  const dx = x2 - x1, dy = y2 - y1;
  const len2 = dx * dx + dy * dy;
  if (len2 === 0) return Math.hypot(px - x1, py - y1);
  let t = ((px - x1) * dx + (py - y1) * dy) / len2;
  t = Math.max(0, Math.min(1, t));
  return Math.hypot(px - (x1 + t * dx), py - (y1 + t * dy));
}

function hitTestHandle(px, py) {
  if (!selectedDrawingId || !drawingsVisible) return null;
  const d = getDrawingsForKey().find(x => x.id === selectedDrawingId);
  if (!d) return null;
  const c1 = pointToCoord(d.p1);
  if (d.type === 'rr' && c1 && d.p2 && d.p3) {
    const c2 = pointToCoord(d.p2);
    const c3 = pointToCoord(d.p3);
    if (!c2 || !c3) return null;
    const xL = Math.min(c1.x, c2.x);
    const xR = Math.max(c1.x, c2.x, xL + 95);
    if (Math.hypot(px - xL, py - c1.y) <= 10) return { id: d.id, part: 'p1' };
    if (Math.hypot(px - xR, py - c2.y) <= 10) return { id: d.id, part: 'p2' };
    if (Math.hypot(px - xR, py - c3.y) <= 10) return { id: d.id, part: 'p3' };
    return null;
  }
  if (c1 && Math.hypot(px - c1.x, py - c1.y) <= 10 && d.type !== 'hline') return { id: d.id, part: 'p1' };
  if (d.p2 && d.type !== 'hline' && d.type !== 'text') {
    const c2 = pointToCoord(d.p2);
    if (c2 && Math.hypot(px - c2.x, py - c2.y) <= 10) return { id: d.id, part: 'p2' };
  }
  if (d.type === 'hline' && c1 && Math.abs(py - c1.y) <= 8) return { id: d.id, part: 'p1' };
  return null;
}

function hitTestDrawing(px, py) {
  if (!drawingsVisible) return null;
  const list = getDrawingsForKey();
  const cEl = document.getElementById('chartContainer');
  const plotW = (cEl ? cEl.clientWidth : 600) - 72;
  for (let i = list.length - 1; i >= 0; i--) {
    const d = list[i];
    const c1 = pointToCoord(d.p1);
    if (!c1) continue;
    if (d.type === 'hline') {
      if (px <= plotW && Math.abs(py - c1.y) <= 8) return d.id;
    } else if (d.type === 'text') {
      if (Math.abs(px - c1.x) <= 75 && Math.abs(py - c1.y) <= 18) return d.id;
    } else if (d.type === 'rr' && d.p2 && d.p3) {
      const c2 = pointToCoord(d.p2);
      const c3 = pointToCoord(d.p3);
      if (!c2 || !c3) continue;
      const xL = Math.min(c1.x, c2.x) - 6;
      const xR = Math.max(c1.x, c2.x, xL + 101) + 6;
      const minY = Math.min(c1.y, c2.y, c3.y) - 6;
      const maxY = Math.max(c1.y, c2.y, c3.y) + 6;
      if (px >= xL && px <= xR && py >= minY && py <= maxY) return d.id;
    } else if (d.p2) {
      const c2 = pointToCoord(d.p2);
      if (!c2) continue;
      if (d.type === 'trend') {
        if (distPointToSeg(px, py, c1.x, c1.y, c2.x, c2.y) <= 9) return d.id;
      } else if (d.type === 'ray') {
        const dx = c2.x - c1.x, dy = c2.y - c1.y;
        const scale = Math.abs(dx) > 0.1 || Math.abs(dy) > 0.1 ? 3000 / Math.max(1, Math.hypot(dx, dy)) : 1;
        if (distPointToSeg(px, py, c1.x, c1.y, c1.x + dx * scale, c1.y + dy * scale) <= 9) return d.id;
      } else {
        const minX = Math.min(c1.x, c2.x) - 6, maxX = Math.max(c1.x, c2.x) + 6;
        const minY = Math.min(c1.y, c2.y) - 6, maxY = Math.max(c1.y, c2.y) + 6;
        if (px >= minX && px <= maxX && py >= minY && py <= maxY) return d.id;
      }
    }
  }
  return null;
}

function drawHandleDot(ctx, x, y, color) {
  ctx.save();
  ctx.beginPath();
  ctx.arc(x, y, 5, 0, Math.PI * 2);
  ctx.fillStyle = '#0f131b';
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = color;
  ctx.stroke();
  ctx.restore();
}

// --- 1C. PATCH v3.6 VPVR (VISIBLE RANGE VOLUME PROFILE) + AUTO PIVOT S/R + 1:2 RR TOOL ---
function computeAutoSRLevels(candles) {
  if (!Array.isArray(candles) || candles.length < 20) return [];
  const win = candles.slice(-Math.min(180, candles.length));
  const lastClose = win[win.length - 1].close;
  const swings = [];
  const lb = 5;
  for (let i = lb; i < win.length - lb; i++) {
    const hi = win[i].high, lo = win[i].low;
    let isHi = true, isLo = true;
    for (let j = i - lb; j <= i + lb; j++) {
      if (j === i) continue;
      if (win[j].high > hi) isHi = false;
      if (win[j].low < lo) isLo = false;
      if (!isHi && !isLo) break;
    }
    if (isHi) swings.push({ price: hi, idx: i });
    if (isLo) swings.push({ price: lo, idx: i });
  }
  const clusters = [];
  for (const s of swings) {
    let matched = null;
    for (const c of clusters) {
      if (Math.abs(s.price - c.price) / Math.max(c.price, 1e-9) <= 0.012) {
        matched = c;
        break;
      }
    }
    if (matched) {
      matched.price = (matched.price * matched.touches + s.price) / (matched.touches + 1);
      matched.touches += 1;
      matched.lastIdx = Math.max(matched.lastIdx, s.idx);
    } else {
      clusters.push({ price: s.price, touches: 1, lastIdx: s.idx });
    }
  }
  clusters.forEach(c => { c.score = c.touches * 2.2 + (c.lastIdx / win.length) * 1.5; });
  const res = clusters
    .filter(c => c.price > lastClose * 1.004)
    .sort((a, b) => b.score - a.score)
    .slice(0, 2)
    .sort((a, b) => a.price - b.price)
    .map((c, i) => ({ kind: 'R', label: `R${i + 1}`, price: Number(c.price), touches: c.touches }));
  const sup = clusters
    .filter(c => c.price < lastClose * 0.996)
    .sort((a, b) => b.score - a.score)
    .slice(0, 2)
    .sort((a, b) => b.price - a.price)
    .map((c, i) => ({ kind: 'S', label: `S${i + 1}`, price: Number(c.price), touches: c.touches }));
  return [...res, ...sup];
}

function renderVpvrOverlay(ctx, plotW, plotH) {
  if (!showVpvr || !chart || !candleSeries || lastLoadedCandles.length < 6 || !lastLoadedVolumes.length) return;
  const vr = chart.timeScale().getVisibleLogicalRange();
  const from = Math.max(0, Math.floor(vr && vr.from != null ? vr.from : 0));
  const to = Math.min(lastLoadedCandles.length - 1, Math.ceil(vr && vr.to != null ? vr.to : lastLoadedCandles.length - 1));
  if (to <= from) return;
  let minP = Infinity, maxP = -Infinity;
  for (let i = from; i <= to; i++) {
    const c = lastLoadedCandles[i];
    if (c.low < minP) minP = c.low;
    if (c.high > maxP) maxP = c.high;
  }
  if (!(maxP > minP) || !isFinite(minP) || !isFinite(maxP)) return;

  const BINS = 28;
  const step = (maxP - minP) / BINS;
  const upVol = new Array(BINS).fill(0);
  const dnVol = new Array(BINS).fill(0);
  let totalVol = 0;

  for (let i = from; i <= to; i++) {
    const c = lastLoadedCandles[i];
    const v = (lastLoadedVolumes[i] && lastLoadedVolumes[i].value) ? Number(lastLoadedVolumes[i].value) : 0;
    if (!(v > 0)) continue;
    const loBin = Math.max(0, Math.min(BINS - 1, Math.floor((c.low - minP) / step)));
    const hiBin = Math.max(0, Math.min(BINS - 1, Math.floor((c.high - minP) / step)));
    const span = Math.max(1, hiBin - loBin + 1);
    const share = v / span;
    const isUp = c.close >= c.open;
    for (let b = loBin; b <= hiBin; b++) {
      if (isUp) upVol[b] += share;
      else dnVol[b] += share;
    }
    totalVol += v;
  }
  if (!(totalVol > 0)) return;

  const totBin = upVol.map((u, i) => u + dnVol[i]);
  let pocIdx = 0, maxBinVol = 0;
  for (let b = 0; b < BINS; b++) {
    if (totBin[b] > maxBinVol) { maxBinVol = totBin[b]; pocIdx = b; }
  }
  if (!(maxBinVol > 0)) return;

  // Value Area (70% volume expanding outward from POC)
  let vaLow = pocIdx, vaHigh = pocIdx, vaSum = totBin[pocIdx];
  const vaTarget = totalVol * 0.70;
  while (vaSum < vaTarget && (vaLow > 0 || vaHigh < BINS - 1)) {
    const nextLo = vaLow > 0 ? totBin[vaLow - 1] : -1;
    const nextHi = vaHigh < BINS - 1 ? totBin[vaHigh + 1] : -1;
    if (nextHi >= nextLo && vaHigh < BINS - 1) { vaHigh++; vaSum += totBin[vaHigh]; }
    else if (vaLow > 0) { vaLow--; vaSum += totBin[vaLow]; }
    else break;
  }

  const maxBarW = Math.min(130, plotW * 0.22);
  const isKr = document.body.classList.contains('kr-colors');
  const upRgb = isKr ? '240,68,82' : '8,153,129';
  const dnRgb = isKr ? '49,130,246' : '242,54,69';

  ctx.save();
  ctx.beginPath();
  ctx.rect(0, 0, plotW, plotH);
  ctx.clip();
  for (let b = 0; b < BINS; b++) {
    if (!(totBin[b] > 0)) continue;
    const yTop = candleSeries.priceToCoordinate(minP + (b + 1) * step);
    const yBot = candleSeries.priceToCoordinate(minP + b * step);
    if (yTop == null || yBot == null) continue;
    const barH = Math.max(1.5, Math.abs(yBot - yTop) - 1);
    const yDraw = Math.min(yTop, yBot) + 0.5;
    const totalW = (totBin[b] / maxBinVol) * maxBarW;
    const uW = (upVol[b] / totBin[b]) * totalW;
    const dW = totalW - uW;
    const alpha = (b >= vaLow && b <= vaHigh) ? 0.30 : 0.15;
    const xStart = plotW - totalW;
    if (dW > 0) {
      ctx.fillStyle = `rgba(${dnRgb},${alpha})`;
      ctx.fillRect(xStart, yDraw, dW, barH);
    }
    if (uW > 0) {
      ctx.fillStyle = `rgba(${upRgb},${alpha})`;
      ctx.fillRect(xStart + dW, yDraw, uW, barH);
    }
  }
  const pocPrice = minP + (pocIdx + 0.5) * step;
  const pocY = candleSeries.priceToCoordinate(pocPrice);
  if (pocY != null && pocY >= 4 && pocY <= plotH - 4) {
    ctx.strokeStyle = '#facc15';
    ctx.lineWidth = 1.4;
    ctx.setLineDash([4, 3]);
    ctx.beginPath();
    ctx.moveTo(0, pocY);
    ctx.lineTo(plotW, pocY);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.font = 'bold 10px "JetBrains Mono", monospace';
    const lbl = `POC ${formatChartPrice(pocPrice)}`;
    const tw = ctx.measureText(lbl).width;
    ctx.fillStyle = 'rgba(19,22,25,0.88)';
    ctx.fillRect(Math.max(6, plotW - tw - 16), Math.max(4, pocY - 17), tw + 10, 15);
    ctx.fillStyle = '#facc15';
    ctx.textBaseline = 'middle';
    ctx.fillText(lbl, Math.max(11, plotW - tw - 11), Math.max(11.5, pocY - 9.5));
  }
  ctx.restore();
  if (pocY != null && pocY >= 4 && pocY <= plotH - 4) {
    ctx.save();
    ctx.fillStyle = '#facc15';
    ctx.fillRect(plotW + 1, pocY - 9, 70, 18);
    ctx.fillStyle = '#0c1017';
    ctx.font = 'bold 10px "JetBrains Mono", monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(formatChartPrice(pocPrice), plotW + 36, pocY);
    ctx.restore();
  }
}

function renderAutoSROverlay(ctx, plotW, plotH) {
  if (!showAutoSR || !cachedAutoSR.length || !candleSeries) return;
  for (const lv of cachedAutoSR) {
    const y = candleSeries.priceToCoordinate(lv.price);
    if (y == null || y < 6 || y > plotH - 6) continue;
    const isRes = lv.kind === 'R';
    const col = isRes ? '#ef5350' : '#089981';
    ctx.save();
    ctx.beginPath();
    ctx.rect(0, 0, plotW, plotH);
    ctx.clip();
    ctx.fillStyle = isRes ? 'rgba(239,83,80,0.09)' : 'rgba(8,153,129,0.09)';
    ctx.fillRect(0, y - 3, plotW, 6);
    ctx.strokeStyle = col;
    ctx.lineWidth = 1.2;
    ctx.setLineDash([5, 4]);
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(plotW, y);
    ctx.stroke();
    ctx.setLineDash([]);
    const tag = `${isRes ? '저항' : '지지'} ${lv.label} · ${lv.touches}회`;
    ctx.font = 'bold 10px "Pretendard Variable", sans-serif';
    const tw = ctx.measureText(tag).width + 10;
    const ty = isRes ? Math.max(4, y - 18) : Math.min(plotH - 18, y + 3);
    ctx.fillStyle = 'rgba(19,22,25,0.88)';
    ctx.strokeStyle = col;
    ctx.lineWidth = 1;
    ctx.fillRect(8, ty, tw, 15);
    ctx.strokeRect(8, ty, tw, 15);
    ctx.fillStyle = col;
    ctx.textBaseline = 'middle';
    ctx.fillText(tag, 13, ty + 7.5);
    ctx.restore();

    ctx.save();
    ctx.fillStyle = col;
    ctx.fillRect(plotW + 1, y - 8, 70, 16);
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 9.8px "JetBrains Mono", monospace';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(formatChartPrice(lv.price), plotW + 36, y);
    ctx.restore();
  }
}

function buildRrDrawingAtPoint(entryPt) {
  let atrSum = 0, atrCnt = 0;
  const startAtr = Math.max(1, lastLoadedCandles.length - 14);
  for (let i = startAtr; i < lastLoadedCandles.length; i++) {
    const c = lastLoadedCandles[i], p = lastLoadedCandles[i - 1];
    const tr = Math.max(c.high - c.low, Math.abs(c.high - p.close), Math.abs(c.low - p.close));
    if (Number.isFinite(tr)) { atrSum += tr; atrCnt++; }
  }
  const atr = atrCnt > 0 ? atrSum / atrCnt : entryPt.price * 0.04;
  const riskDist = Math.max(entryPt.price * 0.02, Math.min(entryPt.price * 0.25, atr * 1.5));
  const stopPrice = Math.max(entryPt.price * 0.05, entryPt.price - riskDist);
  const targetPrice = entryPt.price + riskDist * 2.0;
  const setupId = 'rr_' + Date.now();
  const isKR = String(currentChartTicker).endsWith('.KS') || String(currentChartTicker).endsWith('.KQ');
  const cleanTk = String(currentChartTicker).replace(/\.(KS|KQ)$/, '');
  const nm = (TICKER_LABELS[currentChartTicker] || cleanTk).replace(/\s*\([^)]+\)$/, '').trim() || cleanTk;
  return {
    id: setupId,
    type: 'rr',
    color: '#089981',
    p1: { time: entryPt.time, futureBars: entryPt.futureBars || 0, price: Number(entryPt.price) },
    p2: { time: entryPt.time, futureBars: (entryPt.futureBars || 0) + 14, price: Number(stopPrice) },
    p3: { time: entryPt.time, futureBars: (entryPt.futureBars || 0) + 14, price: Number(targetPrice) },
    rrMeta: {
      setupId,
      symbol: currentChartTicker,
      name: nm,
      tf: currentTimeframe,
      entryPrice: Number(entryPt.price),
      targetPrice: Number(targetPrice),
      stopPrice: Number(stopPrice),
      createdAt: new Date().toISOString().slice(0, 10),
      isKR,
    },
  };
}

function renderSingleDrawing(ctx, d, plotW, plotH, isSel, isDark) {
  const c1 = pointToCoord(d.p1);
  if (!c1) return;
  const col = d.color || '#21b8f3';
  ctx.save();

  if (d.type === 'hline') {
    ctx.beginPath();
    ctx.rect(0, 0, plotW, plotH);
    ctx.clip();
    ctx.strokeStyle = col;
    ctx.lineWidth = isSel ? 2.2 : 1.6;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(0, c1.y);
    ctx.lineTo(plotW, c1.y);
    ctx.stroke();
    ctx.setLineDash([]);
    ctx.restore();
    // Draw right-axis price pill
    if (c1.y >= 4 && c1.y <= plotH - 4) {
      const pTxt = formatChartPrice(d.p1.price);
      ctx.save();
      ctx.fillStyle = col;
      ctx.fillRect(plotW + 1, c1.y - 9, 70, 18);
      ctx.fillStyle = '#0c1017';
      ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pTxt, plotW + 36, c1.y);
      ctx.restore();
    }
    return;
  }

  ctx.beginPath();
  ctx.rect(0, 0, plotW, plotH);
  ctx.clip();

  if (d.type === 'text') {
    const txt = d.text || '메모';
    ctx.font = 'bold 12px "Pretendard Variable", sans-serif';
    const tw = ctx.measureText(txt).width;
    const bx = c1.x - 6, by = c1.y - 12, bw = tw + 14, bh = 24;
    ctx.fillStyle = isDark ? 'rgba(20,25,35,0.92)' : 'rgba(237,240,245,0.95)';
    ctx.strokeStyle = isSel ? '#facc15' : col;
    ctx.lineWidth = isSel ? 2 : 1.3;
    ctx.beginPath();
    ctx.roundRect ? ctx.roundRect(bx, by, bw, bh, 5) : ctx.rect(bx, by, bw, bh);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = col;
    ctx.textBaseline = 'middle';
    ctx.fillText(txt, c1.x + 1, c1.y);
    ctx.restore();
    return;
  }

  if (d.type === 'rr' && d.p2 && d.p3) {
    const c2 = pointToCoord(d.p2);
    const c3 = pointToCoord(d.p3);
    if (!c2 || !c3) { ctx.restore(); return; }
    const xL = Math.min(c1.x, c2.x);
    const xR = Math.max(c1.x, c2.x, xL + 95);
    const bw = Math.max(40, xR - xL);
    const risk = Math.abs(d.p1.price - d.p2.price);
    const reward = Math.abs(d.p3.price - d.p1.price);
    const ratio = risk > 0 ? (reward / risk) : 2.0;
    const rewPct = d.p1.price ? ((d.p3.price / d.p1.price) - 1) * 100 : 0;
    const riskPct = d.p1.price ? ((d.p2.price / d.p1.price) - 1) * 100 : 0;

    // Reward (+2R) zone
    const topY = Math.min(c3.y, c1.y), rewH = Math.abs(c1.y - c3.y);
    ctx.fillStyle = 'rgba(8, 153, 129, 0.20)';
    ctx.fillRect(xL, topY, bw, rewH);
    ctx.strokeStyle = '#089981';
    ctx.lineWidth = isSel ? 2.2 : 1.5;
    ctx.beginPath(); ctx.moveTo(xL, c3.y); ctx.lineTo(xR, c3.y); ctx.stroke();

    // Risk (-1R) zone
    const botY = Math.min(c1.y, c2.y), riskH = Math.abs(c2.y - c1.y);
    ctx.fillStyle = 'rgba(242, 54, 69, 0.20)';
    ctx.fillRect(xL, botY, bw, riskH);
    ctx.strokeStyle = '#f23645';
    ctx.lineWidth = isSel ? 2.2 : 1.5;
    ctx.beginPath(); ctx.moveTo(xL, c2.y); ctx.lineTo(xR, c2.y); ctx.stroke();

    // Entry dashed line
    ctx.strokeStyle = isDark ? 'rgba(245,247,250,0.90)' : 'rgba(31,36,40,0.85)';
    ctx.lineWidth = 1.2;
    ctx.setLineDash([4, 3]);
    ctx.beginPath(); ctx.moveTo(xL, c1.y); ctx.lineTo(xR, c1.y); ctx.stroke();

    // v3.9.1 TP1 (1st split target dashed line inside reward box)
    const tp1P = Number(d.tp1Price || (d.rrMeta && d.rrMeta.tp1Price) || (d.p1.price + (d.p3.price - d.p1.price) * 0.55));
    const tp1Y = (tp1P > d.p1.price && tp1P < d.p3.price) ? candleSeries.priceToCoordinate(tp1P) : null;
    if (tp1Y != null) {
      ctx.strokeStyle = 'rgba(16, 185, 129, 0.85)';
      ctx.lineWidth = 1.1;
      ctx.setLineDash([3, 3]);
      ctx.beginPath(); ctx.moveTo(xL, tp1Y); ctx.lineTo(xR, tp1Y); ctx.stroke();
    }
    ctx.setLineDash([]);

    ctx.font = 'bold 10.2px "JetBrains Mono", monospace';
    ctx.textBaseline = 'middle';
    const lx = Math.max(4, Math.min(plotW - 150, xL + 6));
    ctx.fillStyle = '#089981';
    ctx.fillText(`TP2 +${rewPct.toFixed(1)}% (${formatChartPrice(d.p3.price)})`, lx, Math.max(10, Math.min(plotH - 10, c3.y + 11)));
    if (tp1Y != null && Math.abs(tp1Y - c3.y) > 18 && Math.abs(tp1Y - c1.y) > 16) {
      const tp1Pct = d.p1.price ? ((tp1P / d.p1.price) - 1) * 100 : 0;
      ctx.fillStyle = '#10b981';
      ctx.fillText(`TP1 +${tp1Pct.toFixed(1)}% (${formatChartPrice(tp1P)})`, lx, tp1Y - 8);
    }
    ctx.fillStyle = isDark ? '#f5f7fa' : '#1f2428';
    ctx.fillText(`진입 ${formatChartPrice(d.p1.price)} · 1:${ratio.toFixed(1)}`, lx, Math.max(12, Math.min(plotH - 12, c1.y - 10)));
    ctx.fillStyle = '#f23645';
    ctx.fillText(`손절 ${riskPct.toFixed(1)}% (${formatChartPrice(d.p2.price)})`, lx, Math.max(10, Math.min(plotH - 10, c2.y - 11)));

    if (isSel) {
      drawHandleDot(ctx, xL, c1.y, '#f5f7fa');
      drawHandleDot(ctx, xR, c2.y, '#f23645');
      drawHandleDot(ctx, xR, c3.y, '#089981');
    }
    ctx.restore();
    // Right-axis pills for Target and Stop
    const drawRrPill = (pyRaw, txt, bg) => {
      if (pyRaw < 4 || pyRaw > plotH - 4) return;
      ctx.save();
      ctx.fillStyle = bg;
      ctx.fillRect(plotW + 1, pyRaw - 9, 70, 18);
      ctx.fillStyle = '#f5f7fa';
      ctx.font = 'bold 10px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(txt, plotW + 36, pyRaw);
      ctx.restore();
    };
    drawRrPill(c3.y, formatChartPrice(d.p3.price), '#089981');
    drawRrPill(c2.y, formatChartPrice(d.p2.price), '#f23645');
    return;
  }

  const c2 = d.p2 ? pointToCoord(d.p2) : null;
  if (!c2) { ctx.restore(); return; }

  if (d.type === 'trend' || d.type === 'ray') {
    let ex = c2.x, ey = c2.y;
    if (d.type === 'ray') {
      const dx = c2.x - c1.x, dy = c2.y - c1.y;
      const dist = Math.hypot(dx, dy);
      if (dist > 0.5) {
        const factor = 3000 / dist;
        ex = c1.x + dx * factor;
        ey = c1.y + dy * factor;
      }
    }
    ctx.strokeStyle = col;
    ctx.lineWidth = isSel ? 2.5 : 1.9;
    ctx.beginPath();
    ctx.moveTo(c1.x, c1.y);
    ctx.lineTo(ex, ey);
    ctx.stroke();
    if (isSel) {
      drawHandleDot(ctx, c1.x, c1.y, col);
      drawHandleDot(ctx, c2.x, c2.y, col);
    }
  } else if (d.type === 'rect') {
    const x = Math.min(c1.x, c2.x), y = Math.min(c1.y, c2.y);
    const rw = Math.abs(c2.x - c1.x), rh = Math.abs(c2.y - c1.y);
    ctx.fillStyle = hexToRgba(col, 0.14);
    ctx.strokeStyle = col;
    ctx.lineWidth = isSel ? 2.2 : 1.4;
    ctx.fillRect(x, y, rw, rh);
    ctx.strokeRect(x, y, rw, rh);
    if (isSel) {
      drawHandleDot(ctx, c1.x, c1.y, col);
      drawHandleDot(ctx, c2.x, c2.y, col);
    }
  } else if (d.type === 'fib') {
    const xL = Math.min(c1.x, c2.x);
    const xR = Math.max(c1.x, c2.x, xL + 140);
    const pDiff = d.p2.price - d.p1.price;
    const ys = FIB_LEVELS.map(lv => {
      const pVal = d.p2.price - pDiff * lv.r;
      return { ...lv, pVal, y: candleSeries.priceToCoordinate(pVal) };
    }).filter(x => x.y != null);
    for (let i = 0; i < ys.length - 1; i++) {
      const a = ys[i], b = ys[i + 1];
      ctx.fillStyle = a.fill;
      ctx.fillRect(xL, Math.min(a.y, b.y), xR - xL, Math.abs(b.y - a.y));
    }
    ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
    ctx.textBaseline = 'bottom';
    ys.forEach(lv => {
      ctx.strokeStyle = lv.col;
      ctx.lineWidth = (lv.r === 0 || lv.r === 1 || lv.r === 0.618) ? 1.5 : 1.0;
      ctx.setLineDash(lv.r === 0 || lv.r === 1 ? [] : [4, 3]);
      ctx.beginPath();
      ctx.moveTo(xL, lv.y);
      ctx.lineTo(xR, lv.y);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = lv.col;
      ctx.fillText(`${lv.r} (${formatChartPrice(lv.pVal)})`, xL + 4, lv.y - 2);
    });
    if (isSel) {
      drawHandleDot(ctx, c1.x, c1.y, col);
      drawHandleDot(ctx, c2.x, c2.y, col);
    }
  } else if (d.type === 'measure') {
    const x = Math.min(c1.x, c2.x), y = Math.min(c1.y, c2.y);
    const rw = Math.abs(c2.x - c1.x), rh = Math.abs(c2.y - c1.y);
    const diffP = d.p2.price - d.p1.price;
    const pct = d.p1.price ? (diffP / d.p1.price) * 100 : 0;
    const bars = Math.round(resolvePointLogical(d.p2) - resolvePointLogical(d.p1));
    const isUp = diffP >= 0;
    const mCol = isUp ? '#26a69a' : '#ef5350';
    ctx.fillStyle = isUp ? 'rgba(38,166,154,0.16)' : 'rgba(239,83,80,0.16)';
    ctx.strokeStyle = mCol;
    ctx.lineWidth = 1.4;
    ctx.fillRect(x, y, rw, rh);
    ctx.strokeRect(x, y, rw, rh);
    const label = `${isUp ? '▲ +' : '▼ '}${pct.toFixed(2)}% (${diffP >= 0 ? '+' : ''}${formatChartPrice(diffP)}) · ${Math.abs(bars)}봉`;
    ctx.font = 'bold 11.5px "JetBrains Mono", monospace';
    const tw = ctx.measureText(label).width;
    const lx = x + rw / 2 - (tw + 14) / 2;
    const ly = isUp ? y - 26 : y + rh + 6;
    ctx.fillStyle = mCol;
    ctx.fillRect(lx, Math.max(4, Math.min(plotH - 24, ly)), tw + 14, 20);
    ctx.fillStyle = '#0c1017';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, lx + 7, Math.max(14, Math.min(plotH - 14, ly + 10)));
  }
  ctx.restore();
}

function requestDrawRender() {
  if (drawRafId) return;
  drawRafId = requestAnimationFrame(() => {
    drawRafId = null;
    renderDrawings();
  });
}

function renderDrawings() {
  const cv = document.getElementById('drawCanvas');
  const wrap = document.getElementById('chartContainer');
  if (!cv || !wrap || !chart || !candleSeries) return;
  const w = wrap.clientWidth, h = wrap.clientHeight;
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
  if (!lastLoadedCandles.length) return;
  const plotW = Math.max(10, w - 72);
  const plotH = Math.max(10, h - 26);
  const isDark = document.body.classList.contains('dark-theme');

  renderVpvrOverlay(ctx, plotW, plotH);
  renderAutoSROverlay(ctx, plotW, plotH);

  if (drawingsVisible) {
    getDrawingsForKey().forEach(d => renderSingleDrawing(ctx, d, plotW, plotH, d.id === selectedDrawingId, isDark));
    if (activeDrawDraft) renderSingleDrawing(ctx, activeDrawDraft, plotW, plotH, true, isDark);
    if (drawTool === 'rr' && drawHoverPoint && !activeDrawDraft) {
      renderSingleDrawing(ctx, buildRrDrawingAtPoint(drawHoverPoint), plotW, plotH, false, isDark);
    }
  }

  // Live TradingView dashed crosshair + axis pills + candle-peak snap lock indicator
  if (drawHoverCoord && drawTool !== 'select') {
    const hx = drawHoverCoord.x, hy = drawHoverCoord.y;
    ctx.save();
    ctx.strokeStyle = isDark ? 'rgba(157, 173, 188, 0.45)' : 'rgba(71, 86, 96, 0.45)';
    ctx.lineWidth = 1;
    ctx.setLineDash([3, 3]);
    ctx.beginPath();
    ctx.moveTo(0, hy); ctx.lineTo(plotW, hy);
    ctx.moveTo(hx, 0); ctx.lineTo(hx, plotH);
    ctx.stroke();
    ctx.setLineDash([]);

    if (drawHoverPoint && drawHoverPoint.price != null) {
      // Right-axis price pill
      const pTxt = formatChartPrice(drawHoverPoint.price);
      ctx.fillStyle = '#363a45';
      ctx.fillRect(plotW + 1, Math.max(0, Math.min(plotH - 18, hy - 9)), 70, 18);
      ctx.fillStyle = '#f5f7fa';
      ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(pTxt, plotW + 36, Math.max(9, Math.min(plotH - 9, hy)));

      // Bottom-axis date pill
      if (drawHoverPoint.time) {
        const dTxt = String(drawHoverPoint.time);
        ctx.font = 'bold 10px "JetBrains Mono", monospace';
        const dtw = ctx.measureText(dTxt).width + 12;
        const dx = Math.max(2, Math.min(plotW - dtw - 2, hx - dtw / 2));
        ctx.fillStyle = '#363a45';
        ctx.fillRect(dx, plotH + 2, dtw, 19);
        ctx.fillStyle = '#f5f7fa';
        ctx.fillText(dTxt, dx + dtw / 2, plotH + 11.5);
      }
    }

    if (drawHoverSnap) {
      ctx.beginPath();
      ctx.arc(hx, hy, 6, 0, Math.PI * 2);
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.8;
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(hx, hy, 2.5, 0, Math.PI * 2);
      ctx.fillStyle = '#21b8f3';
      ctx.fill();
      if (drawHoverPoint && drawHoverPoint.snapKind) {
        const badgeTxt = `${drawHoverPoint.snapKind} ${formatChartPrice(drawHoverPoint.price)}`;
        ctx.font = 'bold 10px "JetBrains Mono", monospace';
        const btw = ctx.measureText(badgeTxt).width + 10;
        const bx = Math.min(plotW - btw - 4, hx + 10);
        const by = Math.max(4, hy - 22);
        ctx.fillStyle = 'rgba(19, 22, 25, 0.92)';
        ctx.strokeStyle = '#21b8f3';
        ctx.lineWidth = 1;
        ctx.fillRect(bx, by, btw, 16);
        ctx.strokeRect(bx, by, btw, 16);
        ctx.fillStyle = '#21b8f3';
        ctx.textAlign = 'left';
        ctx.textBaseline = 'middle';
        ctx.fillText(badgeTxt, bx + 5, by + 8);
      }
    }
    ctx.restore();
  }
}

function initDrawingEngine() {
  if (drawEngineInitialized) return;
  drawEngineInitialized = true;
  const cv = document.getElementById('drawCanvas');
  const wrap = document.getElementById('chartContainer');
  if (!cv || !wrap) return;

  const magBtn = document.getElementById('btnMagnet');
  if (magBtn) magBtn.classList.toggle('magnet-on', magnetEnabled);

  const getRelXY = (ev) => {
    const rect = cv.getBoundingClientRect();
    const src = ev.touches && ev.touches[0] ? ev.touches[0] : (ev.changedTouches && ev.changedTouches[0] ? ev.changedTouches[0] : ev);
    return { x: src.clientX - rect.left, y: src.clientY - rect.top };
  };

  const onDown = (ev) => {
    const { x, y } = getRelXY(ev);
    const key = getDrawKey();
    if (drawTool === 'select') {
      const hdl = hitTestHandle(x, y);
      if (hdl) {
        ev.preventDefault();
        pushUndoSnapshot(key);
        draggingHandle = hdl;
        cv.classList.add('hover-handle');
        return;
      }
      const hitId = hitTestDrawing(x, y);
      if (hitId) {
        selectedDrawingId = hitId;
        updateDrawSelectionBar();
        requestDrawRender();
      } else if (selectedDrawingId) {
        selectedDrawingId = null;
        updateDrawSelectionBar();
        requestDrawRender();
      }
      return;
    }
    ev.preventDefault();
    const pt = coordToPoint(x, y, true);
    if (!pt) return;
    if (drawTool === 'rr') {
      const rrObj = buildRrDrawingAtPoint(pt);
      pushUndoSnapshot(key);
      getDrawingsForKey(key).push(rrObj);
      saveDrawingsForKey(key);
      selectedDrawingId = rrObj.id;
      setDrawTool('select');
      updateDrawSelectionBar();
      if (typeof renderRrReviewBoard === 'function') renderRrReviewBoard(false);
      return;
    }
    if (drawTool === 'hline') {
      pushUndoSnapshot(key);
      getDrawingsForKey(key).push({ id: 'd_' + Date.now(), type: 'hline', color: drawColor, p1: pt });
      saveDrawingsForKey(key);
      setDrawTool('select');
      return;
    }
    if (drawTool === 'text') {
      const txt = prompt('차트에 표시할 메모를 입력하세요:');
      if (txt && txt.trim()) {
        pushUndoSnapshot(key);
        getDrawingsForKey(key).push({ id: 'd_' + Date.now(), type: 'text', color: drawColor, p1: pt, text: txt.trim().slice(0, 60) });
        saveDrawingsForKey(key);
      }
      setDrawTool('select');
      return;
    }
    if (!activeDrawDraft) {
      activeDrawDraft = { id: 'd_' + Date.now(), type: drawTool, color: drawColor, p1: pt, p2: { ...pt } };
    } else {
      activeDrawDraft.p2 = pt;
      pushUndoSnapshot(key);
      getDrawingsForKey(key).push(activeDrawDraft);
      activeDrawDraft = null;
      saveDrawingsForKey(key);
      if (drawTool !== 'trend' && drawTool !== 'ray') setDrawTool('select');
    }
    requestDrawRender();
  };

  const onMove = (ev) => {
    const { x, y } = getRelXY(ev);
    if (draggingHandle) {
      const pt = coordToPoint(x, y, true);
      if (pt) {
        const d = getDrawingsForKey().find(it => it.id === draggingHandle.id);
        if (d) {
          if (d.type === 'rr') {
            if (draggingHandle.part === 'p1') {
              d.p1.price = Math.max(0.01, Number(pt.price));
              if (d.p2.price >= d.p1.price * 0.995) d.p2.price = d.p1.price * 0.96;
              d.p3.price = d.p1.price + Math.max(0.01, d.p1.price - d.p2.price) * 2.0;
            } else if (draggingHandle.part === 'p2') {
              d.p2.price = Math.min(d.p1.price * 0.995, Math.max(0.01, Number(pt.price)));
              d.p2.futureBars = (pt.futureBars || 0);
              d.p2.time = pt.time;
              d.p3.futureBars = d.p2.futureBars;
              d.p3.time = d.p2.time;
              d.p3.price = d.p1.price + (d.p1.price - d.p2.price) * 2.0;
            } else if (draggingHandle.part === 'p3') {
              d.p3.price = Math.max(d.p1.price * 1.005, Number(pt.price));
              d.p3.futureBars = (pt.futureBars || 0);
              d.p3.time = pt.time;
              d.p2.futureBars = d.p3.futureBars;
              d.p2.time = d.p3.time;
            }
            if (d.rrMeta) {
              d.rrMeta.entryPrice = Number(d.p1.price);
              d.rrMeta.stopPrice = Number(d.p2.price);
              d.rrMeta.targetPrice = Number(d.p3.price);
            }
          } else {
            d[draggingHandle.part] = pt;
          }
          requestDrawRender();
        }
      }
      return;
    }
    if (drawTool === 'select') {
      const hdl = hitTestHandle(x, y);
      cv.classList.toggle('hover-handle', Boolean(hdl));
      return;
    }
    const pt = coordToPoint(x, y, true);
    if (pt) {
      drawHoverPoint = pt;
      if (pt.snapped && pt.snapX != null && pt.snapY != null) {
        drawHoverCoord = { x: pt.snapX, y: pt.snapY };
      } else {
        const sc = pointToCoord(pt);
        drawHoverCoord = sc ? { x: sc.x, y: sc.y } : { x, y };
      }
      drawHoverSnap = Boolean(pt.snapped);
      if (activeDrawDraft) activeDrawDraft.p2 = pt;
      requestDrawRender();
    }
  };

  const onUp = () => {
    if (draggingHandle) {
      const draggedId = draggingHandle.id;
      draggingHandle = null;
      saveDrawingsForKey(getDrawKey());
      requestDrawRender();
      const dd = getDrawingsForKey().find(it => it.id === draggedId);
      if (dd && dd.rrMeta && typeof renderRrReviewBoard === 'function') renderRrReviewBoard(false);
    }
  };

  cv.addEventListener('pointerdown', onDown);
  cv.addEventListener('pointermove', onMove);
  cv.addEventListener('pointerleave', () => {
    drawHoverCoord = null;
    drawHoverPoint = null;
    drawHoverSnap = false;
    requestDrawRender();
  });
  wrap.addEventListener('pointermove', onMove);
  window.addEventListener('pointermove', (ev) => { if (draggingHandle) onMove(ev); });
  window.addEventListener('pointerup', onUp);
  // Also allow selecting drawings when canvas is click-through in select mode + sync axis drag
  wrap.addEventListener('click', (ev) => {
    if (drawTool !== 'select' || draggingHandle) return;
    const { x, y } = getRelXY(ev);
    const hitId = hitTestDrawing(x, y);
    if (hitId !== selectedDrawingId) {
      selectedDrawingId = hitId;
      updateDrawSelectionBar();
      requestDrawRender();
    }
  });
  wrap.addEventListener('wheel', () => requestDrawRender(), { passive: true });
  wrap.addEventListener('pointermove', (ev) => { if (ev.buttons) requestDrawRender(); });

  window.addEventListener('keydown', (ev) => {
    const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toUpperCase() : '';
    const typing = (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT');
    if (ev.key === 'Escape') {
      if (activeDrawDraft) { activeDrawDraft = null; requestDrawRender(); }
      else if (drawTool !== 'select') setDrawTool('select');
      else {
        const card = document.getElementById('tvWorkspaceCard');
        if (card && card.classList.contains('tv-fullscreen')) toggleTvFullscreen();
      }
      return;
    }
    if (typing) return;
    if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === 'z' && !ev.shiftKey) {
      ev.preventDefault(); undoDrawing();
    } else if ((ev.ctrlKey || ev.metaKey) && (ev.key.toLowerCase() === 'y' || (ev.shiftKey && ev.key.toLowerCase() === 'z'))) {
      ev.preventDefault(); redoDrawing();
    } else if ((ev.key === 'Delete' || ev.key === 'Backspace') && selectedDrawingId) {
      ev.preventDefault(); deleteSelectedDrawing();
    }
  });
}

function jumpChartSymbol() {
  const inp = document.getElementById('tvSymInput');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  loadChart(normalizeTicker(raw), null, true);
}

function addTvWatchlistSymbol() {
  const inp = document.getElementById('tvWlInput');
  const raw = (inp ? inp.value : '').trim();
  if (!raw) return;
  const norm = normalizeTicker(raw);
  if (!norm) return;
  const list = getWatchlist();
  if (!list.includes(norm) && list.length < 20) {
    list.push(norm);
    persistWatchlistChange(list);
  }
  if (inp) inp.value = '';
  refreshWatchlist();
}

function toggleTvSidebar() {
  const body = document.getElementById('tvBody');
  const btn = document.getElementById('btnTvSidebar');
  if (!body) return;
  const hide = body.classList.toggle('hide-sidebar');
  if (btn) btn.classList.toggle('active', !hide);
  setTimeout(resizeAllCharts, 40);
}

function toggleTvFullscreen() {
  const card = document.getElementById('tvWorkspaceCard');
  const btn = document.getElementById('btnTvFull');
  if (!card) return;
  const on = card.classList.toggle('tv-fullscreen');
  if (btn) btn.classList.toggle('active', on);
  if (btn) btn.textContent = on ? '✕' : '⛶';
  document.body.style.overflow = on ? 'hidden' : '';
  setTimeout(resizeAllCharts, 60);
}

function renderTvSidebarWatchlist(rows) {
  const box = document.getElementById('tvWlList');
  if (!box || !Array.isArray(rows)) return;
  const kr = rows.filter(r => r && r.ticker && (r.ticker.endsWith('.KS') || r.ticker.endsWith('.KQ')));
  const us = rows.filter(r => r && r.ticker && !(r.ticker.endsWith('.KS') || r.ticker.endsWith('.KQ')));
  const renderRows = (arr) => arr.map(r => {
    const tk = r.ticker;
    const isKr = tk.endsWith('.KS') || tk.endsWith('.KQ');
    const lbl = (TICKER_LABELS[tk] || tk).replace(/\s*\([^)]+\)$/, '');
    const px = r.error ? '-' : (isKr ? Math.round(r.close).toLocaleString('ko-KR') : '$' + Number(r.close).toFixed(2));
    const ret = r.daily ? r.daily.ret_pct : null;
    const rCls = ret == null ? 'muted' : (ret >= 0 ? 'up' : 'dn');
    const rTxt = ret == null ? '-' : `${ret >= 0 ? '+' : ''}${Number(ret).toFixed(2)}%`;
    const active = tk === currentChartTicker ? 'active' : '';
    return `
      <div class="tv-wl-item ${active}" data-ticker="${tk}" onclick="loadChart('${tk}', null, true)">
        <div style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">
          <span class="tv-wl-sym">${isKr ? tk.replace(/\.K[SQ]$/, '') : tk}</span><span class="tv-wl-sub">${lbl}</span>
        </div>
        <div class="tv-wl-px" style="color:var(--text);font-weight:700;">${px}</div>
        <div class="tv-wl-px ${rCls}" style="font-size:10.8px;min-width:50px;">${rTxt}</div>
      </div>`;
  }).join('');
  box.innerHTML =
    (kr.length ? `<div class="tv-wl-grp">🇰🇷 국내주식 (${kr.length})</div>${renderRows(kr)}` : '') +
    (us.length ? `<div class="tv-wl-grp">🇺🇸 해외주식 (${us.length})</div>${renderRows(us)}` : '') ||
    '<div class="muted" style="padding:12px 10px;font-size:11.5px;">종목을 추가해 보세요!</div>';
}

function updateTvSelectedCard(tk, candles, volumes, rsiData, t3Data) {
  const el = document.getElementById('tvSelectedCard');
  if (!el || !candles || !candles.length) return;
  const last = candles[candles.length - 1];
  const prev = candles[candles.length - 2] || last;
  const ret = prev.close ? ((last.close / prev.close) - 1) * 100 : 0;
  const isKr = String(tk).endsWith('.KS') || String(tk).endsWith('.KQ');
  const pxTxt = isKr ? Math.round(last.close).toLocaleString('ko-KR') + '원' : '$' + Number(last.close).toFixed(2);
  const rCls = ret >= 0 ? 'up' : 'dn';
  let rsiVal = '-';
  for (let i = (rsiData || []).length - 1; i >= 0; i--) {
    if (rsiData[i] && rsiData[i].value != null) { rsiVal = rsiData[i].value.toFixed(1); break; }
  }
  const vArr = (volumes || []).map(x => x.value || 0);
  const vWin = vArr.slice(-21, -1);
  const vAvg = vWin.length ? vWin.reduce((a, b) => a + b, 0) / vWin.length : 0;
  const vRatio = vAvg > 0 ? (vArr[vArr.length - 1] / vAvg).toFixed(2) + 'x' : '-';
  const t3Last = t3Data && t3Data.main && t3Data.main.length ? t3Data.main[t3Data.main.length - 1] : null;
  const t3Txt = t3Last ? (t3Last.color === '#21b8f3' ? '<span style="color:#21b8f3;">상승(시안)</span>' : '<span style="color:#fd761b;">하락(주황)</span>') : '-';
  el.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:baseline;gap:6px;">
      <b style="font-size:13px;color:var(--text);">${TICKER_LABELS[tk] || tk}</b>
    </div>
    <div style="font-family:'JetBrains Mono',monospace;font-size:18px;font-weight:700;color:var(--text);margin:3px 0 2px 0;">${pxTxt}</div>
    <div class="${rCls}" style="font-size:11.5px;margin-bottom:7px;">${ret >= 0 ? '▲ +' : '▼ '}${ret.toFixed(2)}% · ${last.time}</div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;font-size:11px;color:var(--text-2);padding-top:6px;border-top:1px solid var(--border);">
      <div>거래량 <b>${vRatio}</b></div>
      <div>RSI <b>${rsiVal}</b></div>
      <div style="grid-column:1 / -1;">T3 추세: <b>${t3Txt}</b></div>
    </div>
  `;
}

function renderCompareLegend() {
  const box = document.getElementById('cmpLegendList');
  if (!box) return;
  const rows = [];
  compareSeriesMap.forEach((info, tk) => {
    rows.push(`
      <div class="tv-leg-row ${info.visible ? '' : 'tv-leg-off'}">
        <span style="width:9px;height:2px;background:${info.color};display:inline-block;"></span>
        <b style="color:${info.color};">${tk}</b> <span class="muted" style="font-size:10px;">(%)</span>
        <button class="tv-eye-btn ${info.visible ? '' : 'off'}" onclick="toggleCompareVisibility('${tk}')" title="표시/숨기기">👁</button>
        <button class="tv-eye-btn" onclick="removeCompareSymbol('${tk}')" title="비교 제거">✕</button>
      </div>`);
  });
  box.innerHTML = rows.join('');
}

async function fetchAndPlotCompare(tk) {
  if (!chart || !lastLoadedCandles.length) return;
  const tfMeta = {
    '1d': { range: '2y', interval: '1d' },
    '1wk': { range: '5y', interval: '1wk' },
    '1mo': { range: 'max', interval: '1mo' },
  }[currentTimeframe] || { range: '2y', interval: '1d' };
  try {
    let d = null;
    if (IS_VERCEL || LIVE_RELAY_BASE) {
      const live = await fetchLiveYahooChart(tk, tfMeta.range, tfMeta.interval);
      if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
    } else if (IS_LOCAL_SERVER) {
      const r = await fetch(`${API_BASE}/api/ohlcv?ticker=${encodeURIComponent(tk)}`);
      if (r.ok) d = await r.json();
    } else {
      const r = await fetch(`static_api/ohlcv_${encodeURIComponent(tk)}.json`);
      if (r.ok) d = await r.json();
    }
    if (!d || !d.candles || !d.candles.length) return;
    const baseTime = lastLoadedCandles[0].time;
    const aligned = d.candles.filter(c => c.time >= baseTime);
    if (!aligned.length || !aligned[0].close) return;
    const baseClose = aligned[0].close;
    const pctData = aligned.map(c => ({ time: c.time, value: Number((((c.close / baseClose) - 1) * 100).toFixed(2)) }));
    const info = compareSeriesMap.get(tk);
    if (!info) return;
    if (!info.series) {
      try {
        chart.priceScale('cmp').applyOptions({ scaleMargins: { top: 0.08, bottom: 0.26 }, borderVisible: false });
      } catch (e) {}
      info.series = chart.addLineSeries({
        color: info.color,
        lineWidth: 1.5,
        priceScaleId: 'cmp',
        priceLineVisible: false,
        lastValueVisible: true,
        priceFormat: { type: 'custom', formatter: (v) => (v >= 0 ? '+' : '') + Number(v).toFixed(1) + '%' },
        visible: info.visible,
      });
    }
    info.series.setData(pctData);
    renderCompareLegend();
  } catch (e) {}
}

async function addCompareSymbol() {
  const sel = document.getElementById('cmpSelect');
  const tk = sel ? sel.value : '';
  if (!tk || tk === currentChartTicker) return;
  if (sel) sel.value = '';
  if (compareSeriesMap.has(tk)) return;
  if (compareSeriesMap.size >= 5) {
    alert('비교 종목은 최대 5개까지 겹쳐 볼 수 있습니다.');
    return;
  }
  const color = CMP_PALETTE[compareSeriesMap.size % CMP_PALETTE.length];
  compareSeriesMap.set(tk, { series: null, color, visible: true });
  await fetchAndPlotCompare(tk);
}

function toggleCompareVisibility(tk) {
  const info = compareSeriesMap.get(tk);
  if (!info) return;
  info.visible = !info.visible;
  if (info.series) info.series.applyOptions({ visible: info.visible });
  renderCompareLegend();
}

function removeCompareSymbol(tk) {
  const info = compareSeriesMap.get(tk);
  if (info && info.series && chart) {
    try { chart.removeSeries(info.series); } catch (e) {}
  }
  compareSeriesMap.delete(tk);
  renderCompareLegend();
}

function refreshAllCompareOverlays() {
  compareSeriesMap.forEach((_info, tk) => fetchAndPlotCompare(tk));
}

// --- 1D. PATCH v3.7 SIGNAL RADAR QUEUE STEPPER + STOCK AI SWING MENTOR ---
function getRadarQueueTickers() {
  const sigTickers = [];
  if (window._signalRadarCache && window._signalRadarCache.size > 0) {
    window._signalRadarCache.forEach((r, k) => {
      if (r && !r.error && r.signals && Array.isArray(r.signals.badges) && r.signals.badges.length > 0) {
        const tk = r.ticker || k;
        if (tk && !sigTickers.includes(tk)) sigTickers.push(tk);
      }
    });
  }
  const baseList = sigTickers.length >= 2 ? sigTickers : getWatchlist();
  const seen = new Set();
  const out = [];
  baseList.forEach(tk => { if (tk && !seen.has(tk)) { seen.add(tk); out.push(tk); } });
  return out.length ? out : ['QQQ'];
}

function updateRadarStepperUI() {
  const posEl = document.getElementById('radarNavPos');
  if (!posEl) return;
  const q = getRadarQueueTickers();
  const idx = q.indexOf(currentChartTicker);
  posEl.textContent = idx >= 0 ? `${idx + 1}/${q.length}` : `-/${q.length}`;
}

function stepRadarChart(delta) {
  const q = getRadarQueueTickers();
  if (!q.length) return;
  const curIdx = q.indexOf(currentChartTicker);
  const nextIdx = curIdx >= 0 ? ((curIdx + delta + q.length) % q.length) : 0;
  loadChart(q[nextIdx], null, true);
}

function applyMentorRrToChart(entry, stop, tp1OrTarget, maybeTp2) {
  const eP = Number(entry), sP = Number(stop);
  const hasFour = maybeTp2 != null && Number(maybeTp2) > 0;
  const tp1P = hasFour ? Number(tp1OrTarget) : Number((eP + (Number(tp1OrTarget) - eP) * 0.55).toFixed(4));
  const tP = hasFour ? Number(maybeTp2) : Number(tp1OrTarget);
  if (!(eP > 0 && sP > 0 && tP > eP && sP < eP) || !lastLoadedCandles.length) return;
  const key = getDrawKey(currentChartTicker, currentTimeframe);
  const lastBar = lastLoadedCandles[lastLoadedCandles.length - 1];
  const setupId = 'rr_m_' + Date.now();
  const isKR = String(currentChartTicker).endsWith('.KS') || String(currentChartTicker).endsWith('.KQ');
  const rrMeta = {
    setupId,
    symbol: currentChartTicker,
    name: (TICKER_LABELS[currentChartTicker] || currentChartTicker).replace(/\s*\([^)]+\)$/, '').trim(),
    tf: currentTimeframe,
    entryPrice: eP,
    stopPrice: sP,
    tp1Price: tp1P > eP && tp1P < tP ? tp1P : null,
    targetPrice: tP,
    createdAt: new Date().toISOString().slice(0, 10),
    isKR,
  };
  const list = getDrawingsForKey(key);
  pushUndoSnapshot(key);
  list.push({
    id: setupId,
    type: 'rr',
    color: '#089981',
    tp1Price: rrMeta.tp1Price,
    p1: { time: lastBar.time, futureBars: 0, price: eP },
    p2: { time: lastBar.time, futureBars: 14, price: sP },
    p3: { time: lastBar.time, futureBars: 14, price: tP },
    rrMeta,
  });
  saveDrawingsForKey(key);
  requestDrawRender();
  if (typeof renderRrReviewBoard === 'function') renderRrReviewBoard(false);
  const stEl = document.getElementById('chartStatus');
  if (stEl) stEl.innerHTML = `<span class="up">✅ 참고 손절 · TP1 · TP2 분할선이 차트에 적용되었습니다!</span>`;
}

async function requestChartSwingMentor(forceHoldingMode = false, forceRefresh = false) {
  const out = document.getElementById('chartMentorOut');
  const btn = document.getElementById('btnChartMentor');
  const inp = document.getElementById('mentorThesisInp');
  if (!out || !lastChartSnapshot) {
    if (out) { out.style.display = 'block'; out.innerHTML = '<div class="muted" style="font-size:12px;">차트 데이터가 로드된 뒤 다시 눌러주세요.</div>'; }
    return;
  }
  const snap = lastChartSnapshot;
  const userThesis = String(inp ? inp.value : '').trim().slice(0, 140);
  let holdingMeta = null;
  if (typeof pfLastAnalyzed !== 'undefined' && Array.isArray(pfLastAnalyzed)) {
    const valid = pfLastAnalyzed.filter(x => x && !x.error);
    const totalVal = valid.reduce((a, b) => a + (b.valKrw || 0), 0);
    const hit = valid.find(x => x.resolved === snap.ticker || x.ticker === snap.ticker);
    if (hit) {
      holdingMeta = {
        pnlPct: Number((hit.pnlPct || 0).toFixed(1)),
        weightPct: totalVal > 0 ? Number(((hit.valKrw / totalVal) * 100).toFixed(1)) : 0,
        isLev: Boolean(hit.isLev),
        nameKr: hit.name_kr || '',
      };
    }
  }
  const mode = (forceHoldingMode || holdingMeta) && holdingMeta ? 'holding' : 'chart';

  const upcomingEvents = [];
  if (typeof macroCalData !== 'undefined' && macroCalData && Array.isArray(macroCalData.events)) {
    const macroNext = macroCalData.events
      .filter(e => e.type !== 'EARN' && e.impact === 3 && calcKstDDay(e.utc_ms) >= 0)
      .slice(0, 2);
    const earnHit = macroCalData.events.find(e => e.type === 'EARN' && e.ticker === snap.ticker && calcKstDDay(e.utc_ms) >= 0);
    [...macroNext, ...(earnHit ? [earnHit] : [])].forEach(e => {
      upcomingEvents.push({ type: e.type, title: e.title, dDay: calcKstDDay(e.utc_ms), est: e.prev_actual || null });
    });
  }

  out.style.display = 'block';
  if (btn) { btn.disabled = true; btn.textContent = '⏳ 분석 중...'; }
  out.innerHTML = `<div class="mentor-card"><span class="muted" style="font-size:12.2px;">✨ Gemini AI가 <b>${escapeHtml(snap.ticker)}</b> 차트·지지/저항·최근 뉴스·임박 거시 일정·통합 두뇌를 교차 점검 중입니다... (2~5초)</span></div>`;
  try {
    const mCacheKey = `qcc_mentor_cache_v1`;
    const mSig = `${snap.ticker}|${snap.tf}|${mode}|${Math.round(snap.price * 100)}|${userThesis}|${holdingMeta ? Math.round(holdingMeta.pnlPct) : 'n'}`;
    let j = null;
    if (!forceRefresh) {
      try {
        const box = JSON.parse(sessionStorage.getItem(mCacheKey) || '{}');
        const hit = box[mSig];
        if (hit && Date.now() - hit.ts < 600000 && hit.data && hit.data.status === 'OK' && !hit.data.fallback) {
          j = { ...hit.data, cached: true };
        }
      } catch (_ce) {}
    }
    if (!j) {
      const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
      const r = await fetch(`${base}/api/stock-mentor`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...snap,
          mode,
          force: Boolean(forceRefresh),
          userThesis,
          holdingMeta,
          upcomingEvents,
          brainContext: typeof BRAIN_CTX !== 'undefined' ? BRAIN_CTX : {},
        }),
      });
      j = await r.json();
      if (j && j.status === 'OK' && j.mentor && !j.fallback) {
        try {
          const box = JSON.parse(sessionStorage.getItem(mCacheKey) || '{}');
          const keys = Object.keys(box);
          if (keys.length > 20) delete box[keys[0]];
          box[mSig] = { ts: Date.now(), data: j };
          sessionStorage.setItem(mCacheKey, JSON.stringify(box));
        } catch (_se) {}
      }
    }
    if (!j || j.status !== 'OK' || !j.mentor) {
      throw new Error((j && j.error) ? j.error : '응답 오류');
    }
    const m = j.mentor;
    const sp = m.swing_plan || {};
    const toneCls = m.verdict_tone === 'up' ? 'tag-up' : (m.verdict_tone === 'dn' ? 'tag-dn' : 'tag-neu');
    const thMap = { '유지': 'tag-up', '주의': 'tag-neu', '훼손': 'tag-dn', '질문': 'pill' };
    const thBadge = (m.thesis_status && m.thesis_status !== '미입력')
      ? `<span class="${thMap[m.thesis_status] || 'pill'}" style="font-size:10.8px;">${m.thesis_status === '질문' ? '질문 답변' : '근거 ' + escapeHtml(m.thesis_status)}</span>`
      : '';
    const isKR = String(snap.ticker).endsWith('.KS') || String(snap.ticker).endsWith('.KQ');
    const fmtPx = (v) => isKR ? `${Math.round(Number(v)).toLocaleString('ko-KR')}원` : `$${Number(v).toFixed(Math.abs(Number(v)) < 2 ? 4 : 2)}`;
    const eP = Number(snap.price);
    const sP = Number(sp.stop_price || 0);
    const t1 = Number(sp.target_1 || 0);
    const t2 = Number(sp.target_2 || 0);
    const rrBtn = (eP > 0 && sP > 0 && t2 > eP && sP < eP)
      ? `<button type="button" class="tv-icon-btn" style="height:24px;font-size:10.8px;padding:0 8px;margin-top:6px;border-color:var(--up);color:var(--up);" onclick="applyMentorRrToChart(${eP}, ${sP}, ${t1}, ${t2})">📐 차트 TP1·TP2 분할선 적용</button>`
      : '';
    const candleBlock = m.candle_note
      ? `<div style="margin-top:5px;font-size:11.5px;color:var(--text-2);">🕯️ <b>일봉 캔들(#70):</b> ${escapeHtml(m.candle_note)}</div>`
      : '';
    const dragBlock = m.hold_vs_reentry_note
      ? `<div class="drag-note-box">⚖️ <b>변동성 드래그 · 보유 vs 재진입(#74):</b> ${escapeHtml(m.hold_vs_reentry_note)}</div>`
      : '';
    const modeTag = mode === 'holding' ? `보유 진단 (${holdingMeta.pnlPct >= 0 ? '+' : ''}${holdingMeta.pnlPct}%)` : '신규·스윙 진입 점검';
    const cacheTag = j.cached ? ' · 캐시' : '';
    const retryBtn = j.fallback
      ? `<button type="button" class="tv-icon-btn" style="height:22px;font-size:10.4px;padding:0 7px;" onclick="requestChartSwingMentor(${mode === 'holding'}, true)">↻ AI 재시도</button>`
      : '';

    out.innerHTML = `
      <div class="mentor-card" ${j.fallback ? 'style="border-color:var(--warn-bd);"' : ''}>
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="${toneCls}" style="font-size:11.2px;font-weight:700;">${escapeHtml(m.verdict_badge)}</span>
            ${thBadge}
            <b style="font-size:13.2px;color:var(--text);">${escapeHtml(m.headline)}</b>
          </div>
          <div style="display:flex;align-items:center;gap:5px;flex-wrap:wrap;">
            <span class="pill" style="font-size:10.4px;">${modeTag} · ${escapeHtml(j.model || 'Gemini')}${cacheTag}</span>
            ${retryBtn}
          </div>
        </div>
        <div class="mentor-grid">
          <div class="mentor-block">
            <b style="color:var(--text);display:block;margin-bottom:3px;">① 단기·중기 스윙 시나리오</b>
            <div style="font-size:11.6px;margin-bottom:4px;font-family:'JetBrains Mono',monospace;">
              진입: <b>${escapeHtml(sp.entry_zone || fmtPx(eP))}</b><br>
              <span class="dn">손절 ${fmtPx(sP)}</span> · <span class="up">TP1 ${fmtPx(t1)}</span> · <span class="up">TP2 ${fmtPx(t2)}</span>
            </div>
            <div class="muted" style="font-size:11.7px;">${escapeHtml(sp.summary || '')}</div>
            ${candleBlock}
            ${rrBtn}
          </div>
          <div class="mentor-block">
            <b style="color:var(--text);display:block;margin-bottom:3px;">② 거시·이벤트 &amp; 뉴스 체크</b>
            <div style="font-size:11.7px;color:var(--text-2);margin-bottom:4px;">🌐 ${escapeHtml(m.macro_event_note || '')}</div>
            <div style="font-size:11.6px;" class="muted">📰 ${escapeHtml(m.news_summary || '')}</div>
          </div>
        </div>
        ${dragBlock}
        <div style="margin-top:8px;padding:7px 10px;border-radius:7px;background:rgba(242,54,69,0.08);border:1px solid rgba(242,54,69,0.28);font-size:11.8px;color:var(--text);">
          <b class="dn">🛡️ 반대 논리 · 무효화 조건:</b> ${escapeHtml(m.devil_advocate || '')}
        </div>
        <div class="muted" style="font-size:10.4px;margin-top:6px;">※ 정량 데이터 기반 의사결정 보조이며 투자 자문·수익 보장이 아닙니다. (입력 메모 저장 안 함)</div>
      </div>`;
  } catch (e) {
    out.innerHTML = `<div class="mentor-card" style="border-color:var(--down-bd);display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;"><span class="dn" style="font-size:12.2px;">⚠️ AI 스윙 멘토링 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span><button type="button" class="tv-icon-btn" style="height:24px;font-size:11px;padding:0 8px;" onclick="requestChartSwingMentor(${forceHoldingMode}, true)">↻ 다시 시도</button></div>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '✨ AI 스윙 멘토링'; }
  }
}

