# Macro Quant Terminal — Patch History & Rollback Guide

Every major upgrade is tagged with a Git version (`v1.0`, `v1.1`, ...) so we can roll back to any previous stable version in 1 command.

| Patch | Date (KST) | Summary | Git Tag |
|---|---|---|---|
| **v1.0** | 2026-12-23 | Stable baseline: 56-Asset ML + 66-Yr AI + 40-Yr Battle + 9-Expert Daily League + Polymarket Gambler Consensus + Vercel Live All-Ticker API + Mobile App UI + Hourly Auto-Update | `v1.0` |
| **v1.1** | 2026-12-23 | Weekly Autonomous Evolution Engine (`engine/weekly_evolution.py`): Evolutionary Challenger Tournament (12 mutated genomes + Walk-Forward + Brier Skill + Diversity Bonus + Hall-of-Fame Guard) + Adversarial Bull vs Trap Detector (GAN-style) + Weekly Sunday GitHub Action | `v1.1` |

## Instant Rollback Command (to any version)
```powershell
git checkout v1.0 -- engine/ docs/ .github/
```
(Or just tell Antigravity: **"v1.0으로 롤백해줘"**!)
