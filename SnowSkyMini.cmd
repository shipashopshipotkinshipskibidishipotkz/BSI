@echo off
cd /d "%~dp0"
wsl.exe -d SnowSkyMini -u snow -- bash ./tools/snow.sh %*
if errorlevel 1 (
  pause
  exit /b 1
)
