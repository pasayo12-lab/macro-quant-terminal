# Macro Quant Terminal — Session Handoff (`HANDOFF.md`)

> New session quick-start: **`@HANDOFF.md 보고 이어서 작업하자`** (open `C:\Users\park\.gemini\antigravity\scratch\macro-valley-model` as the active workspace so `AGENTS.md` and `.agents/skills/` load automatically).

## Current Snapshot
- **Version:** `v3.5.3` (single source of truth: `TERMINAL_VERSION` in `engine/config.py`)
- **Branch / Tag:** `main` / rollback tag `v3.5.3`
- **Live Vercel:** https://macro-quant-terminal.vercel.app
- **GitHub Pages:** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Supabase Project:** `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, region `ap-northeast-2`, RLS enabled; no secrets in repo)
- **Installed Global Plugins:** `find-skills`, `supabase`
- **Workspace Skill:** `.agents/skills/release-terminal/SKILL.md`

## Recent Milestones
- **`v3.5.3`**: Fixed all findings from the live `v3.5.2` desktop/mobile browser audit — responsive topbar (no clipping at 390px/1440px), `#aiProofCard` SVG chart labels/colors/axis/mobile fit & KPI tile 4 synced with Card `09`, swipe hints on DGM & Card `12`, low-sample Polymarket display (`신규누적`), MACD right-axis de-overlap, AI commentary middot wrap, theme `YYYY-MM-DD` bizdate / `SCHD→ABBV` / `💎` glyph, and Korean particle fix (`reflection_memory.py`).
- **`v3.5.2`**: Modularized `engine/build_quant_command_center.py` (`7,030 → 2,022 lines`) by extracting `web/styles/terminal.css` and `web/js/01..05_*.js` with verified HTML equivalence, centralized `TERMINAL_VERSION` + `US_MARKET_CLOSE_DATE`, added `scripts/verify_terminal.py` integrity gate, and created `AGENTS.md`, `PRD.md`, `HANDOFF.md`, and `.agents/skills/release-terminal/`.
- **`v3.5.1`**: Batched `gemini-3.5-flash-lite` Korean translation + stock-impact badges/notes in `api/news.js` (warm cache + 15-min CDN `s-maxage=900`).
- **`v3.5`**: Added `#aiProofCard` (real-state SVG bar chart vs `50.0%` baseline in `part4`) and `#rrReviewCard` (auto-graded `1:2` RR drawing review in `part5` + `📋 1:2 복기` jump button in `part3`).
- **`v3.4.2`**: Full math/code integrity audit (ratio-based reflection thresholds, exact `100.0%` league weight normalization, dead JS cleanup, Supabase `watchlist` cloud sync, clickable KR hot themes drawer, DOM tab order aligned).

## Key Local-Only & Parked Items
- **Untracked / DO NOT commit:** `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`.
- **No Node.js on this PC:** Use `.venv\Scripts\python.exe` and `scripts\verify_terminal.py`.
- **Parked in Drawer (Stage 3):** `v3.6` Telegram push alerts & `v4.0` KIS paper trading. Do not touch unless requested.

## Quick Commands
```powershell
# Rebuild single-file HTML bundle from engine + web + existing state
.venv\Scripts\python.exe engine\build_quant_command_center.py
Copy-Item outputs\quant_command_center.html docs\index.html -Force

# Mandatory integrity gate (Python compile, JS balance, DOM/ID dupes, state math)
.venv\Scripts\python.exe scripts\verify_terminal.py
```

## Suggested Next Steps
1. Verify live `v3.5.3` polish on desktop & mobile (`#aiProofCard`, topbar, theme board, MACD axis).
2. Test `find-skills` plugin for community finance/charting/design skills (audit `SKILL.md` before installing anything).
3. Prioritize next Stage 2.5 upgrades or, only when explicitly asked, unpark **Stage 3** (`v3.6` Telegram push / `v4.0` KIS paper trading).
