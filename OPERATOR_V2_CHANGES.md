# Operator v2 — recovery and research time boundaries

November 30, 2026. This is an engineering correction and evidence update,
not a new claim of profitable trading. The user's PC installation remains
the previously confirmed read-only monitor; v2 has not been installed there.

## Corrected behavior

| Case | v1 gap | v2 behavior |
| --- | --- | --- |
| Pausing with queued arm requests | A queued arm could survive an immediate disarm if the pause command could not enter a full queue. | Every disarm changes a generation number. Earlier queued arm requests cannot reuse it, including when the queue is full. |
| Delayed phone controls | Queued controls did not expire. | Arm, select, cancel and check requests expire after 30 seconds. Pause acts on the gate immediately and never expires. A queued response is not an execution confirmation. |
| Quote-feed outage | Quote access was part of the first account snapshot, so its failure could prevent order reconciliation. | Account reads and order lookup run independently of market data. A fresh, verified account can support own-order cancellation during a data outage; new orders remain disarmed. |
| Authentication/account mismatch | A failed account read must not leave old authority available for cancellation. | Each cycle clears account evidence first. Cancellation requires current verified account evidence. A changed account cannot reuse the journal. |
| Crash after a terminal order commit | The research decision could retain SHADOW after the execution journal had already committed FILLED. | All linked non-NEW journal states are synchronized before a new decision, including terminal states. |
| Reward base before an observation | v1 could use the observation day's close even if the observation occurred after that close. | The reward base is strictly a session after the recorded market observation date. The target is the full horizon after that base and must already be completed. |
| Daylight-saving changes | Reinterpreting an old UTC observation with today's offset could change its market date. | The market observation date is frozen when collected. Later clocks never reinterpret it. |
| Learning audit | Final weights and rewards were stored without a separate before/after weight record. | Each daily label records the base/target dates and closes, protocol, and before/after bounded weight. No duplicate label update. |

The public preview uses matched versioned HTML, script and stylesheet URLs.
The Windows package is unchanged by this hosting fix. The preview remains a
fixture with no broker requests.

## New diagnostics

The private page separates account status from market-data status, lists the
checks required for a clean arm, and offers **Download redacted status**.
That JSON omits API keys, phone tokens, account identifiers, balances and
Windows paths. It can contain strategy symbols, observation dates, research
rewards and position/order counts. Share it only when you intend to share
that evidence. It is not a profit statement or an independent attestation.

`py -3 operator_server.py --diagnose` loads the existing protected local
configuration and performs a one-shot GET-only account/IEX/history diagnostic.
It does not start an HTTP server, worker, trading loop or order submission.
Its categories distinguish authentication, data permissions and missing history.

## Protocol and upgrade rules

The label protocol is `NEXT_SESSION_AFTER_OBSERVATION_V2`. It is a documented
change to the observation method. The archived v1 package and report are
preserved. Do not combine their outcomes as if they used identical timing.

For an existing v1 operator: stop it, back up the complete installation,
extract v2 into a separate folder inside the same normal Windows profile,
and copy the entire `operator_private` directory only after the process has
stopped. Keep every ledger; do not erase orders or unresolved submissions.
Use the same Windows account for current-user DPAPI. A registered task's old
script path needs a parent/administrator's review before changing it.

The additive database migration retains existing decisions, fills, feedback
and weights. Older observations without a recorded v2 market date/protocol
are excluded from new labels. If v1 feedback already exists, a research review
latch preserves it and prevents silent protocol mixing or new arming. It is
not remotely clearable. Start a new, explicitly reviewed experiment only after
resolving actual positions/orders and retaining the old evidence.

For the currently confirmed read-only monitor, there is no operator trade
ledger to migrate unless an operator was installed later. Use the normal fresh
setup steps in [OPERATOR_SETUP.md](OPERATOR_SETUP.md).

## Verification and remaining limits

The targeted suite adds 19 regression cases to the v1 suite: 121 checks run,
120 pass on Linux, and one native Windows DPAPI check is skipped there. The
GitHub workflow runs Python 3.14 on Windows and Linux; inspect its actual
conclusion before calling a platform verified. The packaged six-stage replay
uses synthetic broker/data responses and exactly one mock POST, with zero
actual broker requests.

No local Windows installation, new authenticated data feed, actual paper order,
reboot recovery, profitability or live-money readiness is established. Day
trading remains observation-only. News/OSINT remains offline research. The
worker still requires the local paper capability and deliberate phone arming,
and the learning challenger cannot change the execution rule.

Primary broker references, checked November 30, 2026:

- [Order handling and client IDs](https://docs.alpaca.markets/us/docs/working-with-orders)
- [Lookup by client order ID](https://docs.alpaca.markets/us/reference/getorderbyclientorderid)
- [Current build evidence](Operator_Build_Report.html)
- [Archived v1 report](Operator_Build_Report_v1.html)
