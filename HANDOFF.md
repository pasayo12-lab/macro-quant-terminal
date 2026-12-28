# Macro Quant Terminal — Session Handoff (`HANDOFF.md`)

> New session quick-start: **`@HANDOFF.md 보고 이어서 작업하자`** (open `C:\Users\park\.gemini\antigravity\scratch\macro-valley-model` as the active workspace so `AGENTS.md` and `.agents/skills/` load automatically).

## Current Snapshot
- **Version:** `v3.8` (single source of truth: `TERMINAL_VERSION` in `engine/config.py`)
- **Branch / Tag:** `main` / rollback tag `v3.8` (previous: `v3.7.2`, `v3.7.1`, `v3.7`, `v3.6.3`, `v3.6.2`)
- **Live Vercel:** https://macro-quant-terminal.vercel.app
- **GitHub Pages:** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Supabase Project:** `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, region `ap-northeast-2`, RLS enabled; no secrets in repo)
- **Installed Global Plugins:** `find-skills`, `github`, `supabase`, `vercel-plugin`, `lightweight-charts`, `web-design-guidelines`
- **Workspace Skill:** `.agents/skills/release-terminal/SKILL.md`

## Recent Milestones
- **`v3.8`**: Full 5-pillar `ROADMAP.md` & 3-principle (`수익·정확성·속도`) alignment — **Security lockdown (`#4`)**: strict Origin Allowlist CORS (`403` on untrusted POST origins), global headers (`vercel.json` + `_shared.js`), `parse-screenshot` IP rate limit (`10/10m`), `AbortController` timeouts across all 10 APIs, Supabase `REVOKE EXECUTE` on `public.rls_auto_enable()` (0 `SECURITY DEFINER` warnings), and Check #5 in `scripts/verify_terminal.py`. **Crash-proof pipeline**: `engine/pipeline_utils.py` (atomic I/O, `run_step_guarded`, `state/pipeline_health.json`, `narrative_feed.json` schema contract), FRED timeout `25s→6s` (`v6_64yr_macro_ai.py`), Actions `timeout-minutes: 15`. **Features**: official WSJ NYSE/NASDAQ ZBT (`engine/breadth_collector.py` + `#zbtBreadthCard` + Event Study + apples-to-apples **VRP**), **Battle v2** (17 strategies, Ulcer/Martin Ratio/UPI, `S/A/B/D` tiers, `HAA` / `다자산+200MA` / `TQQQ vol 25%`), `failure_journal.json` (90-day regime-tagged), `SIMULATION · 실측 모의채점` badge & `skip_audit_log`, **Bollinger(20)+Volume 3-stage filter** (`#btnToggleBB` + `/api/stock-mentor`), and `MA` axis title labels. (`#27` accidental screenshot deleted; 75 study items accounted for.)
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
1. Watch scheduled GitHub Actions populate `state/market_breadth.json` (WSJ NYSE official Adv/Dec accumulating toward 10/10 days for live ZBT state machine), `state/failure_journal.json`, `state/pipeline_health.json`, and updated `docs/40yr_strategy_battle.html` (17 strategies + Martin Ratio tiers).
2. Plan **`v3.9`** collaboratively with the user (keeping `#5/#48/#70/#74/#76` reference drawer & `#38/#50/#73` theme blueprint active):
   - **`내계좌` 통합 보유종목 뉴스 AI 비서 피드 (`#1`)**
   - **`차트` 독립 `2종목 맞대결 비교` + 주식 분석 5대 기능 (`#68`: 어닝스 요약 / 간이 DCF / 산업→수혜주)**
   - **일봉 캔들 패턴 해설 (`#70`) · 정배열/TP1·TP2 (`#36~37`) · 변동성 드래그 보유/재진입 판단 (`#74`)**
   - **미국 4대 거시 축 2×2 (`#14~15`) · 한은 용어 800선 쉬운 툴팁 (`#11~12, #16, #69`) · S&P500 vs EPS (`#40`)**
   - **AI 내러티브·찌라시 노이즈게이트 1~2단계 (`#35, #39, #41, #49`: 외부 AI 비서 꿀벌 수집 → Google Workspace 스테이킹 → `state/narrative_feed.json`)**
   - **초보/고수 설명 깊이 이원화 설계 & 대형 파일 분할 (`build_quant_command_center.py`, `02_chart_and_draw.js`)**
