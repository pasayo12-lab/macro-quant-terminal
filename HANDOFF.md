# Macro Quant Terminal — Session Handoff (`HANDOFF.md`)

> New session quick-start: **`@HANDOFF.md 보고 이어서 작업하자`** (open `C:\Users\park\.gemini\antigravity\scratch\macro-valley-model` as the active workspace so `AGENTS.md` and `.agents/skills/` load automatically).

## Current Snapshot
- **Version:** `v3.6.3` (single source of truth: `TERMINAL_VERSION` in `engine/config.py`)
- **Branch / Tag:** `main` / rollback tag `v3.6.3` (previous: `v3.6.2`, `v3.6.1`, `v3.6`, `v3.5.3`)
- **Live Vercel:** https://macro-quant-terminal.vercel.app
- **GitHub Pages:** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Supabase Project:** `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, region `ap-northeast-2`, RLS enabled; no secrets in repo)
- **Installed Global Plugins:** `find-skills`, `github`, `supabase`, `vercel-plugin`, `lightweight-charts`, `web-design-guidelines`
- **Workspace Skill:** `.agents/skills/release-terminal/SKILL.md`

## Recent Milestones
- **`v3.6.3`**: Showed all 7 M7 earnings (including `NVDA`) under `빅테크 실적` filter and hardened `/api/calendar` DBnomics Core PCE timeout + conditional CDN cache (`s-maxage=3600` when 4/4 ready, `120` when partial).
- **`v3.6.2`**: Closed all Stage 2.5 polish items & pipeline audit fixes — `/api/calendar` now serves live official NY Fed/BLS/BEA(DBnomics) actuals + M7 Q4 earnings; Portfolio X-Ray gained Supabase-synced `cash_krw` reserve & live Nasdaq shock slider; Signal Radar gained static fallback + `BRAIN_CTX` macro guard; fixed `SOYBEANS`/`US_10Y_NOTE` mismatches (`macro_economist_debate.py`), dynamic `n_exp` (`orchestrator.py`), Treasury/NY Fed fallbacks (`data_collector.py`), static `signals` (`command_center_server.py`), and aligned `AGENTS.md`/`ROADMAP_v1.6.md`.
- **`v3.6.1`**: Fixed Portfolio X-Ray sector classification (`QQQ` `Invesco` no longer false-matches `O\b` ticker) by separating exact ticker `Set`/map matching from Korean/English name keywords in `04_portfolio_and_rr.js`.
- **`v3.6`**: Shipped all 4 Stage 2.5 Pro modules — ① Watchlist & Portfolio Multi-Signal Radar (`#signalRadarCard` + `#briefingRadarStrip`), ② Chart Pro Upgrade (`VPVR`+`POC` toggle, auto Pivot `S/R`, 1-click draggable `1:2` RR drawing synced with `#rrReviewCard`), ③ Macro Economic Calendar (`/api/calendar`, official 2027 FOMC/NFP/CPI/PCE dates + DST-safe KST + FRED actuals + D-Day strip & `#macroCalCard`), and ④ Portfolio Risk X-Ray (`#pfXrayCard`, USD/KRW, leverage vs spot, sector SVG donut/HHI, 3-scenario stress test).
- **`v3.5.3`**: Fixed all findings from the live `v3.5.2` desktop/mobile browser audit — responsive topbar (no clipping at 390px/1440px), `#aiProofCard` SVG chart labels/colors/axis/mobile fit & KPI tile 4 synced with Card `09`, swipe hints on DGM & Card `12`, low-sample Polymarket display (`신규누적`), MACD right-axis de-overlap, AI commentary middot wrap, theme `YYYY-MM-DD` bizdate / `SCHD→ABBV` / `💎` glyph, and Korean particle fix (`reflection_memory.py`).
- **`v3.5.2`**: Modularized `engine/build_quant_command_center.py` (`7,030 → 2,022 lines`) by extracting `web/styles/terminal.css` and `web/js/01..05_*.js` with verified HTML equivalence, centralized `TERMINAL_VERSION` + `US_MARKET_CLOSE_DATE`, added `scripts/verify_terminal.py` integrity gate, and created `AGENTS.md`, `PRD.md`, `HANDOFF.md`, and `.agents/skills/release-terminal/`.
- **`v3.5.1`**: Batched `gemini-3.5-flash-lite` Korean translation + stock-impact badges/notes in `api/news.js` (warm cache + 15-min CDN `s-maxage=900`).
- **`v3.5`**: Added `#aiProofCard` (real-state SVG bar chart vs `50.0%` baseline in `part4`) and `#rrReviewCard` (auto-graded `1:2` RR drawing review in `part5` + `📋 1:2 복기` jump button in `part3`).
- **`v3.4.2`**: Full math/code integrity audit (ratio-based reflection thresholds, exact `100.0%` league weight normalization, dead JS cleanup, Supabase `watchlist` cloud sync, clickable KR hot themes drawer, DOM tab order aligned).

## Key Local-Only & Parked Items
- **Untracked / DO NOT commit:** `data/`, `outputs/`, `secrets/`, `engine/kis_paper_trader.py`.
- **No Node.js on this PC:** Use `.venv\Scripts\python.exe` and `scripts\verify_terminal.py`.
- **Parked in Drawer (Stage 3):** `v3.7` Telegram push alerts & `v4.0` KIS paper trading. Do not touch unless requested.

## Quick Commands
```powershell
# Rebuild single-file HTML bundle from engine + web + existing state
.venv\Scripts\python.exe engine\build_quant_command_center.py
Copy-Item outputs\quant_command_center.html docs\index.html -Force

# Mandatory integrity gate (Python compile, JS balance, DOM/ID dupes, state math)
.venv\Scripts\python.exe scripts\verify_terminal.py
```

## Suggested Next Steps
1. Use and fine-tune the new `v3.6` modules (`Signal Radar`, `VPVR / Auto S/R / 1:2 RR`, `Macro Calendar`, `Portfolio X-Ray`) based on real daily usage.
2. Add earnings countdown or custom price-alert rules if desired (Stage 2.5 extensions).
3. Only when explicitly requested, unpark **Stage 3** (`v3.7` Telegram push / `v4.0` KIS paper trading).
