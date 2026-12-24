# Macro Quant Terminal — Patch History & Rollback Guide

Every major upgrade is tagged with a Git version (`v1.0`, `v1.1`, ...) so we can roll back to any previous stable version in 1 command.

| Patch | Date (KST) | Summary | Git Tag |
|---|---|---|---|
| **v1.0** | 2026-12-23 | Stable baseline: 56-Asset ML + 66-Yr AI + 40-Yr Battle + 9-Expert Daily League + Polymarket Gambler Consensus + Vercel Live All-Ticker API + Mobile App UI + Hourly Auto-Update | `v1.0` |
| **v1.1** | 2026-12-23 | Weekly Autonomous Evolution Engine (`engine/weekly_evolution.py`): Evolutionary Challenger Tournament (12 mutated genomes + Walk-Forward + Brier Skill + Diversity Bonus + Hall-of-Fame Guard) + Adversarial Bull vs Trap Detector (GAN-style) + Weekly Sunday GitHub Action | `v1.1` |
| **v1.2** | 2026-12-23 | 5-Minute Shared Edge-Cached Live APIs (`api/macro.js`, `api/polymarket.js`) + Auto-Refresh while tab is visible + Manual `🔄 실시간 갱신` button (eliminates GitHub cron delay, handles 10,000+ users within 0.8% of Vercel free tier) | `v1.2` |
| **v1.3** | 2026-12-23 | **Taste Skill 2.6 (`Leonxlnx/taste-skill`) Visual Redesign:** Installed `design-taste-frontend` skill locally; replaced generic neon-blue/purple AI gradients with calm Obsidian/Zinc hairline surfaces, Pretendard Variable Korean webfont, generous editorial spacing, and high-contrast semantic hierarchy | `v1.3` |
| **v1.4** | 2026-12-23 | **Security Audit, Dead-Code Cleanup & Full Backup System:** Audited all code (0 backdoors/hardcoded secrets), stripped external skill shell hook, whitelisted Vercel API query params + `nosniff` header, removed unused `cloudflare_worker/`, hardened `.gitignore`, backed up `.bat` launchers, and added `BACKUP_AND_RESTORE.md` | `v1.4` |
| **v1.5** | 2026-12-23 | **GRPO Group-Relative Scoring & KL-Divergence Regularization (`engine/weekly_evolution.py`):** Added DeepSeek-R1 style GRPO normalized group advantage + NeurIPS 2025 KL-divergence anchor penalty to prevent model collapse across generations (zero edits to core 13 engines) | `v1.5` |
| **v1.6** | 2026-12-24 | **eSignal Inspiration Pack (`engine/quant_tools.py`):** Added Auto One-Line Market Commentary (한줄시황), Quant TOOLS Board (Coppock Curve, Fear & Greed 0~100, S&P500 ES Basis, VIX/VIX3M Term Structure), 20D SVG Sparklines on Macro cards, and Curated Quant Links Hub | `v1.6` |
| **v1.7** | 2026-12-24 | **Visitor Counter + AI Loss-Recovery & Split-Hedge Coach (`api/visits.js`):** Added live Today/Total visitor badge in topbar + interactive AI stock loss diagnosis & 20-30% split-hedging coach (calculates downside risk vs oversold bounce, ATR support re-entry targets, and improved average cost without all-in whipsaw risk) | `v1.7` |
| **v1.8** | 2026-12-24 | **Tabbed App Architecture + Visual SVG Gauges/Charts:** Eliminated endless scrolling via 5-tab app navigation (`브리핑` / `거시·TOOLS` / `차트·관심종목` / `AI리그·역사` / `내 계좌 코치` + `전체 보기` toggle), added SVG Semicircle Fear & Greed Gauge, 24M Coppock Area Chart, Diverging ES Basis Bar, VIX/VIX3M/VXN Comparison Bars, and compact `🔗 링크` modal popup | `v1.8` |
| **v1.9** | 2026-12-24 | **Multi-Horizon Orchestrator (`engine/orchestrator.py`):** Added 4-Horizon Alignment Board (Ultra-Short/Short/Medium/Long Mixed-Frequency integration), RMATS 4-Trigger Risk Circuit Breaker (hard blocks buys on 2+ systemic triggers), and TradingAgents Convergence Check (dynamically scales Kelly cash deployment when experts disagree) | `v1.9` |
| **v2.0** | 2026-12-24 | **Self-Reflective Evolution (`SEC` + `DGM` + `FinCon Verbal RL`):** Added 1.8x SEC weakness-regime weighting & 4-archetype DGM multi-champion archive crossover in `engine/weekly_evolution.py`, plus `engine/reflection_memory.py` synthesizing daily miss lessons & feeding confidence damping into `orchestrator.py` | `v2.0` |
| **v2.1** | 2026-12-24 | **Dynamic Inverse Beta Hedging (Option B) + Full Codebase Integrity Audit:** Added spot-hold + 1x inverse ETF (`PSQ`/`SH`/`KODEX 인버스`) dynamic beta hedge calculator to Loss-Recovery Coach, synced weekly workflow archive commits, and verified all 16 Python modules compile & run cleanly with zero regressions | `v2.1` |
| **v2.2** | 2026-12-24 | **Evidence-by-Practice Macro Economist Debate & Downside Correlation Breakdown (`engine/macro_economist_debate.py`):** Added negative-return-gated 10D Equities/Bonds/Gold Correlation Breakdown (5th RMATS circuit breaker), 14D ATR/126D inverse-volatility scaling, 3-agent Hawkish/Dovish/Risk independent macro debate (strictly separated from technical league), and `MASTER_ARCHITECTURE_EVIDENCE.md` | `v2.2` |
| **v2.3** | 2026-12-24 | **Anti-Over-Damping + Live Breaking News Shock Radar + Pruning Radar (`api/news.js`):** Replaced 4x multiplicative brake over-damping with single-bottleneck `min()` sizing in `orchestrator.py`, added 5-min cached Yahoo RSS breaking news & shock keyword alerts to Tab 1, and added automatic `✂️ 가지치기 후보` tags for underperforming experts | `v2.3` |

## Instant Rollback Command (to any version)
```powershell
git checkout v1.0 -- engine/ docs/ .github/
```
(Or just tell Antigravity: **"v1.0으로 롤백해줘"**!)
