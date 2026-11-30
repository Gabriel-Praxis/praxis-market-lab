# Paper connection status — November 29, 2026

The user signed in and the dashboard was verified as Paper Trading. No open
positions or orders were shown. No API credentials have been generated or
installed by this project, and no trading worker is running.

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
`Praxis_Paper_Dashboard_Windows_v3.zip`. Demo mode works without credentials.
Publishing this software does not establish that it is installed, connected
or running on the user's computer. It has no order API or trading worker.

## Staged scope

1. Verify the read-only connection.
2. Choose and configure a persistent worker host and private runtime secrets.
3. Implement order intent, duplicate prevention, reconciliation, partial-fill
   handling and recovery. Verify these before unattended paper orders.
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
