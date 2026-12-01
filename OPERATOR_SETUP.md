# Praxis paper operator — Windows and phone

This is a separate build from the connected read-only monitor. Installation
and a successful running connection must be verified separately. The public preview is a fixture, not your
account. The existing monitor and Tailscale connection are left in place.

## What you can use from your phone

After one local installation: inspect fresh worker evidence, choose one
execution schedule while the account is flat, check/reconcile, pause new
orders, arm virtual-money paper orders, and request cancellation of this
worker's own orders. Windows must be awake, online and running the worker.
You cannot remotely power on a shut-down PC through this dashboard.

## 1. Install as your normal Windows user

Download [Praxis_Paper_Operator_Windows_v3_1.zip](Praxis_Paper_Operator_Windows_v3_1.zip)
and extract the complete folder. Use your normal account, not a different
administrator account. Keep the previous monitor folder intact as a rollback.
The package uses only Python's standard library; do not install Python packages.

Open PowerShell **in the extracted `Praxis_Paper_Operator` folder**. First run:

```powershell
py -3 -m unittest test_operator_setup test_operator test_operator_hardening test_trial_scorecard test_news_research test_execution_core test_windows_autostart test_paper_dashboard test_paper_diagnose test_alpaca_paper_check -q
```

Then prepare the local protected configuration:

```powershell
py -3 .\operator_server.py --configure
```

Enter the **paper** API key and secret into the hidden prompts. Nothing appears
while typing or pasting. Never send them here. For the Tailscale hostname,
copy only your computer's `.ts.net` hostname from your existing private URL,
without `https://`, a slash, or a port. This checks paper account reads,
protects credentials and a new control token with Windows current-user DPAPI,
then prepares a boot-task XML. It does not register a task or enable orders.
IEX quotes and completed history must separately pass the running worker's
checks before orders. A bad quote no longer blocks saving the protected setup.
Read [the v3.1 fix](OPERATOR_SETUP_FIX_V3_1.md) if upgrading an existing folder.

Encrypted configuration, SQLite journals and research state stay inside
`operator_private` in this folder. Keep that directory private. API keys are
decrypted in the running Python process; DPAPI does not protect against a
compromised or already authorized Windows session.

## 2. Start shadow research and verify your phone

Stop the old monitor with **Ctrl+C** in its own PowerShell window, releasing
port 8765. Start the new service:

```powershell
py -3 .\operator_server.py --run
```

Leave that window open. The existing Tailscale Serve proxy already points at
the same port. On the computer open `http://127.0.0.1:8765/`; on your phone,
open your existing private Tailscale HTTPS address. Tailscale must be connected.

In a **second** PowerShell window in the same extracted folder, run:

```powershell
py -3 .\operator_server.py --pair
```

Enter the displayed **control token** into the private page's Pair this phone
field. This is not an API key. Keep it private. It is stored in that browser
tab's session storage and must be entered again when the session ends.
Re-running `--configure` rotates it; stop/restart the service afterward.

The local public-news reader starts independently and needs no broker keys.
Use `--no-news` with `--run` to disable it. The paired page also links to
GitHub-hosted public-news summaries that can run while Windows is off.

Wait for fresh account/data evidence. The page should say paper checks
succeeded, feed IEX, new orders disabled, and show observations across the
research schedules. On the first run there are **zero matured future labels**.
Do not interpret research rewards or preview counts as account profit.

## Diagnose and share evidence without keys

In the configured operator folder, this one-shot command performs only reads:

```powershell
py -3 .\operator_server.py --diagnose
```

It reports paper-account access separately from IEX quotes and completed
history for SPY, QQQ and IWM. It does not start a worker or submit orders.
On the paired private page, **Download redacted status** exports the latest
worker checks, observation/label dates and order states. Keys, phone tokens,
account identifiers, balances and Windows paths are omitted.

V2 controls other than pause expire after 30 seconds in the queue. Pause
invalidates previous arm requests immediately, including when the queue is
full. An expired/refused command does not establish a broker action. Check
fresh worker evidence before retrying; never blindly resend an order.

For v3 accounting, frozen comparisons, news and upgrade instructions, read
[OPERATOR_V3_CHANGES.md](OPERATOR_V3_CHANGES.md). Preserve all private state.

For an operator-v1 upgrade, read [OPERATOR_V2_CHANGES.md](OPERATOR_V2_CHANGES.md)
first. Preserve the complete private directory and every unresolved order.
Older learning records are retained, and ambiguous time bases are excluded.

## 3. Enable only a bounded paper engineering experiment

Use a dedicated paper account with no manual positions or open orders. Do not
mix unrelated strategies in the account: this worker verifies that positions
match its own cumulative fill journal.

After the shadow connection and data checks work, stop the service with
Ctrl+C and restart it locally with the explicit capability:

```powershell
py -3 .\operator_server.py --run --paper-orders
```

It still starts **disarmed**. On the paired phone, select one schedule/symbol
while flat, then use **Arm paper orders** and accept its paper-only prompt.
Arming lasts up to eight hours and ends at restart, an evidence failure,
staleness or a review latch. Renew it deliberately when needed. This version
does not promise unattended trading across restarts or multiple days.

At most one execution profile operates, across SPY, QQQ or IWM. The fixed rule
targets at most $900 of the selected ETF when the previous completed session's
close is above its 200-session average, otherwise cash. It checks at the first
eligible armed market session in the current period: daily, weekly, monthly,
quarterly, yearly or a two-calendar-year period. It never catches up missed
periods. Intraday breakout observations **cannot submit orders**.

Orders are whole-share limit DAY orders, regular hours only, after 09:35 and
at least ten minutes before the broker's next close. The IEX ask sets buy
limits and bid sets sell limits. Quotes must pass freshness/spread checks.
A limit order may never fill. Do not expect the same fills as the historical
study, consolidated SIP data, or a real-money broker.

## 4. Automatic reopening after family restarts

Your previous `Praxis Paper Monitor` task was not found. Boot recovery is
still **unverified**. The new `--configure` writes this file locally:

`operator_private\Praxis_Paper_Operator_Boot.xml`

Have your parent/administrator open Windows Task Scheduler, choose **Import
Task**, inspect this XML, and register a task named **Praxis Paper Operator**.
The task must run as **your normal Windows account and its SID**, even when
a parent supplies administrator authorization from a different account.
Use **Run whether user is logged on or not** and store that task user's
Windows account password in the native Windows dialog. A PIN is not that
password. Do not send a password to chat, put it in a command, or run the
entire configuration process under the parent's Windows profile.

The imported action starts shadow mode with `--run`, without the paper-order
capability. If your parent approves that capability, they can review and add
`--paper-orders` to the action. Every boot still requires deliberate phone
arming before any new order. This separation is intentional.

Your parent should also review Tailscale's supported unattended setting for
the correct Windows/Tailscale profile. Tailscale Serve being configured does
not itself prove before-login access. Follow [the existing boot guide](WINDOWS_AUTOSTART.md)
for the native task settings and Tailscale documentation. Do not bypass family
restrictions, auto-login, or run this service as SYSTEM.

Test in order: start the task manually; verify a fresh private phone check;
restart Windows; verify from the phone before normal-user login; confirm the
task's last result and fresh timestamps. Until that succeeds, keep using a
manual session. If the account password or administrator approval is not
available, before-login startup remains blocked.

## Troubleshooting and rollback

| Evidence | Action |
| --- | --- |
| `HTTP_401` | Reconfigure locally with the correct paper credentials. |
| `HTTP_403` | Check the provider's account/data permissions. Never switch silently to another feed. |
| `HTTP_429` | Leave orders paused and wait for provider limits to clear. |
| Clock-skew or offset error | Correct Windows time/timezone; the worker requires a valid broker clock. |
| Missing completed sessions / IEX quote error | The page may open while market data remains unavailable. Stay in shadow mode. Resolve the data gap or entitlement; do not invent missing bars. |
| Worker stopped / no fresh status | Check the local process, task result, network and port conflict. |
| Unknown submission | Check the paper broker dashboard and reconcile by client ID. Do not retry an order or erase its journal. Contact the provider if acceptance cannot be resolved. |
| Fractional residue / evidence review latch | Keep disarmed; inspect actual fills and positions at the paper broker. This whole-share build cannot automatically flatten a fractional remainder. |
| Corrected prices / missing long history | Research stops updating weights; preserve the evidence and review the data basis before a new experiment. |

**Pause new orders** is immediate at the local gate, but cannot undo an HTTP
request already in flight, close positions, or cancel a broker order.
**Request own-order cancel** requires the local paper capability and may be
uncertain. Confirm the later broker state; a partial fill remains a position.
No phone control can clear an evidence-review latch or delete trade history.

To roll back, stop the operator and restart the previous read-only monitor
from its original folder with `--prompt`. Preserve `operator_private` and any
broker positions/orders; reverting the screen does not change the account.

## Verification boundaries

The development checks use mocked broker/data responses and a real local HTTP
listener. Linux checks do not prove native Windows DPAPI; the separate Windows CI job
checks its native round trip. Neither CI job proves account permissions,
authenticated order submission, real quote latency, a successful reboot, or
profitability. No new worker has been installed on your PC by this build.
Paper testing uses virtual money; no live endpoint exists in this adapter.

Primary implementation references, checked November 30, 2026:

- [Alpaca order handling and client IDs](https://docs.alpaca.markets/us/docs/working-with-orders)
- [Paper order API](https://docs.alpaca.markets/us/reference/postorder)
- [Historical bars](https://docs.alpaca.markets/us/reference/stockbarsingle-1)
- [Latest quotes](https://docs.alpaca.markets/us/reference/stocklatestquotes-1)
- [US market calendar](https://docs.alpaca.markets/us/reference/legacycalendar)
- [IEX versus SIP](https://docs.alpaca.markets/us/docs/historical-stock-data-1)
- [Tailscale unattended Windows mode](https://tailscale.com/docs/how-to/run-unattended)
- [Windows DPAPI](https://learn.microsoft.com/en-us/windows/win32/api/dpapi/nf-dpapi-cryptprotectdata)
