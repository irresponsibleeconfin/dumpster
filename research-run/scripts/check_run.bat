@echo off
setlocal
title Number check of a research run

rem --- find Python 3 (the same way as Update US Trade.bat) -----------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (where python >nul 2>nul && set "PY=python")
if not defined PY (where python3 >nul 2>nul && set "PY=python3")
if not defined PY (
  echo Python 3 was not found on this computer.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
  echo.
  pause
  exit /b 1
)

rem --- the run folder: dropped on this file, or typed in -------------------
set "RUN=%~1"
if not defined RUN set /p "RUN=Drag the run folder into this window and press Enter: "
if not defined RUN (
  echo No folder was given.
  pause
  exit /b 1
)
set "RUN=%RUN:"=%"
if "%RUN:~-1%"=="\" set "RUN=%RUN:~0,-1%"

rem --- check it, and open the report in Notepad ----------------------------
%PY% "%~dp0check_run.py" "%RUN%" --plant 120 --open
echo.
pause
