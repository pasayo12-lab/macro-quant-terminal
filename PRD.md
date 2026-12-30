# Macro Quant Terminal — Product & Architecture Spec (`PRD.md`)

Current Version: **`v4.9.0`** (see `TERMINAL_VERSION` in `engine/config.py`)

## 1. Product Overview & Live Endpoints
Personal macro-quant intelligence terminal ("데이터·ML·채점은 AI가, 판단은 내가") combining automated daily/hourly macro-quant ML scoring, interactive charting with cloud-synced drawings, live theme money-flow tracking, and a private AI portfolio sandbox.

- **Primary (Vercel):** https://macro-quant-terminal.vercel.app
- **Mirror (GitHub Pages):** https://pasayo12-lab.github.io/macro-quant-terminal/
- **Repository:** https://github.com/pasayo12-lab/macro-quant-terminal (`main`)
- **Database / Auth:** Supabase project `macro-quant-terminal` (ref `yugmefcgtawwtgfxvmpj`, region `ap-northeast-2`, Google OAuth + owner-only RLS; no secrets stored in repo).

## 2. UX Navigation (6 Tabs + Overview Hub)
Tab order across desktop rail, mobile dock, and DOM `<section class="tab-panel">`:
1. **`part1` 브리핑**: 3-card compressed layout — Executive Verdict Hero (`#orchHeroCard`, integrating signal breakdown row `신호등→AI 보정→실효 레버리지`, 4-KPI strip, ZBT/VRP inline strip, `NEXT EVENT` D-Day strip), US close summary + live translated breaking news + signal radar strip, Top 3 Post-Close Morning Scan checklist (`#morningScanPreviewCard`), plus collapsible `#briefMoreDrawer` (AI directional probabilities, A+B Noise Gate briefing with 3-stage source trust, full 10-row morning scan).
2. **`part6` 테마수급**: KR/US 16-theme money-flow board (default KR toggle with 1-click `🇰🇷/🇺🇸/전체`, strength score, mini SVG sparklines, 3D persistence, role badges, AI explain via `POST /api/themes`, leader vs laggard duel link, Top 30 turnover, JSON import/export, clean mode).
3. **`part3` 차트**: TradingView-style Lightweight Charts (`5m / 15m / 1D / 1W / 1M`), **Intraday Session VWAP ±1σ (`5m`/`15m`) & Rolling AVWAP(20) ±1σ (`1D+`)**, TS-Momentum 6-stage, Bollinger(20)+Volume, RSI-Adaptive T3 `[ChartPrime]`, 4-color MACD, RSI, VPVR+POC, auto Pivot S/R, magnet-snap drawings + `1:2` RR synced to Supabase, `Stock AI Mentor`, independent `2종목 맞대결` & `어닝스/간이 DCF/산업→수혜주` subtabs, plus unified collapsible `종목 탐색` card (Watchlist with drag-and-drop reorder + Multi-Signal Scanner).
4. **`part5` 내계좌**: Private Read-Only wealth sandbox (Google OAuth + owner-only RLS, Adapter A: 0-byte 5-image screenshot OCR + KakaoPay/Toss/brokerage local CSV parser + Snapshot Diff + `failure_journal` 2nd axis; Adapter B: KIS/Kiwoom Read-Only BYOK Stateless Proxy + AES-GCM backup), plus 4-subtab bottom deck (`X-Ray 진단` / `보유뉴스·복기` / `손실 헷징` / `리밸런싱 계산`) with 1-click account data sync.
5. **`part2` 거시·툴**: 3-subtab layout (`거시 핵심` / `심리·토론` / `밸류·엔캐리·툴`) — 12 live macro cards (60-asset universe), Macro Economic Calendar (`/api/calendar` incl. FOMC minutes), US 4-Axis 2×2 snapshot, Polymarket consensus, 3-agent Macro Debate, S&P500 vs EPS log SVG, Yen Carry quantitative alarm, and Quant TOOLS.
6. **`part4` AI리그**: 3-subtab layout (`리그·실전 성과` / `56선물 AI` / `66년 역사·40년 배틀`) — 13-expert daily scoring league with `순위표 ↔ By finger` toggle, `Market Reality Verifier` friction audit, collapsible `CPCV 15-fold` overfit shield / reward-hacking guard / 4-regime router / `RD-Agent` hypothesis lab, 56-asset ML gauges, 66-year twins, and 40-year 21-strategy battle (`docs/40yr_strategy_battle.html`).
7. **`전체`**: 1-card 6-tab Overview Hub (`#allHubPanel`) with optional `[전체 펼쳐보기]` toggle.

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
├── api/                       # Vercel serverless functions (Hobby 12/12 limit enforced)
│   ├── _shared.js             # Shared CORS allowlist, security headers, timeouts, Gemini cascade
│   ├── broker-proxy.js        # Read-Only BYOK KIS/Kiwoom proxy (order URLs hard-blocked)
│   ├── calendar.js            # Official FOMC/FOMC_MIN/NFP/CPI/PCE schedule + actuals
│   ├── chart.js               # Live Yahoo OHLCV (5m/15m/1d/1wk/1mo) + KR/US search autocomplete
│   ├── holding-news.js        # Portfolio holding integrated news AI assistant
│   ├── macro.js               # Live macro indicators proxy
│   ├── news.js                # Breaking news + cached Gemini KR translation/impact
│   ├── parse-screenshot.js    # Multi-asset screenshot OCR (Gemini Vision, 0-byte store)
│   ├── polymarket.js          # Live Polymarket consensus proxy
│   ├── portfolio-coach.js     # Deep AI portfolio strategy coach (Gemini)
│   ├── stock-mentor.js        # Swing AI Mentor + 2-stock duel + earnings/DCF/industry router
│   ├── themes.js              # KR/US theme money flow, constituent drawer & POST AI explain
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

## 6. Roadmap Status (Single Source of Truth: `ROADMAP.md`)
- **Stage 1 (`v3.0`–`v3.3`) · Stage 2 (`v3.4`–`v3.8.1`) · `v3.9-A~D` (`v3.9`–`v3.9.11`):** Complete.
- **`v4.0`–`v4.9.0` (Reality Verifier · CPCV · Morning Scan · TS-Momentum · AVWAP/Intraday VWAP · RD-Agent · Dual-QA · UI 3-Pack Compression):** Complete.
- **Drawer / Deferred (reopen only on explicit user request):** Telegram push bot (`#67`), local KIS paper/live trading (`engine/kis_paper_trader.py` & `failure_journal` 3rd axis).
