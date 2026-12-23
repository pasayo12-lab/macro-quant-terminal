@echo off
cd /d "%~dp0"
echo =====================================================
echo   Updating and Deploying Quant Terminal to Cloud...
echo =====================================================
git pull --rebase --autostash origin main
.venv\Scripts\python.exe engine\export_static_pages.py
git add docs/ state/daily_briefing.json state/expert_league.json state/polymarket_pulse.json state/evolution_genome.json
git commit -m "Update Macro Quant Terminal"
git push origin main
echo https://macro-quant-terminal.vercel.app | clip
echo.
echo [DONE] Live link copied to clipboard! (Ctrl+V to share)
echo   https://macro-quant-terminal.vercel.app
pause
