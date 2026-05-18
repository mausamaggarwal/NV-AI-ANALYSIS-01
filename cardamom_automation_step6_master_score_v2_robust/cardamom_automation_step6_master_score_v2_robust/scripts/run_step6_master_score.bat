@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0.."

echo =====================================================
echo NV Cardamom Market Intelligence - Step 6 Master Score
echo =====================================================
echo.

set PY_CMD=
for %%C in ("py -3.14" "py -3.13" "py -3.12" "py -3.11" "py -3.10" "py -3.9" "py -3" "python" "python3") do (
  if not defined PY_CMD (
    %%~C --version >nul 2>&1
    if !errorlevel! equ 0 set PY_CMD=%%~C
  )
)

if not defined PY_CMD (
  echo ERROR: Python was not found.
  echo Install Python from python.org and tick: Add python.exe to PATH.
  pause
  exit /b 1
)

echo Python detected using: %PY_CMD%
echo Running master score combiner...
%PY_CMD% src\master_score_combiner.py

if errorlevel 1 (
  echo.
  echo ERROR: Step 6 failed. Check outputs\step6_errors.csv
  pause
  exit /b 1
)

echo.
echo Step 6 complete. Check the outputs folder:
echo - outputs\master_market_summary.json
echo - outputs\master_daily_report.md
echo - outputs\module_score_breakdown.csv
echo - outputs\trend_driver_table.csv
echo.
pause
