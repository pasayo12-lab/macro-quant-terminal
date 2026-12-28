# Macro Quant Terminal — Agent Rules (`AGENTS.md`)

Always-on project rules for AI coding agents working in this repository. Keep concise; detailed specs live in `PRD.md`, session state in `HANDOFF.md`, and release runbook in `.agents/skills/release-terminal/SKILL.md`.

## 1. Rollback & Versioning (Top Priority)
- **Backup before edits**: Copy affected files to your session scratch directory before modifying code.
- **Single source of truth**: Bump `TERMINAL_VERSION` in `engine/config.py` (never hardcode version badges in HTML/JS).
- **3-digit semantic versioning**:
  - Patch/polish/refactor/bugfix → bump 3rd digit (e.g., `v3.5.1` → `v3.5.2`).
  - Major new feature module → bump 2nd digit (e.g., `v3.6`).
- **Always tag & push**: Update `PATCH_NOTES.md` and `HANDOFF.md`, commit, create rollback tag `vX.Y.Z`, and push `origin main --tags`.

## 2. Modular Source Boundaries (No Monolith Creep)
- **NEVER embed raw CSS or JS back into Python f-strings** inside `engine/build_quant_command_center.py`.
- Edit the owning module directly:
  - Styles: `web/styles/terminal.css`
  - Core indicators & client Yahoo parser: `web/js/01_core_indicators.js`
  - TradingView chart, indicators, drawings & compare: `web/js/02_chart_and_draw.js`
  - Calculator, watchlist, macro auto-refresh, news, marquee: `web/js/03_macro_and_tools.js`
  - Supabase auth, portfolio sandbox, screenshot OCR, `1:2` RR popup & review: `web/js/04_portfolio_and_rr.js`
  - Theme mode, global search, theme money-flow board, boot sequence: `web/js/05_themes_and_init.js`
  - Serverless APIs (Vercel): `api/*.js`
  - ML/data/pipeline engines: `engine/*.py`, `daily_master_pipeline.py`
  - Integrity gate: `scripts/verify_terminal.py`
- `outputs/quant_command_center.html` and `docs/index.html` are **compiled single-file build artifacts** generated from `engine/build_quant_command_center.py` + `web/` + `state/`. Never hand-edit `docs/index.html`.

## 3. Environment & Pipeline Safety
- Local shell: **Windows PowerShell 5.1** (`;` not `&&`; use single-quoted `@' ... '@` here-strings for inline Python).
- Python interpreter: `.venv\Scripts\python.exe` (**`node` / `npx` are NOT installed** on this PC).
- **Do NOT commit** local-only paths: `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`.
- **Do NOT overwrite cloud `state/`** from stale local `data/`. GitHub Actions updates `state/` on schedule; rebuild `docs/index.html` directly from the repo's existing `state/`.
- **Strict secret separation**: Never place API keys, OAuth secrets, DB passwords, or private tokens in tracked files, docs, or commits. (Only the public client publishable Supabase key lives in `web/js/01_core_indicators.js`.)

## 4. Product & Privacy Principles
- **Zero-byte retention**: Sensitive user uploads (e.g., brokerage screenshots) are parsed in memory and discarded immediately.
- **Token & cost discipline**: Keep LLM prompts/outputs ultra-compact and cache public endpoints on Vercel Edge CDN (`s-maxage`).
- **UI philosophy**: Understated SaveTicker Charcoal + TradingView Obsidian aesthetic. Never add self-congratulatory "AI 연동됨!" bragging banners.
- **Roadmap scope guard**: Stage 3 (`v3.6` Telegram push alerts & `v4.0` KIS paper trading / `engine/kis_paper_trader.py`) is **parked in the drawer** until the user explicitly requests it.

## 5. Mandatory Pre-Commit Verification
Before committing any change, rebuild HTML if `engine/`, `web/`, or `state/` changed and run:
```powershell
.venv\Scripts\python.exe scripts\verify_terminal.py
```
Must exit `0` with `ALL CHECKS PASSED`. For full release/rebase steps, read `.agents/skills/release-terminal/SKILL.md`.

## 6. Proactive Token, `/compact` & Handoff Reminder
- **Mid-task (`/compact` reminder)**: When a conversation grows long (e.g., ~15+ turns or multiple screenshots) while a task is still underway, proactively add a 1-line plain-Korean note at the end of your reply recommending `/compact` so the user trims token overhead without leaving the chat.
- **Clean milestone (`HANDOFF.md` + new chat)**: When a major patch or milestone finishes in a long or previously compacted chat, proactively offer to refresh `HANDOFF.md` and suggest opening a fresh chat (`+`) in this same workspace with `HANDOFF.md 보고 이어서 작업하자`.
