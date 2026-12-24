@echo off
setlocal
set "ROOT=%~dp0"
set "PY=%ROOT%env\python\python.exe"

if /I "%~1"=="init" goto do_init
if not exist "%PY%" goto missing_py

"%PY%" -X utf8 -B "%ROOT%sa.py" %*
exit /b %ERRORLEVEL%

:do_init
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%ROOT%setup.ps1" -Install
exit /b %ERRORLEVEL%

:missing_py
echo [SA] Portable Python not found: %PY%
if not "%~1"=="" goto missing_hint
set /p "DO_INIT=Run setup.ps1 -Install now? [Y/N]: "
if /I "%DO_INIT%"=="Y" goto do_init

:missing_hint
echo Run setup first: powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%ROOT%setup.ps1" -Install
exit /b 1
