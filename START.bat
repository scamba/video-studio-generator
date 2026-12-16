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

rem --- Optional voiceover generator (AI text-to-speech) ---
%PY% -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" >nul 2>nul
if errorlevel 1 (
  echo [TTS] Voiceover generator unavailable: it needs Python 3.10-3.12. VSG works normally without it.
  goto start_server
)
%PY% -c "import importlib.util as u,sys; sys.exit(0 if all(u.find_spec(m) for m in ('kokoro','torch','misaki','espeakng_loader','phonemizer')) else 1)" >nul 2>nul
if not errorlevel 1 goto start_server
if exist ".tts_skip" (
  echo [TTS] Voiceover generator not installed. Run INSTALL_TTS.bat if you want it.
  goto start_server
)
echo.
echo [TTS] The optional voiceover generator ^(AI text-to-speech^) is not installed.
echo       Installing it downloads about 1-2 GB of Python packages ^(estimate^).
choice /c YNL /t 20 /d L /m "Install now (Y), never ask again (N), ask me later (L)"
if errorlevel 3 goto start_server
if errorlevel 2 (
  echo skip>".tts_skip"
  goto start_server
)
call INSTALL_TTS.bat nopause

:start_server
%PY% server.py
pause
