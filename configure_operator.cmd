@echo off
setlocal
cd /d "%~dp0"
echo Run this from your own normal Windows profile, not another administrator account.
py -3 operator_server.py --configure
echo.
echo Configuration finished or stopped. No task was registered and orders remain disabled.
pause
endlocal
