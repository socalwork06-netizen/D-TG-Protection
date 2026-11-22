@echo off
title Abuse Protection Bot v1.4
cd /d "%~dp0"
echo =====================================================
echo       Abuse Protection Bot v1.4 - Starting...
echo =====================================================
echo.
echo [INFO] Activating Python 3.12 Virtual Environment...
call venv\Scripts\activate.bat
echo [INFO] Starting bot... Press Ctrl+C to stop.
echo.
python main.py
echo.
echo [INFO] Bot stopped.
pause
