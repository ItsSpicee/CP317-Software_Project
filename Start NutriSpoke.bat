@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Application\scripts\start.ps1"
if errorlevel 1 (
    echo.
    echo NutriSpoke could not start. See the message above.
    pause
    exit /b 1
)
pause
