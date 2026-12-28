# Macro Quant Terminal — Session Handoff (`HANDOFF.md`)

> New session quick-start: **`@HANDOFF.md 보고 이어서 작업하자`** (open `C:\Users\park\.gemini\antigravity\scratch\macro-valley-model` as the active workspace so `AGENTS.md` and `.agents/skills/` load automatically).

## Current Snapshot
- **Version:** `v3.7.2` (single source of truth: `TERMINAL_VERSION` in `engine/config.py`)
- **Branch / Tag:** `main` / rollback tag `v3.7.2` (previous: `v3.7.1`, `v3.7`, `v3.6.3`, `v3.6.2`)
- **Live Vercel:** https://macro-quant-terminal.vercel.app
- **GitHub Pages:** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Supabase Project:** `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, region `ap-northeast-2`, RLS enabled; no secrets in repo)
- **Installed Global Plugins:** `find-skills`, `github`, `supabase`, `vercel-plugin`, `lightweight-charts`, `web-design-guidelines`
- **Workspace Skill:** `.agents/skills/release-terminal/SKILL.md`

## Recent Milestones
- **`v3.7.2`**: Full speed/token/pipeline audit cleanup — created `api/_shared.js` (60-min `404` dead-model blacklist, removed retired `2.5-flash-lite`), added dual caching on `portfolio-coach` & `stock-mentor` + 1-call multi-image batch screenshot import, added 2-min `fetchLiveYahooChart` cache + inflight dedup + `2y→1y/3mo` slicing, lazy tab hydration, eliminated duplicate cloud-sync refetches, unified `calcRSI` (Wilder) & `calcATR14`, fixed penny-stock decimals & marquee `rAF` idle drain, deduplicated `build_macro_features`, promoted Treasury/NY Fed ahead of FRED CSV, tuned `daily_update.yml` to Mon–Fri 6x/day, and synced `weekly_evolution.yml` with `reflection_memory`/`orchestrator`.
- **`v3.7.1`**: Fixed PC right-side empty gap beneath `.tv-sidebar` & mobile left-offset by promoting `#chartSwingStrip` / `#chartAiBar` / `#chartMentorBox` out of `.tv-center`/`.tv-body` directly into `.chart-shell` (+ mobile `--rail-w: 0px`); upgraded `/api/stock-mentor` & `/api/portfolio-coach` to 4-model Gemini waterfall (`3.5-flash → 2.5-flash → 3.5-flash-lite → 2.5-flash-lite`), direct tactical question handling, and zero-downtime deterministic quant fallback on transient `503`.
- **`v3.7`**: Implemented Phase 1 of `ROADMAP.md` (derived from full 76-item `D:\ai study\macroeconomy` audit) — added `/api/stock-mentor` & upgraded `/api/portfolio-coach` to **`gemini-3.5-flash` FIRST** with rate limiting, caching, and zero storage; added `#chartMentorBox` with 1-click `1:2 RR` transfer, Clean Swing (`MA 5/20/60` `1/2/3px`), `< 1/N >` radar stepper, `BIAS→SETUP→ACTION` strip, holding `thesis` (`유지/주의/훼손` batch checks), Itô leveraged volatility drag (`−½σ²`), FOMC dual-lens (`정책 뉘앙스 vs 시장·IB 반응`) + BOK links, and `재정경제부` news mapping.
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
- **Parked in Drawer (Stage 3 / Backlog):** Telegram push alerts, KIS paper trading (`engine/kis_paper_trader.py`), Top-30 turnover + 3-day persistence scanner, 5m intraday VWAP. Do not touch unless requested.

## Quick Commands
```powershell
# Rebuild single-file HTML bundle from engine + web + existing state
.venv\Scripts\python.exe engine\build_quant_command_center.py
Copy-Item outputs\quant_command_center.html docs\index.html -Force

# Mandatory integrity gate (Python compile, JS balance, DOM/ID dupes, state math)
.venv\Scripts\python.exe scripts\verify_terminal.py
```

## Suggested Next Steps
1. Review live `v3.7` **Stock AI Mentor** output quality on `gemini-3.5-flash` vs real KR/US tickers & holdings.
2. Start **`v3.8`** from `ROADMAP.md` (verify official free NYSE Adv/Dec source for **ZBT**, add **Martin Ratio + S/A/B/C/D** & `HAA`/multi-asset+200MA to `v7_40yr_strategy_battle.py`, and add **`failure_journal` + Skip audit log**).
3. Follow with **`v3.9`** (`차트` standalone 2-stock comparison + AI commentary, MTF alignment, lightweight theme board enhancements, 2×2 macro snapshot).
