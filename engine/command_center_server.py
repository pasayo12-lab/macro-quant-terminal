"""
Lightweight local HTTP server for the Quant Command Center.
Serves outputs/ on http://127.0.0.1:8765 and provides live ticker timing analysis at:
  GET /api/analyze?ticker=NVDA
Uses only Python stdlib + yfinance (zero extra dependencies, zero impact on existing engines).
"""

import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd
import yfinance as yf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import OUTPUT_DIR
from ohlcv_scanner import _describe_candle, _rsi, _timing_verdict


def analyze_single_ticker(raw_ticker: str) -> dict:
    tk = raw_ticker.strip().upper()
    if not tk:
        return {"error": "티커를 입력해 주세요."}

    # Convenience: if user enters 6-digit Korean stock code (e.g. 005930), append .KS automatically
    if tk.isdigit() and len(tk) == 6:
        tk = f"{tk}.KS"

    df = yf.Ticker(tk).history(period="2y", auto_adjust=True)
    if df is None or len(df) < 30:
        return {"ticker": tk, "error": f"'{tk}' 데이터를 찾을 수 없습니다. (예: NVDA, TSLA, AAPL, SCHD, SOXL, 005930.KS)"}

    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"])

    d_last = df.iloc[-1]
    d_prev = df.iloc[-2]
    d_ret = (float(d_last["Close"]) / float(d_prev["Close"]) - 1.0) * 100.0
    d_vol_avg20 = float(df["Volume"].rolling(20).mean().iloc[-1])
    d_vol_ratio = float(d_last["Volume"] / d_vol_avg20) if d_vol_avg20 > 0 else 1.0
    d_rsi = _rsi(df["Close"], 14)
    vol20 = float(df["Close"].pct_change().rolling(20).std().iloc[-1] * np.sqrt(252) * 100.0)

    ma20 = float(df["Close"].rolling(20).mean().iloc[-1])
    ma60 = float(df["Close"].rolling(60, min_periods=20).mean().iloc[-1])
    ma200 = float(df["Close"].rolling(200, min_periods=50).mean().iloc[-1])
    dd52 = (float(d_last["Close"]) / float(df["Close"].rolling(252, min_periods=30).max().iloc[-1]) - 1.0) * 100.0

    w = pd.DataFrame()
    w["Open"] = df["Open"].resample("W-FRI").first()
    w["High"] = df["High"].resample("W-FRI").max()
    w["Low"] = df["Low"].resample("W-FRI").min()
    w["Close"] = df["Close"].resample("W-FRI").last()
    w["Volume"] = df["Volume"].resample("W-FRI").sum()
    w = w.dropna()

    w_last = w.iloc[-1]
    w_prev = w.iloc[-2] if len(w) >= 2 else w_last
    w_ret = (float(w_last["Close"]) / float(w_prev["Close"]) - 1.0) * 100.0
    w_vol_avg10 = float(w["Volume"].rolling(10, min_periods=3).mean().iloc[-1])
    w_vol_ratio = float(w_last["Volume"] / w_vol_avg10) if w_vol_avg10 > 0 else 1.0
    w_rsi = _rsi(w["Close"], 14)

    d_green = bool(d_last["Close"] >= d_last["Open"])
    w_green = bool(w_last["Close"] >= w_last["Open"])
    above_ma200 = bool(d_last["Close"] >= ma200)

    badge_clr, verdict = _timing_verdict(d_green, d_vol_ratio, d_rsi, w_green, w_vol_ratio, w_rsi, above_ma200)

    # Simple intuitive 0-100 Buy Timing Score (higher = better entry risk/reward)
    score = 50.0
    if above_ma200:
        score += 10.0
    if w_green:
        score += 8.0
    if d_green and d_vol_ratio >= 1.1:
        score += 10.0
    if 30 <= w_rsi <= 52:
        score += 12.0
    elif w_rsi >= 70:
        score -= 20.0
    if dd52 <= -15.0 and w_green:
        score += 8.0
    if vol20 > 55.0:
        score -= 10.0
    score = int(np.clip(round(score), 5, 95))

    # Lightweight v3.6.2 static signal radar parity (matches web/js/01_core_indicators.js)
    ema12 = df["Close"].ewm(span=12, adjust=False).mean()
    ema26 = df["Close"].ewm(span=26, adjust=False).mean()
    macd_line = ema12 - ema26
    macd_sig = macd_line.ewm(span=9, adjust=False).mean()
    macd_hist = (macd_line - macd_sig).dropna()
    macd_cross_dir = None
    if len(macd_hist) >= 3:
        h1, h2, h3 = float(macd_hist.iloc[-3]), float(macd_hist.iloc[-2]), float(macd_hist.iloc[-1])
        if (h2 <= 0 and h3 > 0) or (h1 <= 0 and h2 > 0 and h3 > 0):
            macd_cross_dir = "up"
        elif (h2 >= 0 and h3 < 0) or (h1 >= 0 and h2 < 0 and h3 < 0):
            macd_cross_dir = "dn"
    rsi_os = bool(d_rsi <= 32.0)
    rsi_ob = bool(d_rsi >= 70.0)
    vol_surge = bool(d_vol_ratio >= 1.5)
    sig_badges = []
    if rsi_os:
        sig_badges.append({"id": "rsi_os", "label": f"RSI {d_rsi} 과매도", "cls": "tag-up", "prio": 3})
    if rsi_ob:
        sig_badges.append({"id": "rsi_ob", "label": f"RSI {d_rsi} 과열", "cls": "tag-dn", "prio": 3})
    if macd_cross_dir == "up":
        sig_badges.append({"id": "macd_cross", "label": "🟢 MACD 0선돌파", "cls": "tag-up", "prio": 4})
    elif macd_cross_dir == "dn":
        sig_badges.append({"id": "macd_cross", "label": "🔴 MACD 0선이탈", "cls": "tag-dn", "prio": 3})
    if vol_surge:
        sig_badges.append({"id": "vol_surge", "label": f"🔥 거래량 {d_vol_ratio:.1f}x", "cls": "tag-neu", "prio": 2})

    return {
        "ticker": tk,
        "last_date": str(df.index[-1].date()),
        "close": round(float(d_last["Close"]), 2),
        "timing_score": score,
        "verdict_color": badge_clr,
        "verdict": verdict,
        "vol20_pct": round(vol20, 1),
        "dd52_pct": round(dd52, 1),
        "daily": {
            "ret_pct": round(d_ret, 2),
            "vol_ratio": round(d_vol_ratio, 2),
            "rsi14": d_rsi,
            "vs_ma20_pct": round((float(d_last["Close"]) / ma20 - 1.0) * 100, 1),
            "vs_ma60_pct": round((float(d_last["Close"]) / ma60 - 1.0) * 100, 1),
            "vs_ma200_pct": round((float(d_last["Close"]) / ma200 - 1.0) * 100, 1),
            "pattern": _describe_candle(
                float(d_last["Open"]), float(d_last["High"]), float(d_last["Low"]), float(d_last["Close"]), d_vol_ratio
            ),
        },
        "weekly": {
            "ret_pct": round(w_ret, 2),
            "vol_ratio": round(w_vol_ratio, 2),
            "rsi14": w_rsi,
            "pattern": _describe_candle(
                float(w_last["Open"]), float(w_last["High"]), float(w_last["Low"]), float(w_last["Close"]), w_vol_ratio
            ),
        },
        "signals": {
            "rsi_os": rsi_os,
            "rsi_ob": rsi_ob,
            "t3_flip": False,
            "t3_flip_dir": None,
            "t3_trend": "up" if d_last["Close"] >= ma20 else "dn",
            "macd_cross": bool(macd_cross_dir),
            "macd_cross_dir": macd_cross_dir,
            "vol_surge": vol_surge,
            "badges": sig_badges,
            "score": int(sum(b["prio"] for b in sig_badges)),
        },
    }


def get_chart_ohlcv(raw_ticker: str) -> dict:
    """Return 1-year daily OHLCV + MA20/MA60/MA200 for TradingView Lightweight Charts."""
    tk = raw_ticker.strip().upper()
    if tk.isdigit() and len(tk) == 6:
        tk = f"{tk}.KS"
    df = yf.Ticker(tk).history(period="18mo", auto_adjust=True)
    if df is None or len(df) < 20:
        return {"ticker": tk, "error": f"'{tk}' 차트 데이터를 찾을 수 없습니다."}
    df.index = pd.to_datetime(df.index).tz_localize(None).normalize()
    df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"])
    df["ma20"] = df["Close"].rolling(20).mean()
    df["ma60"] = df["Close"].rolling(60).mean()
    df["ma200"] = df["Close"].rolling(200).mean()
    df = df.tail(260)  # ~1 year of trading days

    candles, volumes, ma20, ma60, ma200 = [], [], [], [], []
    for dt, row in df.iterrows():
        t_str = dt.strftime("%Y-%m-%d")
        o, h, l, c, v = float(row["Open"]), float(row["High"]), float(row["Low"]), float(row["Close"]), float(row["Volume"])
        candles.append({"time": t_str, "open": round(o, 2), "high": round(h, 2), "low": round(l, 2), "close": round(c, 2)})
        volumes.append({"time": t_str, "value": int(v), "color": "rgba(34,197,94,0.45)" if c >= o else "rgba(239,68,68,0.45)"})
        if pd.notna(row["ma20"]): ma20.append({"time": t_str, "value": round(float(row["ma20"]), 2)})
        if pd.notna(row["ma60"]): ma60.append({"time": t_str, "value": round(float(row["ma60"]), 2)})
        if pd.notna(row["ma200"]): ma200.append({"time": t_str, "value": round(float(row["ma200"]), 2)})

    return {"ticker": tk, "candles": candles, "volumes": volumes, "ma20": ma20, "ma60": ma60, "ma200": ma200}


class CommandCenterHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(OUTPUT_DIR), **kwargs)

    def log_message(self, format, *args):
        pass  # Keep console clean

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/analyze":
            qs = parse_qs(parsed.query)
            raw = qs.get("ticker", [""])[0]
            tickers = [t.strip() for t in raw.split(",") if t.strip()][:20]
            results = [analyze_single_ticker(t) for t in tickers]
            body = json.dumps({"results": results}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/ohlcv":
            qs = parse_qs(parsed.query)
            tk = qs.get("ticker", ["QQQ"])[0]
            data = get_chart_ohlcv(tk)
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/":
            self.path = "/quant_command_center.html"
        return super().do_GET()


def run_server(port: int = 8765):
    server = ThreadingHTTPServer(("127.0.0.1", port), CommandCenterHandler)
    print(f"[SERVER] Quant Command Center running at http://127.0.0.1:{port}/quant_command_center.html", flush=True)
    print("[SERVER] Leave this window open while using the live ticker analyzer. Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
