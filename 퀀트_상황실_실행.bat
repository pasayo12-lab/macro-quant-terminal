@echo off
cd /d "%~dp0"
:MENU
cls
echo =======================================================
echo      MACRO QUANT TERMINAL - ALL-IN-ONE LAUNCHER
echo =======================================================
echo.
echo   [1] Open Local Quant Terminal (Default - just Enter)
echo   [2] Full AI Refresh + Auto-Deploy to Web Link
echo   [3] Deploy to Web Link Only + Copy URL
echo   [4] Run KIS Paper Trading (Mock Account)
echo   [0] Exit
echo.
echo =======================================================
set "CH=1"
set /p "CH=Select menu [1-4, 0=Exit, Enter=1]: "

if "%CH%"=="1" goto OPEN_LOCAL
if "%CH%"=="2" goto FULL_REFRESH_DEPLOY
if "%CH%"=="3" goto DEPLOY_ONLY
if "%CH%"=="4" goto PAPER_TRADE
if "%CH%"=="0" exit /b 0
goto MENU

:OPEN_LOCAL
echo.
echo [1] Starting local Quant Terminal server...
start "" http://127.0.0.1:8765/quant_command_center.html
.venv\Scripts\python.exe engine\command_center_server.py
pause
goto MENU

:FULL_REFRESH_DEPLOY
echo.
echo [2] Running full AI pipeline (Data + ML + League + Polymarket)...
.venv\Scripts\python.exe daily_master_pipeline.py
if errorlevel 1 (
  echo [ERROR] Pipeline failed. Check log above.
  pause
  goto MENU
)
echo.
echo [2] Deploying updated terminal to GitHub and Vercel...
git pull --rebase --autostash origin main
.venv\Scripts\python.exe engine\export_static_pages.py
git add docs/ state/daily_briefing.json state/expert_league.json state/polymarket_pulse.json state/evolution_genome.json
git commit -m "Update Macro Quant Terminal"
git push origin main
echo https://macro-quant-terminal.vercel.app | clip
echo.
echo [DONE] All refreshed and live! URL copied to clipboard (Ctrl+V):
echo   https://macro-quant-terminal.vercel.app
pause
goto MENU

:DEPLOY_ONLY
echo.
echo [3] Syncing and deploying to GitHub and Vercel...
git pull --rebase --autostash origin main
.venv\Scripts\python.exe engine\export_static_pages.py
git add docs/ state/daily_briefing.json state/expert_league.json state/polymarket_pulse.json state/evolution_genome.json
git commit -m "Update Macro Quant Terminal"
git push origin main
echo https://macro-quant-terminal.vercel.app | clip
echo.
echo [DONE] Live URL copied to clipboard (Ctrl+V):
echo   https://macro-quant-terminal.vercel.app
pause
goto MENU

:PAPER_TRADE
echo.
echo [4] Starting KIS Paper Trader (Mock Account)...
.venv\Scripts\python.exe engine\kis_paper_trader.py
pause
goto MENU