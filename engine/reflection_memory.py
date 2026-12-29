"""
Patch v2.0 — FinCon / TradingGroup Verbal RL Self-Reflection Memory ("AI 오답 교훈 메모리")
- Standalone zero-GPU module that inspects daily expert league misses, regime weaknesses,
  and SEC/DGM evolution results to synthesize actionable natural-language lessons.
- Outputs a calibrated confidence damping factor (0.85 ~ 1.00) consumed by orchestrator.py
  so repeated high-confidence misses automatically tighten risk without waiting for GPU retraining.
- Persists rolling lesson history in state/reflection_memory.json.
"""

from datetime import datetime
import json
from typing import Dict, List

from config import STATE_DIR, TERMINAL_VERSION
from pipeline_utils import load_json_safe, write_json_atomic

REFLECT_PATH = STATE_DIR / "reflection_memory.json"
FAILURE_JOURNAL_PATH = STATE_DIR / "failure_journal.json"


def _load(name: str) -> dict:
    return load_json_safe(STATE_DIR / name, default={})


def run_reflection_memory() -> Dict:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M KST")
    league = _load("expert_league.json")
    evo = _load("evolution_genome.json")
    tools = _load("quant_tools.json")

    lessons: List[str] = []
    conf_factor = 1.0

    # 1. Diagnose yesterday's miss rate across all active quant experts (ratio-based for scaling)
    yest = league.get("yesterday_scorecard", {})
    hits = int(yest.get("hits", 4))
    tot = max(1, int(yest.get("total", 8)))
    hit_ratio = hits / tot
    qqq_r = float(yest.get("qqq_ret_pct", 0.0))
    soxx_r = float(yest.get("soxx_ret_pct", 0.0))
    reg = league.get("today_regime", "횡보장")

    if hit_ratio <= 0.30:
        conf_factor *= 0.88
        lessons.append(
            f"🔴 <b>직전 거래일 집단 오답 경고 ({hits}/{tot}명 적중):</b> QQQ({qqq_r:+.2f}%)·SOXX({soxx_r:+.2f}%) 급변동에서 단기 모델 다수가 방향을 놓침 → 단기 확신도 자동 -12% 감쇠 적용."
        )
    elif hit_ratio >= 0.70:
        lessons.append(
            f"🟢 <b>직전 거래일 높은 적중 ({hits}/{tot}명 적중):</b> 현재 {reg} 패턴을 AI 리그가 잘 포착 중 → 기존 가중치 신뢰 유지."
        )
    else:
        conf_factor *= 0.96
        lessons.append(
            f"🟡 <b>직전 거래일 혼조 채점 ({hits}/{tot}명 적중):</b> QQQ({qqq_r:+.2f}%) 방향성 혼재 → 추격 매수보다 분할 대응 유지."
        )

    # 2. Identify the weakest overconfident expert in the current regime
    lb = [x for x in league.get("leaderboard", []) if x.get("brier_skill_5d") is not None]
    if lb:
        worst = min(lb, key=lambda x: x["brier_skill_5d"])
        best = max(lb, key=lambda x: x["weight_pct"])
        if worst["brier_skill_5d"] < -15.0:
            _wname = str(worst["name_kr"]).strip()
            _last_ch = _wname[-1] if _wname else ""
            _josa = "이" if (_last_ch and "가" <= _last_ch <= "힣" and (ord(_last_ch) - 0xAC00) % 28 != 0) else ("가" if (_last_ch and "가" <= _last_ch <= "힣") else "이")
            lessons.append(
                f"🛡️ <b>과신 모델 자동 제동:</b> [{worst['name_kr']}]{_josa} 브라이어 점수 {worst['brier_skill_5d']}로 과신 오답 누적 → 발언권 {worst['weight_pct']}%로 강등, [{best['name_kr']}]({best['weight_pct']}%) 중심 운영."
            )

    # 3. Semiconductor shock / rate stress edge-case lesson
    olc_m = (tools.get("one_line_commentary") or {}).get("metrics", {})
    soxx_p = olc_m.get("soxx_pct")
    tnx_v = olc_m.get("tnx")
    if soxx_p is not None and float(soxx_p) <= -3.5:
        conf_factor *= 0.94
        lessons.append(
            f"⚡ <b>반도체 급락 엣지 케이스:</b> SOXX가 {float(soxx_p):+.2f}% 급락한 직후에는 가짜 반등(데드캣 바운스) 빈도가 높음 → 1~2거래일 지지 확인 전까지 레버리지 진입 보수화."
        )
    if tnx_v is not None and float(tnx_v) >= 4.95:
        lessons.append(
            f"🏦 <b>고금리 압박 기억:</b> 미국 10년물 금리({float(tnx_v):.2f}%)가 5% 부근일 때는 기술주 멀티플 부담이 커지므로 고점 추격 금지, 과매도 골짜기만 노림."
        )

    # 4. SEC + DGM Archive Evolution & failure_journal lesson (#75)
    if evo.get("status") == "OK":
        champ = evo.get("champion_summary", {})
        arch_n = len(evo.get("dgm_archive", []))
        lessons.append(
            f"🧬 <b>SEC 약점 과외 & DGM 아카이브:</b> 하락·공포장 1.8배 가중 시험에서 [{champ.get('label','-')}] 1위 유지 (명예의 전당 {arch_n}개 유전자 교배 풀 가동 중)."
        )

    fj = load_json_safe(FAILURE_JOURNAL_PATH, default={"entries": []})
    fj_entries = fj.get("entries") or []
    fj_regime_key = "약세·공포" if reg in ("하락장", "공포장") else "정상·상승"
    fj_same_reg = sum(1 for e in fj_entries if isinstance(e, dict) and e.get("regime") == fj_regime_key)
    if fj_same_reg >= 3:
        lessons.append(
            f"📓 <b>실패 기억 아카이브(failure_journal):</b> [{fj_regime_key}] 장세에서 기각된 전략 패턴 {fj_same_reg}건을 블랙리스트로 보관해 중복 실수를 자동 차단 중입니다."
        )

    conf_factor = round(max(0.80, min(1.0, conf_factor)), 2)

    out = {
        "patch_version": TERMINAL_VERSION,
        "status": "OK",
        "updated_at": ts,
        "today_regime": reg,
        "confidence_factor": conf_factor,
        "failure_journal_count": len(fj_entries),
        "lessons": lessons[:5],
    }
    write_json_atomic(REFLECT_PATH, out)
    print(f"[REFLECTION {TERMINAL_VERSION}] factor={conf_factor} | lessons={len(out['lessons'])} | fj={len(fj_entries)}", flush=True)
    return out


if __name__ == "__main__":
    run_reflection_memory()
