"""
V7 40-Year Strategy Survival Battle Arena (1986-2026, 14 Strategies, Monthly 100만원 DCA)
Inspired by the 40-year TQQQ survival battle video!
Compares 14 diverse strategies across 4 lenses:
  1) Stability Winner (최저 MDD / 가장 안전)
  2) Efficiency Winner (최고 위험대비수익률 Sortino/Calmar 점수 — 영상 랭킹 기준!)
  3) Opportunity-Cost Winner (하락장 방어 + 상승장 추종 균형)
  4) High Risk High Return Winner (최종 자산 금액 1등!)
Generates an interactive HTML Battle Arena with a 1986-2026 animated timeline race chart & today's live signals!
"""

import json
import webbrowser
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

from config import DATA_DIR, OUTPUT_DIR
from pipeline_utils import write_parquet_atomic


def load_40yr_daily_data(force_full: bool = False) -> pd.DataFrame:
    cache = DATA_DIR / "battle_40yr_daily.parquet"
    if cache.exists() and not force_full:
        old = pd.read_parquet(cache)
        if len(old) > 9000:
            fetch_from = str((old.index.max() - pd.Timedelta(days=14)).date())
            print(f"[FAST] Updating 40-year daily cache incrementally from {fetch_from}...", flush=True)
            try:
                raw = yf.download(["^NDX", "^GSPC", "^VIX", "SCHD"], start=fetch_from, auto_adjust=True, progress=False, group_by="ticker", threads=False)
                if raw is None or raw.empty:
                    print("[WARN] 40-year incremental Yahoo empty — reusing cached dataset.", flush=True)
                    return old
                def _g(tk):
                    if tk not in raw.columns.get_level_values(0):
                        return pd.Series(dtype=float)
                    s = raw[tk]["Close"].dropna()
                    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
                    return s[~s.index.duplicated(keep="last")].sort_index()
                ndx, sp, vix, schd = _g("^NDX"), _g("^GSPC"), _g("^VIX"), _g("SCHD")
                if ndx.empty or sp.empty:
                    print("[WARN] 40-year incremental NDX/SP500 missing — reusing cached dataset.", flush=True)
                    return old
                cal = ndx.index
                upd = pd.DataFrame(index=cal)
                upd["NDX"] = ndx.reindex(cal).ffill()
                upd["SP500"] = sp.reindex(cal).ffill()
                upd["VIX"] = vix.reindex(cal).ffill() if not vix.empty else old["VIX"].reindex(cal, method="ffill").bfill()
                upd["R_SCHD"] = schd.reindex(cal).pct_change().combine_first(upd["SP500"].pct_change()).fillna(0.0) if not schd.empty else upd["SP500"].pct_change().fillna(0.0)
                p64 = DATA_DIR / "macro_64yr_weekly.parquet"
                if p64.exists():
                    w64 = pd.read_parquet(p64)
                    upd["CREDIT"] = (w64["BAA"] - w64["GS10"]).reindex(cal, method="ffill").bfill()
                else:
                    upd["CREDIT"] = old["CREDIT"].iloc[-1]
                df = pd.concat([old.loc[old.index < upd.index.min()], upd])
                df = df[~df.index.duplicated(keep="last")].sort_index().ffill()
                write_parquet_atomic(cache, df)
                print(f"[DONE] 40-year cache updated -> {df.index[-1].date()} ({len(df)} days)", flush=True)
                return df
            except Exception as exc:
                print(f"[WARN] 40-year incremental update failed ({exc}) — reusing cached dataset.", flush=True)
                return old

    print("[INFO] Preparing 40-year daily dataset (1986-01-01 -> 2026-12-16)...", flush=True)
    raw = yf.download(["^NDX", "^GSPC", "^VIX", "SCHD"], start="1985-10-01", auto_adjust=True, progress=False, group_by="ticker", threads=False)

    def _get(tk):
        s = raw[tk]["Close"].dropna()
        s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
        return s[~s.index.duplicated(keep="last")].sort_index()

    ndx = _get("^NDX")
    sp = _get("^GSPC")
    vix = _get("^VIX")
    schd = _get("SCHD")

    cal = ndx.loc["1986-01-01":].index
    df = pd.DataFrame(index=cal)
    df["NDX"] = ndx.reindex(cal).ffill()
    df["SP500"] = sp.reindex(cal).ffill()
    df["VIX"] = vix.reindex(cal).ffill()
    # Proxy pre-1990 VIX using 20-day realized annualized volatility of SP500 (scaled to match VIX)
    rv20 = df["SP500"].pct_change().rolling(20).std() * np.sqrt(252) * 100.0 * 1.15
    df["VIX"] = df["VIX"].combine_first(rv20).bfill()

    # SCHD proxy before 2011-10: SP500
    r_sp = df["SP500"].pct_change().fillna(0.0)
    r_schd_real = schd.reindex(cal).pct_change()
    df["R_SCHD"] = r_schd_real.combine_first(r_sp).fillna(0.0)

    # Load 64-year FRED credit spread if available
    p64 = DATA_DIR / "macro_64yr_weekly.parquet"
    if p64.exists():
        w64 = pd.read_parquet(p64)
        cr = (w64["BAA"] - w64["GS10"]).reindex(cal, method="ffill").bfill()
        df["CREDIT"] = cr
    else:
        df["CREDIT"] = 2.0

    df.to_parquet(cache)
    print(f"[DONE] 40-year battle dataset ready: {len(df)} trading days ({df.index[0].date()} -> {df.index[-1].date()})", flush=True)
    return df


def run_14_strategy_battle(df: pd.DataFrame):
    n = len(df)
    idx = df.index
    p = df["NDX"]
    r_qqq = (p.pct_change().fillna(0.0) - 0.0020 / 252.0).values
    r_qld = np.clip(2.0 * p.pct_change().fillna(0.0).values - (0.0095 + 0.035) / 252.0, -0.95, 5.0)
    r_tqqq = np.clip(3.0 * p.pct_change().fillna(0.0).values - (0.0095 + 0.070) / 252.0, -0.95, 5.0)
    r_schd = df["R_SCHD"].values
    r_cash = np.full(n, 0.035 / 252.0)

    # Strictly causal indicators (computed up to day i, applied to day i+1!)
    ma120 = p.rolling(120).mean().values
    ma200 = p.rolling(200).mean().values
    ma50 = p.rolling(50).mean().values
    dd_ath = (p / p.cummax() - 1.0).values
    vix = df["VIX"].values
    vol20 = (p.pct_change().rolling(20).std() * np.sqrt(252)).bfill().values
    credit = df["CREDIT"].values
    cr_chg60 = pd.Series(credit).diff(60).fillna(0.0).values

    # Weekly RSI-14 (forward-filled to daily, strictly causal)
    w_close = p.resample("W-FRI").last()
    d = w_close.diff()
    w_rsi = 100.0 - 100.0 / (1.0 + d.clip(lower=0).rolling(14).mean() / (-d.clip(upper=0)).rolling(14).mean().replace(0, np.nan))
    rsi_w = w_rsi.reindex(idx, method="ffill").fillna(50.0).values

    # Monthly DCA schedule (100만원/month = 1.0 unit)
    months = idx.to_period("M")
    is_new_m = np.zeros(n, dtype=bool)
    is_new_m[0] = True
    is_new_m[1:] = months[1:] != months[:-1]
    is_rebal_q = np.array([is_new_m[i] and idx[i].month in (1, 4, 7, 10) for i in range(n)])
    is_month_end = np.zeros(n, dtype=bool)
    is_month_end[:-1] = months[:-1] != months[1:]

    # --- BUILD DAILY STRATEGY WEIGHTS (w_qqq, w_qld, w_tqqq, w_schd, w_cash) ---
    # Each strategy returns a daily return array + today's live signal description
    strategies = {}

    def _sim_dca(daily_rets: np.ndarray, name: str, cat: str, color: str, today_sig: str):
        bal = np.zeros(n)
        inv = np.zeros(n)
        cur = 0.0
        tot_inv = 0.0
        for i in range(n):
            cur *= (1.0 + daily_rets[i])
            if is_new_m[i]:
                cur += 1.0  # 100만원
                tot_inv += 1.0
            bal[i] = cur
            inv[i] = tot_inv

        s = pd.Series(bal, index=idx)
        # Unit-NAV (time-weighted return for fair Sharpe/Sortino/Calmar scoring!)
        nav = pd.Series(1.0 + daily_rets, index=idx).cumprod()
        yrs = (idx[-1] - idx[0]).days / 365.25
        cagr = (nav.iloc[-1] ** (1.0 / yrs) - 1.0) * 100.0
        nav_mdd = ((nav / nav.cummax()) - 1.0).min() * 100.0
        dca_mdd = ((s / s.cummax()) - 1.0).min() * 100.0
        r_s = pd.Series(daily_rets, index=idx)
        down_std = r_s[r_s < 0].std() * np.sqrt(252)
        tot_std = r_s.std() * np.sqrt(252)
        sharpe = (r_s.mean() * 252 - 0.035) / tot_std if tot_std > 0 else 0.0
        sortino = (r_s.mean() * 252 - 0.035) / down_std if down_std > 0 else 0.0
        calmar = (cagr / abs(nav_mdd)) if nav_mdd < 0 else 0.0
        dd_pct_series = ((nav / nav.cummax()) - 1.0) * 100.0
        ulcer_index = float(np.sqrt(np.mean(dd_pct_series.values ** 2)))
        martin_ratio = (cagr - 3.5) / max(ulcer_index, 0.5)

        # Yearly snapshots for interactive battle timeline!
        yearly_scores = {}
        yearly_eok = {}
        for yr in range(1988, 2027):
            sub_nav = nav.loc[:f"{yr}-12-31"]
            sub_bal = s.loc[:f"{yr}-12-31"]
            if len(sub_nav) > 250:
                y_yrs = (sub_nav.index[-1] - sub_nav.index[0]).days / 365.25
                y_cagr = (sub_nav.iloc[-1] ** (1.0 / y_yrs) - 1.0) * 100.0
                y_mdd = abs(((sub_nav / sub_nav.cummax()) - 1.0).min() * 100.0)
                y_r = r_s.loc[:f"{yr}-12-31"]
                y_down = y_r[y_r < 0].std() * np.sqrt(252)
                y_sortino = (y_r.mean() * 252 - 0.035) / y_down if y_down > 0 else 0.0
                # Efficiency score (blended Sortino + Calmar, like video's survival score!)
                eff = 0.5 * y_sortino + 0.5 * (y_cagr / max(y_mdd, 10.0))
                yearly_scores[str(yr)] = round(float(eff), 3)
                yearly_eok[str(yr)] = round(float(sub_bal.iloc[-1] / 100.0), 2)

        def _crash_mdd(y0, y1):
            sub = s.loc[y0:y1]
            return round(float(((sub / sub.cummax()) - 1).min() * 100), 1) if len(sub) > 10 else 0.0

        strategies[name] = {
            "name": name,
            "category": cat,
            "color": color,
            "final_eok": round(float(s.iloc[-1] / 100.0), 1),
            "invested_eok": round(float(tot_inv / 100.0), 2),
            "multiple": round(float(s.iloc[-1] / tot_inv), 1),
            "cagr_pct": round(float(cagr), 2),
            "dca_mdd_pct": round(float(dca_mdd), 1),
            "nav_mdd_pct": round(float(nav_mdd), 1),
            "sharpe": round(float(sharpe), 2),
            "sortino": round(float(sortino), 2),
            "calmar": round(float(calmar), 2),
            "ulcer_index": round(float(ulcer_index), 2),
            "martin_ratio": round(float(martin_ratio), 3),
            "tier": "B",
            "eff_score": yearly_scores.get("2026", round(float(0.5 * sortino + 0.5 * calmar), 3)),
            "mdd_2000": _crash_mdd("2000-01-01", "2003-03-31"),
            "mdd_2008": _crash_mdd("2007-10-01", "2009-12-31"),
            "mdd_2022": _crash_mdd("2022-01-01", "2023-12-31"),
            "today_signal": today_sig,
            "yearly_scores": yearly_scores,
            "yearly_eok": yearly_eok,
        }

    # 1. QQQ 단순 적립 (Benchmark)
    _sim_dca(r_qqq, "QQQ (1배) 단순 적립", "기준선", "#22c55e", "항상 매수 (기준선)")

    # 2. QLD (2배) 그냥 적립
    _sim_dca(r_qld, "QLD (2배) 무한 적립", "순수 레버리지", "#ef4444", "항상 적립")

    # 3. TQQQ (3배) 그냥 적립
    _sim_dca(r_tqqq, "TQQQ (3배) 무한 적립", "순수 레버리지", "#b91c1c", "항상 적립")

    # 4. 바벨 (SCHD 50% + QLD 50% 분기 리밸런싱)
    r_barbell = np.zeros(n)
    w_d, w_q = 0.5, 0.5
    for i in range(n):
        r_barbell[i] = w_d * r_schd[i] + w_q * r_qld[i]
        d_new = w_d * (1 + r_schd[i]); q_new = w_q * (1 + r_qld[i])
        tot = d_new + q_new
        w_d, w_q = (0.5, 0.5) if is_rebal_q[i] else (d_new / tot, q_new / tot)
    _sim_dca(r_barbell, "바벨 (SCHD 50% + QLD 50%)", "바벨 전략", "#f59e0b", "비중 리밸런싱 유지")

    # 5. VIX 40 매수 · 20 매도 (TQQQ) — 영상 공동 1위 전략!
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = r_tqqq[i] if st == 1 else r_cash[i]
        if st == 0 and vix[i] >= 40.0:
            st = 1
        elif st == 1 and vix[i] <= 20.0:
            st = 0
    _sim_dca(dr, "VIX 40 매수 · 20 매도 (TQQQ)", "공포 바닥 사냥", "#ec4899", "TQQQ 보유" if st == 1 else f"현금 대기 (현재 VIX {vix[-1]:.1f})")

    # 6. 변동성 2선 타겟팅 (변동성 낮을 때 TQQQ/QLD, 높을 때 현금) — 영상 1위 패밀리키드 계열!
    # Low vol (<20%) -> TQQQ, Mid vol (20~30%) -> QLD, High vol (>30%) -> Cash
    dr = np.zeros(n); st_v = 1
    for i in range(n):
        if st_v == 2: dr[i] = r_tqqq[i]
        elif st_v == 1: dr[i] = r_qld[i]
        else: dr[i] = r_cash[i]
        if vol20[i] < 0.18: st_v = 2
        elif vol20[i] < 0.28: st_v = 1
        else: st_v = 0
    sig_v = ["현금 대피 (고변동성)", "QLD 2배 (중간 변동성)", "TQQQ 3배 (저변동성)"][st_v]
    _sim_dca(dr, "변동성 2선 타겟팅 (TQQQ/QLD/현금)", "변동성 방어", "#06b6d4", f"{sig_v} (연변동성 {vol20[-1]*100:.0f}%)")

    # 7. 200일선 ±3% 밴드 (TQQQ) — 영상 4위 전략!
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = r_tqqq[i] if st == 1 else r_cash[i]
        if not np.isnan(ma200[i]):
            if st == 0 and p.iloc[i] > ma200[i] * 1.03: st = 1
            elif st == 1 and p.iloc[i] < ma200[i] * 0.97: st = 0
    _sim_dca(dr, "200일선 ±3% 밴드 (TQQQ)", "추세 방어", "#3b82f6", "TQQQ 보유" if st == 1 else "현금 대피 (200일선 하단)")

    # 8. 200일선 ±3% 밴드 (QLD)
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = r_qld[i] if st == 1 else r_cash[i]
        if not np.isnan(ma200[i]):
            if st == 0 and p.iloc[i] > ma200[i] * 1.03: st = 1
            elif st == 1 and p.iloc[i] < ma200[i] * 0.97: st = 0
    _sim_dca(dr, "200일선 ±3% 밴드 (QLD)", "추세 방어", "#60a5fa", "QLD 보유" if st == 1 else "현금 대피 (200일선 하단)")

    # 9. 월말 120일선 80/20 (TQQQ) — 영상 3위 전략!
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = (0.8 * r_tqqq[i] + 0.2 * r_cash[i]) if st == 1 else r_cash[i]
        if is_month_end[i] and not np.isnan(ma120[i]):
            st = 1 if p.iloc[i] > ma120[i] else 0
    _sim_dca(dr, "월말 120일선 80/20 (TQQQ)", "추세 방어", "#f97316", "TQQQ 80% 보유" if st == 1 else "현금 100% 대피")

    # 10. 평소 QQQ, 고점대비 -30% 폭락 시 TQQQ 스위칭 — 영상 11위!
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = r_tqqq[i] if st == 1 else r_qqq[i]
        if st == 0 and dd_ath[i] <= -0.30: st = 1
        elif st == 1 and dd_ath[i] >= -0.05: st = 0
    _sim_dca(dr, "평소 QQQ · -30% 폭락 시 TQQQ", "폭락 스위칭", "#a855f7", "TQQQ 스위칭!" if st == 1 else f"QQQ 유지 (고점대비 {dd_ath[-1]*100:.1f}%)")

    # 11. 주봉 RSI 30 매수 / 70 매도 (TQQQ) — 영상 14위!
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = r_tqqq[i] if st == 1 else r_cash[i]
        if st == 0 and rsi_w[i] <= 30.0: st = 1
        elif st == 1 and rsi_w[i] >= 70.0: st = 0
    _sim_dca(dr, "주봉 RSI 30 매수 · 70 매도 (TQQQ)", "역추세 지표", "#64748b", "TQQQ 보유" if st == 1 else f"현금 대기 (주봉 RSI {rsi_w[-1]:.1f})")

    # 12. 64년 거시 신용+추세 방패 (QLD)
    st = 0; dr = np.zeros(n)
    for i in range(n):
        dr[i] = r_qld[i] if st == 1 else r_cash[i]
        if not np.isnan(ma200[i]):
            if st == 0 and p.iloc[i] > ma200[i] * 1.015 and cr_chg60[i] <= 0.40: st = 1
            elif st == 1 and (p.iloc[i] < ma200[i] * 0.985 or (cr_chg60[i] > 0.70 and p.iloc[i] < ma50[i])): st = 0
    _sim_dca(dr, "거시 신용+추세 방패 (QLD)", "거시 AI 방어", "#10b981", "QLD 보유" if st == 1 else "현금 대피 (신용/추세 경계)")

    # 13. 사용자 바벨 (SCHD 40% + QLD 20%) + 대기현금 40% → 변동성 2선 TQQQ/QLD!
    dr = np.zeros(n); st_v = 1
    w1, w2, w3 = 0.40, 0.20, 0.40
    for i in range(n):
        r_tac = r_tqqq[i] if st_v == 2 else (r_qld[i] if st_v == 1 else r_cash[i])
        dr[i] = w1 * r_schd[i] + w2 * r_qld[i] + w3 * r_tac
        a1 = w1 * (1 + r_schd[i]); a2 = w2 * (1 + r_qld[i]); a3 = w3 * (1 + r_tac)
        tot = a1 + a2 + a3
        w1, w2, w3 = (0.40, 0.20, 0.40) if is_rebal_q[i] else (a1/tot, a2/tot, a3/tot)
        if vol20[i] < 0.18: st_v = 2
        elif vol20[i] < 0.28: st_v = 1
        else: st_v = 0
    _sim_dca(dr, "★ 바벨(SCHD40+QLD20) + 변동성2선(40%)", "하이브리드 추천", "#eab308", f"바벨 유지 + 대기현금 {['현금','QLD','TQQQ'][st_v]}")

    # 14. 사용자 궁극기: 바벨(SCHD 30% + QLD 20%) + 대기현금 50% → [변동성2선 + VIX40 바닥사냥] TQQQ!
    dr = np.zeros(n); st_h = 1; vix_hunt = 0
    w1, w2, w3 = 0.30, 0.20, 0.50
    for i in range(n):
        if vix_hunt == 1:
            r_tac = r_tqqq[i]
        elif st_h == 2:
            r_tac = r_tqqq[i]
        elif st_h == 1:
            r_tac = r_qld[i]
        else:
            r_tac = r_cash[i]
        dr[i] = w1 * r_schd[i] + w2 * r_qld[i] + w3 * r_tac
        a1 = w1 * (1 + r_schd[i]); a2 = w2 * (1 + r_qld[i]); a3 = w3 * (1 + r_tac)
        tot = a1 + a2 + a3
        w1, w2, w3 = (0.30, 0.20, 0.50) if is_rebal_q[i] else (a1/tot, a2/tot, a3/tot)
        # VIX 40 extreme panic override!
        if vix[i] >= 40.0: vix_hunt = 1
        elif vix_hunt == 1 and vix[i] <= 22.0: vix_hunt = 0
        if vol20[i] < 0.18: st_h = 2
        elif vol20[i] < 0.28: st_h = 1
        else: st_h = 0
    tac_txt = "VIX40 바닥사냥 TQQQ!" if vix_hunt == 1 else ["현금 대피", "QLD 2배", "TQQQ 3배"][st_h]
    _sim_dca(dr, "★ 궁극 바벨(30/20) + 변동성·VIX40(50%)", "하이브리드 추천", "#14b8a6", f"바벨 유지 + 대기현금 {tac_txt}")

    # 15. HAA형 방어 자산배분 (QQQ·SCHD·단기채) — #56/#58 S티어 인과적 재현
    sp_s = df["SP500"]
    sp_ma200 = sp_s.rolling(200).mean().values
    st_haa = 1
    dr = np.zeros(n)
    for i in range(n):
        dr[i] = (0.70 * r_qqq[i] + 0.30 * r_schd[i]) if st_haa == 1 else (0.30 * r_schd[i] + 0.70 * r_cash[i])
        if is_month_end[i] and not np.isnan(sp_ma200[i]):
            st_haa = 1 if (sp_s.iloc[i] > sp_ma200[i] and cr_chg60[i] <= 0.50) else 0
    _sim_dca(dr, "HAA형 방어 자산배분 (QQQ·SCHD·단기채)", "거시 추세 배분", "#38bdf8", "공격(QQQ70+SCHD30)" if st_haa == 1 else "방어(SCHD30+현금70)")

    # 16. 다자산+200일선 추세필터 (QQQ·SCHD·현금) — #56/#58 S티어
    st_ma = 1
    dr = np.zeros(n)
    for i in range(n):
        dr[i] = (0.60 * r_qqq[i] + 0.40 * r_schd[i]) if st_ma == 1 else (0.30 * r_schd[i] + 0.70 * r_cash[i])
        if not np.isnan(ma200[i]):
            st_ma = 1 if p.iloc[i] > ma200[i] else 0
    _sim_dca(dr, "다자산+200일선 추세필터 (QQQ·SCHD·현금)", "거시 추세 배분", "#818cf8", "QQQ60+SCHD40 보유" if st_ma == 1 else "방어(SCHD30+현금70)")

    # 17. TQQQ 변동성 25% 타겟팅 (strictly causal: i uses vol20[i-1]) — #56/#58
    dr = np.zeros(n)
    w_t = 0.0
    for i in range(n):
        dr[i] = w_t * r_tqqq[i] + (1.0 - w_t) * r_cash[i]
        v_prev = max(float(vol20[i]) * 3.0, 0.25)
        w_t = float(np.clip(0.25 / v_prev, 0.0, 1.0))
    _sim_dca(dr, "TQQQ 변동성 25% 타겟팅", "변동성 타겟", "#f472b6", f"TQQQ 목표비중 {int(round(w_t*100))}% (나머지 현금)")

    # Assign S / A / B / D tiers relative to QQQ & TQQQ Martin Ratio (#56/#58)
    qqq_m = strategies["QQQ (1배) 단순 적립"]["martin_ratio"]
    tqqq_m = strategies["TQQQ (3배) 무한 적립"]["martin_ratio"]
    for s in strategies.values():
        m = s["martin_ratio"]
        if m >= max(qqq_m * 1.8, 0.9):
            s["tier"] = "S"
        elif m > qqq_m:
            s["tier"] = "A"
        elif m > tqqq_m:
            s["tier"] = "B"
        else:
            s["tier"] = "D"

    return list(strategies.values())


def generate_interactive_html(strat_list: list, latest_date: str):
    # Identify 4 Category Winners!
    by_eff = sorted(strat_list, key=lambda x: x["eff_score"], reverse=True)
    by_ret = sorted(strat_list, key=lambda x: x["final_eok"], reverse=True)
    by_safe = sorted(strat_list, key=lambda x: x["dca_mdd_pct"], reverse=True)  # least negative MDD
    # Opportunity-cost winner: high return among strategies with MDD better than QQQ (-64%)
    by_opp = sorted([s for s in strat_list if s["dca_mdd_pct"] > -65.0], key=lambda x: x["final_eok"], reverse=True)
    opp_winner = by_opp[0] if by_opp else by_eff[0]

    data_json = json.dumps(strat_list, ensure_ascii=False)

    html = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>40년 전략 생존 배틀 아레나 (1986~2026)</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: 'Malgun Gothic', sans-serif; background: #0b1120; color: #f8fafc; margin: 0; padding: 24px; line-height: 1.5; }}
  .wrap {{ max-width: 1180px; margin: 0 auto; }}
  h1 {{ font-size: 28px; margin: 0 0 6px 0; }}
  .sub {{ color: #94a3b8; font-size: 14px; margin-bottom: 24px; }}
  .winners {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 24px; }}
  .wcard {{ background: #1e293b; border-radius: 12px; padding: 16px; border-top: 4px solid #38bdf8; }}
  .wcard .tag {{ font-size: 12px; font-weight: bold; color: #38bdf8; margin-bottom: 6px; }}
  .wcard .wname {{ font-size: 16px; font-weight: bold; margin-bottom: 8px; min-height: 44px; }}
  .wcard .wstat {{ font-size: 13px; color: #cbd5e1; }}
  .panel {{ background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 20px; margin-bottom: 24px; }}
  .controls {{ display: flex; align-items: center; gap: 14px; margin-bottom: 16px; flex-wrap: wrap; }}
  button {{ background: #2563eb; color: #fff; border: none; padding: 8px 16px; border-radius: 8px; font-weight: bold; cursor: pointer; font-size: 14px; }}
  button:hover {{ background: #1d4ed8; }}
  button.sec {{ background: #334155; }}
  button.active {{ background: #16a34a; }}
  input[type=range] {{ flex: 1; min-width: 220px; accent-color: #38bdf8; }}
  .yr-badge {{ font-size: 28px; font-weight: 900; color: #facc15; min-width: 90px; text-align: right; }}
  .bar-row {{ display: grid; grid-template-columns: 36px 260px 1fr 110px 110px; align-items: center; gap: 10px; margin-bottom: 8px; font-size: 14px; }}
  .bar-track {{ background: #1f2937; height: 24px; border-radius: 6px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 6px; transition: width 0.25s ease; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th, td {{ padding: 10px 8px; border-bottom: 1px solid #1f2937; text-align: right; }}
  th:nth-child(1), td:nth-child(1), th:nth-child(2), td:nth-child(2), th:last-child, td:last-child {{ text-align: left; }}
  th {{ color: #94a3b8; cursor: pointer; user-select: none; }}
  th:hover {{ color: #fff; }}
  tr:hover {{ background: #1e293b; }}
  .pill {{ display: inline-block; padding: 3px 8px; border-radius: 6px; font-size: 12px; background: #1e293b; color: #e2e8f0; }}
  @media (max-width: 900px) {{ .winners {{ grid-template-columns: repeat(2, 1fr); }} }}
</style>
</head>
<body>
<div class="wrap">
  <h1>40년 전략 생존 배틀 아레나 (1986 ~ 2026)</h1>
  <div class="sub">매달 100만 원 적립 (40년 총 원금 약 4.9억) &nbsp;|&nbsp; 기준일: <b>{latest_date}</b> &nbsp;|&nbsp; 1987 블랙먼데이 · 2000 닷컴 · 2008 리먼 · 2020 코로나 · 2022 긴축 · 2026 조정장 전부 포함</div>

  <div class="winners">
    <div class="wcard" style="border-color:#22c55e;">
      <div class="tag" style="color:#22c55e;">① 효율성 1등 (위험 대비 수익)</div>
      <div class="wname">{by_eff[0]['name']}</div>
      <div class="wstat">효율점수 <b>{by_eff[0]['eff_score']}</b><br>최종 <b>{by_eff[0]['final_eok']}억</b> · 최대낙폭 {by_eff[0]['dca_mdd_pct']}%</div>
    </div>
    <div class="wcard" style="border-color:#38bdf8;">
      <div class="tag" style="color:#38bdf8;">② 안정성 1등 (최소 낙폭)</div>
      <div class="wname">{by_safe[0]['name']}</div>
      <div class="wstat">최대낙폭 <b>{by_safe[0]['dca_mdd_pct']}%</b><br>최종 <b>{by_safe[0]['final_eok']}억</b> · 2022낙폭 {by_safe[0]['mdd_2022']}%</div>
    </div>
    <div class="wcard" style="border-color:#facc15;">
      <div class="tag" style="color:#facc15;">③ 기회비용 1등 (QQQ보다 안전+고수익)</div>
      <div class="wname">{opp_winner['name']}</div>
      <div class="wstat">최종 <b>{opp_winner['final_eok']}억</b> ({opp_winner['multiple']}배)<br>최대낙폭 <b>{opp_winner['dca_mdd_pct']}%</b></div>
    </div>
    <div class="wcard" style="border-color:#f43f5e;">
      <div class="tag" style="color:#f43f5e;">④ High Risk High Return 1등</div>
      <div class="wname">{by_ret[0]['name']}</div>
      <div class="wstat">최종 <b>{by_ret[0]['final_eok']}억</b> ({by_ret[0]['multiple']}배)<br>최대낙폭 {by_ret[0]['dca_mdd_pct']}%</div>
    </div>
  </div>

  <div class="panel">
    <h2 style="margin-top:0; font-size:19px;">🎬 1988 ~ 2026 실시간 생존 배틀 타임라인</h2>
    <div class="controls">
      <button id="playBtn" onclick="togglePlay()">▶ 재생</button>
      <button id="modeEff" class="sec active" onclick="setMode('eff')">효율 점수순</button>
      <button id="modeEok" class="sec" onclick="setMode('eok')">누적 자산(억)순</button>
      <input type="range" id="yrSlider" min="1988" max="2026" value="2026" oninput="renderBars()">
      <div class="yr-badge" id="yrLabel">2026</div>
    </div>
    <div id="bars"></div>
  </div>

  <div class="panel">
    <h2 style="margin-top:0; font-size:19px;">📊 전체 {len(strat_list)}개 전략 상세 비교표 &amp; 마틴지수 티어 · 오늘({latest_date}) 실시간 신호 (열 제목 클릭 시 정렬)</h2>
    <table id="tbl">
      <thead>
        <tr>
          <th>#</th>
          <th onclick="sortTbl('name')">전략명</th>
          <th onclick="sortTbl('tier')">티어 ↕</th>
          <th onclick="sortTbl('martin_ratio')">마틴(UPI) ↕</th>
          <th onclick="sortTbl('eff_score')">효율점수 ↕</th>
          <th onclick="sortTbl('final_eok')">최종자산(억) ↕</th>
          <th onclick="sortTbl('cagr_pct')">연수익률 ↕</th>
          <th onclick="sortTbl('dca_mdd_pct')">최대낙폭 ↕</th>
          <th onclick="sortTbl('mdd_2000')">2000닷컴 ↕</th>
          <th onclick="sortTbl('mdd_2008')">2008리먼 ↕</th>
          <th onclick="sortTbl('mdd_2022')">2022하락 ↕</th>
          <th>오늘({latest_date}) 신호</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
  </div>
</div>

<script>
const DATA = {data_json};
let mode = 'eff';
let playing = false;
let timer = null;
let sortKey = 'eff_score';
let sortDesc = true;

function setMode(m) {{
  mode = m;
  document.getElementById('modeEff').classList.toggle('active', m === 'eff');
  document.getElementById('modeEok').classList.toggle('active', m === 'eok');
  renderBars();
}}

function renderBars() {{
  const yr = document.getElementById('yrSlider').value;
  document.getElementById('yrLabel').textContent = yr;
  const rows = DATA.map(d => ({{
    name: d.name,
    color: d.color,
    val: mode === 'eff' ? (d.yearly_scores[yr] ?? 0) : (d.yearly_eok[yr] ?? 0),
    eok: d.yearly_eok[yr] ?? 0,
    eff: d.yearly_scores[yr] ?? 0
  }})).sort((a, b) => b.val - a.val);

  const maxV = Math.max(...rows.map(r => Math.max(r.val, 0.01)), 0.1);
  const el = document.getElementById('bars');
  el.innerHTML = rows.map((r, i) => {{
    const pct = Math.max(2, Math.min(100, (Math.max(r.val, 0) / maxV) * 100));
    return `<div class="bar-row">
      <div style="color:#94a3b8;font-weight:bold;">#${{i+1}}</div>
      <div style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${{r.name}}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${{pct}}%;background:${{r.color}};"></div></div>
      <div style="text-align:right;font-weight:bold;">${{r.eff.toFixed(3)}}</div>
      <div style="text-align:right;color:#94a3b8;">${{r.eok.toFixed(1)}}억</div>
    </div>`;
  }}).join('');
}}

function togglePlay() {{
  const btn = document.getElementById('playBtn');
  if (playing) {{
    clearInterval(timer); playing = false; btn.textContent = '▶ 재생';
  }} else {{
    const sl = document.getElementById('yrSlider');
    if (parseInt(sl.value) >= 2026) sl.value = 1988;
    playing = true; btn.textContent = '⏸ 일시정지';
    timer = setInterval(() => {{
      let v = parseInt(sl.value);
      if (v >= 2026) {{ togglePlay(); return; }}
      sl.value = v + 1;
      renderBars();
    }}, 350);
  }}
}}

function sortTbl(k) {{
  if (sortKey === k) sortDesc = !sortDesc;
  else {{ sortKey = k; sortDesc = true; }}
  renderTbl();
}}

function renderTbl() {{
  const rows = [...DATA].sort((a, b) => {{
    const va = a[sortKey], vb = b[sortKey];
    if (typeof va === 'string') return sortDesc ? vb.localeCompare(va) : va.localeCompare(vb);
    return sortDesc ? (vb - va) : (va - vb);
  }});
  const tierColor = (t) => t === 'S' ? '#22c55e' : (t === 'A' ? '#38bdf8' : (t === 'B' ? '#eab308' : '#ef4444'));
  document.getElementById('tbody').innerHTML = rows.map((d, i) => `
    <tr>
      <td>${{i+1}}</td>
      <td><span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${{d.color}};margin-right:6px;"></span><b>${{d.name}}</b></td>
      <td style="font-weight:900;color:${{tierColor(d.tier || 'B')}};">${{d.tier || 'B'}}</td>
      <td><b>${{(d.martin_ratio ?? 0).toFixed(3)}}</b></td>
      <td>${{d.eff_score.toFixed(3)}}</td>
      <td><b>${{d.final_eok}}억</b></td>
      <td>${{d.cagr_pct}}%</td>
      <td style="color:${{d.dca_mdd_pct > -60 ? '#4ade80' : '#f87171'}};">${{d.dca_mdd_pct}}%</td>
      <td>${{d.mdd_2000}}%</td>
      <td>${{d.mdd_2008}}%</td>
      <td>${{d.mdd_2022}}%</td>
      <td><span class="pill">${{d.today_signal}}</span></td>
    </tr>
  `).join('');
}}

renderBars();
renderTbl();
</script>
</body>
</html>
"""
    out = OUTPUT_DIR / "40yr_strategy_battle.html"
    out.write_text(html, encoding="utf-8")
    print(f"[SAVED] Interactive 40-Year Battle Arena -> {out}", flush=True)
    return out


def main():
    df = load_40yr_daily_data()
    strats = run_14_strategy_battle(df)

    # Print clean summary table sorted by efficiency score
    print("\n=== 40-YEAR SURVIVAL BATTLE FINAL STANDINGS (1986-2026, 100만원/월) ===", flush=True)
    for i, s in enumerate(sorted(strats, key=lambda x: x["eff_score"], reverse=True), 1):
        print(
            f"#{i:2d} | {s['name']:36s} | 효율:{s['eff_score']:6.3f} | 최종:{s['final_eok']:6.1f}억 | "
            f"최대낙폭:{s['dca_mdd_pct']:6.1f}% | 2022:{s['mdd_2022']:5.1f}% | 오늘: {s['today_signal']}",
            flush=True,
        )

    with open(OUTPUT_DIR / "v7_40yr_battle_results.json", "w", encoding="utf-8") as f:
        json.dump(strats, f, indent=2, ensure_ascii=False)

    out_html = generate_interactive_html(strats, str(df.index[-1].date()))
    # Also create a dedicated double-click .bat launcher!
    bat = Path(__file__).resolve().parent / "40년_전략배틀_열기.bat"
    bat.write_text(
        '@echo off\nchcp 65001 > nul\ncd /d "C:\\Users\\park\\.gemini\\antigravity\\scratch\\macro-valley-model"\n'
        '".venv\\Scripts\\python.exe" v7_40yr_strategy_battle.py\n'
        'start "" "outputs\\40yr_strategy_battle.html"\n',
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
