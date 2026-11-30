# Windows computer + private phone access

Prepared November 29, 2026. This package is a **read-only paper-account monitor**.
It does not run strategies, learn continuously, submit orders or start the
reserved prospective experiment. The historical project has not established
a profitable edge.

## What runs where

| Part | Location | Purpose |
| --- | --- | --- |
| Paper monitor | Your Windows computer | Reads Alpaca account status, clock, position count and open-order count every 60 seconds |
| Private HTTPS access | Tailscale Serve on Windows | Proxies the local monitor to devices allowed by your Tailscale access rules |
| Phone dashboard | Safari with Tailscale connected | Displays status; it has no trading or remote-control buttons |
| Public project website | GitHub Pages | Historical research, reports and software downloads |

The Python listener binds only to `127.0.0.1`. Remote access depends on Tailscale;
the application has no separate login. Use your own personal Tailscale network.
Other users/devices allowed by its access policy can also reach the monitor.
Keep this service private: use **Serve**, not the public-sharing **Funnel** command.

## 1. Download and extract

Download this small package:

https://gabriel-praxis.github.io/praxis-market-lab/Praxis_Paper_Dashboard_Windows_v5.zip

In File Explorer, use **Extract All**. Open the extracted folder containing
`paper_dashboard.py`, `alpaca_paper_check.py`, the HTML/CSS/JavaScript files and
this guide. Do not launch from inside the ZIP.

Python 3 is required. The monitor needs **no pip packages**. The research
archives' scientific requirements are separate and are not needed here.
In PowerShell, `py --version` should show Python 3. To open PowerShell in this
folder, enter `powershell` in File Explorer's address bar and press Enter.

## 2. Test the local page without credentials

Run:

```powershell
py -3 paper_dashboard.py --demo
```

Leave that PowerShell window open. On the same computer, open:

http://127.0.0.1:8765/

The page must say **DEMO — no broker account connected**. Its zero counts are
a fixture; no broker requests are made. This only tests the dashboard software.

## 3. Connect the phone privately

Install Tailscale on Windows and on your iPhone. Sign into the **same personal
account** on both and connect both devices. On iPhone, accept the VPN
configuration when prompted. Official installation instructions:

- https://tailscale.com/docs/install/windows
- https://tailscale.com/docs/install/ios

On Windows, open a **second** PowerShell window using **Run as administrator**.
Check existing settings before changing them:

```powershell
tailscale serve status
```

If it already shows a different application on HTTPS port 443, keep that
configuration and resolve the port choice before continuing. Otherwise run:

```powershell
tailscale serve --bg http://127.0.0.1:8765
```

Follow the Tailscale consent link if prompted to enable HTTPS. This issues an
HTTPS certificate for the device name; certificate transparency can disclose
that hostname, so avoid sensitive information in device names.

If `tailscale` is not recognized, reopen PowerShell after installation, or use:

```powershell
& "$env:ProgramFiles\Tailscale\tailscale.exe" serve --bg http://127.0.0.1:8765
```

Copy the **actual HTTPS address printed by Tailscale**. It will resemble
`https://your-pc.your-tailnet.ts.net`; the sample is not your address.
Do not use `127.0.0.1` on your phone because it refers to the phone itself.

With Tailscale connected on the phone, open that HTTPS address in Safari.
You should see the same labeled demo. Test with phone Wi-Fi off and cellular
data on to verify access away from your home network. Then disconnect
Tailscale on the phone and refresh: a new request should fail. Reconnect it.
An already displayed browser page may remain visible; a fresh response is
what tests access. Keep a bookmark or add it to the Home Screen if desired.

## 4. Verify the real paper-account connection

In the first PowerShell window, press **Ctrl+C** to stop demo mode. Then:

```powershell
py -3 paper_dashboard.py --prompt
```

In Alpaca, verify the dashboard is explicitly **Paper Trading**, then generate
paper API credentials. Enter the key and secret **only into the two hidden
local terminal prompts**. Nothing appears while typing or pasting; press
Enter after each. Never put credentials into chat, screenshots, GitHub,
browser URLs or the public website. They stay in process memory and are not
saved by this program. Use no live credentials for this setup.

Once all four paper API reads succeed, the local and phone pages will say
**Paper account connected — read-only**. Allow up to roughly 80 seconds for
an initial sequence of four requests before diagnosing a slow connection.
A closed market is normal outside trading hours. `ACTIVE` account status does
not imply that a strategy is running or that trading restrictions are absent.

Double-clicking `start_dashboard.cmd` performs the same prompted start.
Credentials must be entered again after a restart. The 60-second polling is
in memory: this version does not write a durable research/trading ledger.
Account balances, account identifiers, holdings detail and API keys are not
included in the dashboard response.

## 5. Keep it available and stop it deliberately

The Windows computer must stay powered on, awake and connected to the
internet, with Python running. Keep the Python window open; closing it stops
monitoring. Review Windows power/sleep settings while plugged in. Closing a
laptop lid can sleep it. An outage means no new monitoring during the outage.
Tailscale cannot make a sleeping computer run this program.

Tailscale `--bg` keeps the **proxy** configured across reboots. It does not
restart Python, restore its in-memory credentials or run any trading code.
For encrypted saved credentials and an importable Windows boot task, follow
[WINDOWS_AUTOSTART.md](WINDOWS_AUTOSTART.md). This requires local preparation,
task registration and a real reboot test; downloading software alone does not enable it.

To stop the monitor: **Ctrl+C** in its PowerShell window. To disable this
HTTPS proxy, in Administrator PowerShell run:

```powershell
tailscale serve --https=443 off
```

That disables the port's configuration. If you later share other apps on
that same port, review `tailscale serve status` before disabling it.

## Diagnose a failed paper check (v3)

A running dashboard does not prove that Alpaca authenticated the requests.
The original monitor replaced every failure with one generic message. The v3
monitor displays a safe fixed error category. Its one-shot diagnostic also
works alongside the v1/v2 probe without changing the running monitor:

```powershell
py -3 paper_diagnose.py
```

Enter both credentials into the hidden local prompts. The tool makes only the
existing fixed GET requests. Its output distinguishes an HTTP rejection,
network failure, inactive account, invalid response or malformed local input.
It omits keys, raw exceptions, account identifiers and balances. Report the
safe error code, HTTP status and failed resource; do not send credentials.
An HTTP 401 identifies rejected authentication, not which credential is wrong.
Verify a matching current pair from Paper Trading. Paper and live accounts
have different credentials: https://docs.alpaca.markets/us/docs/authentication.
The provider status page is https://status.alpaca.markets/.

## Link-opening correction in v2

The original monitor rejected all requests labeled cross-site, including a
normal click from another app into the static landing page. Version 2 allows
that landing-page navigation and continues to reject cross-site account API,
asset and frame requests. Three additional HTTP regression tests cover this.
The header meanings follow https://www.w3.org/TR/fetch-metadata/.

An already running v1 monitor will not update itself when GitHub changes.
Download and extract the v2 package, stop the old Python process with Ctrl+C,
and start the new package's demo or prompted monitor. The private Serve proxy
can continue pointing at the same local port. Until updating, paste the URL
directly into Safari's address bar rather than opening it from another app.

## Checks and limits

```powershell
py -3 -m unittest test_alpaca_paper_check test_paper_dashboard test_paper_diagnose -v
```

Software tests use mocks, a demo fixture and a loopback HTTP server. They do
not establish Windows installation, authenticated broker access or phone
connectivity. Those require the checks on your own devices above. Network
failures revoke the green connection state, and last-success times remain
visible. Browser failures mark the dashboard unavailable. The monitor cannot
measure profit, run a data collector or replace the missing trading worker.

Official references checked for this setup:

- Private Serve and access rules: https://tailscale.com/docs/features/tailscale-serve
- CLI syntax/background/disable: https://tailscale.com/docs/reference/tailscale-cli/serve
- Certificate privacy: https://tailscale.com/docs/how-to/set-up-https-certificates
- Personal plan: https://tailscale.com/pricing
- Paper endpoint and simulation: https://docs.alpaca.markets/us/docs/paper-trading

Next engineering work after connection: an order-intent ledger, duplicate
prevention, reconciliation, failure recovery and risk limits, tested before
any unattended paper orders. Phone controls require a separate authenticated,
audited design; this monitor offers status only.
