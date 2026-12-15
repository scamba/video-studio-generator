@echo off
setlocal
cd /d "%~dp0"
title VIDEO STUDIO GENERATOR
set "PY="
where py >nul 2>nul && set "PY=py"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
  echo ERROR: Python 3 was not found. Please install Python and try again.
  pause
  exit /b 1
)
echo.
echo === VIDEO STUDIO GENERATOR ===
echo Checking dependencies...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo ERROR: Failed to install dependencies.
  pause
  exit /b 1
)
%PY% server.py
pause
