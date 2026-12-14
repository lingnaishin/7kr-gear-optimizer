@echo off
cd /d "%~dp0"
set URL=http://7krgo.local:8765
netstat -ano | findstr ":8765" | findstr "LISTENING" >nul
if %errorlevel%==0 (
  start "" "%URL%"
  exit /b 0
)
py -3 -m app
