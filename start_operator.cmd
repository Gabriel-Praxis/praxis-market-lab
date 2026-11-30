@echo off
setlocal
cd /d "%~dp0"
py -3 operator_server.py --run
echo.
echo The paper operator stopped. Keep this window open to read any setup message.
pause
endlocal
