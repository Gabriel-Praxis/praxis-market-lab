# Operator v3.1 — setup must not depend on executable quotes

November 30, 2026 (US Eastern). No strategy or order gate changes.

## The failure

V3's `protect_config` called the combined account-and-quote snapshot. A valid
paper account could therefore fail configuration with
`MISSING_CROSSED_OR_WIDE_IEX_QUOTE` before encrypted credentials were saved.
No saved configuration meant the local HTTP dashboard could not start. A
working Tailscale proxy could not correct that local startup failure.

That quote code means at least one required quote had a missing/nonpositive
bid or ask, a crossed market, or a spread over the adapter's 0.5% limit. The
code alone does not establish why the provider returned that quote.

## The correction

Setup validates the hostname, authenticates paper account reads, checks the
broker clock and saves current-user encrypted configuration. It leaves IEX
quotes and completed-history checks to the running worker. The HTTP dashboard
can then display an account connection alongside a market-data failure.

The quote adapter, feed, freshness/spread limits, execution engine, arming
requirements and strategy rules are unchanged. Failed market checks still
disarm and block order submission. Quotes are not replaced with guessed prices.
An unavailable quote does not become a model fill or performance observation.

Startup failures now print fixed error categories. They never echo arbitrary
exception text, API bodies, keys, tokens, balances or Windows paths. Failed
authentication still prevents configuration, and a failed setup preserves any
existing protected configuration rather than overwriting it with invalid keys.

## Update an existing v3 installation

Stop the operator before changing its Python module. Preserve the complete
`operator_private` directory and every execution/research journal. No journal
reset or data migration is part of this fix.

The versioned `operator_server_v3_1.py` download has the same bytes as the
corrected canonical `operator_server.py`. Verify its separately published
SHA-256, retain a copy of the old server module, and replace that one module
in the existing operator folder. Reconfigure under the same normal Windows
user if no protected configuration was saved, then start with `--run`.

Alternatively extract `Praxis_Paper_Operator_Windows_v3_1.zip` to a new folder
and follow `OPERATOR_SETUP.md`. For a previously configured installation,
copy the complete private directory only while the old process is stopped,
under the original Windows user. Never run two workers against the same account.

Pair the phone locally after configuration. The control token is private;
do not send it, API keys or Windows passwords to chat or GitHub. If quote
checks still fail, the page can open while orders remain disabled. Wait for
valid data or diagnose the feed before arming. A successful page load does
not verify an actual broker order or a profitable strategy.

Boot-task registration and before-login reboot recovery still require their
separate parent/administrator-approved setup and verification.

## Reproduce

`test_operator_setup.py` verifies independent setup, unchanged quote failures,
account/clock guards, ciphertext handling, preservation on auth failure and
fixed-category CLI error redaction. Run it alongside the full operator suite:

```powershell
py -3 -m unittest test_operator_setup test_operator test_operator_hardening test_trial_scorecard test_news_research test_execution_core test_windows_autostart test_paper_dashboard test_paper_diagnose test_alpaca_paper_check -q
```

`build_operator_setup_fix.py` builds the v3.1 archive and evidence. It refuses
to overwrite an existing v3.1 archive. Prior release ZIPs remain immutable.
The package contains both offline replays, all source/tests, and a file hash
manifest. Fixtures submit zero actual broker orders. Local/Linux evidence
explicitly skips native Windows DPAPI; the separate Windows CI job tests it.
