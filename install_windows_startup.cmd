@echo off
setlocal
cd /d "%~dp0"
echo Praxis read-only paper monitor startup installer
echo This saves encrypted paper keys, registers a boot task, and enables private Tailscale unattended mode.
echo No trading orders are enabled. Windows will request your account password locally.
echo.

powershell.exe -NoProfile -Command "if (-not ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { exit 1 }"
if errorlevel 1 goto need_admin

schtasks.exe /Query /TN "Praxis Paper Monitor" >nul 2>&1
if not errorlevel 1 goto task_exists

if not exist "%ProgramFiles%\Tailscale\tailscale.exe" goto missing_tailscale

py -3 windows_autostart.py --prepare
if errorlevel 1 goto preparation_failed

echo.
echo The next password prompt comes from Windows Schtasks.exe.
echo Enter the actual Windows account password, not a PIN or an Alpaca API secret.
echo The installer does not receive or store that password in a file or command argument.
schtasks.exe /Create /TN "Praxis Paper Monitor" /XML "%~dp0paper_private\Praxis_Paper_Monitor_Boot.xml" /RP *
if errorlevel 1 goto registration_failed

"%ProgramFiles%\Tailscale\tailscale.exe" set --unattended=true
if errorlevel 1 goto unattended_failed

echo.
echo Task registration succeeded and Tailscale unattended mode was requested successfully.
echo Before starting the task, stop the OLD dashboard PowerShell window with Ctrl+C.
echo Then return here and press any key. Leave this installer window open until then.
pause

schtasks.exe /Run /TN "Praxis Paper Monitor"
if errorlevel 1 goto start_failed

echo.
echo Windows accepted the task start request. This is not yet proof of an authenticated dashboard.
echo Refresh the phone dashboard and confirm Paper account connected and advancing timestamps.
echo Then test a real Windows restart without signing in, as described in WINDOWS_AUTOSTART.md.
echo Keep the computer powered on, awake and online for remote access.
pause
exit /b 0

:need_admin
echo Open this file with right-click, Run as administrator, using your own Windows account.
goto failed

:task_exists
echo A task named Praxis Paper Monitor already exists. Nothing was overwritten.
echo Review it in Task Scheduler or use the manual guide before updating this installation.
goto failed

:missing_tailscale
echo Tailscale was not found in its standard Program Files folder. Use the manual guide.
goto failed

:preparation_failed
echo Credential preparation failed. The boot task was not created.
goto failed

:registration_failed
echo Windows did not register the boot task. Check the local Windows account password and permissions.
echo Your encrypted paper credential file may already exist; no automatic task was enabled by this step.
goto failed

:unattended_failed
echo The task was registered, but Tailscale unattended configuration failed.
echo Enable Preferences, Run unattended in Tailscale before relying on remote boot access.
echo The installer has not requested a task start. Follow WINDOWS_AUTOSTART.md to finish.
goto failed

:start_failed
echo The task was registered, but Windows did not accept the start request. Check Task Scheduler.
goto failed

:failed
echo Setup is incomplete. No reboot recovery has been verified.
pause
exit /b 1
