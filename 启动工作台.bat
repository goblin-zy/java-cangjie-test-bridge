@echo off
setlocal
call "%~dp0repo\ui\start_ui.bat" %*
exit /b %ERRORLEVEL%
