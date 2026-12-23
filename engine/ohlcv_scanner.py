"""
Standalone Daily & Weekly Candle + Volume Scanner for SPY, QQQ, SOXX.
100% additive module — does not alter any existing ML/Macro/Battle engine!
Saves structured scan results to state/ohlcv_scan.json.
"""

import json
from datetime import datetime

import numpy as np
import pandas as pd
import yfinance as yf

from config import STATE_DIR, TARGETS


def _rsi(close: pd.Series, period: int = 14) -> float:
    d = close.diff()
    gain = d.clip(lower=0).rolling(period).mean()
    loss = (-d.clip(upper=0)).rolling(period).mean()
    rs = gain / loss.replace(0, np.nan)
    val = (100.0 - 100.0 / (1.0 + rs)).iloc[-1]
    return round(float(val), 1) if pd.notna(val) else 50.0


def _describe_candle(o: float, h: float, l: float, c: float, vol_ratio: float) -> str:
    rng = max(h - l, 1e-6)
    body = abs(c - o)
    body_pct = body / rng
    lower_wick = (min(o, c) - l) / rng
    upper_wick = (h - max(o, c)) / rng
    is_green = c >= o

    if is_green:
        if lower_wick >= 0.40:
            shape = "아래꼬리 반전 양봉 (저가 매수세 강함)"
        elif body_pct >= 0.65:
            shape = "강한 장대양봉"
        else:
            shape = "일반 양봉"
    else:
        if lower_wick >= 0.45:
            shape = "아래꼬리 음봉 (하락 방어 시도)"
        elif upper_wick >= 0.45:
            shape = "윗꼬리 음봉 (고점 매도 압력)"
        elif body_pct >= 0.65:
            shape = "강한 장대음봉"
        else:
            shape = "일반 음봉"

    if vol_ratio >= 1.5:
        vol_tag = f"거래량 폭발({vol_ratio:.2f}배)"
    elif vol_ratio >= 1.15:
        vol_tag = f"거래량 유입({vol_ratio:.2f}배)"
    elif vol_ratio <= 0.75:
        vol_tag = f"거래량 급감({vol_ratio:.2f}배)"
    else:
        vol_tag = f"보통 거래량({vol_ratio:.2f}배)"

    return f"{shape} · {vol_tag}"


def _timing_verdict(d_green: bool, d_vol: float, d_rsi: float, w_green: bool, w_vol: float, w_rsi: float, above_ma200: bool) -> tuple:
    if w_green and d_green and (w_vol >= 1.1 or d_vol >= 1.15) and w_rsi <= 55:
        return ("#16a34a", "매수 타이밍 우호적 (일봉·주봉 동반 양봉 + 거래량 유입)")
    if (not d_green) and d_vol >= 1.5 and d_rsi <= 35:
        return ("#ec4899", "투매 클라이맥스 주시 (거래량 폭발 과매도 — 다음 양봉 확인 대기)")
    if d_green and d_vol < 0.85 and (not above_ma200):
        return ("#f97316", "거래량 부족한 반등 (추격 매수 주의 · 관망)")
    if w_rsi >= 70 or d_rsi >= 72:
        return ("#dc2626", "단기/주봉 과열권 (불타기 금지)")
    if w_green and not d_green:
        return ("#eab308", "주봉 반등 속 일봉 숨 고르기 (눌림 관찰)")
    if not w_green and d_green:
        return ("#eab308", "주봉 조정 속 일봉 반등 시도 (거래량 확인 필요)")
    return ("#64748b", "중립 / 방향성 탐색 구간")


def scan_ohlcv_targets() -> dict:
    print("[SCAN] Scanning Daily & Weekly Candles + Volume for SPY, QQQ, SOXX...", flush=True)
    out = {"updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "targets": {}}

    for tk in TARGETS:
        t_obj = yf.Ticker(tk)
        df = t_obj.history(period="2y", auto_adjust=True)
        if df is None or df.empty:
            continue
        df.index = pd.to_datetime(df.index).tz_localize(None).normalize()

        # Parallel-safe live patch: if latest row has NaN Close (ex-div/settlement lag), patch with live fast_info!
        try:
            fi = t_obj.fast_info
            lp = fi.get("lastPrice")
            if lp is not None and np.isfinite(float(lp)) and float(lp) > 0:
                lp = float(lp)
                if pd.isna(df["Close"].iloc[-1]):
                    prev_c = float(df["Close"].dropna().iloc[-1])
                    df.iloc[-1, df.columns.get_loc("Close")] = lp
                    df.iloc[-1, df.columns.get_loc("Open")] = prev_c if pd.isna(df["Open"].iloc[-1]) else df["Open"].iloc[-1]
                    df.iloc[-1, df.columns.get_loc("High")] = max(lp, df["Open"].iloc[-1]) if pd.isna(df["High"].iloc[-1]) else df["High"].iloc[-1]
                    df.iloc[-1, df.columns.get_loc("Low")] = min(lp, df["Open"].iloc[-1]) if pd.isna(df["Low"].iloc[-1]) else df["Low"].iloc[-1]
                    if pd.isna(df["Volume"].iloc[-1]) or df["Volume"].iloc[-1] == 0:
                        df.iloc[-1, df.columns.get_loc("Volume")] = float(df["Volume"].dropna().tail(5).mean())
                else:
                    df.iloc[-1, df.columns.get_loc("Close")] = lp
        except Exception:
            pass

        df = df.dropna(subset=["Open", "High", "Low", "Close", "Volume"])

        # Daily stats
        d_last = df.iloc[-1]
        d_prev = df.iloc[-2]
        d_ret = (d_last["Close"] / d_prev["Close"] - 1.0) * 100.0
        d_vol_avg20 = float(df["Volume"].rolling(20).mean().iloc[-1])
        d_vol_ratio = float(d_last["Volume"] / d_vol_avg20) if d_vol_avg20 > 0 else 1.0
        d_rsi = _rsi(df["Close"], 14)

        ma20 = float(df["Close"].rolling(20).mean().iloc[-1])
        ma60 = float(df["Close"].rolling(60).mean().iloc[-1])
        ma200 = float(df["Close"].rolling(200).mean().iloc[-1])

        # Weekly candle resampling (W-FRI)
        w = pd.DataFrame()
        w["Open"] = df["Open"].resample("W-FRI").first()
        w["High"] = df["High"].resample("W-FRI").max()
        w["Low"] = df["Low"].resample("W-FRI").min()
        w["Close"] = df["Close"].resample("W-FRI").last()
        w["Volume"] = df["Volume"].resample("W-FRI").sum()
        w = w.dropna()

        w_last = w.iloc[-1]
        w_prev = w.iloc[-2]
        w_ret = (w_last["Close"] / w_prev["Close"] - 1.0) * 100.0
        w_vol_avg10 = float(w["Volume"].rolling(10).mean().iloc[-1])
        w_vol_ratio = float(w_last["Volume"] / w_vol_avg10) if w_vol_avg10 > 0 else 1.0
        w_rsi = _rsi(w["Close"], 14)
        w_ma20 = float(w["Close"].rolling(20).mean().iloc[-1])
        w_ma40 = float(w["Close"].rolling(40).mean().iloc[-1])

        d_green = bool(d_last["Close"] >= d_last["Open"])
        w_green = bool(w_last["Close"] >= w_last["Open"])
        above_ma200 = bool(d_last["Close"] >= ma200)

        badge_clr, verdict = _timing_verdict(d_green, d_vol_ratio, d_rsi, w_green, w_vol_ratio, w_rsi, above_ma200)

        out["targets"][tk] = {
            "last_date": str(df.index[-1].date()),
            "close": round(float(d_last["Close"]), 2),
            "daily": {
                "ret_pct": round(float(d_ret), 2),
                "is_green": d_green,
                "vol_ratio_20d": round(d_vol_ratio, 2),
                "volume_m": round(float(d_last["Volume"]) / 1e6, 1),
                "rsi14": d_rsi,
                "vs_ma20_pct": round((float(d_last["Close"]) / ma20 - 1.0) * 100, 1),
                "vs_ma60_pct": round((float(d_last["Close"]) / ma60 - 1.0) * 100, 1),
                "vs_ma200_pct": round((float(d_last["Close"]) / ma200 - 1.0) * 100, 1),
                "pattern": _describe_candle(
                    float(d_last["Open"]), float(d_last["High"]), float(d_last["Low"]), float(d_last["Close"]), d_vol_ratio
                ),
            },
            "weekly": {
                "week_end": str(w.index[-1].date()),
                "ret_pct": round(float(w_ret), 2),
                "is_green": w_green,
                "vol_ratio_10w": round(w_vol_ratio, 2),
                "volume_m": round(float(w_last["Volume"]) / 1e6, 1),
                "rsi14": w_rsi,
                "vs_ma20w_pct": round((float(w_last["Close"]) / w_ma20 - 1.0) * 100, 1),
                "vs_ma40w_pct": round((float(w_last["Close"]) / w_ma40 - 1.0) * 100, 1),
                "pattern": _describe_candle(
                    float(w_last["Open"]), float(w_last["High"]), float(w_last["Low"]), float(w_last["Close"]), w_vol_ratio
                ),
            },
            "verdict_color": badge_clr,
            "verdict": verdict,
        }
        print(
            f"  [{tk}] Close={d_last['Close']:.2f} | 일봉 {d_ret:+.2f}% (Vol {d_vol_ratio:.2f}x, RSI {d_rsi}) | "
            f"주봉 {w_ret:+.2f}% (Vol {w_vol_ratio:.2f}x, RSI {w_rsi}) -> {verdict}",
            flush=True,
        )

    out_path = STATE_DIR / "ohlcv_scan.json"
    out_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SAVED] OHLCV Candle+Volume Scan -> {out_path}", flush=True)
    return out


if __name__ == "__main__":
    scan_ohlcv_targets()
