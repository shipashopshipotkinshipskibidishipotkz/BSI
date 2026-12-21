@echo off
setlocal
if "%~1"=="" (
  echo Drag a local music folder onto covers.cmd to prepare BSI album covers.
  pause
  exit /b 1
)
if not exist "%~f1\." (
  echo Expected a folder on this PC.
  pause
  exit /b 1
)
wsl.exe -d SnowSkyMini -u snow --cd "%~dp0.." -- bash bsi/covers.sh "%~f1"
set "result=%errorlevel%"
if not defined BSI_NONINTERACTIVE pause
exit /b %result%
