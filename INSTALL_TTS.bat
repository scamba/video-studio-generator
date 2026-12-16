@echo off
setlocal
cd /d "%~dp0"
title VSG - Install voiceover generator
if not defined PY (
  where py >nul 2>nul && set "PY=py"
)
if not defined PY (
  where python >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo ERROR: Python 3 was not found.
  if /i not "%~1"=="nopause" pause
  exit /b 1
)
%PY% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo ERROR: The voiceover generator requires Python 3.10, 3.11 or 3.12.
  echo VSG keeps working normally without it.
  if /i not "%~1"=="nopause" pause
  exit /b 1
)
if exist ".tts_skip" del ".tts_skip"
echo.
echo === VSG: voiceover generator (Kokoro-82M) ===
echo Installing Python packages ^(roughly 1-2 GB, estimate; Internet required^)...
%PY% -m pip install -r requirements-tts.txt
if errorlevel 1 (
  echo.
  echo ERROR: Failed to install the voiceover generator. VSG keeps working without it.
  if /i not "%~1"=="nopause" pause
  exit /b 1
)
echo.
echo Done. The voice model ^(about 330 MB^) is NOT downloaded yet:
echo open VSG and press "Download voice model" in the voiceover generator section.
if /i not "%~1"=="nopause" pause
exit /b 0
