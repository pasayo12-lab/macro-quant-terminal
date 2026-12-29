# Macro Quant Terminal — Agent Rules (`AGENTS.md`)

Always-on project rules for AI coding agents working in this repository. Keep concise; detailed specs live in `PRD.md`, master plan in `ROADMAP.md`, chronological user intent ledger in `DECISION_LOG.md`, session state in `HANDOFF.md`, and release runbook in `.agents/skills/release-terminal/SKILL.md`.

## 0. Four Immutable Product Principles (Top Priority)
1. **1원칙 — "그래서 수익이 되는가?" (`#71`)**: Every feature, metric, and AI briefing must clarify actionable market/spot context (`흐름 좋음 · 관심 자리` / `애매한 자리 · 지켜보기` / `과열·하락 주의`), never decorative noise.
2. **2원칙 — "정확한가?"**: Official/verifiable sources only (zero fabricated proxies); separate Facts vs Assumptions (`#59~66`); explicitly badge `SIMULATION` vs `PAPER` vs `LIVE` (`#34`, `#72`).
3. **3원칙 — "속도"**: Fast timeouts, multi-layer caching, atomic state I/O, and zero pipeline jams or crash dumps.
4. **4원칙 — "법적·보안 안전선"**: Never collect financial login credentials (ID/PW/certificates); minimize server storage (Zero-Storage / local-only BYOK / stateless proxy with read-only URL allowlist); avoid investment-advisory/discretionary wording and order execution in the public web terminal (use the friendly, direct **"날씨·자리 브리핑"** tone + permanent bottom legal footer).

## 1. Rollback & Versioning (Top Priority)
- **Backup before edits**: Copy affected files to your session scratch directory before modifying code.
- **Single source of truth**: Bump `TERMINAL_VERSION` in `engine/config.py` (never hardcode version badges in HTML/JS).
- **3-digit semantic versioning**: Patch/polish/refactor/bugfix → bump 3rd digit; major feature module → bump 2nd digit.
- **Always tag & push**: Update `PATCH_NOTES.md` and `HANDOFF.md`, commit, create rollback tag `vX.Y.Z`, and push `origin main --tags`.

## 2. Modular Source Boundaries (No Monolith Creep)
- **NEVER embed raw CSS or JS back into Python f-strings** inside `engine/build_quant_command_center.py`.
- Edit the owning module directly:
  - Styles: `web/styles/terminal.css`
  - Core indicators & client Yahoo parser: `web/js/01_core_indicators.js`
  - TradingView chart, indicators, drawings & VPVR: `web/js/02_chart_and_draw.js`, `web/js/02a_draw_and_vpvr.js`
  - Chart sub-menus (2-stock duel, earnings/DCF/industry lab): `web/js/02b_chart_skills.js`
  - Calculator, watchlist, macro auto-refresh, news, marquee: `web/js/03_macro_and_tools.js`
  - Supabase auth, portfolio sandbox, Read-Only wealth adapters, screenshot OCR, `1:2` RR popup & review: `web/js/04_portfolio_and_rr.js`
  - Depth toggle (`입문/실전`) & BoK 800 glossary/Q&A: `web/js/04c_glossary_and_depth.js`
  - Theme mode, global search, theme money-flow board, boot sequence: `web/js/05_themes_and_init.js`
  - Serverless APIs (Vercel, max **12/12** Hobby routes): `api/*.js` (use `api/_shared.js` for CORS, security headers, timeouts, Gemini cascade)
  - ML/data/pipeline engines & renderers: `engine/*.py` (incl. `macro_v39d_pack.py`, `narrative_refiner.py`, `render_sections_v39d.py`, `pipeline_utils.py`), `daily_master_pipeline.py`
  - Integrity gate: `scripts/verify_terminal.py`
- `outputs/quant_command_center.html` and `docs/index.html` are **compiled single-file build artifacts**. Never hand-edit `docs/index.html`.

## 3. Environment & Pipeline Safety
- Local shell: **Windows PowerShell 5.1** (`;` not `&&`; use single-quoted `@' ... '@` here-strings piped to `.venv\Scripts\python.exe -`).
- Python interpreter: `.venv\Scripts\python.exe` (**`node` / `npx` are NOT installed** on this PC).
- **Do NOT commit** local-only paths: `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`.
- **Do NOT overwrite cloud `state/`** from stale local `data/`. GitHub Actions updates `state/` on schedule; rebuild `docs/index.html` directly from the repo's existing `state/`.
- **Strict secret & CORS separation**: Zero secrets/keys/tokens in tracked files. AI POST endpoints enforce strict Origin allowlist + IP rate limiting + security headers.

## 4. Product, Privacy & Partnership Principles
- **Zero-byte retention**: Sensitive user uploads (e.g., brokerage screenshots) are parsed in memory and discarded immediately.
- **Token & cost discipline**: Compact LLM prompts, multi-layer caching, Edge CDN `s-maxage`, atomic `state/` JSON.
- **Partner & coaching tone**: Never silently discard user study material; explain tradeoffs plainly, surface first-principles reverse questions (`#59~66`), and keep responses calm and scannable.
- **Roadmap drift & pre-alert rule**: Whenever a new constraint, factual error, legal/API limit, or conflict with prior decisions surfaces, **STOP and report it to the user BEFORE changing or skipping any roadmap direction**. Log new user intent, requirements, and agreed direction changes chronologically in `DECISION_LOG.md`.
- **UI philosophy**: Understated SaveTicker Charcoal + TradingView Obsidian aesthetic. Never add self-congratulatory bragging banners.
- **Roadmap scope guard**: Stage 3 auto-execution (`engine/kis_paper_trader.py` / Telegram push) waits until explicitly requested.

## 5. Mandatory Pre-Commit Verification
Before committing any change, rebuild HTML if `engine/`, `web/`, or `state/` changed and run:
```powershell
.venv\Scripts\python.exe scripts\verify_terminal.py
```
Must exit `0` with `ALL CHECKS PASSED`. For full release/rebase steps, read `.agents/skills/release-terminal/SKILL.md`.

## 6. Proactive Token, `/compact`, Antigravity Tips & Handoff Reminder
- **Mid-task (`/compact`)**: When a chat grows long (~15+ turns or multiple screenshots), add a 1-line note recommending `/compact` so context stays clean (`#6~7`).
- **Incremental learning (`#42~47`)**: Share 1 bite-sized practical Antigravity workflow tip at major milestones without overwhelming the user.
- **Clean milestone (`HANDOFF.md`)**: Refresh `HANDOFF.md` and `DECISION_LOG.md`, and suggest opening a fresh chat (`+`) that reads `AGENTS.md`, `HANDOFF.md`, `ROADMAP.md`, and `DECISION_LOG.md`.
