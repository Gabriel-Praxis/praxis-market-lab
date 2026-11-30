# Paper connection status — November 29, 2026

The read-only Windows monitor and private phone access are connected.
Evidence is the user's sanitized local diagnostic output and subsequent
confirmation that the continuing monitor connected. The project has not
submitted orders, and no trading worker or continuous learning service is
running.

## Connection milestone

- November 29, 2026 (US Eastern): the user ran `paper_diagnose.py` locally.
  Its output reported `PAPER_READS_SUCCEEDED` for the fixed paper endpoint
  after reading account, clock, positions and open orders. This is
  authenticated connectivity evidence, distinct from mocked software tests.
- The user restarted the continuing monitor with hidden local credentials
  and confirmed it connected. A supplied phone screenshot had already shown
  the demo dashboard at the private HTTPS address over cellular.
- The host is the user's Windows computer while awake and online. Phone
  access uses private Tailscale Serve. Credentials remain in the Python
  process's memory; startup and credential re-entry are manual.
- Evidence was supplied by the user. The development environment cannot
  independently inspect the Windows process or establish continuing uptime.
  A previous successful check is not a guarantee that the service is online now.

The initial generic connection failure did not reveal its cause. A separate
diagnostic succeeded, and the monitor connected after re-entry. No specific
cause for the earlier failure has been established.

## First connection check

Download `alpaca_paper_check.py` and use Python 3 on the computer that will run
the research worker. It requires only the Python standard library.

In the Alpaca **Paper Trading** dashboard, generate paper API credentials when
ready. Enter them only into your local hidden prompt, never chat, screenshots,
GitHub files or the GitHub Pages frontend:

```sh
python3 alpaca_paper_check.py --prompt
```

This probe reads account status, market clock, position count and open-order
count. It only accepts the exact paper endpoint, refuses redirects and has no
order-submission method. Credentials exist in process memory for the check;
the script does not save them. An automated service will need separately
configured runtime secrets. Do not create live credentials for this task.

Run software checks with:

```sh
python3 -m unittest test_alpaca_paper_check -v
```

Eight mocked software tests verify the restrictions and response handling.
They do not establish authenticated API connectivity. Only a successful run
with your paper credentials can establish that.

## Private monitor on Windows and phone

The new [Windows + phone setup guide](WINDOWS_PHONE_SETUP.md) provides a
continuing read-only monitor with hidden credential prompts, a local mobile
dashboard and private Tailscale Serve instructions. It is downloadable as
`Praxis_Paper_Dashboard_Windows_v5.zip`. Demo mode works without credentials.
Publishing this software does not establish that it is installed, connected
or running on a computer. The user's installation is evidenced separately
above. It has no order API or trading worker. The user is currently running
the original v1 monitor; v3 diagnostics were run as a separate drop-in tool.

## Staged scope

1. Completed: verify the read-only connection and private phone access.
2. Host chosen: the user's Windows computer. [Boot-task preparation and encrypted credentials](WINDOWS_AUTOSTART.md)
   are implemented in v4, but are not installed or reboot-verified on the PC.
   An offline [execution journal and safety core](EXECUTION_FOUNDATION.md)
   is implemented and tested; authenticated order submission and a continuing
   trading worker remain unimplemented.
3. Offline simulation now verifies intent logging, duplicate prevention,
   reconciliation, partial fills and interruption recovery. A real paper-only
   adapter and integration verification are still required before paper orders.
4. Connect the existing monthly ETF strategies and keep independent controls.
5. Add separate weekly and intraday strategies, data and evaluation logs.

GitHub Pages remains the public report, not a secret store or trading server.
The paper dashboard does not simulate dividends; keep a separate total-return
ledger for long-horizon evaluations. Paper results do not establish live fills.

Official references:
- https://docs.alpaca.markets/us/docs/paper-trading
- https://docs.alpaca.markets/us/reference/getaccount-1
- https://docs.alpaca.markets/us/reference/legacyclock
- https://docs.alpaca.markets/us/reference/getallorders-1
