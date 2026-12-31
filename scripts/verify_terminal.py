"""Permanent integrity gate for Macro Quant Terminal (no Node.js required).

Checks:
1. Python syntax & SyntaxWarning compile check (daily_master_pipeline.py, scripts/, engine/*.py)
2. Regex-aware JS delimiter/template-literal balance check on:
   - web/js/*.js
   - api/*.js
   - compiled inline <script> inside docs/index.html
3. Compiled docs/index.html invariants:
   - No unreplaced placeholders (__TERMINAL_CSS__, __TERMINAL_JS__)
   - No Python f-string leaks (${{)
   - Contains TERMINAL_VERSION from engine/config.py
   - Zero duplicate HTML id="..." attributes outside <script>
   - Zero duplicate top-level JS function declarations
4. State math & deduplication invariants (when state files exist):
   - state/expert_league.json leaderboard weight_pct sums to ~100.0%
   - state/hedge_weights.json each horizon sums to ~1.0
   - state/prediction_log.parquet has zero duplicate (date, key) rows
"""

from __future__ import annotations

import json
import py_compile
import re
import sys
import warnings
from collections import Counter
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "engine"))
from config import TERMINAL_VERSION  # noqa: E402


def check_js_balance(js: str, label: str) -> list[str]:
    """Regex-aware bracket/paren/brace/template-literal balance validator."""
    errors: list[str] = []
    lines = js.splitlines()
    for idx, ln in enumerate(lines, 1):
        if "${{" in ln:
            errors.append(f"[{label}] Python f-string leak '${{{{' at line {idx}: {ln.strip()[:100]}")

    i = 0
    n = len(js)
    stack: list[tuple[str, int, str]] = []
    pairs = {")": "(", "]": "[", "}": "{"}
    line = 1
    in_s: str | None = None

    while i < n:
        ch = js[i]
        nxt = js[i + 1] if i + 1 < n else ""
        if ch == "\n":
            line += 1
            if in_s == "//":
                in_s = None
            i += 1
            continue
        if in_s == "//":
            i += 1
            continue
        if in_s == "/*":
            if ch == "*" and nxt == "/":
                in_s = None
                i += 2
                continue
            i += 1
            continue
        if in_s in ("'", '"'):
            if ch == "\\":
                i += 2
                continue
            if ch == in_s:
                in_s = None
            i += 1
            continue
        if in_s == "`":
            if ch == "\\":
                i += 2
                continue
            if ch == "`":
                in_s = None
                i += 1
                continue
            if ch == "$" and nxt == "{":
                stack.append(("{", line, "tpl"))
                in_s = None
                i += 2
                continue
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_s = "//"
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_s = "/*"
            i += 2
            continue
        if ch in ("'", '"', "`"):
            in_s = ch
            i += 1
            continue
        if ch == "/" and nxt not in ("/", "*"):
            j = i - 1
            while j >= 0 and js[j] in " \t":
                j -= 1
            prev = js[j] if j >= 0 else ""
            if prev in ("(", "=", ":", "[", "!", "&", "|", "?", ",", ";", "{", "}", "\n"):
                k = i + 1
                in_cls = False
                while k < n and js[k] != "\n":
                    if js[k] == "\\":
                        k += 2
                        continue
                    if js[k] == "[":
                        in_cls = True
                    elif js[k] == "]":
                        in_cls = False
                    elif js[k] == "/" and not in_cls:
                        i = k + 1
                        break
                    k += 1
                else:
                    i += 1
                continue
        if ch in "([{":
            stack.append((ch, line, "norm"))
        elif ch in ")]}":
            if not stack or stack[-1][0] != pairs[ch]:
                snippet = lines[line - 1].strip()[:100] if 0 < line <= len(lines) else ""
                errors.append(f"[{label}] Mismatched '{ch}' at line {line}: {snippet}")
                return errors
            top = stack.pop()
            if top[2] == "tpl":
                in_s = "`"
        i += 1

    if stack:
        errors.append(f"[{label}] Unclosed delimiters: {stack[-5:]}")
    if in_s is not None:
        errors.append(f"[{label}] Unclosed string/comment state: {in_s!r}")
    return errors


def check_python_compile() -> list[str]:
    errors: list[str] = []
    targets: list[Path] = [PROJECT_DIR / "daily_master_pipeline.py", Path(__file__).resolve()]
    targets.extend(sorted((PROJECT_DIR / "engine").glob("*.py")))
    for p in targets:
        if not p.exists():
            continue
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", SyntaxWarning)
                py_compile.compile(str(p), doraise=True)
        except Exception as exc:
            errors.append(f"[py_compile] {p.relative_to(PROJECT_DIR)}: {exc}")
    return errors


def check_web_and_api_js() -> list[str]:
    errors: list[str] = []
    js_files = sorted((PROJECT_DIR / "web" / "js").glob("*.js"))
    if not js_files:
        errors.append("[web/js] No JS modules found.")
    for jf in js_files:
        errors.extend(check_js_balance(jf.read_text(encoding="utf-8"), f"web/js/{jf.name}"))

    api_files = sorted((PROJECT_DIR / "api").glob("*.js"))
    for af in api_files:
        errors.extend(check_js_balance(af.read_text(encoding="utf-8"), f"api/{af.name}"))
    return errors


def check_compiled_html() -> list[str]:
    errors: list[str] = []
    doc_path = PROJECT_DIR / "docs" / "index.html"
    if not doc_path.exists():
        return ["[docs/index.html] Missing compiled HTML bundle."]
    html = doc_path.read_text(encoding="utf-8")

    for ph in ("__TERMINAL_CSS__", "__TERMINAL_JS__", "__ZBT_INLINE_STRIP__", "__LEDGER_INLINE_STRIP__"):
        if ph in html:
            errors.append(f"[docs/index.html] Unreplaced placeholder: {ph}")

    if f'<span class="ver-tag">{TERMINAL_VERSION}</span>' not in html:
        errors.append(f"[docs/index.html] Version badge does not match TERMINAL_VERSION={TERMINAL_VERSION}")

    # Extract main inline <script>...</script> (skip external <script src=...>)
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.DOTALL)
    if len(scripts) != 1:
        errors.append(f"[docs/index.html] Expected 1 inline <script> block, found {len(scripts)}")
    else:
        inline_js = scripts[0]
        errors.extend(check_js_balance(inline_js, "docs/index.html:<script>"))
        fn_names = re.findall(r"^(?:async\s+)?function\s+(\w+)\s*\(", inline_js, flags=re.MULTILINE)
        dup_fns = [name for name, cnt in Counter(fn_names).items() if cnt > 1]
        if dup_fns:
            errors.append(f"[docs/index.html] Duplicate top-level JS functions: {dup_fns}")

    # Strip <script> and <style> before scanning HTML id="..." attributes
    html_no_script = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    html_no_assets = re.sub(r"<style\b[^>]*>.*?</style>", "", html_no_script, flags=re.DOTALL | re.IGNORECASE)
    ids = re.findall(r'\bid="([^"]+)"', html_no_assets)
    dup_ids = [hid for hid, cnt in Counter(ids).items() if cnt > 1]
    if dup_ids:
        errors.append(f"[docs/index.html] Duplicate HTML id attributes: {dup_ids}")
    return errors


def check_state_invariants() -> list[str]:
    errors: list[str] = []
    state_dir = PROJECT_DIR / "state"

    league_path = state_dir / "expert_league.json"
    if league_path.exists():
        league = json.loads(league_path.read_text(encoding="utf-8"))
        lb = league.get("leaderboard") or []
        if lb:
            wsum = round(sum(float(r.get("weight_pct", 0.0)) for r in lb), 2)
            if not (99.9 <= wsum <= 100.1):
                errors.append(f"[state/expert_league.json] weight_pct sum={wsum:.2f} (expected ~100.0)")

    hedge_path = state_dir / "hedge_weights.json"
    if hedge_path.exists():
        hw = json.loads(hedge_path.read_text(encoding="utf-8"))
        for key, dist in hw.items():
            if isinstance(dist, dict):
                s = sum(float(v) for v in dist.values())
                if not (0.999 <= s <= 1.001):
                    errors.append(f"[state/hedge_weights.json] {key} sum={s:.4f} (expected ~1.0)")

    pred_path = state_dir / "prediction_log.parquet"
    if pred_path.exists():
        try:
            import pandas as pd
            df = pd.read_parquet(pred_path)
            if {"date", "key"}.issubset(df.columns):
                dups = int(df.duplicated(subset=["date", "key"]).sum())
                if dups > 0:
                    errors.append(f"[state/prediction_log.parquet] Found {dups} duplicate (date, key) rows")
        except Exception as exc:
            errors.append(f"[state/prediction_log.parquet] Failed to inspect: {exc}")

    arch_path = state_dir / "narrative_archive.jsonl"
    if arch_path.exists():
        seen_arch: set[tuple[str, str]] = set()
        for ln_no, ln in enumerate(arch_path.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            try:
                obj = json.loads(ln)
            except Exception as exc:
                errors.append(f"[state/narrative_archive.jsonl] Invalid JSON at line {ln_no}: {exc}")
                continue
            key = (str(obj.get("date") or ""), str(obj.get("id") or ""))
            if key in seen_arch:
                errors.append(f"[state/narrative_archive.jsonl] Duplicate (date, id) at line {ln_no}: {key}")
            seen_arch.add(key)

    return errors


def check_security_and_json() -> list[str]:
    """Patch v3.8/v3.9.1: verify POST AI API CORS lockdown, Vercel 12-route limit, vercel.json headers, and valid state JSONs."""
    errors: list[str] = []
    api_routes = [p for p in (PROJECT_DIR / "api").glob("*.js") if not p.name.startswith("_")]
    if len(api_routes) > 12:
        errors.append(f"[vercel_limit] api/ has {len(api_routes)} serverless routes (Hobby plan max is 12)")
    strict_apis = ["stock-mentor.js", "portfolio-coach.js", "parse-screenshot.js", "broker-proxy.js", "holding-news.js", "themes.js"]
    for name in strict_apis:
        p = PROJECT_DIR / "api" / name
        if not p.exists():
            errors.append(f"[security] Missing api/{name}")
            continue
        txt = p.read_text(encoding="utf-8")
        if '"Access-Control-Allow-Origin", "*"' in txt or "'Access-Control-Allow-Origin', '*'" in txt:
            errors.append(f"[security] api/{name} still allows wildcard CORS '*'")
        if "applyCorsAndSecurityHeaders" not in txt:
            errors.append(f"[security] api/{name} missing applyCorsAndSecurityHeaders()")
        if "createRateLimiter" not in txt:
            errors.append(f"[security] api/{name} missing createRateLimiter()")

    bp = PROJECT_DIR / "api" / "broker-proxy.js"
    if bp.exists():
        btxt = bp.read_text(encoding="utf-8")
        for forbidden in ("order-cash", "order-rvsecncl", "TTTC0802U", "TTTC0801U", "kt10000", "kt10001"):
            if forbidden in btxt:
                errors.append(f"[security] api/broker-proxy.js contains forbidden order endpoint/tr_id: {forbidden}")

    vj = PROJECT_DIR / "vercel.json"
    if vj.exists():
        try:
            vdata = json.loads(vj.read_text(encoding="utf-8"))
            hdr_blob = json.dumps(vdata.get("headers") or [])
            for req_h in ("X-Frame-Options", "X-Content-Type-Options"):
                if req_h not in hdr_blob:
                    errors.append(f"[security] vercel.json missing global header {req_h}")
        except Exception as exc:
            errors.append(f"[security] vercel.json invalid JSON: {exc}")

    for jf in sorted((PROJECT_DIR / "state").glob("*.json")):
        try:
            json.loads(jf.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"[state_json] Corrupt JSON in state/{jf.name}: {exc}")

    # Principle 4 non-advisory tone guard on compiled HTML
    doc_path = PROJECT_DIR / "docs" / "index.html"
    if doc_path.exists():
        html_txt = doc_path.read_text(encoding="utf-8")
        for forbidden_phrase in ("지금 사세요", "매수 추천", "매도 추천", "최종 추천"):
            if forbidden_phrase in html_txt:
                errors.append(f"[legal_tone] docs/index.html contains forbidden advisory phrase: {forbidden_phrase}")
    return errors


def check_v5_auto_regression_qa() -> list[str]:
    """v5.0.0 Auto-Regression QA: display leaks (double-minus, None/NaN/undefined), cross-section metric parity, and data contract."""
    errors: list[str] = []
    doc_path = PROJECT_DIR / "docs" / "index.html"
    state_dir = PROJECT_DIR / "state"
    if not doc_path.exists():
        return ["[qa] Missing docs/index.html"]

    html = doc_path.read_text(encoding="utf-8")
    body_only = re.sub(r"<script\b[^>]*>.*?</script>", "", html, flags=re.DOTALL | re.IGNORECASE)
    body_only = re.sub(r"<style\b[^>]*>.*?</style>", "", body_only, flags=re.DOTALL | re.IGNORECASE)

    # 1. Double-minus / sign corruption & raw None/NaN/undefined leak guard
    if re.search(r"▼\s*-\d", body_only):
        m = re.search(r".{0,25}▼\s*-\d.{0,25}", body_only)
        errors.append(f"[qa_display] Double-minus sign leak detected: {m.group(0)!r}")
    for pat, label in (
        (r">\s*(?:None|NaN|undefined)\s*<", "raw None/NaN/undefined cell"),
        (r"\b(?:NaN|undefined)\s*%", "NaN%/undefined% metric"),
    ):
        m = re.search(pat, body_only)
        if m:
            errors.append(f"[qa_display] {label} leak in rendered HTML: {m.group(0)!r}")

    # 2. Required v5.0.0 header pipeline monitor & v5.1.0 decision ledger drawer presence
    if 'id="pipelineMonitorBox"' not in body_only and "id='pipelineMonitorBox'" not in body_only:
        errors.append("[qa_monitor] Missing #pipelineMonitorBox inside #dataHealthPopover")
    if 'id="decisionLedgerDrawer"' not in body_only and "id='decisionLedgerDrawer'" not in body_only:
        errors.append("[qa_ledger] Missing #decisionLedgerDrawer inside #orchHeroCard")

    # 2b. Immutable Append-Only Decision Ledger hash & uniqueness check
    ledger_path = state_dir / "decision_ledger.jsonl"
    if ledger_path.exists():
        from decision_ledger import compute_snapshot_hash
        seen_ldates: set[str] = set()
        for ln_no, ln in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            try:
                rec = json.loads(ln)
            except Exception as exc:
                errors.append(f"[qa_ledger] Invalid JSON at line {ln_no}: {exc}")
                continue
            ld = str(rec.get("date") or "")
            if ld in seen_ldates:
                errors.append(f"[qa_ledger] Duplicate date {ld} at line {ln_no}")
            seen_ldates.add(ld)
            exp_hash = compute_snapshot_hash(rec)
            if rec.get("snapshot_sha256") != exp_hash:
                errors.append(f"[qa_ledger] Tampered/mismatched SHA-256 at line {ln_no} ({ld})")

    # 2c. v5.2.0 Swing 3-Axis Shadow Consensus presence & ledger uniqueness
    if "function calcSwing3AxisConsensus(" not in html:
        errors.append("[qa_swing3] Missing calcSwing3AxisConsensus() in compiled HTML")
    shadow_path = state_dir / "swing_shadow_ledger.jsonl"
    if shadow_path.exists():
        seen_sh: set[tuple[str, str]] = set()
        for ln_no, ln in enumerate(shadow_path.read_text(encoding="utf-8").splitlines(), 1):
            if not ln.strip():
                continue
            try:
                srec = json.loads(ln)
            except Exception as exc:
                errors.append(f"[qa_swing3] Invalid JSON in swing_shadow_ledger.jsonl line {ln_no}: {exc}")
                continue
            sk = (str(srec.get("date") or ""), str(srec.get("ticker") or ""))
            if sk in seen_sh:
                errors.append(f"[qa_swing3] Duplicate (date, ticker) in swing_shadow_ledger.jsonl line {ln_no}: {sk}")
            seen_sh.add(sk)

    # 3. Cross-section core metric consistency (orchestrator.json vs JS constant vs Hub card)
    orch_path = state_dir / "orchestrator.json"
    if orch_path.exists():
        orch = json.loads(orch_path.read_text(encoding="utf-8"))
        if orch.get("status") == "OK":
            exp_pct = int(((orch.get("final_allocation") or {}).get("adjusted_deploy_pct")) or 0)
            if f"const ORCH_ADJ_PCT = {exp_pct};" not in html:
                errors.append(f"[qa_parity] JS ORCH_ADJ_PCT mismatch (expected {exp_pct})")
            if f'<div class="hero-v2-pct">{exp_pct}<span>%</span></div>' not in body_only:
                errors.append(f"[qa_parity] Briefing Hero 참고 비중 mismatch (expected {exp_pct}%)")
            if f"최종 터미널 참고 비중: <b>{exp_pct}%</b>" not in body_only:
                errors.append(f"[qa_parity] AI League 최종 참고 비중 mismatch (expected {exp_pct}%)")
            if f"참고 비중 <b>{exp_pct}%</b>" not in body_only:
                errors.append(f"[qa_parity] All-Hub 참고 비중 mismatch (expected {exp_pct}%)")

    # 4. Data contract: daily_briefing.json core timestamp/health fields & VIX parity
    brief_path = state_dir / "daily_briefing.json"
    if brief_path.exists():
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
        for req_k in ("us_market_close_date", "generated_at_kst", "data_health"):
            if not brief.get(req_k):
                errors.append(f"[qa_contract] daily_briefing.json missing required key: {req_k}")
        vix_now = (((brief.get("engine1_56asset_ml") or {}).get("macro_pulse") or {}).get("VIX 공포지수") or {}).get("now")
        if vix_now is not None:
            vix_s = f"{float(vix_now):.2f}"
            if vix_s not in body_only:
                errors.append(f"[qa_parity] VIX value {vix_s} from daily_briefing.json not found in rendered HTML")

    # 5. Step 5-4 guards: source_evaluation WARMING_UP no-leaderboard + RD-Agent no-auto-promotion
    se_path = state_dir / "source_evaluation.json"
    if se_path.exists():
        se = json.loads(se_path.read_text(encoding="utf-8"))
        if se.get("status") == "WARMING_UP" and se.get("leaderboard_enabled") is not False:
            errors.append("[qa_5_4] source_evaluation.json enabled leaderboard while WARMING_UP")
        if se.get("min_samples_required", 0) < 100:
            errors.append("[qa_5_4] source_evaluation.json min_samples_required must be >= 100")
    rd_path = state_dir / "rd_agent_lab.json"
    if rd_path.exists():
        rd = json.loads(rd_path.read_text(encoding="utf-8"))
        sg = rd.get("shadow_gate") or {}
        if sg.get("auto_promotion_enabled") is not False:
            errors.append("[qa_5_4] rd_agent_lab.json shadow_gate.auto_promotion_enabled must be False")

    return errors


def main() -> int:
    print(f"=== Macro Quant Terminal Integrity Gate ({TERMINAL_VERSION}) ===")
    all_errors: list[str] = []
    checks = [
        ("Python compile (-W error::SyntaxWarning)", check_python_compile),
        ("Modular web/js + api/*.js balance", check_web_and_api_js),
        ("Compiled docs/index.html integrity", check_compiled_html),
        ("State math & deduplication invariants", check_state_invariants),
        ("Security headers, CORS lockdown & state JSON", check_security_and_json),
        ("v5.0 Auto-Regression QA (parity, leaks, contract)", check_v5_auto_regression_qa),
    ]
    for title, fn in checks:
        errs = fn()
        if errs:
            print(f"[FAIL] {title} ({len(errs)} issue(s))")
            for e in errs:
                print(f"  - {e}")
            all_errors.extend(errs)
        else:
            print(f"[PASS] {title}")

    if all_errors:
        print(f"\nFAILED: {len(all_errors)} total issue(s).")
        return 1
    print("\nALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
