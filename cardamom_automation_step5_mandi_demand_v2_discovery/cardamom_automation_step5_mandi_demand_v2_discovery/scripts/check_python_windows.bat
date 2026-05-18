@echo off
echo Checking Python commands...
for %%C in ("py -3.14" "py -3.13" "py -3.12" "py -3.11" "py -3.10" "py -3.9" "py -3" "python" "python3") do (
    echo Testing %%~C
    %%~C --version
)
pause
