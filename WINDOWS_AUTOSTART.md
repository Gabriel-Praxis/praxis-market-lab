# Start the paper monitor after a Windows restart

This setup starts the **read-only account monitor** after boot, including
before anyone signs into Windows. It does not add automated trading. Prepared
November 29, 2026. Installation and a real reboot test are still required on
the user's computer; publishing the package does not install it.

Three parts must persist: Windows starts Python through Task Scheduler;
Windows DPAPI protects the saved paper credentials for the same Windows user;
Tailscale unattended mode keeps the private network available at the sign-in
screen. The existing private Serve proxy remains on local port 8765.

## Quick installation with v5

The included `install_windows_startup.cmd` performs preparation, task import
and the Tailscale unattended setting. Run it locally as your own Windows user
with administrator access. This assistant cannot operate your personal PC.

1. Download and extract the v5 ZIP linked below into a permanent folder.
2. Right-click `install_windows_startup.cmd` and choose **Run as administrator**.
3. Enter the paper key and secret into the Python hidden prompts. After the
   account check and encryption succeed, **Windows Schtasks.exe** prompts for
   your **Windows account password**, not a PIN or an Alpaca secret. The
   installer passes only the literal `*` password-prompt marker; it does not
   receive the account password or put it in a command line or a file.
4. When the installer pauses, stop the old dashboard PowerShell process with
   **Ctrl+C**, then return to the installer and press a key to start the task.
5. Verify the connected phone dashboard and then perform the real reboot test
   in section 6. Setup is incomplete until that test passes.

The installer refuses to overwrite an existing task with the same name and
stops on failed preparation, registration, unattended configuration or task
start. It reports partial completion when a later step fails. It does not
reboot the PC, change sleep settings, enable public sharing, or turn on trading.
If a task already exists, use the manual review/update instructions below.
The native Windows command is documented at
https://learn.microsoft.com/en-us/windows/win32/taskschd/schtasks.

The steps below remain an alternative for manual setup and troubleshooting.

## Requirements

- Python and Tailscale are already installed on the personal Windows computer.
- Perform preparation and task registration as the Windows account that will
  run the monitor. Administrator access is needed to register a boot task.
- You need that account's actual Windows password for Task Scheduler's native
  dialog. A Windows Hello PIN is not the account password. Do not send either
  the Windows password or paper API credentials to chat.
- If you only have a PIN or use a passwordless account, pause before importing
  the boot task. The simpler fallback is a task that runs when you sign in,
  which does not provide availability while the PC is at the sign-in screen.

## 1. Download the complete package on Windows

Download and extract:

https://gabriel-praxis.github.io/praxis-market-lab/Praxis_Paper_Dashboard_Windows_v5.zip

Put it in a permanent folder rather than a temporary ZIP preview. The existing
manual installation can continue running during preparation. For download and extraction, open PowerShell and paste:

```powershell
& {
    $ErrorActionPreference = 'Stop'
    $praxisStartup = Join-Path $env:LOCALAPPDATA 'PraxisMarketLab\paper-monitor-v5'
    New-Item -ItemType Directory -Path $praxisStartup -Force | Out-Null
    $praxisArchive = Join-Path $praxisStartup 'dashboard-v5.zip'
    Invoke-WebRequest -UseBasicParsing -Uri 'https://gabriel-praxis.github.io/praxis-market-lab/Praxis_Paper_Dashboard_Windows_v5.zip' -OutFile $praxisArchive
    Expand-Archive -LiteralPath $praxisArchive -DestinationPath $praxisStartup -Force
    py -3 (Join-Path $praxisStartup 'Praxis_Paper_Dashboard\windows_autostart.py') --prepare
}
```

This downloads and runs the project's preparation tool; it does not register
a task, change Tailscale settings, restart the PC or alter sleep settings.
The ZIP's hash is provided separately at
https://gabriel-praxis.github.io/praxis-market-lab/Praxis_Paper_Dashboard_Windows_v5.zip.sha256
because a package cannot contain its own final hash. Existing `paper_private` contents
are not part of the ZIP.

## 2. Enter paper credentials locally once

The preparation tool prompts for paper API key and secret with hidden input,
verifies the account/clock/positions/open orders, encrypts the credentials
using Windows **current-user DPAPI**, and verifies a real encryption/decryption
round trip. No plaintext credential file is written. Its private directory is
`paper_private` beside the extracted program.

If authentication fails, the tool reports a sanitized error and does not
replace the credential store. If successful, it prints the full path of:

`paper_private\Praxis_Paper_Monitor_Boot.xml`

At this point the task is only **prepared**. Windows has not registered or
started it. Do not move the program folder afterward: the task uses absolute
paths to Python, the launcher and the working directory.

Other programs running as the same Windows account can use that account's
DPAPI access. Use separate Windows accounts for family members. This setup
does not enable automatic Windows login, store an account password in a script,
or change the private site into a public site.

## 3. Import the prepared task in Windows Task Scheduler

1. Open Start, search **Task Scheduler**, right-click it, and select **Run as administrator**.
2. Select **Task Scheduler Library**, then **Import Task** in the Actions panel.
3. Select the XML path printed by preparation. It is inside the v5 program's
   `paper_private` folder. You may need to paste that path into the file picker.
4. Name the task **Praxis Paper Monitor**. Keep its Windows user account as
   the same user that prepared the credential store.
5. On **General**, verify **Run whether user is logged on or not** is selected.
   Keep **Do not store password** unchecked: that option uses S4U, which lacks
   the network/encrypted-file access this monitor needs. **Run with highest
   privileges** is not needed for the monitor.
6. Review the imported settings, then save. Enter the Windows account password
   **only into the native Windows credential dialog**. The Python tool never
   asks for it. If you cannot authenticate that account here, the boot task is
   not installed successfully; use the sign-in fallback described below.

The XML includes a startup trigger with a 45-second delay, no three-day
execution cutoff, no requirement to run only on AC power, restart-on-failure
every minute up to 999 attempts, and an ignore-new-instances policy. Failed
API polling stays in the running monitor and retries normally. These settings
do not prevent Windows from sleeping or guarantee availability through outages.

## 4. Keep Tailscale connected before Windows sign-in

On Windows, right-click the Tailscale tray icon, open **Preferences**, select
**Run unattended**, and approve the app's prompt. Confirm that this setting
has a check mark. It makes your current Tailscale profile persist after sign-out
and reboot. Other Windows users cannot switch its profile while your
unattended mode owns the configuration.

The private `tailscale serve --bg` proxy already configured for port 8765
resumes after restart; it does not itself start Python. Keep using **Serve**.
No Funnel, public port forwarding, or new public URL is needed.

Tailscale device authentication can eventually expire and require you to sign
in again. This installer does not change device key expiry or access rules.

## 5. Hand over from the manual process and verify before reboot

1. Press **Ctrl+C** in the old PowerShell window running the manual dashboard
   to free port 8765. Leave the Tailscale service connected.
2. In Task Scheduler, select **Praxis Paper Monitor**, right-click, and choose **Run**.
3. Refresh the existing private dashboard tab on the phone, with Tailscale
   connected. Look for **Paper account connected — read-only**, and verify
   that the last successful check advances. A task showing Running alone does
   not prove successful API authentication.
4. If the task fails, check **Last Run Result** and task History. Do not paste
   the encrypted credential file or any credentials into chat. A result of
   0x41301 means the task is currently running, not a terminal failure.

When the task runs in the background, no PowerShell window needs to remain
open. This happens only after the task has actually been registered and tested.

## 6. Test a real restart

Once the task works manually, restart Windows. Do not sign into the PC yet.
Wait roughly 1–2 minutes for Windows, Tailscale and the delayed task to start.
On the phone over cellular, keep Tailscale connected and refresh the private
dashboard. Confirm the broker connection and advancing timestamps.

That is the test that establishes unattended restart for this PC. An open
browser page from before reboot is not evidence of a new successful check.
Do not count boot recovery as verified until this test passes.

For access throughout the day, review Windows power settings so that the PC
does not automatically sleep while plugged in. The computer must be powered
on, awake and online. A PC that stays shut down cannot serve the dashboard;
automatic restart after a reboot does not power on an off PC.

## Sign-in fallback, changes and removal

If boot-password registration is unavailable, review the task in Task
Scheduler and choose **Run only when user is logged on**, remove the startup
trigger and add **At log on** for your account. That version starts only after
you sign into Windows and does not provide the boot-before-login behavior.

If your Windows account password changes, update the stored task credentials
in Task Scheduler. If API keys change, stop the scheduled task, run preparation
again as the same user to verify and replace the encrypted paper keys, and
start the task. Updating the task's password and updating paper API keys are
different operations.

To stop automatic startup, disable **Praxis Paper Monitor** in Task Scheduler;
to stop the current process, choose **End**. To remove it, delete that task and
delete the local `.dpapi` credential store if no longer needed. Turning off
Tailscale unattended mode is a separate setting. Do not delete historical
research data or other tasks.

## Verification limits and sources

The package has 39 passing account/dashboard/diagnostic/startup checks in the
development environment. One additional real DPAPI test is Windows-only and
is skipped there. Native Windows encryption, task import, before-login launch
and reboot recovery require local verification. Preparation performs the real
DPAPI round trip; the reboot test above verifies the rest. No automated trading
or actual paper orders have been introduced.

- DPAPI encryption: https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata
- DPAPI decryption: https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptunprotectdata
- Password/S4U logon: https://learn.microsoft.com/en-us/windows/win32/taskschd/principal-logontype
- Boot trigger: https://learn.microsoft.com/en-us/windows/win32/taskschd/taskschedulerschema-boottrigger-triggergroup-element
- Unattended Tailscale: https://tailscale.com/docs/how-to/run-unattended
- Serve background behavior: https://tailscale.com/docs/reference/tailscale-cli/serve
