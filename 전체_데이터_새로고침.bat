@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo ====================================================
echo   Refreshing 56 Futures + 66yr Macro AI + 40yr Battle
echo   Please wait about 2-3 minutes...
echo ====================================================
".venv\Scripts\python.exe" -u daily_master_pipeline.py
if not errorlevel 1 start "" "outputs\quant_command_center.html"
echo.
echo Done! You can close this window.
pause
