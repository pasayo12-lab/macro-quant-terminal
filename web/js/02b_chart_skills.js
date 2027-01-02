// --- 1E. PATCH v3.9.1 (v3.9-B): CHART SKILLS, 2-STOCK DUEL, EARNINGS, DCF, INDUSTRY ---
// - Deterministic swing enrichments (#36~37, #70 daily candle, #74 volatility drag 1x/2x/3x)
// - Independent PART 3 sub-menus: 차트·스윙 / 2종목 맞대결 비교 / 펀더멘털·스킬랩
// - Friendly non-advisory "날씨·자리 브리핑" tone (Principle 4)

let lastDuelState = null;
let lastDcfState = null;

function _detectLeverageMult(ticker, holdingMeta) {
  const tk = String(ticker || '').toUpperCase().replace(/\.(KS|KQ)$/, '');
  if (/^(TQQQ|SOXL|UPRO|SPXL|SQQQ|SOXS|TMF|TMV|LABU|LABD|BULZ|FNGU|TECL|YINN|YANG|KOLD|BOIL|UVXY)$/.test(tk)) return 3;
  if (/^(QLD|SSO|USD|ROM|UYG|NVDL|TSLL|CONL|MSTU|NVDU|AAPU|AMZU|MSFU|GGLL|UGL|AGQ|QID|SDS)$/.test(tk)) return 2;
  if (holdingMeta && holdingMeta.isLev) return 2;
  return 1;
}

function calcAlignmentScore(price, ma5, ma20, ma60, ma200) {
  const p = Number(price);
  if (!Number.isFinite(p) || p <= 0) {
    return { total: 50, short: 50, mid: 50, long: 50, badgeCls: 'tag-neu', label: '보합' };
  }
  const has = (v) => v != null && Number.isFinite(Number(v)) && Number(v) > 0;
  let shortPts = 0;
  if (has(ma5)) shortPts += p >= ma5 ? 18 : 0; else shortPts += 9;
  if (has(ma20)) shortPts += p >= ma20 ? 15 : 0; else shortPts += 7;
  if (has(ma5) && has(ma20)) shortPts += ma5 >= ma20 ? 10 : 0; else shortPts += 5;
  const shortScore = Math.round((shortPts / 43) * 100);

  let midPts = 0;
  if (has(ma20) && has(ma60)) midPts += ma20 >= ma60 ? 18 : 0; else midPts += 9;
  if (has(ma60)) midPts += p >= ma60 ? 14 : 0; else midPts += 7;
  const midScore = Math.round((midPts / 32) * 100);

  let longPts = 0;
  if (has(ma60) && has(ma200)) longPts += ma60 >= ma200 ? 12 : 0; else longPts += 6;
  if (has(ma200)) longPts += p >= ma200 ? 13 : 0; else longPts += 6;
  const longScore = Math.round((longPts / 25) * 100);

  const total = Math.max(0, Math.min(100, shortPts + midPts + longPts));
  let badgeCls = 'tag-neu', label = '혼조';
  if (total >= 75) { badgeCls = 'tag-up'; label = '정배열'; }
  else if (total <= 30) { badgeCls = 'tag-dn'; label = '역배열'; }
  return { total, short: shortScore, mid: midScore, long: longScore, badgeCls, label };
}

function detectDailyCandlePattern(candles) {
  if (!Array.isArray(candles) || candles.length < 2) {
    return { name: '데이터 대기', tone: 'neu', plainKr: '캔들 2봉 이상 로드 후 패턴을 판독합니다.' };
  }
  const c = candles[candles.length - 1];
  const p = candles[candles.length - 2];
  const body = Math.abs(c.close - c.open);
  const range = Math.max(c.high - c.low, 1e-6);
  const upperWick = Math.max(0, c.high - Math.max(c.open, c.close));
  const lowerWick = Math.max(0, Math.min(c.open, c.close) - c.low);
  const bull = c.close >= c.open;
  const pBull = p.close >= p.open;
  const pBody = Math.abs(p.close - p.open);
  const retPct = p.close ? ((c.close / p.close) - 1) * 100 : 0;
  const bodyRatio = body / range;

  if (bodyRatio <= 0.12) {
    return { name: '도지 (힘겨루기)', tone: 'neu', plainKr: '시가와 종가가 거의 같아 매수·매도가 팽팽히 맞선 눈치 보기 자리입니다.' };
  }
  if (bull && !pBull && c.open <= p.close && c.close >= p.open && body > pBody * 1.1) {
    return { name: '상승 장악형', tone: 'up', plainKr: '전날 음봉을 오늘 양봉이 통째로 감싸 안으며 매수 힘이 되살아난 신호입니다.' };
  }
  if (!bull && pBull && c.open >= p.close && c.close <= p.open && body > pBody * 1.1) {
    return { name: '하락 장악형', tone: 'dn', plainKr: '전날 양봉을 오늘 음봉이 덮으며 단기 차익 매물이 강하게 나온 신호입니다.' };
  }
  if (lowerWick >= body * 2.0 && upperWick <= Math.max(body, range * 0.2)) {
    return { name: '아래꼬리 반전(망치형)', tone: 'up', plainKr: '장중 눌림을 저가 매수세가 강하게 받아올린 지지 확인 캔들입니다.' };
  }
  if (upperWick >= body * 2.0 && lowerWick <= Math.max(body, range * 0.2)) {
    return { name: '윗꼬리 저항(유성형)', tone: 'dn', plainKr: '장중 고점에서 매도 압력이 강해 위쪽 저항을 확인한 캔들입니다.' };
  }
  if (p.high > 0 && c.low > p.high * 1.006) {
    return { name: '상승 갭 돌파', tone: 'up', plainKr: '전날 고가 위에서 출발한 강한 수요 갭 — 갭 하단 지지 여부가 핵심입니다.' };
  }
  if (p.low > 0 && c.high < p.low * 0.994) {
    return { name: '하락 갭 이탈', tone: 'dn', plainKr: '전날 저가 아래에서 출발한 충격 갭 — 성급한 받아치기보다 진정 확인이 우선입니다.' };
  }
  if (bull && bodyRatio >= 0.72 && retPct >= 1.5) {
    return { name: '강한 장대양봉', tone: 'up', plainKr: '장 마감까지 매수 힘이 유지된 힘 좋은 캔들 — 거래량 동반 시 신뢰도가 높습니다.' };
  }
  if (!bull && bodyRatio >= 0.72 && retPct <= -1.5) {
    return { name: '강한 장대음봉', tone: 'dn', plainKr: '매도 압력이 끝까지 이어진 캔들 — 다음 날 저점 방어 여부를 먼저 지켜보세요.' };
  }
  return bull
    ? { name: '일반 양봉', tone: 'up', plainKr: '완만한 매수 우위 흐름으로, 이평선 및 거래량과 함께 방향을 확인하는 자리입니다.' }
    : { name: '일반 음봉', tone: 'dn', plainKr: '소폭 눌림·쉬어가는 흐름으로, 지지선 이탈 여부만 차분히 체크하면 됩니다.' };
}

function calcVolatilityDragProfile(ticker, candles, holdingMeta) {
  const L = _detectLeverageMult(ticker, holdingMeta);
  if (!Array.isArray(candles) || candles.length < 22) {
    return { leverageL: L, sigma20Pct: 0, annualDragPct: 0, monthlyDragPct: 0, effRatio: 0.5, tone: 'neu', regimeBadge: '데이터 대기', plainKr: '일봉 22개 이상 로드 후 변동성 드래그를 계산합니다.' };
  }
  const rets = [];
  for (let i = candles.length - 20; i < candles.length; i++) {
    const prev = Number(candles[i - 1].close), cur = Number(candles[i].close);
    if (prev > 0 && cur > 0) rets.push(Math.log(cur / prev));
  }
  const mean = rets.length ? rets.reduce((a, b) => a + b, 0) / rets.length : 0;
  const variance = rets.length > 1 ? rets.reduce((a, b) => a + Math.pow(b - mean, 2), 0) / (rets.length - 1) : 0;
  const sigmaAnn = Math.sqrt(Math.max(0, variance) * 252);
  // #74 Itô lemma variance drain: -0.5 * (L * sigma)^2 (explicitly includes 1x spot!)
  const annualDragPct = -0.5 * Math.pow(L * sigmaAnn, 2) * 100;
  const monthlyDragPct = annualDragPct / 12;

  const netMove = Math.abs(candles[candles.length - 1].close - candles[candles.length - 21].close);
  let pathSum = 0;
  for (let i = candles.length - 20; i < candles.length; i++) {
    pathSum += Math.abs(candles[i].close - candles[i - 1].close);
  }
  const effRatio = pathSum > 0 ? netMove / pathSum : 0;
  const trendUp = candles[candles.length - 1].close >= candles[candles.length - 21].close;

  let tone = 'neu', regimeBadge = '⛅ 횡보 흔들림 · 잠식 주의', plainKr = '';
  if (effRatio >= 0.35 && trendUp) {
    tone = 'up';
    regimeBadge = '☀️ 추세 효율 양호 · 보유 편한 자리';
    plainKr = `${L}배 기준 연 드래그가 약 ${annualDragPct.toFixed(1)}% 있으나 방향 효율(${effRatio.toFixed(2)})이 좋아 추세 보유가 상대적으로 유리한 자리입니다.`;
  } else if (!trendUp && Math.abs(annualDragPct) >= (L === 1 ? 4.5 : 10)) {
    tone = 'dn';
    regimeBadge = '🌧️ 고변동 하락 압력 · 방어·재진입 점검';
    plainKr = `${L}배 기준 연 복리 잠식(${annualDragPct.toFixed(1)}%)과 하락 흔들림이 겹쳐, 지지선 이탈 시 방어 후 재진입 기준을 점검해 볼 자리입니다.`;
  } else if (effRatio < 0.25 && Math.abs(annualDragPct) >= (L === 1 ? 2.8 : 7)) {
    tone = 'neu';
    regimeBadge = '⛅ 횡보 잠식 구간 · 재진입 기준 체크';
    plainKr = L === 1
      ? `현물(1x)이라도 제자리 출렁임(효율 ${effRatio.toFixed(2)})이 길면 연 ${annualDragPct.toFixed(1)}% 복리 잠식이 생깁니다. 추세 복귀 여부를 확인하세요.`
      : `레버리지(${L}x)가 횡보(효율 ${effRatio.toFixed(2)}) 중이라 연 ${annualDragPct.toFixed(1)}% 변동성 잠식이 누적되는 자리입니다.`;
  } else {
    plainKr = `${L}배 기준 연 드래그 약 ${annualDragPct.toFixed(1)}% (추세 효율 ${effRatio.toFixed(2)})로 보통 수준의 흔들림 구간입니다.`;
  }

  return {
    leverageL: L,
    sigma20Pct: Number((sigmaAnn * 100).toFixed(1)),
    annualDragPct: Number(annualDragPct.toFixed(2)),
    monthlyDragPct: Number(monthlyDragPct.toFixed(2)),
    effRatio: Number(effRatio.toFixed(2)),
    tone,
    regimeBadge,
    plainKr,
  };
}

function calcScenarioProbabilities(opts) {
  const { price, atr14, align, rsi14, t3Bull, aboveT3, hNow, hPrev, brain } = opts || {};
  let up = 34, dn = 32;
  const al = align ? align.total : 50;
  const shiftAlign = (al - 50) * 0.30; // -15 .. +15
  up += shiftAlign;
  dn -= shiftAlign * 0.9;
  if (t3Bull && aboveT3) { up += 5; dn -= 4; }
  else if (!t3Bull && !aboveT3) { dn += 5; up -= 4; }
  if (hNow > 0 && hNow > hPrev) { up += 4; dn -= 3; }
  else if (hNow < 0 && hNow < hPrev) { dn += 4; up -= 3; }
  if (rsi14 >= 72) { up -= 6; dn += 5; }
  else if (rsi14 <= 30) { up += 6; dn -= 5; }
  if (brain && brain.cb_count >= 2) { dn += 8; up -= 7; }
  if (brain && brain.zbt_state === 'TRIGGERED') { up += 5; dn -= 4; }

  up = Math.round(Math.max(15, Math.min(68, up)));
  dn = Math.round(Math.max(14, Math.min(66, dn)));
  let flat = 100 - up - dn;
  if (flat < 12) {
    const excess = 12 - flat;
    const takeUp = Math.round(excess / 2);
    up = Math.max(12, up - takeUp);
    dn = Math.max(12, dn - (excess - takeUp));
    flat = 100 - up - dn;
  }

  const p = Number(price) || 1;
  const atr = Number(atr14) > 0 ? Number(atr14) : p * 0.035;
  const riskDist = Math.max(p * 0.02, Math.min(p * 0.20, atr * 1.5));
  const stopPrice = Number(Math.max(p * 0.1, p - riskDist).toFixed(4));
  const tp1Price = Number((p + riskDist * 1.2).toFixed(4));
  const tp2Price = Number((p + riskDist * 2.2).toFixed(4));
  return { up, flat, dn, stopPrice, tp1Price, tp2Price };
}

function renderChartMarketConditionBar() {
  const el = document.getElementById('chartMktConditionBar');
  if (!el || typeof BRAIN_CTX === 'undefined') return;
  const qGap = BRAIN_CTX.qqq_vs_ma200_pct;
  const sGap = BRAIN_CTX.spy_vs_ma200_pct;
  let condChip = '⛅ 시장 컨디션 점검';
  let condCls = 'tag-neu';
  if (BRAIN_CTX.cb_count >= 2) {
    condChip = `🌧️ 거시 경보 ${BRAIN_CTX.cb_count}개 · 방어 점검`;
    condCls = 'tag-dn';
  } else if (qGap != null && qGap >= 2) {
    condChip = '☀️ 상승 진행 구간 (200일선 위)';
    condCls = 'tag-up';
  } else if (qGap != null && qGap <= -5) {
    condChip = '🌧️ 하락 압력 구간 (200일선 아래)';
    condCls = 'tag-dn';
  } else if (qGap != null) {
    condChip = qGap >= 0 ? '⛅ 200일선 위 숨고르기' : '⛅ 200일선 부근 쉬어가는 구간';
    condCls = 'tag-neu';
  }
  const qTxt = qGap != null ? `QQQ 200일선 대비 <b>${qGap >= 0 ? '+' : ''}${Number(qGap).toFixed(1)}%</b>` : 'QQQ 200일선 참고';
  const sTxt = sGap != null ? ` · SPY <b>${sGap >= 0 ? '+' : ''}${Number(sGap).toFixed(1)}%</b>` : '';
  const zTxt = BRAIN_CTX.zbt_state === 'TRIGGERED'
    ? ' · <span class="up">⚡ ZBT 강세 초입</span>'
    : (BRAIN_CTX.zbt_state === 'ARMED' ? ' · <span class="neu">⚡ ZBT 임박</span>' : '');
  el.innerHTML = `<span class="${condCls}" style="font-size:10.8px;padding:2px 7px;font-weight:700;">${condChip}</span><span>${qTxt}${sTxt}</span><span class="muted">· 거시 ${escapeHtml(BRAIN_CTX.macro_regime || '탐색')}</span>${zTxt}`;
}

function applyQuickTpLinesToChart() {
  if (!lastChartSnapshot || !lastChartSnapshot.scenarioProb) return;
  const sp = lastChartSnapshot.scenarioProb;
  const eP = Number(lastChartSnapshot.price);
  if (typeof applyMentorRrToChart === 'function' && eP > 0 && sp.stopPrice > 0 && sp.tp2Price > sp.tp1Price) {
    applyMentorRrToChart(eP, sp.stopPrice, sp.tp1Price, sp.tp2Price);
  }
}

// --- INDEPENDENT SUB-MENU SWITCHER (PART 3) ---
function applyTopTickerInCompare(ticker) {
  const tk = String(ticker || '').trim();
  if (!tk) return;
  const aInp = document.getElementById('cmpTickerA');
  const bInp = document.getElementById('cmpTickerB');
  if (aInp && !aInp.value.trim()) {
    aInp.value = tk;
    if (bInp) bInp.value = '';
    return;
  }
  if (bInp) {
    // Keep Left(A) fixed and set Right(B) to the clicked quick ticker
    if (aInp && aInp.value.trim().toUpperCase() === tk.toUpperCase()) return;
    bInp.value = tk;
  }
}

function _clearCompareTopBtnHighlightIfMismatch(val) {
  const up = String(val || '').trim().toUpperCase();
  document.querySelectorAll('#chartBtns button.active').forEach((b) => {
    const oc = String(b.getAttribute('onclick') || '');
    const m = oc.match(/loadChart\(['"]([^'"]+)['"]/);
    if (!m || m[1].toUpperCase() !== up) b.classList.remove('active');
  });
}

function syncChartSubInputs(ticker, fromCompareEnter = false) {
  const tk = String(ticker || currentChartTicker || '').trim();
  const aInp = document.getElementById('cmpTickerA');
  const bInp = document.getElementById('cmpTickerB');
  if (bInp && !bInp.dataset.hlClearBound) {
    bInp.dataset.hlClearBound = '1';
    bInp.addEventListener('input', () => _clearCompareTopBtnHighlightIfMismatch(bInp.value));
  }
  if (fromCompareEnter) {
    // v5.7.7: Only prefill Left(A) when user explicitly picked a chart; otherwise start with BOTH A and B empty
    if (aInp) aInp.value = window._userPickedChart ? tk : '';
    if (bInp) bInp.value = '';
    if (!window._userPickedChart) _clearCompareTopBtnHighlightIfMismatch('');
  }
  const eInp = document.getElementById('earnTickerInp');
  const dInp = document.getElementById('dcfTickerInp');
  if (eInp && tk) eInp.value = tk;
  if (dInp && tk) dInp.value = tk;
}

function switchChartSubTab(mode) {
  const valid = ['chart', 'compare', 'research'].includes(mode) ? mode : 'chart';
  document.querySelectorAll('#chartSubNav button[data-sub]').forEach((b) => {
    b.classList.toggle('active', b.dataset.sub === valid);
  });
  const secChart = document.getElementById('chartSubChart');
  const secCmp = document.getElementById('chartSubCompare');
  const secRes = document.getElementById('chartSubResearch');
  if (secChart) secChart.style.display = valid === 'chart' ? 'block' : 'none';
  if (secCmp) secCmp.style.display = valid === 'compare' ? 'block' : 'none';
  if (secRes) secRes.style.display = valid === 'research' ? 'block' : 'none';
  const expCard = document.getElementById('chartExplorerCard');
  if (expCard) expCard.open = (valid === 'chart');

  if (valid === 'chart') {
    setTimeout(() => { if (typeof resizeAllCharts === 'function') resizeAllCharts(); }, 45);
  } else if (valid === 'compare') {
    syncChartSubInputs(currentChartTicker || '', true);
  } else if (valid === 'research') {
    syncChartSubInputs(currentChartTicker || '', false);
  }
}

function switchResearchSkillTab(skill) {
  const valid = ['earnings', 'dcf', 'industry'].includes(skill) ? skill : 'earnings';
  document.querySelectorAll('#researchSkillNav button[data-skill]').forEach((b) => {
    b.classList.toggle('active', b.dataset.skill === valid);
  });
  ['earnings', 'dcf', 'industry'].forEach((k) => {
    const pane = document.getElementById(k === 'earnings' ? 'earnSkillPane' : (k === 'dcf' ? 'dcfSkillPane' : 'indSkillPane'));
    if (pane) pane.style.display = k === valid ? 'block' : 'none';
  });
}

function jumpFromSkillToChart(tk) {
  const sym = normalizeTicker(tk);
  if (!sym) return;
  switchChartSubTab('chart');
  loadChart(sym, null, false);
}

function jumpFromSkillToCompare(a, b) {
  switchChartSubTab('compare');
  setComparePreset(a, b);
}

// --- #68-4: INDEPENDENT 2-STOCK DUEL COMPARISON ---
async function _fetchSymbolCandlesForSkill(rawTicker, range = '2y') {
  const tk = (typeof resolveTickerAsync === 'function')
    ? await resolveTickerAsync(rawTicker)
    : normalizeTicker(rawTicker);
  if (!tk) return null;
  let d = null;
  if (IS_VERCEL || LIVE_RELAY_BASE) {
    const live = await fetchLiveYahooChart(tk, range, '1d');
    if (live) d = parseYahooToChartData(live.res, live.resolvedTicker);
  }
  if (!d && IS_LOCAL_SERVER) {
    try {
      const r = await fetch(`${API_BASE}/api/ohlcv?ticker=${encodeURIComponent(tk)}`);
      if (r.ok) d = await r.json();
    } catch (_e) {}
  }
  if (!d) {
    try {
      const r = await fetch(`static_api/ohlcv_${encodeURIComponent(tk)}.json`);
      if (r.ok) d = await r.json();
    } catch (_e) {}
  }
  if (!d || !Array.isArray(d.candles) || d.candles.length < 25) return null;
  return { ticker: d.ticker || tk, candles: d.candles, volumes: d.volumes || [] };
}

function _computeDuelMetrics(ticker, candles) {
  const n = candles.length;
  const close = Number(candles[n - 1].close);
  const retSince = (bars) => {
    const idx = Math.max(0, n - 1 - bars);
    const base = Number(candles[idx].close);
    return base > 0 ? Number((((close / base) - 1) * 100).toFixed(1)) : 0;
  };
  const win1y = candles.slice(-Math.min(252, n));
  let peak = 0, mdd = 0;
  win1y.forEach((b) => {
    if (b.close > peak) peak = b.close;
    if (peak > 0) {
      const dd = ((b.close / peak) - 1) * 100;
      if (dd < mdd) mdd = dd;
    }
  });
  const lastVal = (arr) => (arr && arr.length && arr[arr.length - 1].value != null) ? Number(arr[arr.length - 1].value) : null;
  const ma5 = lastVal(calcMA(candles, 5));
  const ma20 = lastVal(calcMA(candles, 20));
  const ma60 = lastVal(calcMA(candles, 60));
  const ma200 = lastVal(calcMA(candles, 200));
  const align = calcAlignmentScore(close, ma5, ma20, ma60, ma200);
  const rsi14 = calcRSI(candles.map((c) => c.close), 14);
  const t3 = calcRSIAdaptiveT3(candles, 14, 5, 50, 0.7, 100);
  const t3Last = t3.main && t3.main.length ? t3.main[t3.main.length - 1] : null;
  const t3Trend = t3Last ? (t3Last.color === '#21b8f3' ? '상승(시안)' : '하락(주황)') : '-';
  const volDrag = calcVolatilityDragProfile(ticker, candles, null);
  const ret1y = retSince(Math.min(252, n - 1));
  const ret3m = retSince(63);
  const ret1m = retSince(21);
  const ret1d = retSince(1);
  const retVolScore = volDrag.sigma20Pct > 0 ? Number((ret1y / volDrag.sigma20Pct).toFixed(2)) : 0;
  const dateMap = new Map(candles.map((c) => [c.time, Number(c.close)]));
  const isKr = /\.(KS|KQ)$/.test(ticker);
  const label = (TICKER_LABELS[ticker] || ticker).replace(/\s*\([^)]+\)$/, '');
  return {
    ticker,
    name: label,
    isKr,
    price: close,
    ret1d,
    ret1m,
    ret3m,
    ret1y,
    mdd1y: Number(mdd.toFixed(1)),
    vol20: volDrag.sigma20Pct,
    alignScore: align.total,
    alignLabel: align.label,
    rsi14: Number(rsi14.toFixed(1)),
    t3Trend,
    volDragPct: volDrag.annualDragPct,
    effRatio: volDrag.effRatio,
    leverageL: volDrag.leverageL,
    retVolScore,
    dateMap,
  };
}

function _calcPairCorrelation(mapA, mapB) {
  const dates = Array.from(mapA.keys()).filter((d) => mapB.has(d)).sort().slice(-253);
  if (dates.length < 25) return null;
  const rA = [], rB = [];
  for (let i = 1; i < dates.length; i++) {
    const a0 = mapA.get(dates[i - 1]), a1 = mapA.get(dates[i]);
    const b0 = mapB.get(dates[i - 1]), b1 = mapB.get(dates[i]);
    if (a0 > 0 && a1 > 0 && b0 > 0 && b1 > 0) {
      rA.push(a1 / a0 - 1);
      rB.push(b1 / b0 - 1);
    }
  }
  if (rA.length < 20) return null;
  const mA = rA.reduce((x, y) => x + y, 0) / rA.length;
  const mB = rB.reduce((x, y) => x + y, 0) / rB.length;
  let num = 0, dA = 0, dB = 0;
  for (let i = 0; i < rA.length; i++) {
    const xa = rA[i] - mA, xb = rB[i] - mB;
    num += xa * xb; dA += xa * xa; dB += xb * xb;
  }
  const den = Math.sqrt(dA * dB);
  return den > 0 ? Number((num / den).toFixed(2)) : null;
}

let _duelOverlayDays = 252;

function setDuelOverlayRange(days) {
  _duelOverlayDays = Number(days) || 252;
  document.querySelectorAll('.duel-range-btn').forEach(b => b.classList.toggle('active', Number(b.dataset.days) === _duelOverlayDays));
  if (lastDuelState && lastDuelState.mA && lastDuelState.mB) {
    _drawDuelOverlayCanvas(lastDuelState.mA, lastDuelState.mB, _duelOverlayDays);
  }
}

function _drawDuelOverlayCanvas(a, b, maxDays) {
  const daysLimit = Number(maxDays || _duelOverlayDays || 252);
  const cv = document.getElementById('duelOverlayCanvas');
  if (!cv) return;
  const wrap = cv.parentElement;
  const w = Math.max(260, (wrap ? wrap.clientWidth : 600));
  const h = 190;
  const dpr = window.devicePixelRatio || 1;
  cv.width = Math.round(w * dpr);
  cv.height = Math.round(h * dpr);
  cv.style.width = w + 'px';
  cv.style.height = h + 'px';
  const ctx = cv.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);

  const dates = Array.from(a.dateMap.keys()).filter((d) => b.dateMap.has(d)).sort().slice(-daysLimit);
  if (dates.length < 10) return;
  const bA = a.dateMap.get(dates[0]), bB = b.dateMap.get(dates[0]);
  const sA = dates.map((d) => ((a.dateMap.get(d) / bA) - 1) * 100);
  const sB = dates.map((d) => ((b.dateMap.get(d) / bB) - 1) * 100);
  let minV = Math.min(0, ...sA, ...sB);
  let maxV = Math.max(0, ...sA, ...sB);
  const pad = Math.max(3, (maxV - minV) * 0.12);
  minV -= pad; maxV += pad;

  const pL = 44, pR = 64, pT = 16, pB = 22;
  const gW = w - pL - pR, gH = h - pT - pB;
  const xOf = (i) => pL + (i / (dates.length - 1)) * gW;
  const yOf = (v) => pT + ((maxV - v) / Math.max(1e-6, maxV - minV)) * gH;

  const isDark = document.body.classList.contains('dark-theme');
  const gridCol = isDark ? 'rgba(148,163,184,0.14)' : 'rgba(15,23,42,0.10)';
  const txtCol = isDark ? '#94a3b8' : '#475569';

  // Grid & 0% line
  ctx.strokeStyle = gridCol;
  ctx.lineWidth = 1;
  ctx.font = '10px "JetBrains Mono", monospace';
  ctx.fillStyle = txtCol;
  ctx.textAlign = 'right';
  ctx.textBaseline = 'middle';
  [maxV - pad * 0.3, 0, minV + pad * 0.3].forEach((val) => {
    const yy = yOf(val);
    ctx.beginPath();
    if (val === 0) ctx.setLineDash([4, 3]); else ctx.setLineDash([]);
    ctx.moveTo(pL, yy); ctx.lineTo(w - pR, yy); ctx.stroke();
    ctx.fillText(`${val >= 0 ? '+' : ''}${val.toFixed(0)}%`, pL - 5, yy);
  });
  ctx.setLineDash([]);

  const drawLine = (arr, color) => {
    ctx.strokeStyle = color;
    ctx.lineWidth = 2.0;
    ctx.beginPath();
    arr.forEach((v, i) => {
      const x = xOf(i), y = yOf(v);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    const lastV = arr[arr.length - 1];
    ctx.fillStyle = color;
    ctx.textAlign = 'left';
    ctx.font = 'bold 10.5px "JetBrains Mono", monospace';
    ctx.fillText(`${lastV >= 0 ? '+' : ''}${lastV.toFixed(1)}%`, w - pR + 6, Math.max(pT + 6, Math.min(h - pB - 6, yOf(lastV))));
  };
  drawLine(sA, '#21b8f3');
  drawLine(sB, '#f59e0b');

  ctx.fillStyle = txtCol;
  ctx.textAlign = 'left';
  ctx.font = '10px "JetBrains Mono", monospace';
  ctx.fillText(dates[0], pL, h - 7);
  ctx.textAlign = 'right';
  ctx.fillText(dates[dates.length - 1], w - pR, h - 7);
}

function setComparePreset(a, b) {
  const iA = document.getElementById('cmpTickerA');
  const iB = document.getElementById('cmpTickerB');
  if (iA) iA.value = a;
  if (iB) iB.value = b;
  runTwoStockDuel();
}

async function runTwoStockDuel() {
  const iA = document.getElementById('cmpTickerA');
  const iB = document.getElementById('cmpTickerB');
  const out = document.getElementById('cmpDuelOut');
  const aiOut = document.getElementById('cmpDuelAiOut');
  if (!out) return;
  const rawA = (iA ? iA.value : '').trim() || 'QQQ';
  const rawB = (iB ? iB.value : '').trim() || 'SPY';
  if (aiOut) { aiOut.style.display = 'none'; aiOut.innerHTML = ''; }
  out.innerHTML = `<div class="muted" style="padding:12px 0;font-size:12.5px;">⏳ <b>${escapeHtml(rawA)}</b> vs <b>${escapeHtml(rawB)}</b> 2년 일봉 데이터를 병렬 분석 중입니다...</div>`;

  try {
    const [dA, dB] = await Promise.all([_fetchSymbolCandlesForSkill(rawA), _fetchSymbolCandlesForSkill(rawB)]);
    if (!dA || !dB) {
      out.innerHTML = `<div class="dn" style="padding:10px 0;font-size:12.5px;">⚠️ 종목 데이터를 찾지 못했습니다 (${!dA ? escapeHtml(rawA) : ''}${!dA && !dB ? ', ' : ''}${!dB ? escapeHtml(rawB) : ''}). 티커나 한글명을 확인해 주세요.</div>`;
      return;
    }
    const mA = _computeDuelMetrics(dA.ticker, dA.candles);
    const mB = _computeDuelMetrics(dB.ticker, dB.candles);
    const corr1y = _calcPairCorrelation(mA.dateMap, mB.dateMap);
    lastDuelState = { mA, mB, corr1y };

    const scoreOf = (m) => m.alignScore * 0.45 + m.ret3m * 0.6 - Math.abs(m.mdd1y) * 0.35 - m.vol20 * 0.25;
    const sA = scoreOf(mA), sB = scoreOf(mB);
    const badgeTxt = Math.abs(sA - sB) < 3
      ? '⚖️ 막상막하 · 성향에 따라 갈리는 자리'
      : (sA > sB ? `⚖️ 체력 비교: ${mA.ticker} 탄탄` : `⚖️ 체력 비교: ${mB.ticker} 탄탄`);
    const badgeCls = Math.abs(sA - sB) < 3 ? 'tag-neu' : 'tag-up';
    const pxFmt = (m) => m.isKr ? `${Math.round(m.price).toLocaleString('ko-KR')}원` : `$${m.price.toFixed(Math.abs(m.price) < 2 ? 4 : 2)}`;
    const winCls = (av, bv, higherGood = true) => {
      if (av === bv) return ['', ''];
      const aWin = higherGood ? av > bv : av < bv;
      return aWin ? ['up', 'muted'] : ['muted', 'up'];
    };
    const [w1mA, w1mB] = winCls(mA.ret1m, mB.ret1m, true);
    const [w3mA, w3mB] = winCls(mA.ret3m, mB.ret3m, true);
    const [w1yA, w1yB] = winCls(mA.ret1y, mB.ret1y, true);
    const [wMddA, wMddB] = winCls(Math.abs(mA.mdd1y), Math.abs(mB.mdd1y), false);
    const [wVolA, wVolB] = winCls(mA.vol20, mB.vol20, false);
    const [wAlA, wAlB] = winCls(mA.alignScore, mB.alignScore, true);
    const [wDrA, wDrB] = winCls(Math.abs(mA.volDragPct), Math.abs(mB.volDragPct), false);
    const [wRvA, wRvB] = winCls(mA.retVolScore, mB.retVolScore, true);

    const corrDesc = corr1y == null ? '산출 대기' : `${corr1y.toFixed(2)} (${Math.abs(corr1y) >= 0.75 ? '높은 동조' : (Math.abs(corr1y) >= 0.4 ? '보통 동조' : '분산 효과 우수')})`;

    out.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;margin:10px 0 8px 0;">
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          <span class="${badgeCls}" style="font-size:12px;font-weight:700;padding:3px 9px;">${escapeHtml(badgeTxt)}</span>
          <span class="muted" style="font-size:11.6px;">1년 상관계수: <b style="color:var(--text);">${corrDesc}</b></span>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          <button type="button" class="tv-icon-btn" style="height:26px;padding:0 8px;font-size:11px;" onclick="jumpFromSkillToChart('${mA.ticker}')">📈 ${escapeHtml(mA.ticker)} 차트</button>
          <button type="button" class="tv-icon-btn" style="height:26px;padding:0 8px;font-size:11px;" onclick="jumpFromSkillToChart('${mB.ticker}')">📈 ${escapeHtml(mB.ticker)} 차트</button>
          <button type="button" class="btn" id="btnDuelAi" style="height:26px;padding:0 10px;font-size:11.5px;" onclick="requestTwoStockDuelAI()">✨ AI 맞대결 첨언</button>
        </div>
      </div>
      <div class="duel-grid">
        <div class="duel-canvas-wrap">
          <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap;font-size:11px;margin-bottom:4px;">
            <span><b style="color:#21b8f3;">● ${escapeHtml(mA.ticker)}</b> vs <b style="color:#f59e0b;">● ${escapeHtml(mB.ticker)}</b></span>
            <span style="display:inline-flex;gap:3px;">
              <button type="button" class="radar-fbtn duel-range-btn ${_duelOverlayDays===63?'active':''}" data-days="63" style="padding:1px 6px;font-size:10px;" onclick="setDuelOverlayRange(63)">3M</button>
              <button type="button" class="radar-fbtn duel-range-btn ${_duelOverlayDays===126?'active':''}" data-days="126" style="padding:1px 6px;font-size:10px;" onclick="setDuelOverlayRange(126)">6M</button>
              <button type="button" class="radar-fbtn duel-range-btn ${_duelOverlayDays===252?'active':''}" data-days="252" style="padding:1px 6px;font-size:10px;" onclick="setDuelOverlayRange(252)">1Y</button>
            </span>
          </div>
          <canvas id="duelOverlayCanvas"></canvas>
          <div class="muted" style="font-size:10.5px;margin-top:3px;">※ 선택 기간 공통 거래일 첫날 = 0% 기준 정규화 누적 수익률 비교</div>
        </div>
        <div class="tbl-wrap">
          <table class="duel-table">
            <thead>
              <tr><th>핵심 체력 지표</th><th style="color:#21b8f3;">${escapeHtml(mA.ticker)}</th><th style="color:#f59e0b;">${escapeHtml(mB.ticker)}</th></tr>
            </thead>
            <tbody>
              <tr><td>현재가 (오늘)</td><td><b>${pxFmt(mA)}</b> <span class="muted">(${mA.ret1d >= 0 ? '+' : ''}${mA.ret1d}%)</span></td><td><b>${pxFmt(mB)}</b> <span class="muted">(${mB.ret1d >= 0 ? '+' : ''}${mB.ret1d}%)</span></td></tr>
              <tr><td>1개월 / 3개월</td><td class="${w3mA}">${mA.ret1m >= 0 ? '+' : ''}${mA.ret1m}% / <b>${mA.ret3m >= 0 ? '+' : ''}${mA.ret3m}%</b></td><td class="${w3mB}">${mB.ret1m >= 0 ? '+' : ''}${mB.ret1m}% / <b>${mB.ret3m >= 0 ? '+' : ''}${mB.ret3m}%</b></td></tr>
              <tr><td>1년 수익률</td><td class="${w1yA}"><b>${mA.ret1y >= 0 ? '+' : ''}${mA.ret1y}%</b></td><td class="${w1yB}"><b>${mB.ret1y >= 0 ? '+' : ''}${mB.ret1y}%</b></td></tr>
              <tr><td>1년 최대낙폭(MDD)</td><td class="${wMddA}"><b>${mA.mdd1y}%</b></td><td class="${wMddB}"><b>${mB.mdd1y}%</b></td></tr>
              <tr><td>연변동성 (20일)</td><td class="${wVolA}"><b>${mA.vol20}%</b></td><td class="${wVolB}"><b>${mB.vol20}%</b></td></tr>
              <tr><td>정배열 점수</td><td class="${wAlA}"><b>${mA.alignScore}점</b> (${mA.alignLabel})</td><td class="${wAlB}"><b>${mB.alignScore}점</b> (${mB.alignLabel})</td></tr>
              <tr><td>RSI / T3 추세</td><td>${mA.rsi14} · ${escapeHtml(mA.t3Trend)}</td><td>${mB.rsi14} · ${escapeHtml(mB.t3Trend)}</td></tr>
              <tr><td>변동성 드래그</td><td class="${wDrA}">${mA.leverageL}x 연 <b>${mA.volDragPct}%</b></td><td class="${wDrB}">${mB.leverageL}x 연 <b>${mB.volDragPct}%</b></td></tr>
              <tr><td>수익/변동성 효율</td><td class="${wRvA}"><b>${mA.retVolScore}</b></td><td class="${wRvB}"><b>${mB.retVolScore}</b></td></tr>
            </tbody>
          </table>
        </div>
      </div>
    `;
    setTimeout(() => _drawDuelOverlayCanvas(mA, mB), 20);
  } catch (e) {
    out.innerHTML = `<div class="dn" style="padding:10px 0;font-size:12.5px;">⚠️ 비교 분석 오류: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</div>`;
  }
}

async function requestTwoStockDuelAI() {
  const aiOut = document.getElementById('cmpDuelAiOut');
  const btn = document.getElementById('btnDuelAi');
  if (!aiOut || !lastDuelState) return;
  const { mA, mB, corr1y } = lastDuelState;
  const stripMap = (m) => {
    const { dateMap, ...rest } = m;
    return rest;
  };
  aiOut.style.display = 'block';
  aiOut.innerHTML = `<div class="mentor-card"><span class="muted" style="font-size:12px;">✨ AI가 <b>${escapeHtml(mA.ticker)}</b> vs <b>${escapeHtml(mB.ticker)}</b> 체력·속보를 교차 비교 중입니다...</span></div>`;
  if (btn) { btn.disabled = true; btn.textContent = '⏳ 분석 중...'; }
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/stock-mentor`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        task: 'compare',
        stockA: stripMap(mA),
        stockB: stripMap(mB),
        corr1y,
        brainContext: typeof BRAIN_CTX !== 'undefined' ? BRAIN_CTX : {},
      }),
    });
    const j = await r.json();
    if (!j || j.status !== 'OK' || !j.compare) throw new Error((j && j.error) || '응답 오류');
    const c = j.compare;
    aiOut.innerHTML = `
      <div class="mentor-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:7px;">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="tag-up" style="font-size:11.2px;font-weight:700;">${escapeHtml(c.verdict_badge)}</span>
            <b style="font-size:13px;color:var(--text);">${escapeHtml(c.headline)}</b>
          </div>
          <span class="pill" style="font-size:10.3px;">${escapeHtml(j.model || 'Gemini')}${j.cached ? ' · 캐시' : ''}</span>
        </div>
        <div class="mentor-grid">
          <div class="mentor-block"><b style="color:#21b8f3;">${escapeHtml(mA.ticker)} 강점</b><div class="muted" style="margin-top:3px;">${escapeHtml(c.a_edge)}</div></div>
          <div class="mentor-block"><b style="color:#f59e0b;">${escapeHtml(mB.ticker)} 강점</b><div class="muted" style="margin-top:3px;">${escapeHtml(c.b_edge)}</div></div>
        </div>
        <div style="margin-top:7px;font-size:11.8px;color:var(--text-2);">🧭 <b>성향·상황별 체크:</b> ${escapeHtml(c.situation_fit)}</div>
        <div style="margin-top:6px;padding:6px 9px;border-radius:7px;background:rgba(242,54,69,0.08);border:1px solid rgba(242,54,69,0.28);font-size:11.5px;">
          <b class="dn">🛡️ 구도 반전 신호:</b> ${escapeHtml(c.devil_advocate)}
        </div>
      </div>`;
  } catch (e) {
    aiOut.innerHTML = `<div class="mentor-card"><span class="dn" style="font-size:12px;">⚠️ AI 비교 첨언 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span></div>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '✨ AI 맞대결 첨언'; }
  }
}

// --- #68-2: EARNINGS SUMMARY ---
async function runEarningsSkill() {
  const inp = document.getElementById('earnTickerInp');
  const memoInp = document.getElementById('earnMemoInp');
  const out = document.getElementById('earnSkillOut');
  const btn = document.getElementById('btnEarnSkill');
  if (!out) return;
  const rawTk = (inp ? inp.value : '').trim() || currentChartTicker || 'NVDA';
  const tk = normalizeTicker(rawTk);
  const userMemo = String(memoInp ? memoInp.value : '').trim().slice(0, 400);
  out.innerHTML = `<div class="mentor-card"><span class="muted" style="font-size:12px;">⏳ <b>${escapeHtml(tk)}</b> 최근 속보·캘린더 예상치·가격 위치를 확인하는 중입니다...</span></div>`;
  if (btn) { btn.disabled = true; btn.textContent = '⏳ 요약 중...'; }
  try {
    let price = null, ret20d = null, ret60d = null;
    const d = await _fetchSymbolCandlesForSkill(tk, '6mo');
    if (d && d.candles.length >= 25) {
      const n = d.candles.length;
      price = Number(d.candles[n - 1].close);
      ret20d = Number((((price / d.candles[Math.max(0, n - 21)].close) - 1) * 100).toFixed(1));
      ret60d = Number((((price / d.candles[Math.max(0, n - 61)].close) - 1) * 100).toFixed(1));
    }
    let calendarEst = '';
    if (typeof macroCalData !== 'undefined' && macroCalData && Array.isArray(macroCalData.events)) {
      const ev = macroCalData.events.find((e) => e.type === 'EARN' && e.ticker === tk);
      if (ev) calendarEst = `${ev.title} (${ev.est || '컨센서스 대기'})`;
    }
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/stock-mentor`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        task: 'earnings',
        ticker: tk,
        price,
        ret20d,
        ret60d,
        calendarEst,
        userMemo,
        brainContext: typeof BRAIN_CTX !== 'undefined' ? BRAIN_CTX : {},
      }),
    });
    const j = await r.json();
    if (!j || j.status !== 'OK' || !j.earnings) throw new Error((j && j.error) || '응답 오류');
    const er = j.earnings;
    const ptsHtml = (er.key_points || []).map((p) => `<li>${escapeHtml(p)}</li>`).join('');
    out.innerHTML = `
      <div class="mentor-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:7px;">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="tag-neu" style="font-size:11.2px;font-weight:700;">${escapeHtml(er.verdict_badge)}</span>
            <b style="font-size:13px;color:var(--text);">${escapeHtml(er.headline)}</b>
          </div>
          <span class="pill" style="font-size:10.3px;">${escapeHtml(j.model || 'Gemini')} · 속보 ${j.news_count ?? 0}건</span>
        </div>
        <ul style="margin:4px 0 8px 18px;font-size:12px;line-height:1.55;color:var(--text);">${ptsHtml}</ul>
        <div class="mentor-grid">
          <div class="mentor-block"><b class="up">긍정 촉매 체크</b><div class="muted" style="margin-top:3px;">${escapeHtml(er.bull_catalysts)}</div></div>
          <div class="mentor-block"><b class="dn">실적 전후 주의 포인트</b><div class="muted" style="margin-top:3px;">${escapeHtml(er.risk_watch)}</div></div>
        </div>
        <div style="margin-top:7px;font-size:11.6px;color:var(--text-2);">📊 ${escapeHtml(er.chart_spot_note)}</div>
        <div class="muted" style="margin-top:5px;font-size:10.7px;">ℹ️ ${escapeHtml(er.data_honesty_note)} (입력 메모는 서버에 저장되지 않습니다)</div>
      </div>`;
  } catch (e) {
    out.innerHTML = `<div class="mentor-card"><span class="dn" style="font-size:12px;">⚠️ 어닝스 요약 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span></div>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '📑 어닝스 요약'; }
  }
}

// --- #68-3: SIMPLE DCF VALUATION ---
function _calcDcfFairValue(fcf, gPct, waccPct, termGPct) {
  const g = gPct / 100, w = waccPct / 100, tg = termGPct / 100;
  if (!(fcf > 0) || w <= tg + 0.01) return null;
  let pv = 0, cur = fcf;
  for (let yr = 1; yr <= 5; yr++) {
    cur *= (1 + g);
    pv += cur / Math.pow(1 + w, yr);
  }
  const tv = (cur * (1 + tg)) / (w - tg);
  pv += tv / Math.pow(1 + w, 5);
  return pv;
}

async function syncDcfFromChart() {
  const tkInp = document.getElementById('dcfTickerInp');
  const pxInp = document.getElementById('dcfPriceInp');
  const fcfInp = document.getElementById('dcfFcfInp');
  const rawTk = (tkInp ? tkInp.value : '').trim() || currentChartTicker || 'QQQ';
  const tk = normalizeTicker(rawTk);
  if (tkInp) tkInp.value = tk;
  let price = (lastChartSnapshot && lastChartSnapshot.ticker === tk) ? lastChartSnapshot.price : null;
  if (!(price > 0)) {
    const d = await _fetchSymbolCandlesForSkill(tk, '3mo');
    if (d && d.candles.length) price = d.candles[d.candles.length - 1].close;
  }
  if (price > 0 && pxInp) {
    const isKr = /\.(KS|KQ)$/.test(tk);
    pxInp.value = isKr ? String(Math.round(price)) : String(Number(price.toFixed(2)));
    if (fcfInp && !(Number(fcfInp.value) > 0)) {
      // Explicitly labeled example assumption (~4% FCF yield = Price / 25)
      fcfInp.value = isKr ? String(Math.round(price / 25)) : String(Number((price / 25).toFixed(2)));
    }
  }
  recalcDcfModel();
}

function recalcDcfModel() {
  const matOut = document.getElementById('dcfMatrixOut');
  if (!matOut) return;
  const ticker = normalizeTicker((document.getElementById('dcfTickerInp')?.value || currentChartTicker || 'QQQ').trim());
  const price = Number(document.getElementById('dcfPriceInp')?.value || 0);
  const fcf = Number(document.getElementById('dcfFcfInp')?.value || 0);
  const g = Number(document.getElementById('dcfGrowthInp')?.value ?? 10);
  const wacc = Number(document.getElementById('dcfWaccInp')?.value ?? 9.5);
  const tg = Number(document.getElementById('dcfTermInp')?.value ?? 2.5);
  const isKr = /\.(KS|KQ)$/.test(ticker);
  const fmt = (v) => v == null ? '-' : (isKr ? `${Math.round(v).toLocaleString('ko-KR')}원` : `$${v.toFixed(2)}`);

  if (!(price > 0 && fcf > 0)) {
    matOut.innerHTML = `<div class="muted" style="font-size:12px;">종목 현재가를 불러오거나 <b>현재가 · 주당 FCF</b>를 입력해 주세요. (현재가는 사실, FCF·성장률·할인율은 직접 조정하는 가정입니다.)</div>`;
    return;
  }
  if (wacc <= tg + 1.0) {
    matOut.innerHTML = `<div class="dn" style="font-size:12px;">⚠️ 할인율(WACC ${wacc}%)은 영구성장률(${tg}%)보다 최소 <b>1%p 이상</b> 높아야 계산이 안정됩니다.</div>`;
    return;
  }

  const bear = _calcDcfFairValue(fcf, g - 3, wacc + 1, tg);
  const base = _calcDcfFairValue(fcf, g, wacc, tg);
  const bull = _calcDcfFairValue(fcf, g + 3, Math.max(tg + 1.2, wacc - 1), tg);
  const marginPct = base != null ? Number((((base / price) - 1) * 100).toFixed(1)) : 0;
  const badge = marginPct >= 15
    ? '☀️ 가정상 여유 폭 있음'
    : (marginPct <= -15 ? '🔥 현재가에 높은 기대 반영 주의' : '⛅ 현재가 부근 균형 자리');
  const bCls = marginPct >= 15 ? 'tag-up' : (marginPct <= -15 ? 'tag-dn' : 'tag-neu');

  const vol20Pct = (lastChartSnapshot && lastChartSnapshot.ticker === ticker && lastChartSnapshot.volDrag)
    ? lastChartSnapshot.volDrag.sigma20Pct
    : null;
  lastDcfState = {
    ticker,
    price,
    fcfPerShare: fcf,
    growthPct: g,
    waccPct: wacc,
    termGrowthPct: tg,
    fairBear: bear ? Number(bear.toFixed(2)) : null,
    fairBase: base ? Number(base.toFixed(2)) : null,
    fairBull: bull ? Number(bull.toFixed(2)) : null,
    marginPct,
    vol20Pct,
  };

  const wRows = [wacc - 1, wacc, wacc + 1];
  const gCols = [g - 3, g, g + 3];
  const mRows = wRows.map((wv) => {
    const cells = gCols.map((gv) => {
      const val = _calcDcfFairValue(fcf, gv, Math.max(tg + 1.1, wv), tg);
      const isBase = wv === wacc && gv === g;
      const gap = val != null ? ((val / price) - 1) * 100 : null;
      const cls = gap == null ? 'muted' : (gap >= 10 ? 'up' : (gap <= -10 ? 'dn' : ''));
      return `<td class="${cls}" style="${isBase ? 'border:1px solid var(--primary);background:var(--surface-2);font-weight:700;' : ''}">${fmt(val)}<br><span class="muted" style="font-size:10px;">${gap != null ? `${gap >= 0 ? '+' : ''}${gap.toFixed(0)}%` : '-'}</span></td>`;
    }).join('');
    return `<tr><td class="muted"><b>WACC ${wv.toFixed(1)}%</b></td>${cells}</tr>`;
  }).join('');

  matOut.innerHTML = `
    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:8px;">
      <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
        <span class="${bCls}" style="font-size:11.4px;font-weight:700;">${badge}</span>
        <span style="font-size:12px;">기본 괴리율 <b class="${marginPct >= 0 ? 'up' : 'dn'}">${marginPct >= 0 ? '+' : ''}${marginPct}%</b></span>
      </div>
      <span class="pill" style="font-size:10.4px;">사실: 현재가 ${fmt(price)} | 가정: FCF·성장·WACC</span>
    </div>
    <div class="grid3" style="gap:8px;margin-bottom:8px;">
      <div class="mentor-block" style="text-align:center;"><div class="muted" style="font-size:11px;">보수 (성장-3% / WACC+1%)</div><b style="font-size:14px;">${fmt(bear)}</b></div>
      <div class="mentor-block" style="text-align:center;border-color:var(--primary);"><div class="muted" style="font-size:11px;">기본 가정 적정가</div><b style="font-size:15px;color:var(--primary);">${fmt(base)}</b></div>
      <div class="mentor-block" style="text-align:center;"><div class="muted" style="font-size:11px;">낙관 (성장+3% / WACC-1%)</div><b style="font-size:14px;">${fmt(bull)}</b></div>
    </div>
    <div class="tbl-wrap">
      <table class="dcf-matrix">
        <thead><tr><th>할인율 \\ 성장률</th><th>${(g - 3).toFixed(1)}%</th><th>${g.toFixed(1)}% (기본)</th><th>${(g + 3).toFixed(1)}%</th></tr></thead>
        <tbody>${mRows}</tbody>
      </table>
    </div>
    <div style="margin-top:8px;display:flex;justify-content:flex-end;">
      <button type="button" class="btn" id="btnDcfAi" style="padding:5px 11px;font-size:11.6px;" onclick="requestDcfAiAudit()">✨ AI 가정 점검 &amp; 역질문</button>
    </div>
  `;
}

async function requestDcfAiAudit() {
  const aiOut = document.getElementById('dcfAiOut');
  const btn = document.getElementById('btnDcfAi');
  if (!aiOut || !lastDcfState) return;
  aiOut.style.display = 'block';
  aiOut.innerHTML = `<div class="mentor-card"><span class="muted" style="font-size:12px;">✨ AI가 입력한 DCF 가정의 현실성과 민감도를 감사 중입니다...</span></div>`;
  if (btn) { btn.disabled = true; btn.textContent = '⏳ 점검 중...'; }
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/stock-mentor`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        task: 'dcf',
        ...lastDcfState,
        brainContext: typeof BRAIN_CTX !== 'undefined' ? BRAIN_CTX : {},
      }),
    });
    const j = await r.json();
    if (!j || j.status !== 'OK' || !j.audit) throw new Error((j && j.error) || '응답 오류');
    const a = j.audit;
    aiOut.innerHTML = `
      <div class="mentor-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px;">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="tag-neu" style="font-size:11.2px;font-weight:700;">${escapeHtml(a.verdict_badge)}</span>
            <b style="font-size:12.8px;">${escapeHtml(a.headline)}</b>
          </div>
          <span class="pill" style="font-size:10.3px;">${escapeHtml(j.model || 'Gemini')}${j.cached ? ' · 캐시' : ''}</span>
        </div>
        <div style="font-size:11.8px;color:var(--text-2);margin-bottom:5px;">🔍 ${escapeHtml(a.assumption_audit)}</div>
        <div style="font-size:11.6px;" class="muted">⚡ ${escapeHtml(a.sensitivity_note)}</div>
        <div style="margin-top:6px;padding:6px 9px;border-radius:7px;background:rgba(133,134,255,0.09);border:1px solid rgba(133,134,255,0.28);font-size:11.6px;">
          <b>❓ 제1원칙 역질문:</b> ${escapeHtml(a.reverse_question)}
        </div>
      </div>`;
  } catch (e) {
    aiOut.innerHTML = `<div class="mentor-card"><span class="dn" style="font-size:12px;">⚠️ AI 가정 점검 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span></div>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '✨ AI 가정 점검 & 역질문'; }
  }
}

// --- #68-5: INDUSTRY -> BENEFICIARIES VALUE-CHAIN RESEARCH ---
function setIndustryPreset(topic) {
  const inp = document.getElementById('indTopicInp');
  if (inp) inp.value = topic;
  runIndustrySkill();
}

async function runIndustrySkill() {
  const inp = document.getElementById('indTopicInp');
  const out = document.getElementById('indResearchOut');
  const btn = document.getElementById('btnIndSkill');
  if (!out) return;
  const topic = String(inp ? inp.value : '').trim().slice(0, 80);
  if (topic.length < 2) {
    out.innerHTML = `<div class="muted" style="font-size:12px;">조사할 산업·테마를 2자 이상 입력하거나 위 빠른 버튼을 눌러주세요.</div>`;
    return;
  }
  out.innerHTML = `<div class="mentor-card"><span class="muted" style="font-size:12px;">⏳ <b>${escapeHtml(topic)}</b> 병목·밸류체인 수혜 구조를 정리 중입니다...</span></div>`;
  if (btn) { btn.disabled = true; btn.textContent = '⏳ 리서치 중...'; }
  try {
    const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
    const r = await fetch(`${base}/api/stock-mentor`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        task: 'industry',
        topic,
        brainContext: typeof BRAIN_CTX !== 'undefined' ? BRAIN_CTX : {},
      }),
    });
    const j = await r.json();
    if (!j || j.status !== 'OK' || !j.research) throw new Error((j && j.error) || '응답 오류');
    const rs = j.research;
    const firstSyms = [];
    const tiersHtml = (rs.value_chain || []).map((tier) => {
      const chips = (tier.tickers || []).map((t) => {
        if (firstSyms.length < 2) firstSyms.push(t.symbol);
        return `<button type="button" class="tv-icon-btn" style="height:auto;padding:4px 8px;font-size:11.2px;display:inline-flex;align-items:center;gap:4px;" onclick="jumpFromSkillToChart('${escapeHtml(t.symbol)}')" title="${escapeHtml(t.role || '')} · 클릭 시 차트 이동"><b>${escapeHtml(t.name)}</b> <span class="muted">(${escapeHtml(t.symbol)})</span></button>`;
      }).join('');
      return `
        <div class="vchain-tier">
          <div style="font-weight:700;font-size:12px;color:var(--text);margin-bottom:2px;">${escapeHtml(tier.tier)}</div>
          <div class="muted" style="font-size:11.2px;margin-bottom:6px;">${escapeHtml(tier.desc)}</div>
          <div style="display:flex;flex-wrap:wrap;gap:5px;">${chips}</div>
        </div>`;
    }).join('');
    const duelBtn = firstSyms.length >= 2
      ? `<button type="button" class="tv-icon-btn" style="height:24px;padding:0 8px;font-size:11px;" onclick="jumpFromSkillToCompare('${escapeHtml(firstSyms[0])}', '${escapeHtml(firstSyms[1])}')">⚖️ ${escapeHtml(firstSyms[0])} vs ${escapeHtml(firstSyms[1])} 맞대결</button>`
      : '';
    out.innerHTML = `
      <div class="mentor-card">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:6px;margin-bottom:6px;">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="tag-up" style="font-size:11.2px;font-weight:700;">${escapeHtml(rs.industry_weather)}</span>
            <b style="font-size:13px;">${escapeHtml(rs.headline)}</b>
          </div>
          <div style="display:flex;gap:5px;align-items:center;flex-wrap:wrap;">
            ${duelBtn}
            <span class="pill" style="font-size:10.3px;">${escapeHtml(j.model || 'Gemini')}${j.cached ? ' · 캐시' : ''}</span>
          </div>
        </div>
        <div style="font-size:11.7px;color:var(--text-2);margin-bottom:8px;">🔑 <b>핵심 병목:</b> ${escapeHtml(rs.bottleneck_key)}</div>
        <div class="vchain-grid">${tiersHtml}</div>
        <div style="margin-top:8px;padding:6px 9px;border-radius:7px;background:rgba(242,54,69,0.08);border:1px solid rgba(242,54,69,0.28);font-size:11.5px;">
          <b class="dn">🛡️ 가설 무효화 리스크:</b> ${escapeHtml(rs.risk_invalidator)}
        </div>
      </div>`;
  } catch (e) {
    out.innerHTML = `<div class="mentor-card"><span class="dn" style="font-size:12px;">⚠️ 산업 리서치 실패: ${escapeHtml(e.message || '잠시 후 다시 시도해 주세요')}</span></div>`;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '🏭 수혜주 리서치'; }
  }
}
