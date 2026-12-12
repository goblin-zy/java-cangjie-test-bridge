@echo off
setlocal
chcp 65001 >nul
title Java -^> Cangjie Migration Console

set "SCRIPT_DIR=%~dp0"
echo Starting Java -^> Cangjie Migration Console...
echo Close this window or press Ctrl+C to stop the server.
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%start_ui.ps1" %*
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [ERROR] Console exited with code %EXIT_CODE%.
    pause
)
exit /b %EXIT_CODE%
