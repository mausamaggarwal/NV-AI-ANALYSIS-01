@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0\.."

echo =====================================================
echo NV Cardamom Market Intelligence - Step 5 Mandi Demand v2
echo =====================================================
echo.

set "PY_CMD="
for %%C in ("py -3.14" "py -3.13" "py -3.12" "py -3.11" "py -3.10" "py -3.9" "py -3" "python" "python3") do (
    if not defined PY_CMD (
        %%~C --version >nul 2>&1
        if !errorlevel! EQU 0 set "PY_CMD=%%~C"
    )
)

if not defined PY_CMD (
    echo ERROR: Python was not found.
    echo Run scripts\check_python_windows.bat to check available Python commands.
    pause
    exit /b 1
)

echo Python detected using: %PY_CMD%
echo.

if not exist .venv (
    echo Creating virtual environment...
    %PY_CMD% -m venv .venv
    if errorlevel 1 (
        echo ERROR: Could not create virtual environment.
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo Installing/updating required packages...
python -m pip install --upgrade pip
python -m pip install --only-binary=:all: -r requirements.txt
if errorlevel 1 (
    echo ERROR: Package installation failed.
    echo Check internet connection / proxy / firewall.
    pause
    exit /b 1
)

echo.
echo Running Step 5 v2 mandi demand discovery fetcher...
python scripts\run_step5_mandi_demand.py
if errorlevel 1 (
    echo ERROR: Script failed. Check outputs\step5_fatal_error.txt if present.
    pause
    exit /b 1
)

echo.
echo Done. Check the outputs folder.
pause
