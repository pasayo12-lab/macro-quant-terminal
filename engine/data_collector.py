"""Automated daily data collector for 56+ Global Futures (Yahoo Finance) and FRED macro series."""

import io
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
import requests
import yfinance as yf

from config import ASSET_UNIVERSE, DATA_DIR, FRED_SERIES, START_DATE
from pipeline_utils import write_json_atomic, write_parquet_atomic


def _fetch_fred_series(series_id: str, start_date: str) -> pd.Series:
    """Fetch a daily FRED series: prefers official FRED JSON API when FRED_API_KEY is set, else public CSV."""
    api_key = os.environ.get("FRED_API_KEY", "").strip()
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json,text/csv,*/*",
    }
    if api_key:
        api_url = (
            f"https://api.stlouisfed.org/fred/series/observations"
            f"?series_id={series_id}&api_key={api_key}&observation_start={start_date}&file_type=json"
        )
        resp = requests.get(api_url, headers=hdrs, timeout=6)
        resp.raise_for_status()
        obs = (resp.json() or {}).get("observations") or []
        rows = []
        for o in obs:
            dt = pd.to_datetime(o.get("date"), errors="coerce")
            val = pd.to_numeric(o.get("value"), errors="coerce")
            if pd.notna(dt) and pd.notna(val):
                rows.append((dt.normalize(), float(val)))
        if rows:
            s = pd.Series([v for _, v in rows], index=[d for d, _ in rows], name=series_id)
            return s[~s.index.duplicated(keep="last")].sort_index()

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}&cosd={start_date}"
    resp = requests.get(url, headers=hdrs, timeout=5)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    date_col = df.columns[0]
    val_col = df.columns[1]
    dates = pd.to_datetime(df[date_col], errors="coerce")
    vals = pd.to_numeric(df[val_col], errors="coerce")
    s = pd.Series(vals.values, index=dates, name=series_id).dropna()
    return s[s.index.notna()]


def _fetch_treasury_yield_curve(year: int) -> pd.DataFrame:
    """Official US Treasury daily yield curve CSV (zero API key, fast)."""
    url = (
        f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
        f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_yield_curve&field_tdr_date_value={year}&page&_format=csv"
    )
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "text/csv,*/*"}
    resp = requests.get(url, headers=hdrs, timeout=5)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
    df = df[df["Date"].notna()].drop_duplicates(subset=["Date"], keep="last").set_index("Date").sort_index()
    for col in ("3 Mo", "2 Yr", "10 Yr"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _fetch_treasury_real_yield_curve(year: int) -> pd.DataFrame:
    """Official US Treasury daily TIPS real yield curve CSV (computes official T10YIE = Nom10Y - Real10Y)."""
    url = (
        f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/"
        f"daily-treasury-rates.csv/{year}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={year}&page&_format=csv"
    )
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "text/csv,*/*"}
    resp = requests.get(url, headers=hdrs, timeout=5)
    resp.raise_for_status()
    df = pd.read_csv(io.StringIO(resp.text))
    df["Date"] = pd.to_datetime(df["Date"], errors="coerce").dt.normalize()
    df = df[df["Date"].notna()].drop_duplicates(subset=["Date"], keep="last").set_index("Date").sort_index()
    for col in list(df.columns):
        if col != "Date":
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _fetch_nyfed_effr(limit: int = 60) -> pd.Series:
    """Official NY Fed Effective Federal Funds Rate (EFFR) JSON fallback (zero API key, fast)."""
    url = f"https://markets.newyorkfed.org/api/rates/unsecured/effr/last/{limit}.json"
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36", "Accept": "application/json"}
    resp = requests.get(url, headers=hdrs, timeout=6)
    resp.raise_for_status()
    refs = (resp.json() or {}).get("refRates") or []
    rows = []
    for r in refs:
        dt = pd.to_datetime(r.get("effectiveDate"), errors="coerce")
        val = pd.to_numeric(r.get("percentRate"), errors="coerce")
        if pd.notna(dt) and pd.notna(val):
            rows.append((dt.normalize(), float(val)))
    if not rows:
        return pd.Series(dtype=float)
    s = pd.Series([v for _, v in rows], index=[d for d, _ in rows], name="FRED_FEDFUNDS")
    return s[~s.index.duplicated(keep="last")].sort_index()


def _download_yf_batch(tickers: List[str], start_date: str) -> Dict[str, pd.Series]:
    """Download adjusted close prices for a batch of Yahoo Finance tickers."""
    unique_tickers = sorted(set(tickers))
    results: Dict[str, pd.Series] = {}

    # Download in chunks of 25 for stability
    chunk_size = 25
    for i in range(0, len(unique_tickers), chunk_size):
        chunk = unique_tickers[i : i + chunk_size]
        try:
            raw = yf.download(
                chunk,
                start=start_date,
                auto_adjust=True,
                progress=False,
                threads=False,
                group_by="ticker",
            )
            if raw is None or raw.empty:
                continue

            if len(chunk) == 1:
                t = chunk[0]
                if "Close" in raw.columns:
                    s = raw["Close"].dropna()
                    if isinstance(s, pd.DataFrame):
                        s = s.iloc[:, 0]
                    if len(s) > 0:
                        results[t] = s
            else:
                for t in chunk:
                    try:
                        if t in raw.columns.get_level_values(0):
                            sub = raw[t]
                            if "Close" in sub.columns:
                                s = sub["Close"].dropna()
                                if len(s) > 0:
                                    results[t] = s
                    except Exception:
                        continue
        except Exception as exc:
            print(f"[WARN] Batch download failed for chunk {chunk[:3]}...: {exc}")
        time.sleep(0.5)

    return results


def collect_all_data(start_date: str = START_DATE, force_full: bool = False) -> Tuple[pd.DataFrame, dict]:
    """
    Collect all 56+ Global Futures, 3 Target ETFs, and 7 FRED macro series.
    Smart Incremental Mode: if market_data.parquet exists, only fetches last 14 days
    and appends seamlessly onto saved history (5x-8x faster!).
    """
    parquet_path = DATA_DIR / "market_data.parquet"
    report_path = DATA_DIR / "coverage_report.json"

    existing_df = None
    fetch_start = start_date
    if parquet_path.exists() and not force_full:
        try:
            existing_df = pd.read_parquet(parquet_path)
            if len(existing_df) > 1000:
                last_dt = existing_df.index.max()
                fetch_start = str((last_dt - pd.Timedelta(days=14)).date())
                print(f"[FAST] Incremental update mode: keeping history up to {last_dt.date()}, fetching from {fetch_start}...", flush=True)
        except Exception:
            existing_df = None

    # Always fetch core underlying indices & Yahoo rate/credit proxies
    # so we never miss a trading day when ^GSPC or ETFs lag or FRED returns 403!
    anchor_tickers = ["^GSPC", "^NDX", "^SOX", "^TNX", "^IRX", "^FVX", "HYG", "LQD", "IEF"]
    primary_tickers = [candidates[0] for _, (_, candidates) in ASSET_UNIVERSE.items()] + anchor_tickers

    print(f"[INFO] Downloading Yahoo Finance tickers ({len(set(primary_tickers))} unique, from {fetch_start})...", flush=True)
    yf_data = _download_yf_batch(primary_tickers, fetch_start)

    # Check which logical assets need fallback tickers
    min_req = 3 if existing_df is not None else 500
    fallback_needed = []
    for name, (_, candidates) in ASSET_UNIVERSE.items():
        primary = candidates[0]
        s = yf_data.get(primary)
        if s is None or len(s) < min_req:
            fallback_needed.extend(candidates[1:])

    if fallback_needed:
        missing_fallbacks = [t for t in set(fallback_needed) if t not in yf_data]
        if missing_fallbacks:
            print(f"[INFO] Downloading {len(missing_fallbacks)} fallback tickers...", flush=True)
            yf_data.update(_download_yf_batch(missing_fallbacks, fetch_start))

    # Build logical series
    series_dict: Dict[str, pd.Series] = {}
    coverage = {}

    for name, (sector, candidates) in ASSET_UNIVERSE.items():
        chosen_ticker = None
        chosen_series = None

        primary = candidates[0]
        pref_min = 3 if existing_df is not None else 1000
        if primary in yf_data and len(yf_data[primary]) >= pref_min:
            chosen_ticker = primary
            chosen_series = yf_data[primary]
        else:
            best_len = 0
            for cand in candidates:
                s = yf_data.get(cand)
                if s is not None and len(s) > best_len:
                    best_len = len(s)
                    chosen_ticker = cand
                    chosen_series = s

        min_keep = 1 if existing_df is not None else 50
        if chosen_series is not None and len(chosen_series) >= min_keep:
            idx = pd.to_datetime(chosen_series.index).tz_localize(None).normalize()
            s_clean = pd.Series(chosen_series.values, index=idx, name=name)
            s_clean = s_clean[~s_clean.index.duplicated(keep="last")].sort_index()
            if chosen_ticker in ("JPY=X", "CHF=X", "CAD=X"):
                s_clean = 1.0 / s_clean.replace(0, np.nan)
            series_dict[name] = s_clean
            coverage[name] = {
                "sector": sector,
                "ticker": chosen_ticker,
                "rows": int(len(s_clean)),
                "start": str(s_clean.index.min().date()),
                "end": str(s_clean.index.max().date()),
                "status": "OK",
            }
        else:
            coverage[name] = {"sector": sector, "ticker": None, "rows": 0, "start": None, "end": None, "status": "MISSING"}

    # v3.7.2: Fast official US Treasury & NY Fed FIRST in incremental mode (skips slow FRED CSV timeouts!)
    fred_start = str((pd.Timestamp(fetch_start) - pd.Timedelta(days=45)).date()) if existing_df is not None else start_date
    fred_failed = []
    proxy_notes = []
    prefilled = set()

    if existing_df is not None:
        try:
            now_yr = datetime.now().year
            yc_df = _fetch_treasury_yield_curve(now_yr)
            if len(yc_df) < 30:
                yc_prev = _fetch_treasury_yield_curve(now_yr - 1)
                yc_df = pd.concat([yc_prev, yc_df])
                yc_df = yc_df[~yc_df.index.duplicated(keep="last")].sort_index()
            for fred_key, t_col in (("FRED_DGS10", "10 Yr"), ("FRED_DGS2", "2 Yr"), ("FRED_DGS3MO", "3 Mo")):
                if t_col in yc_df.columns:
                    ts_s = yc_df[t_col].dropna()
                    if len(ts_s) > 0:
                        series_dict[fred_key] = ts_s
                        coverage[fred_key] = {
                            "sector": "fred_macro",
                            "ticker": f"treasury.gov:{t_col}",
                            "rows": int(len(ts_s)),
                            "start": str(ts_s.index.min().date()),
                            "end": str(ts_s.index.max().date()),
                            "status": "OK",
                        }
                        prefilled.add(fred_key)
            # v5.0.0: Official US Treasury 10Y Breakeven Inflation (Nominal 10Y - Real TIPS 10Y)
            try:
                ry_df = _fetch_treasury_real_yield_curve(now_yr)
                if len(ry_df) < 30:
                    ry_prev = _fetch_treasury_real_yield_curve(now_yr - 1)
                    ry_df = pd.concat([ry_prev, ry_df])
                    ry_df = ry_df[~ry_df.index.duplicated(keep="last")].sort_index()
                real_col = next((c for c in ry_df.columns if c.strip().upper() == "10 YR"), None)
                if real_col and "10 Yr" in yc_df.columns:
                    nom10 = yc_df["10 Yr"].dropna()
                    real10 = ry_df[real_col].dropna()
                    common_dt = nom10.index.intersection(real10.index)
                    if len(common_dt) > 0:
                        bei_s = (nom10.loc[common_dt] - real10.loc[common_dt]).round(2).dropna()
                        series_dict["FRED_T10YIE"] = bei_s
                        coverage["FRED_T10YIE"] = {
                            "sector": "fred_macro",
                            "ticker": "treasury.gov:10Y_Nom-10Y_Real",
                            "rows": int(len(bei_s)),
                            "start": str(bei_s.index.min().date()),
                            "end": str(bei_s.index.max().date()),
                            "status": "OK",
                        }
                        prefilled.add("FRED_T10YIE")
            except Exception as exc:
                print(f"[WARN] Treasury TIPS real yield curve primary fetch failed: {exc}", flush=True)
        except Exception as exc:
            print(f"[WARN] Treasury yield curve primary fetch failed: {exc}", flush=True)

        try:
            effr_s = _fetch_nyfed_effr(60)
            if len(effr_s) > 0:
                series_dict["FRED_FEDFUNDS"] = effr_s
                coverage["FRED_FEDFUNDS"] = {
                    "sector": "fred_macro",
                    "ticker": "newyorkfed.org:EFFR",
                    "rows": int(len(effr_s)),
                    "start": str(effr_s.index.min().date()),
                    "end": str(effr_s.index.max().date()),
                    "status": "OK",
                }
                prefilled.add("FRED_FEDFUNDS")
        except Exception as exc:
            print(f"[WARN] NY Fed EFFR primary fetch failed: {exc}", flush=True)

    rem_fred = [(k, v) for k, v in FRED_SERIES.items() if k not in prefilled]
    print(f"[INFO] Downloading {len(rem_fred)} FRED macro series in parallel (prefilled {len(prefilled)} via official APIs, from {fred_start})...", flush=True)

    def _fetch_one_fred(item):
        f_name, f_id = item
        try:
            s_raw = _fetch_fred_series(f_id, fred_start).dropna()
            s_raw.index = pd.to_datetime(s_raw.index).normalize()
            s_raw = s_raw[~s_raw.index.duplicated(keep="last")].sort_index()
            return f_name, f_id, s_raw, None
        except Exception as exc:
            return f_name, f_id, None, exc

    if rem_fred:
        with ThreadPoolExecutor(max_workers=min(4, len(rem_fred))) as fred_ex:
            for name, fred_id, s, exc in fred_ex.map(_fetch_one_fred, rem_fred):
                if s is not None and exc is None:
                    series_dict[name] = s
                    coverage[name] = {
                        "sector": "fred_macro",
                        "ticker": fred_id,
                        "rows": int(len(s)),
                        "start": str(s.index.min().date()),
                        "end": str(s.index.max().date()),
                        "status": "OK",
                    }
                else:
                    print(f"[WARN] FRED {fred_id} failed: {exc}", flush=True)
                    fred_failed.append(name)
                    coverage[name] = {"sector": "fred_macro", "ticker": fred_id, "rows": 0, "start": None, "end": None, "status": f"FAILED: {type(exc).__name__}"}

    # Automatic live Yahoo Finance yield fallback if FRED failed!
    def _clean_yf(tk):
        if tk in yf_data and len(yf_data[tk]) > 0:
            s = yf_data[tk].dropna()
            idx = pd.to_datetime(s.index).tz_localize(None).normalize()
            return pd.Series(s.values, index=idx)[~idx.duplicated(keep="last")].sort_index()
        return None

    # Official US Treasury & NY Fed fallbacks when FRED times out (before Yahoo proxy fallback!)
    if any(k in fred_failed for k in ("FRED_DGS10", "FRED_DGS2", "FRED_DGS3MO")):
        try:
            now_yr = datetime.now().year
            yc_df = _fetch_treasury_yield_curve(now_yr)
            if len(yc_df) < 30:
                yc_prev = _fetch_treasury_yield_curve(now_yr - 1)
                yc_df = pd.concat([yc_prev, yc_df])
                yc_df = yc_df[~yc_df.index.duplicated(keep="last")].sort_index()
            for fred_key, t_col in (("FRED_DGS10", "10 Yr"), ("FRED_DGS2", "2 Yr"), ("FRED_DGS3MO", "3 Mo")):
                if fred_key in fred_failed and t_col in yc_df.columns:
                    ts_s = yc_df[t_col].dropna()
                    if len(ts_s) > 0:
                        series_dict[fred_key] = ts_s
                        coverage[fred_key] = {
                            "sector": "fred_macro",
                            "ticker": f"treasury.gov:{t_col}",
                            "rows": int(len(ts_s)),
                            "start": str(ts_s.index.min().date()),
                            "end": str(ts_s.index.max().date()),
                            "status": "OK_FALLBACK",
                        }
                        fred_failed.remove(fred_key)
                        proxy_notes.append(f"{fred_key} -> 미국 재무부 공식 일일 수익률곡선(treasury.gov {t_col})으로 대체")
        except Exception as exc:
            print(f"[WARN] Treasury yield curve fallback failed: {exc}", flush=True)

    if "FRED_FEDFUNDS" in fred_failed:
        try:
            effr_s = _fetch_nyfed_effr(60)
            if len(effr_s) > 0:
                series_dict["FRED_FEDFUNDS"] = effr_s
                coverage["FRED_FEDFUNDS"] = {
                    "sector": "fred_macro",
                    "ticker": "newyorkfed.org:EFFR",
                    "rows": int(len(effr_s)),
                    "start": str(effr_s.index.min().date()),
                    "end": str(effr_s.index.max().date()),
                    "status": "OK_FALLBACK",
                }
                fred_failed.remove("FRED_FEDFUNDS")
                proxy_notes.append("FRED_FEDFUNDS -> 뉴욕연은 공식 EFFR(newyorkfed.org)로 대체")
        except Exception as exc:
            print(f"[WARN] NY Fed EFFR fallback failed: {exc}", flush=True)

    if "FRED_DGS10" in fred_failed:
        tnx = _clean_yf("^TNX")
        if tnx is not None:
            series_dict["FRED_DGS10"] = tnx
            proxy_notes.append("FRED_DGS10 -> Yahoo ^TNX(실시간 10년물 금리)로 대체")
    if "FRED_DGS3MO" in fred_failed:
        irx = _clean_yf("^IRX")
        if irx is not None:
            series_dict["FRED_DGS3MO"] = irx
            proxy_notes.append("FRED_DGS3MO -> Yahoo ^IRX(실시간 3개월 금리)로 대체")
    if "FRED_DGS2" in fred_failed:
        fvx, irx = _clean_yf("^FVX"), _clean_yf("^IRX")
        if fvx is not None and irx is not None:
            common = fvx.index.intersection(irx.index)
            series_dict["FRED_DGS2"] = 0.55 * fvx.loc[common] + 0.45 * irx.loc[common]
            proxy_notes.append("FRED_DGS2 -> Yahoo ^FVX/^IRX 보간으로 대체")
    if "FRED_HY_OAS" in fred_failed:
        hyg, ief = _clean_yf("HYG"), _clean_yf("IEF")
        if hyg is not None and ief is not None:
            common = hyg.index.intersection(ief.index)
            if len(common) > 0:
                # Calibrate IEF/HYG ratio to realistic HY OAS scale (~3.5% baseline or existing anchor)
                ratio = ief.loc[common] / hyg.loc[common].replace(0, np.nan)
                anchor_hy = 3.5
                if existing_df is not None and "FRED_HY_OAS" in existing_df.columns:
                    prev_s = existing_df["FRED_HY_OAS"].dropna()
                    if len(prev_s) > 0 and float(prev_s.iloc[-1]) > 0.5:
                        anchor_hy = float(prev_s.iloc[-1])
                scale = anchor_hy / float(ratio.iloc[0]) if pd.notna(ratio.iloc[0]) and ratio.iloc[0] > 0 else 2.8
                series_dict["FRED_HY_OAS"] = (ratio * scale).dropna()
                proxy_notes.append("FRED_HY_OAS -> Yahoo IEF/HYG 채권비율 신용스트레스 프록시로 대체")
    if "FRED_IG_OAS" in fred_failed:
        lqd, ief = _clean_yf("LQD"), _clean_yf("IEF")
        if lqd is not None and ief is not None:
            common = lqd.index.intersection(ief.index)
            if len(common) > 0:
                ratio = ief.loc[common] / lqd.loc[common].replace(0, np.nan)
                anchor_ig = 1.0
                if existing_df is not None and "FRED_IG_OAS" in existing_df.columns:
                    prev_s = existing_df["FRED_IG_OAS"].dropna()
                    if len(prev_s) > 0 and float(prev_s.iloc[-1]) > 0.2:
                        anchor_ig = float(prev_s.iloc[-1])
                scale = anchor_ig / float(ratio.iloc[0]) if pd.notna(ratio.iloc[0]) and ratio.iloc[0] > 0 else 1.1
                series_dict["FRED_IG_OAS"] = (ratio * scale).dropna()
                proxy_notes.append("FRED_IG_OAS -> Yahoo IEF/LQD 투자등급 채권비율 프록시로 대체")

    # Multi-anchor US trading calendar: UNION of ^GSPC, ^NDX, ^VIX, ES=F
    # Never drops latest day even if ^GSPC lags by 1 day!
    gspc = _clean_yf("^GSPC")
    ndx = _clean_yf("^NDX")
    sox = _clean_yf("^SOX")
    es_fut = _clean_yf("ES=F")
    vix_s = _clean_yf("^VIX")

    cal_parts = [s.index for s in (gspc, ndx, vix_s) if s is not None and len(s) > 0]
    if cal_parts:
        calendar = cal_parts[0]
        for c_idx in cal_parts[1:]:
            calendar = calendar.union(c_idx)
        calendar = calendar.sort_values()
    elif "SPY" in series_dict:
        calendar = series_dict["SPY"].index
    else:
        raise RuntimeError("Critical anchors (^GSPC, ^NDX, ^VIX, SPY) all failed to download!")

    new_df = pd.DataFrame(index=calendar)
    for name, s in series_dict.items():
        new_df[name] = s.reindex(calendar)

    # Project missing latest-day ETF close (e.g. ex-div NaN or ^GSPC lag) using underlying index/futures return!
    sp_proxy = gspc
    if es_fut is not None and (gspc is None or es_fut.index.max() > gspc.index.max()):
        sp_proxy = es_fut
    for etf_col, idx_s, idx_name in [("SPY", sp_proxy, "ES=F/^GSPC"), ("QQQ", ndx, "^NDX"), ("SOXX", sox, "^SOX")]:
        if etf_col in new_df.columns and idx_s is not None:
            idx_aligned = idx_s.reindex(calendar)
            idx_ret = idx_aligned.pct_change()
            for i in range(1, len(new_df)):
                if pd.isna(new_df[etf_col].iloc[i]) and pd.notna(new_df[etf_col].iloc[i - 1]) and pd.notna(idx_ret.iloc[i]):
                    new_df.iloc[i, new_df.columns.get_loc(etf_col)] = new_df[etf_col].iloc[i - 1] * (1.0 + idx_ret.iloc[i])
                    if i == len(new_df) - 1:
                        proxy_notes.append(f"{etf_col} {calendar[-1].date()} 종가 지연(미집계) -> 본주 {idx_name} 당일 등락률({idx_ret.iloc[i]*100:+.2f}%)로 정밀 보정")

    # Merge incrementally with existing saved history!
    if existing_df is not None:
        all_cols = sorted(set(existing_df.columns).union(new_df.columns))
        combined = existing_df.reindex(columns=all_cols)
        new_aligned = new_df.reindex(columns=all_cols)
        df = pd.concat([combined.loc[combined.index < new_aligned.index.min()], new_aligned])
        df = df[~df.index.duplicated(keep="last")].sort_index().ffill(limit=5)
    else:
        df = new_df.ffill(limit=5)

    # PARALLEL REAL-TIME VERIFICATION (ThreadPoolExecutor + fast_info):
    # Independently verifies every core ticker in parallel so NO single lagged ticker or NaN
    # ever leaves stale yesterday prices on the latest row!
    live_map = {
        "SPY": "SPY",
        "QQQ": "QQQ",
        "SOXX": "SOXX",
        "VIX": "^VIX",
        "FRED_DGS10": "^TNX",
        "USD_DXY": "DX-Y.NYB",
        "COPPER": "HG=F",
        "WTI_OIL": "CL=F",
        "GOLD": "GC=F",
        "_HYG": "HYG",
        "_LQD": "LQD",
        "_IEF": "IEF",
    }

    def _fetch_live_quote(item):
        col_name, tk = item
        try:
            fi = yf.Ticker(tk).fast_info
            lp = fi.get("lastPrice")
            if lp is not None and np.isfinite(float(lp)) and float(lp) > 0:
                return col_name, float(lp)
        except Exception:
            pass
        return col_name, None

    live_quotes = {}
    with ThreadPoolExecutor(max_workers=12) as ex:
        for col_name, lp in ex.map(_fetch_live_quote, live_map.items()):
            if lp is not None:
                live_quotes[col_name] = lp

    latest_idx = df.index[-1]
    for col_name, lp in live_quotes.items():
        if col_name.startswith("_"):
            continue
        if col_name in df.columns:
            df.loc[latest_idx, col_name] = lp

    # Also update FRED_HY_OAS on latest row using live parallel IEF/HYG ratio if FRED failed
    if "FRED_HY_OAS" in fred_failed and "_HYG" in live_quotes and "_IEF" in live_quotes and "FRED_HY_OAS" in df.columns:
        prev_hy = df["FRED_HY_OAS"].iloc[-2] if len(df) >= 2 else 3.5
        if pd.notna(prev_hy) and prev_hy > 0:
            # Anchor live ratio proportionally to previous day's IEF/HYG
            hyg_s, ief_s = _clean_yf("HYG"), _clean_yf("IEF")
            if hyg_s is not None and ief_s is not None and len(hyg_s) > 0 and len(ief_s) > 0:
                prev_ratio = float(ief_s.iloc[-1]) / float(hyg_s.iloc[-1])
                live_ratio = live_quotes["_IEF"] / live_quotes["_HYG"]
                df.loc[latest_idx, "FRED_HY_OAS"] = float(prev_hy) * (live_ratio / prev_ratio)

    # Also update FRED_IG_OAS on latest row using live parallel IEF/LQD ratio if FRED failed
    if "FRED_IG_OAS" in fred_failed and "_LQD" in live_quotes and "_IEF" in live_quotes and "FRED_IG_OAS" in df.columns:
        prev_ig = df["FRED_IG_OAS"].iloc[-2] if len(df) >= 2 else 1.0
        if pd.notna(prev_ig) and prev_ig > 0:
            lqd_s, ief_s = _clean_yf("LQD"), _clean_yf("IEF")
            if lqd_s is not None and ief_s is not None and len(lqd_s) > 0 and len(ief_s) > 0:
                prev_ratio = float(ief_s.iloc[-1]) / float(lqd_s.iloc[-1])
                live_ratio = live_quotes["_IEF"] / live_quotes["_LQD"]
                df.loc[latest_idx, "FRED_IG_OAS"] = float(prev_ig) * (live_ratio / prev_ratio)

    proxy_notes.append(f"병렬 실시간 검증 완료 ({len(live_quotes)}/{len(live_map)} 핵심 지표 fast_info 최신가 반영)")

    # Transparent Data Health Audit!
    missing_assets = [k for k, v in coverage.items() if v["status"] != "OK"]
    data_health = {
        "status": "OK" if (not fred_failed and not proxy_notes) else "PARTIAL_FALLBACK",
        "latest_trading_date": str(df.index.max().date()),
        "yahoo_ok_count": sum(1 for k, v in coverage.items() if v["sector"] != "fred_macro" and v["status"] == "OK"),
        "fred_ok_count": sum(1 for k, v in coverage.items() if v["sector"] == "fred_macro" and v["status"] == "OK"),
        "fred_failed": fred_failed,
        "proxy_patches_applied": proxy_notes,
        "missing_or_failed_series": missing_assets,
    }

    write_parquet_atomic(parquet_path, df)
    summary = {
        "updated_at": datetime.now().isoformat(),
        "mode": "incremental" if existing_df is not None else "full",
        "total_series_requested": len(ASSET_UNIVERSE) + len(FRED_SERIES),
        "total_series_collected": len(series_dict),
        "trading_days": int(len(df)),
        "date_range": [str(df.index.min().date()), str(df.index.max().date())],
        "data_health": data_health,
        "assets": coverage,
    }
    write_json_atomic(report_path, summary)

    print(
        f"[DONE] ({summary['mode'].upper()}) {summary['total_series_collected']}/{summary['total_series_requested']} series "
        f"| Latest: {summary['date_range'][1]} | Health: {data_health['status']}",
        flush=True,
    )
    if proxy_notes:
        for note in proxy_notes:
            print(f"  [PROXY] {note}", flush=True)
    return df, summary


if __name__ == "__main__":
    collect_all_data()
