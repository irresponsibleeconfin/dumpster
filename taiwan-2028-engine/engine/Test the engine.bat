@echo off
setlocal
cd /d "%~dp0"
title Taiwan 2028 - test on made-up polls
chcp 65001 >nul
set PYTHONUTF8=1

rem --- find Python 3 -------------------------------------------------------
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

rem --- make sure the packages the engine needs are installed ---------------
%PY% -c "import numpy, pandas, openpyxl" >nul 2>nul
if errorlevel 1 (
  echo Installing the Python packages the engine needs: numpy, pandas, openpyxl ...
  %PY% -m pip install --user numpy pandas openpyxl
  echo.
)

rem --- run it --------------------------------------------------------------
%PY% tw2028_engine.py --inputs test_inputs --results results_test
echo.
pause
