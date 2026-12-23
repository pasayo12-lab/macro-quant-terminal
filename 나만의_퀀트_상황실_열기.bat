@echo off
chcp 65001 > nul
cd /d "%~dp0"
echo ====================================================
echo   Opening Quant Command Center + Live Ticker Server...
echo   (Keep this window open while analyzing custom tickers)
echo ====================================================
".venv\Scripts\python.exe" engine\build_quant_command_center.py
start "" "http://127.0.0.1:8765/quant_command_center.html"
".venv\Scripts\python.exe" engine\command_center_server.py
pause
