@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0setup.ps1"
set "rc=%errorlevel%"
pause
exit /b %rc%
