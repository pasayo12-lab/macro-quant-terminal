"""
v5.1.0 (v5.0 Step 5-2) — Append-Only Immutable Decision Ledger & Post-Hoc Reality Grader.

Core Contract (4-way v5.0 Consensus):
  1. Immutable Snapshot (state/decision_ledger.jsonl):
     - Append-only per US market close date; existing dates are NEVER overwritten or edited.
     - Records verdict, orch_adj_pct, effective_lev_pct, use_qld, macro indicators,
       scan top-3, QQQ/SPY/QLD prices, and USD/KRW FX at the same snapshot timestamp,
       sealed with a deterministic SHA-256 hash (`snapshot_sha256`).
  2. Post-Hoc Automated Grading (state/decision_ledger_summary.json):
     - Grades 5D & 20D matured snapshots without touching the immutable ledger file.
     - Compares Strategy Net Return (after 0.25% round-trip friction + cash yield, USD & KRW)
       against:
         (a) QQQ 100% Buy & Hold (USD & KRW)
         (b) SPY 100% Buy & Hold (USD & KRW)
         (c) Equal-Risk Cash-Matched Benchmark (w% QQQ + (1-w)% Cash, and w% SPY + (1-w)% Cash)
"""

from __future__ import annotations

import bisect
import hashlib
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import DATA_DIR, STATE_DIR  # noqa: E402
from pipeline_utils import load_json_safe, write_json_atomic  # noqa: E402

LEDGER_PATH = STATE_DIR / "decision_ledger.jsonl"
SUMMARY_PATH = STATE_DIR / "decision_ledger_summary.json"
KST = timezone(timedelta(hours=9))
ROUNDTRIP_FEE_PCT = 0.25
CASH_ANNUAL_PCT = 4.0


def compute_snapshot_hash(rec: dict) -> str:
    """Deterministic SHA-256 seal over core immutable snapshot fields."""
    core = {
        "date": rec.get("date"),
        "orch_adj_pct": rec.get("orch_adj_pct"),
        "signal_deploy_pct": rec.get("signal_deploy_pct"),
        "effective_lev_pct": rec.get("effective_lev_pct"),
        "use_qld": rec.get("use_qld"),
        "qqq_price": rec.get("qqq_price"),
        "spy_price": rec.get("spy_price"),
        "usdkrw": rec.get("usdkrw"),
        "roundtrip_fee_pct": rec.get("roundtrip_fee_pct"),
    }
    blob = json.dumps(core, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:16]


def _fetch_yahoo_last_price(ticker: str, timeout: float = 4.0) -> float | None:
    """Fast read-only Yahoo chart meta price lookup for USD/KRW or QLD snapshot."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?range=5d&interval=1d"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (MacroQuantTerminal/5.1)"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        meta = (((data.get("chart") or {}).get("result") or [{}])[0].get("meta")) or {}
        px = meta.get("regularMarketPrice") or meta.get("chartPreviousClose")
        if px is not None and float(px) > 0:
            return round(float(px), 2)
    except Exception:
        pass
    return None


def _load_existing_ledger() -> list[dict]:
    if not LEDGER_PATH.exists():
        return []
    out: list[dict] = []
    for ln in LEDGER_PATH.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        try:
            out.append(json.loads(ln))
        except Exception:
            continue
    return out


def _build_today_snapshot() -> dict | None:
    brief = load_json_safe(STATE_DIR / "daily_briefing.json", default={}) or {}
    orch = load_json_safe(STATE_DIR / "orchestrator.json", default={}) or {}
    ohlcv = load_json_safe(STATE_DIR / "ohlcv_scan.json", default={}) or {}
    morning = load_json_safe(STATE_DIR / "morning_scan.json", default={}) or {}
    debate = load_json_safe(STATE_DIR / "macro_debate.json", default={}) or {}

    as_of = str(brief.get("us_market_close_date") or "").strip()[:10]
    if not as_of:
        return None

    targets = ohlcv.get("targets") or {}
    qqq_px = (targets.get("QQQ") or {}).get("close")
    spy_px = (targets.get("SPY") or {}).get("close")
    if qqq_px is None or spy_px is None:
        return None

    # Signal deploy % from volatility / drawdown rule (matches build_quant_command_center.py)
    eng1 = brief.get("engine1_56asset_ml") or {}
    pulse = eng1.get("macro_pulse") or {}
    vix_now = (pulse.get("VIX 공포지수") or {}).get("now")
    us10y_now = (pulse.get("미국 10년물 금리") or {}).get("now")
    if us10y_now is None:
        us10y_now = (pulse.get("미국 10년물 국채금리") or {}).get("now")

    fa = orch.get("final_allocation") or {}
    adj_pct = int(fa.get("adjusted_deploy_pct") or 0)
    raw_pct = int(fa.get("raw_deploy_pct") or adj_pct)

    # Volatility traffic-light QLD/QQQ ratio from daily_briefing or fallback 70% if calm
    vol20 = ((brief.get("engine3_40yr_top_strategies") or [{}])[0]).get("vol20_pct")
    if vix_now is not None and float(vix_now) >= 28.0:
        sig_pct = 0
    elif vix_now is not None and float(vix_now) >= 22.0:
        sig_pct = 40
    else:
        sig_pct = 70
    eff_lev_pct = round(adj_pct * (sig_pct / 100.0), 1)
    use_qld = sig_pct > 0 and adj_pct > 0

    cb_cnt = int(((orch.get("circuit_breaker") or {}).get("triggered_count")) or 0)
    verdict = str((orch.get("summary") or {}).get("short_title") or orch.get("stance_kr") or "중립 · 관망")
    regime = str(((debate.get("regime") or {}).get("name")) or "")

    top3 = [str(it.get("ticker") or "") for it in (morning.get("items") or [])[:3] if it.get("ticker")]
    usdkrw = _fetch_yahoo_last_price("KRW=X")
    qld_px = _fetch_yahoo_last_price("QLD")

    rec = {
        "schema_version": "1.0",
        "date": as_of,
        "recorded_at_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S KST"),
        "verdict_label": verdict[:60],
        "orch_adj_pct": adj_pct,
        "raw_deploy_pct": raw_pct,
        "signal_deploy_pct": sig_pct,
        "effective_lev_pct": eff_lev_pct,
        "use_qld": use_qld,
        "cb_count": cb_cnt,
        "vix": round(float(vix_now), 2) if vix_now is not None else None,
        "us10y": round(float(us10y_now), 2) if us10y_now is not None else None,
        "macro_regime": regime[:40],
        "scan_top3": top3,
        "qqq_price": round(float(qqq_px), 2),
        "spy_price": round(float(spy_px), 2),
        "qld_price": qld_px,
        "usdkrw": usdkrw,
        "roundtrip_fee_pct": ROUNDTRIP_FEE_PCT,
        "cash_annual_pct": CASH_ANNUAL_PCT,
    }
    rec["snapshot_sha256"] = compute_snapshot_hash(rec)
    return rec


def _load_price_series(ledger_rows: list[dict]) -> tuple[list[str], dict[str, dict[str, float]]]:
    """Build date-indexed price lookup from market_data.parquet (if present) + ledger snapshots."""
    by_date: dict[str, dict[str, float]] = {}

    mp = DATA_DIR / "market_data.parquet"
    if mp.exists():
        try:
            import pandas as pd
            df = pd.read_parquet(mp)
            for dt, row in df.iterrows():
                ds = str(dt.date())
                entry: dict[str, float] = {}
                if "QQQ" in df.columns and pd.notna(row["QQQ"]):
                    entry["QQQ"] = float(row["QQQ"])
                if "SPY" in df.columns and pd.notna(row["SPY"]):
                    entry["SPY"] = float(row["SPY"])
                if entry:
                    by_date[ds] = entry
        except Exception:
            pass

    # Overlay exact immutable ledger snapshot prices & FX (authoritative for recorded dates)
    for r in ledger_rows:
        ds = str(r.get("date") or "")[:10]
        if not ds:
            continue
        entry = by_date.setdefault(ds, {})
        if r.get("qqq_price"):
            entry["QQQ"] = float(r["qqq_price"])
        if r.get("spy_price"):
            entry["SPY"] = float(r["spy_price"])
        if r.get("qld_price"):
            entry["QLD"] = float(r["qld_price"])
        if r.get("usdkrw"):
            entry["USDKRW"] = float(r["usdkrw"])

    dates = sorted(by_date.keys())
    return dates, by_date


def _grade_horizon(rec: dict, dates: list[str], by_date: dict[str, dict[str, float]], horizon: int) -> dict | None:
    ds = str(rec.get("date") or "")[:10]
    if not ds or ds not in by_date:
        return None
    pos = bisect.bisect_left(dates, ds)
    if pos + horizon >= len(dates):
        return None
    end_ds = dates[pos + horizon]
    p0 = by_date.get(ds) or {}
    p1 = by_date.get(end_ds) or {}
    if not (p0.get("QQQ") and p1.get("QQQ") and p0.get("SPY") and p1.get("SPY")):
        return None

    qqq_ret = p1["QQQ"] / p0["QQQ"] - 1.0
    spy_ret = p1["SPY"] / p0["SPY"] - 1.0
    fx0 = rec.get("usdkrw") or p0.get("USDKRW")
    fx1 = p1.get("USDKRW") or fx0
    fx_mult = (float(fx1) / float(fx0)) if (fx0 and fx1 and float(fx0) > 0) else 1.0

    w = max(0.0, min(1.0, float(rec.get("orch_adj_pct") or 0) / 100.0))
    eff_w = max(0.0, float(rec.get("effective_lev_pct") or 0) / 100.0)
    cash_w = max(0.0, 1.0 - w)
    cash_ret = (float(rec.get("cash_annual_pct") or CASH_ANNUAL_PCT) / 100.0) * (horizon / 252.0)
    fee = (float(rec.get("roundtrip_fee_pct") or ROUNDTRIP_FEE_PCT) / 100.0) * w

    # If QLD actual price exists at both endpoints, use exact QLD return; else scaled QQQ return
    if rec.get("use_qld") and p0.get("QLD") and p1.get("QLD"):
        qld_ret = p1["QLD"] / p0["QLD"] - 1.0
        sig_ratio = max(0.0, min(1.0, float(rec.get("signal_deploy_pct") or 0) / 100.0))
        equity_ret = w * (sig_ratio * qld_ret + (1.0 - sig_ratio) * qqq_ret)
    else:
        equity_ret = eff_w * qqq_ret

    strat_usd = equity_ret + cash_w * cash_ret - fee
    eq_risk_qqq_usd = w * qqq_ret + cash_w * cash_ret
    eq_risk_spy_usd = w * spy_ret + cash_w * cash_ret

    def _krw(r_usd: float) -> float:
        return ((1.0 + r_usd) * fx_mult - 1.0) * 100.0

    return {
        "eval_date": end_ds,
        "strat_net_usd_pct": round(strat_usd * 100.0, 2),
        "strat_net_krw_pct": round(_krw(strat_usd), 2),
        "qqq_bh_usd_pct": round(qqq_ret * 100.0, 2),
        "qqq_bh_krw_pct": round(_krw(qqq_ret), 2),
        "spy_bh_usd_pct": round(spy_ret * 100.0, 2),
        "spy_bh_krw_pct": round(_krw(spy_ret), 2),
        "eq_risk_qqq_krw_pct": round(_krw(eq_risk_qqq_usd), 2),
        "eq_risk_spy_krw_pct": round(_krw(eq_risk_spy_usd), 2),
        "alpha_vs_qqq_bh_krw": round(_krw(strat_usd) - _krw(qqq_ret), 2),
        "alpha_vs_eq_risk_krw": round(_krw(strat_usd) - _krw(eq_risk_qqq_usd), 2),
        "fx_used": bool(fx0 and fx1 and p1.get("USDKRW")),
    }


def run_decision_ledger() -> dict:
    """Append today's immutable snapshot (if not yet recorded) and compute post-hoc grading summary."""
    existing = _load_existing_ledger()
    seen_dates = {str(r.get("date") or "")[:10] for r in existing}

    snap = _build_today_snapshot()
    appended = False
    if snap and snap["date"] not in seen_dates:
        # Pure append-only write: never rewrites historical lines
        LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LEDGER_PATH, "a", encoding="utf-8", newline="\n") as fp:
            fp.write(json.dumps(snap, ensure_ascii=False) + "\n")
        existing.append(snap)
        appended = True

    dates, by_date = _load_price_series(existing)
    graded_rows: list[dict] = []
    m5_list: list[dict] = []
    m20_list: list[dict] = []

    for r in existing:
        g5 = _grade_horizon(r, dates, by_date, 5)
        g20 = _grade_horizon(r, dates, by_date, 20)
        if g5:
            m5_list.append(g5)
        if g20:
            m20_list.append(g20)
        graded_rows.append({
            "date": r.get("date"),
            "verdict_label": r.get("verdict_label"),
            "orch_adj_pct": r.get("orch_adj_pct"),
            "effective_lev_pct": r.get("effective_lev_pct"),
            "use_qld": r.get("use_qld"),
            "vix": r.get("vix"),
            "us10y": r.get("us10y"),
            "qqq_price": r.get("qqq_price"),
            "spy_price": r.get("spy_price"),
            "usdkrw": r.get("usdkrw"),
            "scan_top3": r.get("scan_top3") or [],
            "snapshot_sha256": r.get("snapshot_sha256") or "",
            "grade_5d": g5,
            "grade_20d": g20,
        })

    def _agg(items: list[dict]) -> dict | None:
        if not items:
            return None
        n = len(items)
        return {
            "count": n,
            "avg_strat_krw_pct": round(sum(x["strat_net_krw_pct"] for x in items) / n, 2),
            "avg_qqq_bh_krw_pct": round(sum(x["qqq_bh_krw_pct"] for x in items) / n, 2),
            "avg_spy_bh_krw_pct": round(sum(x["spy_bh_krw_pct"] for x in items) / n, 2),
            "avg_eq_risk_krw_pct": round(sum(x["eq_risk_qqq_krw_pct"] for x in items) / n, 2),
            "avg_alpha_vs_qqq_bh": round(sum(x["alpha_vs_qqq_bh_krw"] for x in items) / n, 2),
            "avg_alpha_vs_eq_risk": round(sum(x["alpha_vs_eq_risk_krw"] for x in items) / n, 2),
            "win_vs_eq_risk_pct": round(sum(1 for x in items if x["alpha_vs_eq_risk_krw"] >= 0) / n * 100.0, 1),
        }

    summary = {
        "schema_version": "1.0",
        "updated_at_kst": datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
        "total_snapshots": len(existing),
        "appended_today": appended,
        "scored_5d": len(m5_list),
        "scored_20d": len(m20_list),
        "fee_assumption_pct": ROUNDTRIP_FEE_PCT,
        "cash_annual_pct": CASH_ANNUAL_PCT,
        "agg_5d": _agg(m5_list),
        "agg_20d": _agg(m20_list),
        "recent": graded_rows[-10:][::-1],
    }
    write_json_atomic(SUMMARY_PATH, summary)
    print(
        f"[LEDGER] snapshots={len(existing)} (appended={appended}) | scored_5d={len(m5_list)} | scored_20d={len(m20_list)}",
        flush=True,
    )
    return summary


if __name__ == "__main__":
    run_decision_ledger()
