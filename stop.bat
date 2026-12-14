@echo off
cd /d "%~dp0"
py -3 -m app stop
timeout /t 2 >nul
