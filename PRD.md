# Macro Quant Terminal — Product & Architecture Spec (`PRD.md`)

Current Version: **`v3.6.3`** (see `TERMINAL_VERSION` in `engine/config.py`)

## 1. Product Overview & Live Endpoints
Personal macro-quant intelligence terminal ("데이터·ML·채점은 AI가, 판단은 내가") combining automated daily/hourly macro-quant ML scoring, interactive charting with cloud-synced drawings, live theme money-flow tracking, and a private AI portfolio sandbox.

- **Primary (Vercel):** https://macro-quant-terminal.vercel.app
- **Mirror (GitHub Pages):** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Repository:** https://github.com/pasayo12-lab/macro-quant-terminal (`main`)
- **Database / Auth:** Supabase project `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, region `ap-northeast-2`, Google OAuth + owner-only RLS; no secrets stored in repo).

## 2. UX Navigation (6 Tabs + Full View)
Tab order across desktop rail, mobile dock, and DOM `<section class="tab-panel">`:
1. **`part1` 브리핑**: Dual-engine traffic light, US close summary, live translated breaking news (`[tag] EN (한국어) ↗` + impact badge/note), macro event countdown strip (`#macroCalMiniStrip`), watchlist/holding signal radar strip (`#briefingRadarStrip`), macro pulse marquee, orchestrator action card.
2. **`part6` 테마수급**: KR/US theme money-flow board (foreign/institutional/retail net flow), clickable KR hot themes opening constituent stock drawers (`GET /api/themes?themeNo=<id>`).
3. **`part3` 차트**: TradingView-style Lightweight Charts (`1D / 1W / 1M`), volume, MA 20/60/200, RSI-Adaptive T3 `[ChartPrime]`, 4-color MACD histogram, RSI, `VPVR`+`POC` volume profile toggle, auto Pivot `S/R`, compare overlays, magnet-snap drawing tools + 1-click draggable `1:2` RR tool synced to Supabase, AI chart commentary, and Watchlist/Portfolio Multi-Signal Scanner (`#signalRadarCard`).
4. **`part5` 내계좌**: Private portfolio sandbox (Google login), brokerage screenshot AI auto-importer (up to 5 images, 0-byte retention), customizable investment style (dropdown + free-text), AI coach advice, **Portfolio Risk X-Ray & 3-scenario stress test (`#pfXrayCard`)**, **`1:2` Risk-Reward popup** & auto-graded drawing review (`#rrReviewCard`).
5. **`part2` 거시·툴**: Macro pulse cards, **Macro Economic Calendar & D-Day countdown (`#macroCalCard` via `/api/calendar`)**, Polymarket live gambler consensus, split/hedge calculators, 66-year historical twins, 40-year strategy battle link.
6. **`part4` AI리그**: Dynamic N-expert daily scoring league, reflection memory, DGM weekly evolution panel, transparent AI performance & evolution proof card (`#aiProofCard`, SVG bar chart vs `50.0%` baseline).
7. **`전체`**: Shows all 6 panels stacked.

## 3. Modular Repository Architecture
```text
macro-valley-model/
├── AGENTS.md                  # Always-on agent rules (short, low token cost)
├── PRD.md                     # This product & architecture spec (on-demand)
├── HANDOFF.md                 # Crisp 1-page session handoff snapshot
├── PATCH_NOTES.md             # Chronological release notes
├── daily_master_pipeline.py   # End-to-end daily/hourly Python orchestrator
├── .agents/skills/
│   └── release-terminal/      # Release, verify, rebase & rollback-tag skill
├── .github/workflows/
│   ├── daily_update.yml       # Hourly cron (:17) -> pipeline + static export
│   └── weekly_evolution.yml   # Sunday 21:00 KST -> evolution tournament
├── engine/
│   ├── config.py              # Paths, universe, TERMINAL_VERSION, WEB_DIR
│   ├── build_quant_command_center.py  # Slim Python HTML assembler (~2,022 lines)
│   ├── export_static_pages.py # Pre-bakes 26 static OHLCV/watchlist JSONs
│   ├── data_collector.py      # 56+ global futures + FRED data collector
│   ├── features_and_labels.py # Macro features & forward zone labels
│   ├── models_and_scoring.py  # 5-expert ensemble & FixedShareHedge
│   ├── expert_league.py       # Dynamic N-expert daily scoring (100.0% norm)
│   ├── polymarket_collector.py# Polymarket live macro odds
│   ├── v6_64yr_macro_ai.py    # 66-year weekly macro twins
│   ├── v7_40yr_strategy_battle.py # 40-year 14-strategy survival battle
│   ├── ohlcv_scanner.py       # Daily/weekly candle & volume scanner
│   ├── quant_tools.py         # Valuation, breadth & regime utilities
│   ├── macro_economist_debate.py # Hawk vs Dove debate engine
│   ├── reflection_memory.py   # Ratio-based error lessons & confidence damping
│   ├── orchestrator.py        # Circuit breaker & final deploy % allocation
│   ├── weekly_evolution.py    # Weekly genetic tournament & hall-of-fame
│   └── command_center_server.py # Local dev server helper
├── web/                       # Modular frontend source (embedded into docs/index.html)
│   ├── styles/terminal.css    # Complete Light/Dark design tokens & layout CSS
│   └── js/
│       ├── 01_core_indicators.js  # Constants, Yahoo v8 parser, RSI/MA/EMA/MACD/T3
│       ├── 02_chart_and_draw.js   # Chart engine, indicators, drawings, compare
│       ├── 03_macro_and_tools.js  # Calculator, watchlist, macro refresh, news, marquee
│       ├── 04_portfolio_and_rr.js # Supabase auth, portfolio, OCR, 1:2 RR popup & review
│       └── 05_themes_and_init.js  # Theme mode, global search, theme flows, boot
├── api/                       # Vercel serverless functions (zero-cost tier)
│   ├── calendar.js            # Official 2027 FOMC/NFP/CPI/PCE schedule + FRED actuals
│   ├── chart.js               # Live Yahoo OHLCV proxy
│   ├── macro.js               # Live macro indicators proxy
│   ├── news.js                # Breaking news + cached Gemini KR translation/impact
│   ├── parse-screenshot.js    # Brokerage screenshot OCR (Gemini Vision, 0-byte store)
│   ├── polymarket.js          # Live Polymarket consensus proxy
│   ├── portfolio-coach.js     # Deep AI portfolio strategy coach (Gemini)
│   ├── themes.js              # KR/US theme money flow & constituent drawer API
│   └── visits.js              # Lightweight visit counter
├── scripts/
│   └── verify_terminal.py     # Permanent syntax, balance, DOM, & state invariant gate
├── state/                     # Cloud-updated JSON/Parquet intelligence state
└── docs/                      # Compiled self-contained Vercel/GitHub Pages output
    ├── index.html             # Single-file bundle built from engine + web + state
    ├── 40yr_strategy_battle.html
    └── static_api/            # Pre-baked JSON fallbacks for 26 core tickers
```

## 4. Unified Living Brain Data Flow
```mermaid
flowchart LR
  Data["56+ Futures & FRED"] --> League["Expert League (N experts, sum=100%)"]
  Evo["Weekly Evolution (Gen N)"] --> League
  League --> Ref["Reflection Memory (Ratio lessons)"]
  Macro["Macro Debate & Polymarket"] --> Orch["Orchestrator (Circuit Breaker)"]
  Ref --> Orch
  League --> Orch
  Orch --> Brain["BRAIN_CTX JSON"]
  Brain --> UI["Briefing / Chart / 1:2 Popup / Portfolio Coach"]
```

## 5. Supabase Schema (Owner-Only RLS)
- `public.user_portfolios`: `user_id`, `target_amount`, `cash_krw`, `currency`, `hedge_style`, `custom_strategy`, `holdings` (jsonb), `watchlist` (jsonb), `updated_at`.
- `public.user_chart_drawings`: `user_id`, `symbol`, `timeframe`, `drawings` (jsonb; includes optional `rrMeta` for `1:2` auto-review), `updated_at`.

## 6. Roadmap Status
- **Stage 1 (Core Terminal, Cloud Sync, Chart/Drawings, AI Coach):** Complete (`v3.0`–`v3.3`).
- **Stage 2 (Theme Money Flow, Brain Audit, AI Proof Card, `1:2` RR Review, News KR Translation, Modular `web/` + Verify Gate, Live UI Polish):** Complete (`v3.4`–`v3.5.3`).
- **Stage 2.5 (Signal Radar + Macro Guard, Chart Pro VPVR/S&R/1:2 RR, Macro & M7 Earnings Calendar with Live Official Actuals, Portfolio Risk X-Ray with Cash & Shock Slider, Pipeline Conflict Fixes):** Complete (`v3.6`–`v3.6.2`).
- **Stage 3 (Parked in Drawer — Do NOT Start Unprompted):**
  - `v3.7` Telegram Push Alerts
  - `v4.0` KIS Paper Trading (`engine/kis_paper_trader.py` local untracked draft)
