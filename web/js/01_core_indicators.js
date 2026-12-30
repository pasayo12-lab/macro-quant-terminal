const SUPABASE_URL = 'https://yugmefcgtawwtgfxvmpj.supabase.co';
const SUPABASE_KEY = 'sb_publishable_UYxl1e7JZVgKl60EBEqrDQ_iXL-ZZhU';
const IS_LOCAL_SERVER = (window.location.hostname === '127.0.0.1' || window.location.hostname === 'localhost');
const IS_VERCEL = window.location.hostname.endsWith('.vercel.app');
const API_BASE = IS_LOCAL_SERVER ? '' : 'http://127.0.0.1:8765';
const LIVE_RELAY_BASE = IS_VERCEL ? '' : 'https://macro-quant-terminal.vercel.app';

// --- CLIENT-SIDE LIVE YAHOO v8 PARSER (FOR ALL GLOBAL TICKERS ON WEB) ---
// v3.7.2: Unified Wilder RMA RSI (exact match with Chart RSI series!)
function calcRSI(closes, period = 14) {
  if (!closes || closes.length <= period) return 50.0;
  let avgGain = 0, avgLoss = 0;
  for (let i = 1; i <= period; i++) {
    const diff = closes[i] - closes[i - 1];
    if (diff > 0) avgGain += diff; else avgLoss -= diff;
  }
  avgGain /= period;
  avgLoss /= period;
  for (let i = period + 1; i < closes.length; i++) {
    const diff = closes[i] - closes[i - 1];
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? -diff : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
  }
  const rs = avgGain / Math.max(avgLoss, 1e-9);
  return Math.round((100 - 100 / (1 + rs)) * 10) / 10;
}

// v3.7.2: Shared ATR-14 helper (removes duplicated loops across 02/03/04)
function calcATR14(candles, fallbackPct = 0.04) {
  if (!Array.isArray(candles) || candles.length < 2) {
    const lastC = (candles && candles.length) ? (Number(candles[candles.length - 1].close) || 1) : 1;
    return lastC * fallbackPct;
  }
  let atrSum = 0, atrCnt = 0;
  const start = Math.max(1, candles.length - 14);
  for (let i = start; i < candles.length; i++) {
    const c = candles[i], p = candles[i - 1];
    const tr = Math.max(c.high - c.low, Math.abs(c.high - p.close), Math.abs(c.low - p.close));
    if (Number.isFinite(tr)) { atrSum += tr; atrCnt++; }
  }
  const lastC = Number(candles[candles.length - 1].close) || 1;
  return atrCnt > 0 ? atrSum / atrCnt : lastC * fallbackPct;
}

function calcMA(candles, period) {
  const out = [];
  for (let i = period - 1; i < candles.length; i++) {
    let sum = 0;
    for (let j = i - period + 1; j <= i; j++) sum += candles[j].close;
    out.push({ time: candles[i].time, value: Math.round((sum / period) * 100) / 100 });
  }
  return out;
}

// v3.7.2: 2-min TTL cache + inflight Promise dedup + 2y->1y/3mo zero-network slice
const _yfChartCache = new Map();
const _yfInflight = new Map();
const _YF_TTL_MS = 120000;
const _YF_MAX_KEYS = 80;

function _sliceYahooResultByDays(res, daysBack) {
  const ts = res && res.timestamp;
  const q0 = res && res.indicators && res.indicators.quote && res.indicators.quote[0];
  if (!Array.isArray(ts) || !ts.length || !q0) return null;
  const cutoff = Math.floor(Date.now() / 1000) - daysBack * 86400;
  let startIdx = ts.findIndex(t => t >= cutoff);
  if (startIdx < 0 || ts.length - startIdx < 12) return null;
  const sliceArr = (arr) => Array.isArray(arr) ? arr.slice(startIdx) : arr;
  return {
    ...res,
    timestamp: ts.slice(startIdx),
    indicators: {
      ...res.indicators,
      quote: [{
        open: sliceArr(q0.open),
        high: sliceArr(q0.high),
        low: sliceArr(q0.low),
        close: sliceArr(q0.close),
        volume: sliceArr(q0.volume),
      }],
    },
  };
}

async function fetchLiveYahooChart(ticker, range = '1y', interval = '1d') {
  const base = IS_VERCEL ? '' : LIVE_RELAY_BASE;
  if (!IS_VERCEL && !LIVE_RELAY_BASE) return null;
  const cacheKey = `${ticker}__${range}__${interval}`;
  const now = Date.now();
  const cached = _yfChartCache.get(cacheKey);
  if (cached && now - cached.ts < _YF_TTL_MS) return cached.val;

  // Reuse cached 2y/1d payload for 1y/1d or 3mo/1d requests (0ms, zero extra network!)
  if (interval === '1d' && (range === '1y' || range === '3mo')) {
    const big = _yfChartCache.get(`${ticker}__2y__1d`);
    if (big && big.val && now - big.ts < _YF_TTL_MS) {
      const sliced = _sliceYahooResultByDays(big.val.res, range === '3mo' ? 100 : 370);
      if (sliced) return { res: sliced, resolvedTicker: big.val.resolvedTicker };
    }
  }

  if (_yfInflight.has(cacheKey)) return _yfInflight.get(cacheKey);

  const p = (async () => {
    let tkTry = ticker;
    for (let attempt = 0; attempt < 2; attempt++) {
      const r = await fetch(`${base}/api/chart?ticker=${encodeURIComponent(tkTry)}&range=${encodeURIComponent(range)}&interval=${encodeURIComponent(interval)}`);
      if (r.ok) {
        const j = await r.json();
        const res = j && j.chart && j.chart.result && j.chart.result[0];
        if (res && res.timestamp && res.timestamp.length > 10) {
          const val = { res, resolvedTicker: tkTry };
          if (_yfChartCache.size >= _YF_MAX_KEYS) _yfChartCache.delete(_yfChartCache.keys().next().value);
          _yfChartCache.set(cacheKey, { ts: Date.now(), val });
          if (tkTry !== ticker) _yfChartCache.set(`${tkTry}__${range}__${interval}`, { ts: Date.now(), val });
          return val;
        }
      }
      if (attempt === 0 && tkTry.endsWith('.KS')) {
        tkTry = tkTry.replace('.KS', '.KQ'); // Auto-retry KOSDAQ
      } else break;
    }
    return null;
  })().finally(() => {
    _yfInflight.delete(cacheKey);
  });

  _yfInflight.set(cacheKey, p);
  return p;
}

function parseYahooToChartData(res, ticker, isIntraday = false) {
  const ts = res.timestamp || [];
  const q = (res.indicators && res.indicators.quote && res.indicators.quote[0]) || {};
  const byKey = new Map();
  const isKrVol = document.body.classList.contains('kr-colors');
  for (let i = 0; i < ts.length; i++) {
    const o = q.open[i], h = q.high[i], l = q.low[i], c = q.close[i], v = q.volume[i] || 0;
    if (o == null || h == null || l == null || c == null) continue;
    const dec = Math.abs(c) < 2 ? 4 : 2;
    const tKey = isIntraday ? Number(ts[i]) : new Date(ts[i] * 1000).toISOString().slice(0, 10);
    if (isIntraday && (!Number.isFinite(tKey) || tKey <= 0)) continue;
    byKey.set(tKey, {
      candle: { time: tKey, open: +o.toFixed(dec), high: +h.toFixed(dec), low: +l.toFixed(dec), close: +c.toFixed(dec) },
      vol: { time: tKey, value: v, color: c >= o ? (isKrVol ? 'rgba(251,113,133,0.40)' : 'rgba(34,197,94,0.40)') : (isKrVol ? 'rgba(96,165,250,0.40)' : 'rgba(239,68,68,0.40)') },
    });
  }
  const sortedKeys = isIntraday
    ? Array.from(byKey.keys()).sort((a, b) => a - b)
    : Array.from(byKey.keys()).sort();
  const candles = sortedKeys.map(k => byKey.get(k).candle);
  const volumes = sortedKeys.map(k => byKey.get(k).vol);
  return {
    ticker,
    candles,
    volumes,
    ma20: calcMA(candles, 20),
    ma60: calcMA(candles, 60),
    ma200: calcMA(candles, 200),
  };
}

function calcRSISeries(candles, period = 14) {
  if (!candles || candles.length <= period) return [];
  const out = [];
  for (let i = 0; i < period; i++) out.push({ time: candles[i].time });
  let avgGain = 0, avgLoss = 0;
  for (let i = 1; i <= period; i++) {
    const diff = candles[i].close - candles[i - 1].close;
    if (diff > 0) avgGain += diff; else avgLoss -= diff;
  }
  avgGain /= period;
  avgLoss /= period;
  const rs0 = avgGain / Math.max(avgLoss, 1e-9);
  out.push({ time: candles[period].time, value: Math.round((100 - 100 / (1 + rs0)) * 100) / 100 });
  for (let i = period + 1; i < candles.length; i++) {
    const diff = candles[i].close - candles[i - 1].close;
    const gain = diff > 0 ? diff : 0;
    const loss = diff < 0 ? -diff : 0;
    avgGain = (avgGain * (period - 1) + gain) / period;
    avgLoss = (avgLoss * (period - 1) + loss) / period;
    const rs = avgGain / Math.max(avgLoss, 1e-9);
    out.push({ time: candles[i].time, value: Math.round((100 - 100 / (1 + rs)) * 100) / 100 });
  }
  return out;
}

function calcEMA(values, period) {
  const k = 2 / (period + 1);
  const out = new Array(values.length).fill(null);
  if (values.length < period) return out;
  let sum = 0;
  for (let i = 0; i < period; i++) sum += values[i];
  out[period - 1] = sum / period;
  for (let i = period; i < values.length; i++) {
    out[i] = values[i] * k + out[i - 1] * (1 - k);
  }
  return out;
}

function calcMACDSeries(candles, fast = 12, slow = 26, sig = 9) {
  if (!candles || candles.length < slow + sig) return { macd: [], signal: [], hist: [] };
  const closes = candles.map(c => c.close);
  const emaFast = calcEMA(closes, fast);
  const emaSlow = calcEMA(closes, slow);
  const macdRaw = [];
  const macdIdx = [];
  for (let i = 0; i < closes.length; i++) {
    if (emaFast[i] != null && emaSlow[i] != null) {
      macdRaw.push(emaFast[i] - emaSlow[i]);
      macdIdx.push(i);
    }
  }
  const sigRaw = calcEMA(macdRaw, sig);
  const macdMap = new Map(), sigMap = new Map(), histMap = new Map();
  const isKr = document.body.classList.contains('kr-colors');
  // TradingView 4-Color Momentum Histogram (accelerate vs decelerate!)
  const upStrong = isKr ? '#f04452' : '#26a69a';
  const upWeak   = isKr ? '#fda4af' : '#b2dfdb';
  const dnStrong = isKr ? '#3182f6' : '#ff5252';
  const dnWeak   = isKr ? '#93c5fd' : '#ffcdd2';
  let prevH = null;
  for (let j = 0; j < macdRaw.length; j++) {
    const t = candles[macdIdx[j]].time;
    const mVal = Math.round(macdRaw[j] * 1000) / 1000;
    macdMap.set(t, mVal);
    if (sigRaw[j] != null) {
      const sVal = Math.round(sigRaw[j] * 1000) / 1000;
      const hVal = Math.round((mVal - sVal) * 1000) / 1000;
      let hClr = hVal >= 0 ? upStrong : dnStrong;
      if (prevH !== null) {
        // Exact Pine Script v6: hist >= 0 ? (hist > hist[1] ? #26a69a : #b2dfdb) : (hist > hist[1] ? #ffcdd2 : #ff5252)
        hClr = hVal >= 0
          ? (hVal > prevH ? upStrong : upWeak)
          : (hVal > prevH ? dnWeak : dnStrong);
      }
      prevH = hVal;
      sigMap.set(t, sVal);
      histMap.set(t, { value: hVal, color: hClr });
    }
  }
  // Pad leading whitespace timestamps so candle/RSI/MACD align pixel-for-pixel!
  const macd = [], signal = [], hist = [];
  let lastH = null, prevLastH = null;
  for (const c of candles) {
    const t = c.time;
    macd.push(macdMap.has(t) ? { time: t, value: macdMap.get(t) } : { time: t });
    signal.push(sigMap.has(t) ? { time: t, value: sigMap.get(t) } : { time: t });
    if (histMap.has(t)) {
      const hObj = histMap.get(t);
      prevLastH = lastH;
      lastH = hObj.value;
      hist.push({ time: t, ...hObj });
    } else {
      hist.push({ time: t });
    }
  }
  let alertTxt = '';
  if (lastH !== null && prevLastH !== null) {
    if (prevLastH <= 0 && lastH > 0) alertTxt = '<span class="tag-up" style="margin-left:6px;">🟢 0선 상향돌파 (매수전환)</span>';
    else if (prevLastH >= 0 && lastH < 0) alertTxt = '<span class="tag-dn" style="margin-left:6px;">🔴 0선 하향돌파 (하락전환)</span>';
    else if (lastH >= 0) alertTxt = lastH > prevLastH ? '<span style="color:#26a69a;margin-left:6px;font-weight:700;">▲ 상승 가속</span>' : '<span style="color:#b2dfdb;margin-left:6px;font-weight:700;">● 상승 둔화</span>';
    else alertTxt = lastH > prevLastH ? '<span style="color:#ffcdd2;margin-left:6px;font-weight:700;">▲ 하락 소진</span>' : '<span style="color:#ff5252;margin-left:6px;font-weight:700;">▼ 하락 가속</span>';
  }
  return { macd, signal, hist, alertTxt };
}

// Exact Pine Script v6 Port: RSI-Adaptive T3 [ChartPrime] (14, 5, 50, 0.7, 100)
function calcRSIAdaptiveT3(candles, rsiLen = 14, minLen = 5, maxLen = 50, v = 0.7, volat = 100) {
  if (!candles || candles.length < 30) return { main: [], sig: [], upper: [], lower: [], markers: [], lastLen: null };
  const rsiArr = calcRSISeries(candles, rsiLen);
  const c1 = -(v ** 3);
  const c2 = 3 * (v ** 2) + 3 * (v ** 3);
  const c3 = -6 * (v ** 2) - 3 * v - 3 * (v ** 3);
  const c4 = 1 + 3 * v + (v ** 3) + 3 * (v ** 2);

  let e1 = null, e2 = null, e3 = null, e4 = null, e5 = null, e6 = null;
  const pineEma = (prev, val, length) => {
    const alpha = 2 / (length + 1);
    return prev === null ? val : alpha * val + (1 - alpha) * prev;
  };

  const t3Vals = [];
  let lastLen = Math.round((minLen + maxLen) / 2);
  const main = [], sig = [], upper = [], lower = [], markers = [];
  const colUp = '#21b8f3', colDn = '#fd761b';

  for (let i = 0; i < candles.length; i++) {
    const c = candles[i];
    const rsiVal = (rsiArr[i] && rsiArr[i].value != null) ? rsiArr[i].value : 50.0;
    const rsiScale = 1 - rsiVal / 100;
    const len = Math.max(minLen, Math.min(maxLen, Math.round(minLen + (maxLen - minLen) * rsiScale)));
    lastLen = len;

    e1 = pineEma(e1, c.close, len);
    e2 = pineEma(e2, e1, len);
    e3 = pineEma(e3, e2, len);
    e4 = pineEma(e4, e3, len);
    e5 = pineEma(e5, e4, len);
    e6 = pineEma(e6, e5, len);
    const t3 = c1 * e6 + c2 * e5 + c3 * e4 + c4 * e3;
    t3Vals.push(t3);

    if (i >= rsiLen + 2) {
      const t3Prev2 = t3Vals[i - 2];
      const t3Col = t3 > t3Prev2 ? colUp : colDn;
      const t3Rnd = Math.round(t3 * 100) / 100;
      const t3P2Rnd = Math.round(t3Prev2 * 100) / 100;
      main.push({ time: c.time, value: t3Rnd, color: t3Col });
      sig.push({ time: c.time, value: t3P2Rnd, color: t3Col });

      // Exact ta.stdev(t3, volat) population std over last `volat` bars
      if (i >= volat - 1) {
        const winStart = i - volat + 1;
        let sum = 0;
        for (let k = winStart; k <= i; k++) sum += t3Vals[k];
        const mean = sum / volat;
        let sq = 0;
        for (let k = winStart; k <= i; k++) sq += (t3Vals[k] - mean) ** 2;
        const stdv = Math.sqrt(sq / volat);
        upper.push({ time: c.time, value: Math.round((t3 + stdv) * 100) / 100 });
        lower.push({ time: c.time, value: Math.round((t3 - stdv) * 100) / 100 });
      }

      // Crossover / Crossunder diamond flip marker (t3 vs t3[2])
      if (i >= rsiLen + 3) {
        const prevDiff = t3Vals[i - 1] - t3Vals[i - 3];
        const currDiff = t3 - t3Prev2;
        if ((prevDiff <= 0 && currDiff > 0) || (prevDiff >= 0 && currDiff < 0)) {
          markers.push({
            time: c.time,
            position: currDiff > 0 ? 'belowBar' : 'aboveBar',
            color: t3Col,
            shape: 'circle',
            text: '',
            size: 0.35,
          });
        }
      }
    }
  }
  return { main, sig, upper, lower, markers, lastLen };
}

function aggregateCandles(dailyCandles, dailyVols, tf) {
  if (tf === '1d') return { candles: dailyCandles, volumes: dailyVols };
  const map = new Map();
  const volMap = new Map();
  dailyVols.forEach(v => volMap.set(v.time, v.value || 0));
  for (const c of dailyCandles) {
    let key = c.time.slice(0, 7) + '-01';
    if (tf === '1wk') {
      const dt = new Date(c.time + 'T00:00:00Z');
      const day = dt.getUTCDay() || 7;
      dt.setUTCDate(dt.getUTCDate() - day + 1);
      key = dt.toISOString().slice(0, 10);
    }
    const v = volMap.get(c.time) || 0;
    if (!map.has(key)) {
      map.set(key, { time: key, open: c.open, high: c.high, low: c.low, close: c.close, vol: v });
    } else {
      const b = map.get(key);
      b.high = Math.max(b.high, c.high);
      b.low = Math.min(b.low, c.low);
      b.close = c.close;
      b.vol += v;
    }
  }
  const isKrVol = document.body.classList.contains('kr-colors');
  const candles = [], volumes = [];
  Array.from(map.keys()).sort().forEach(k => {
    const b = map.get(k);
    candles.push({ time: b.time, open: b.open, high: b.high, low: b.low, close: b.close });
    volumes.push({ time: b.time, value: b.vol, color: b.close >= b.open ? (isKrVol ? 'rgba(251,113,133,0.40)' : 'rgba(34,197,94,0.40)') : (isKrVol ? 'rgba(96,165,250,0.40)' : 'rgba(239,68,68,0.40)') });
  });
  return { candles, volumes };
}

function analyzeYahooForWatchlist(res, ticker) {
  const cd = parseYahooToChartData(res, ticker);
  const c = cd.candles;
  if (c.length < 25) return { ticker, error: '데이터가 부족합니다.' };
  const closes = c.map(x => x.close);
  const vols = cd.volumes.map(x => x.value);
  const last = c[c.length - 1], prev = c[c.length - 2];
  const dRet = ((last.close / prev.close) - 1) * 100;
  const avgVol20 = vols.slice(-21, -1).reduce((a, b) => a + b, 0) / Math.max(1, Math.min(20, vols.length - 1));
  const volRatio = avgVol20 > 0 ? vols[vols.length - 1] / avgVol20 : 1.0;
  const rsi14 = calcRSI(closes, 14);
  const ma20 = closes.slice(-20).reduce((a, b) => a + b, 0) / 20;
  const ma200Arr = closes.slice(-Math.min(200, closes.length));
  const ma200 = ma200Arr.reduce((a, b) => a + b, 0) / ma200Arr.length;
  const vsMa20 = ((last.close / ma20) - 1) * 100;
  const vsMa200 = ((last.close / ma200) - 1) * 100;
  const high52 = Math.max(...closes);
  const dd52 = ((last.close / high52) - 1) * 100;
  const rets20 = [];
  for (let i = closes.length - 20; i < closes.length; i++) rets20.push(closes[i] / closes[i - 1] - 1);
  const meanR = rets20.reduce((a, b) => a + b, 0) / rets20.length;
  const stdR = Math.sqrt(rets20.reduce((a, b) => a + (b - meanR) ** 2, 0) / rets20.length);
  const vol20Pct = stdR * Math.sqrt(252) * 100;

  // Weekly approximation (5 trading days)
  const wPrev = closes[Math.max(0, closes.length - 6)];
  const wRet = ((last.close / wPrev) - 1) * 100;
  const wCloses = closes.filter((_, idx) => (closes.length - 1 - idx) % 5 === 0);
  const wRsi = calcRSI(wCloses, 14);

  let score = 50;
  if (vsMa200 > 0) score += 12; else score -= 10;
  if (vsMa20 > 0) score += 8; else score -= 6;
  if (rsi14 < 35) score += 14; else if (rsi14 > 72) score -= 12;
  if (dRet > 0 && volRatio >= 1.2) score += 10;
  if (dd52 <= -15 && dRet > 0) score += 8;
  score = Math.max(10, Math.min(95, Math.round(score)));

  let verdict = '중립 / 방향성 탐색', vColor = '#eab308';
  if (score >= 70) { verdict = '흐름 우호 · 관심 구간'; vColor = '#10b981'; }
  else if (score <= 42) { verdict = '과열·하락 경계'; vColor = '#ef4444'; }
  const pat = dRet >= 1.5 && volRatio >= 1.2 ? '거래량 동반 강세 양봉' : (dRet <= -1.5 ? '단기 매도 압력' : '숨 고르기 캔들');

  // --- v3.6 Multi-Signal Radar flags (zero extra network calls) ---
  const t3Data = calcRSIAdaptiveT3(c, 14, 5, 50, 0.7, 100);
  const macdData = calcMACDSeries(c, 12, 26, 9);
  const signal_badges = [];
  const rsi_os = rsi14 <= 32;
  const rsi_ob = rsi14 >= 70;
  if (rsi_os) signal_badges.push({ id: 'rsi_os', label: `RSI ${rsi14} 과매도`, cls: 'tag-up', prio: 3 });
  if (rsi_ob) signal_badges.push({ id: 'rsi_ob', label: `RSI ${rsi14} 과열`, cls: 'tag-dn', prio: 3 });

  const last3Times = new Set(c.slice(-3).map(x => x.time));
  let t3FlipDir = null;
  if (Array.isArray(t3Data.markers) && t3Data.markers.length) {
    for (let i = t3Data.markers.length - 1; i >= 0; i--) {
      if (last3Times.has(t3Data.markers[i].time)) {
        t3FlipDir = t3Data.markers[i].position === 'belowBar' ? 'up' : 'dn';
        break;
      }
    }
  }
  const t3_trend = (t3Data.main.length && t3Data.main[t3Data.main.length - 1].color === '#21b8f3') ? 'up' : 'dn';
  if (t3FlipDir === 'up') signal_badges.push({ id: 't3_flip', label: '⚡ T3 상승전환', cls: 'tag-up', prio: 4 });
  else if (t3FlipDir === 'dn') signal_badges.push({ id: 't3_flip', label: '⚡ T3 하락전환', cls: 'tag-dn', prio: 4 });

  const hVals = (macdData.hist || []).filter(x => x && x.value != null).map(x => x.value);
  let macdCrossDir = null;
  if (hVals.length >= 3) {
    const hn = hVals.length;
    if ((hVals[hn - 2] <= 0 && hVals[hn - 1] > 0) || (hVals[hn - 3] <= 0 && hVals[hn - 2] > 0 && hVals[hn - 1] > 0)) {
      macdCrossDir = 'up';
      signal_badges.push({ id: 'macd_cross', label: '🟢 MACD 0선돌파', cls: 'tag-up', prio: 4 });
    } else if ((hVals[hn - 2] >= 0 && hVals[hn - 1] < 0) || (hVals[hn - 3] >= 0 && hVals[hn - 2] < 0 && hVals[hn - 1] < 0)) {
      macdCrossDir = 'dn';
      signal_badges.push({ id: 'macd_cross', label: '🔴 MACD 0선이탈', cls: 'tag-dn', prio: 3 });
    }
  }

  const vol_surge = volRatio >= 1.5;
  if (vol_surge) signal_badges.push({ id: 'vol_surge', label: `🔥 거래량 ${volRatio.toFixed(1)}x`, cls: 'tag-neu', prio: 2 });

  const signal_score = signal_badges.reduce((s, b) => s + b.prio, 0);

  return {
    ticker,
    last_date: last.time,
    close: Math.round(last.close * 100) / 100,
    timing_score: score,
    verdict,
    verdict_color: vColor,
    dd52_pct: Math.round(dd52 * 10) / 10,
    vol20_pct: Math.round(vol20Pct * 10) / 10,
    daily: {
      ret_pct: Math.round(dRet * 100) / 100,
      vol_ratio: Math.round(volRatio * 100) / 100,
      rsi14,
      pattern: pat,
      vs_ma20_pct: Math.round(vsMa20 * 10) / 10,
      vs_ma200_pct: Math.round(vsMa200 * 10) / 10,
    },
    weekly: {
      ret_pct: Math.round(wRet * 100) / 100,
      vol_ratio: Math.round(volRatio * 100) / 100,
      rsi14: wRsi,
    },
    signals: {
      rsi_os,
      rsi_ob,
      t3_flip: Boolean(t3FlipDir),
      t3_flip_dir: t3FlipDir,
      t3_trend,
      macd_cross: Boolean(macdCrossDir),
      macd_cross_dir: macdCrossDir,
      vol_surge,
      badges: signal_badges,
      score: signal_score,
    },
  };
}

// --- v4.6.0 (#76) Volatility-Normalized Time-Series Momentum 6-Stage State Machine ---
// M_t = P_t / P_{t-k} - 1, Z_t = M_t / (sigma_20 * sqrt(k))
function calcTsMomentum6Stage(candles, k = 20) {
  if (!candles || candles.length < k + 10) return null;
  const n = candles.length;
  const zAt = (endIdx) => {
    if (endIdx < k + 2) return 0;
    const pNow = candles[endIdx].close;
    const pPrev = candles[endIdx - k].close;
    if (!pPrev || pPrev <= 0) return 0;
    const mt = pNow / pPrev - 1;
    const rets = [];
    for (let i = endIdx - k + 1; i <= endIdx; i++) {
      const a = candles[i - 1].close, b = candles[i].close;
      if (a > 0) rets.push(b / a - 1);
    }
    const mean = rets.reduce((s, v) => s + v, 0) / Math.max(rets.length, 1);
    const variance = rets.reduce((s, v) => s + (v - mean) ** 2, 0) / Math.max(rets.length - 1, 1);
    const sigma = Math.max(Math.sqrt(variance), 0.004);
    return mt / (sigma * Math.sqrt(k));
  };
  const zNow = zAt(n - 1);
  const zPrev5 = zAt(n - 6);
  const pNow = candles[n - 1].close;
  const pPrev5 = candles[n - 6].close;
  const dz = zNow - zPrev5;

  let stage = '지속', tone = 'up', detail = '변동성 대비 추세 모멘텀 유지';
  if (zNow <= -0.5) {
    stage = '반전·하락'; tone = 'dn'; detail = '변동성 정규화 모멘텀 음수 전환 (하락 압력)';
  } else if (pNow >= pPrev5 && dz <= -0.30 && zPrev5 >= 0.4) {
    stage = '힘 빠짐(다이버전스)'; tone = 'neu'; detail = '가격은 버티나 모멘텀 급감 — 추격 주의';
  } else if (zNow >= 1.5 && dz > 0.25) {
    stage = '가속'; tone = 'up'; detail = '강한 추세 가속 구간 (추격보다 눌림 확인)';
  } else if (zNow >= 0.5 && dz > 0) {
    stage = '매수 구간'; tone = 'up'; detail = '추세 초입·확장 구간 (관심 자리)';
  } else if (zNow >= 0.5) {
    stage = '지속'; tone = 'up'; detail = '상승 모멘텀 안정 유지';
  } else if (Math.abs(zNow) < 0.5 && Math.abs(dz) >= 0.45) {
    stage = '가짜신호 주의'; tone = 'neu'; detail = '횡보권 급변동 — 방향성 미확인';
  } else {
    stage = '중립·대기'; tone = 'neu'; detail = '뚜렷한 시계열 모멘텀 우위 없음';
  }
  return {
    stage,
    tone,
    zNow: Math.round(zNow * 100) / 100,
    zPrev5: Math.round(zPrev5 * 100) / 100,
    detail,
  };
}

// --- v4.7.0 / v4.9.0 (#70) Rolling AVWAP (daily+) & Session VWAP (5m/15m intraday) ±1σ Bounce 4-Stage ---
function calcAvwapBounce4Stage(candles, volumes, win = 20, isIntraday = false) {
  if (!candles || !volumes || candles.length < 10) return null;
  if (isIntraday) {
    const band = computeAvwapBandSeries(candles, volumes, win, true);
    if (!band.mid || band.mid.length < 6) return null;
    const mNow = band.mid[band.mid.length - 1].value;
    const mPrev = band.mid[band.mid.length - 6].value;
    const sdNow = Math.max(band.upper[band.upper.length - 1].value - mNow, candles[candles.length - 1].close * 0.002);
    const last = candles[candles.length - 1];
    const slopeUp = mNow > mPrev * 1.0005;
    const slopeDn = mNow < mPrev * 0.9995;
    const zDist = (last.close - mNow) / sdNow;
    const inPullbackZone = last.low <= mNow + 0.35 * sdNow && last.close >= mNow - 1.0 * sdNow;
    const holding = last.close >= mNow || (last.close > last.open && last.low <= mNow);
    let step = 1, label = '세션 VWAP 탐색', tone = 'neu', detail = '장중 세션 VWAP 방향 확인 중';
    if (slopeDn && last.close < mNow - sdNow) {
      step = 0; label = 'VWAP 하단(-1σ) 이탈'; tone = 'dn'; detail = '세션 VWAP 하향·-1σ 이탈 — 단기 방어 점검';
    } else if (slopeUp && inPullbackZone && holding) {
      step = 4; label = '4/4 분봉 바운스 관심'; tone = 'up'; detail = '세션 VWAP 우상향 + 눌림 도달 + 지지 마감 충족';
    } else if (slopeUp && inPullbackZone) {
      step = 3; label = '3/4 VWAP 지지 확인 중'; tone = 'neu'; detail = '세션 VWAP 눌림 도달 — 양봉 지지 확인 필요';
    } else if (slopeUp && zDist > 1.0) {
      step = 2; label = '2/4 +1σ 상단 이격'; tone = 'neu'; detail = '세션 VWAP +1σ 상단 — 추격보다 눌림 대기';
    } else if (slopeUp) {
      step = 2; label = '2/4 VWAP 상승 유지'; tone = 'up'; detail = '세션 VWAP 위 우상향 흐름 유지';
    }
    return { step, label, tone, avwap: Math.round(mNow * 100) / 100, zDist: Math.round(zDist * 100) / 100, detail, mode: 'intraday_vwap' };
  }
  if (candles.length < win + 6 || volumes.length < win + 6) return null;
  const n = candles.length;
  const avwapAt = (endIdx) => {
    let sumPV = 0, sumV = 0;
    for (let i = endIdx - win + 1; i <= endIdx; i++) {
      const c = candles[i];
      const typ = (c.high + c.low + c.close) / 3;
      const v = Math.max(Number((volumes[i] && volumes[i].value) || 0), 1);
      sumPV += typ * v;
      sumV += v;
    }
    const mean = sumPV / Math.max(sumV, 1);
    let sumSq = 0;
    for (let i = endIdx - win + 1; i <= endIdx; i++) {
      const c = candles[i];
      const typ = (c.high + c.low + c.close) / 3;
      const v = Math.max(Number((volumes[i] && volumes[i].value) || 0), 1);
      sumSq += v * (typ - mean) ** 2;
    }
    const sigma = Math.sqrt(sumSq / Math.max(sumV, 1));
    return { avwap: mean, sigma };
  };
  const nowV = avwapAt(n - 1);
  const prev5V = avwapAt(n - 6);
  const last = candles[n - 1];
  const slopeUp = nowV.avwap > prev5V.avwap * 1.003;
  const slopeDn = nowV.avwap < prev5V.avwap * 0.997;
  const sigma = Math.max(nowV.sigma, last.close * 0.005);
  const zDist = (last.close - nowV.avwap) / sigma;
  const inPullbackZone = last.low <= nowV.avwap + 0.35 * sigma && last.close >= nowV.avwap - 1.0 * sigma;
  const holding = last.close >= nowV.avwap || (last.close > last.open && last.low <= nowV.avwap);

  let step = 1, label = '기울기 대기', tone = 'neu', detail = 'AVWAP 방향성 탐색 중';
  if (slopeDn && last.close < nowV.avwap - sigma) {
    step = 0; label = '하단(-1σ) 이탈'; tone = 'dn'; detail = 'AVWAP 하락·하단 이탈 — 방어 점검';
  } else if (slopeUp && inPullbackZone && holding) {
    step = 4; label = '4/4 바운스 관심'; tone = 'up'; detail = '기울기 상승 + AVWAP 눌림 + 지지 마감 충족';
  } else if (slopeUp && inPullbackZone) {
    step = 3; label = '3/4 지지 확인 중'; tone = 'neu'; detail = 'AVWAP 눌림 도달 — 지지 마감 확인 필요';
  } else if (slopeUp && zDist > 1.0) {
    step = 2; label = '2/4 눌림 대기 (+1σ↑)'; tone = 'neu'; detail = 'AVWAP +1σ 상단 이격 — 추격보다 눌림 대기';
  } else if (slopeUp) {
    step = 2; label = '2/4 상승 유지'; tone = 'up'; detail = 'AVWAP 우상향 유지 구간';
  }
  return {
    step,
    label,
    tone,
    avwap: Math.round(nowV.avwap * 100) / 100,
    zDist: Math.round(zDist * 100) / 100,
    detail,
  };
}

function computeAvwapBandSeries(candles, volumes, win = 20, isIntraday = false) {
  const mid = [], upper = [], lower = [];
  if (!candles || !volumes || candles.length < 2) return { mid, upper, lower };
  if (isIntraday) {
    // True Intraday Session VWAP ±1σ: resets automatically at session breaks (>4h gap between bars)
    let sumPV = 0, sumV = 0, sumPV2 = 0, prevT = null;
    for (let i = 0; i < candles.length; i++) {
      const c = candles[i];
      const t = Number(c.time);
      if (prevT !== null && (t - prevT) > 4 * 3600) {
        sumPV = 0; sumV = 0; sumPV2 = 0;
      }
      prevT = t;
      const typ = (c.high + c.low + c.close) / 3;
      const v = Math.max(Number((volumes[i] && volumes[i].value) || 0), 1);
      sumPV += typ * v;
      sumPV2 += typ * typ * v;
      sumV += v;
      const m = sumPV / Math.max(sumV, 1);
      const variance = Math.max(0, (sumPV2 / Math.max(sumV, 1)) - m * m);
      const sd = Math.sqrt(variance);
      mid.push({ time: c.time, value: Math.round(m * 100) / 100 });
      upper.push({ time: c.time, value: Math.round((m + sd) * 100) / 100 });
      lower.push({ time: c.time, value: Math.round((m - sd) * 100) / 100 });
    }
    return { mid, upper, lower };
  }
  if (candles.length < win) return { mid, upper, lower };
  for (let end = win - 1; end < candles.length; end++) {
    let sumPV = 0, sumV = 0;
    for (let i = end - win + 1; i <= end; i++) {
      const c = candles[i];
      const typ = (c.high + c.low + c.close) / 3;
      const v = Math.max(Number((volumes[i] && volumes[i].value) || 0), 1);
      sumPV += typ * v;
      sumV += v;
    }
    const m = sumPV / Math.max(sumV, 1);
    let sumSq = 0;
    for (let i = end - win + 1; i <= end; i++) {
      const c = candles[i];
      const typ = (c.high + c.low + c.close) / 3;
      const v = Math.max(Number((volumes[i] && volumes[i].value) || 0), 1);
      sumSq += v * (typ - m) ** 2;
    }
    const sd = Math.sqrt(sumSq / Math.max(sumV, 1));
    const t = candles[end].time;
    mid.push({ time: t, value: Math.round(m * 100) / 100 });
    upper.push({ time: t, value: Math.round((m + sd) * 100) / 100 });
    lower.push({ time: t, value: Math.round((m - sd) * 100) / 100 });
  }
  return { mid, upper, lower };
}

// --- v5.2.0 (Step 5-3) Fixed 3-Axis Swing Consensus (SHADOW Validation Mode) ---
// Replaces correlated 0-100 score stacking with 3 orthogonal fixed axes:
//   1) Trend (TS-Momentum Z > 0 or MA20 >= MA60 & Close >= MA20)
//   2) Price Location (AVWAP/VWAP within [-1.0σ, +1.0σ], not chasing >+1σ or broken <-1σ)
//   3) Risk/Reward (Recent 20-bar range or 2x ATR14 upside vs downside >= 2.0)
// Strictly SHADOW badge only (no action directives until shadow buckets are validated).
function calcSwing3AxisConsensus(candles, volumes, isIntraday = false) {
  if (!candles || candles.length < 25) return null;
  const n = candles.length;
  const last = candles[n - 1];
  const close = last.close;
  if (!close || close <= 0) return null;

  const tsMom = (typeof calcTsMomentum6Stage === 'function') ? calcTsMomentum6Stage(candles, 20) : null;
  const avwap = (typeof calcAvwapBounce4Stage === 'function') ? calcAvwapBounce4Stage(candles, volumes, 20, isIntraday) : null;

  // Axis 1: Trend
  let ma20 = 0, ma60 = 0;
  for (let i = n - 20; i < n; i++) ma20 += candles[i].close;
  ma20 /= 20;
  const m60Len = Math.min(60, n);
  for (let i = n - m60Len; i < n; i++) ma60 += candles[i].close;
  ma60 /= m60Len;
  const trendOk = (tsMom && tsMom.zNow > 0) || (ma20 >= ma60 && close >= ma20);

  // Axis 2: Price Location (AVWAP ±1σ non-chasing support zone)
  const locOk = avwap ? (avwap.zDist >= -1.0 && avwap.zDist <= 1.0 && avwap.step > 0) : (close >= ma20 * 0.96 && close <= ma20 * 1.05);

  // Axis 3: 1:2 Risk/Reward Ratio (20-bar swing low stop vs 20-bar high or 2x ATR14 target)
  let low20 = Infinity, high20 = -Infinity, trSum = 0;
  for (let i = n - 20; i < n; i++) {
    if (candles[i].low < low20) low20 = candles[i].low;
    if (candles[i].high > high20) high20 = candles[i].high;
    if (i >= n - 14 && i > 0) {
      const prevC = candles[i - 1].close;
      trSum += Math.max(candles[i].high - candles[i].low, Math.abs(candles[i].high - prevC), Math.abs(candles[i].low - prevC));
    }
  }
  const atr14 = trSum / 14;
  const risk = Math.max(close - low20, atr14 * 0.5, close * 0.005);
  const reward = Math.max(high20 - close, atr14 * 1.8);
  const rrRatio = Math.round((reward / risk) * 100) / 100;
  const rrOk = rrRatio >= 2.0;

  const count = (trendOk ? 1 : 0) + (locOk ? 1 : 0) + (rrOk ? 1 : 0);
  const tone = count === 3 ? 'up' : (count === 0 ? 'dn' : 'neu');
  const stageTxt = count === 3 ? '3/3 일치' : (count === 2 ? '2/3 부분' : (count === 1 ? '1/3 혼조' : '0/3 비우호'));
  const mark = (ok) => ok ? '✓' : '✕';
  const detail = `추세 ${mark(trendOk)} · 위치 ${mark(locOk)} · 손익비 ${mark(rrOk)} (${rrRatio.toFixed(1)}:1)`;
  const tooltip = `[SHADOW 검증 모드 · 행동 지시 아님] 고정 3축 기준 — ① 추세(TS모멘텀/정배열): ${mark(trendOk)} | ② 가격 위치(AVWAP ±1σ): ${mark(locOk)} | ③ 손익비(1:2 RR): ${mark(rrOk)} (${rrRatio.toFixed(1)}:1)`;

  return { count, stageTxt, label: `SHADOW ${stageTxt}`, tone, trendOk, locOk, rrOk, rrRatio, detail, tooltip };
}

