@echo off
setlocal
cd /d "%~dp0"
py -3 operator_server.py --pair
echo.
pause
endlocal
