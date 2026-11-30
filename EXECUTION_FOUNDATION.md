# Execution-safety foundation — November 29, 2026

This is an **offline simulation core**, separate from the connected read-only
account monitor. It does not submit Alpaca paper or live orders, collect market
data, generate strategy signals, run continuously or establish profitability.
No API keys or administrator permissions are used by its demo. Normal computer
and account restrictions still apply.

## Implemented behavior

- SQLite on-disk intent and event journal, with explicit immediate transactions,
  WAL mode and FULL synchronous writes. Restart tests reopen actual database
  files; this is not an in-memory-only decision log.
- Stable client identifiers for a strategy/decision pair. A repeated decision
  is not resubmitted; changing its payload under the same identifier is rejected.
- A durable DISPATCHING record is committed before the simulated submit call.
  Losing the response, or crashing before acceptance, leaves unresolved evidence.
  Recovery performs lookup only. A missing lookup never triggers an automatic
  resend; other new decisions are blocked until the unresolved order is reviewed.
- Serialized claims across workers using the same ledger, one unresolved order
  at a time, and separate rejection of open orders observed at the broker.
- Long-only whole-share limit intents for SPY/QQQ/IWM. Decimal arithmetic is used
  for cash, notional and potentially fractional partial fills. No short sale,
  leverage, market-order, options or crypto path is implemented.
- Freshness checks for decision, account snapshot and quotes; future timestamps,
  missing data, closed/restricted accounts and invalid inputs fail closed.
- Cumulative fill evidence and incremental fill journal entries. Repeated
  observations are not double counted. Canceled remainders retain prior fills.
  Mismatched identities, regressing quantities or fills outside the limit pause
  new decisions and preserve prior ledger evidence for review.
- A persistent pause flag blocks new decisions while allowing reconciliation.
  The configuration is frozen in each ledger; changing its limits requires a
  separate ledger, not a silent update to an existing experiment.

## Engineering limits, not investment advice

| Rule | Simulation default |
| --- | --- |
| Maximum order value | $1,000, using the greater of limit and current mark |
| Maximum resulting position per symbol | $2,000 |
| Maximum resulting gross exposure | $3,000 |
| Cash check | No borrowing; 10 bps additional buy-side cash reserve |
| Maximum limit deviation from mark | 5% |
| Maximum decision/snapshot/quote age | 60 seconds |
| Future clock tolerance | 2 seconds |
| Dispatch-attempt quota | 3 per UTC date, including uncertain attempts |
| Concurrent unresolved orders | One per ledger/account model |

These dollar amounts are arbitrary software-test settings, not a recommended
allocation. The core does not independently verify exchange calendars, trade
halts, the quality of an account clock, feed identity or real-time source
receipt. Such verification is required in a future data/broker integration.

## Validation and retained fixtures

27 new execution tests cover restart persistence, duplicate and conflicting
decisions, two-worker concurrency, partial fills, explicit rejection,
lost responses, interruption before acceptance, exposure/cash/short-sale
limits, quotas, stale/future/missing data, pause persistence, invalid broker
evidence and refusal of PAPER/LIVE modes. With the previous monitor and startup
checks, 67 tests run: 66 pass and one Windows-only DPAPI test is skipped on
the Linux development host. These are software tests, not market experiments.

The accompanying report retains eight deterministic fixtures and their
SQLite ledgers and JSON journals. Artificial prices are all $100, and event
times use a labeled synthetic UTC clock. Actual report generation time and
source hashes are separate. No fixture simulates realistic execution or
measures returns. Demo outcomes are not prospective investment evidence.

## Run without changing the existing monitor

Download and extract `Execution_Safety_Foundation_v1.zip`. In its folder:

```powershell
py -3 -m unittest test_execution_core -v
py -3 run_execution_demo.py --out paper_private\execution_demo
```

Choose a new output path if it already exists; the demo preserves previous
records. Open the generated `Execution_Foundation_Report.html` to inspect all
fixtures and journal entries. The release package also contains a completed
demo under `results/`. It requires Python's standard library including sqlite3,
and does not replace or restart the phone dashboard.

## Limits and next integration work

This is a synchronous execution kernel with an in-memory fault simulator,
not a market-driven worker. Simulator broker state is not persistent across
separate program launches; recovery tests keep the simulated broker alive
while reopening the worker's ledger. A real adapter must obtain fresh broker
state independently. There is no broker POST adapter, cancellation/replace
workflow, manual ambiguity-resolution API or phone control API in this release.

The declared broker mode must be SIMULATED. This is a programming guard, not
a security boundary against someone modifying code or mislabeling an adapter.
The supplied CLI only instantiates the included simulator and has no network
transport. The journal is durable but not tamper-proof, externally timestamped
or independently attested. Hardware power loss and real provider outages have
not been tested. Risk checks assume consistent snapshot inputs and a shared
ledger; external/manual activity can race a future submission and needs
additional broker-side controls and reconciliation.

Next steps: verify data entitlements and feed identity; implement and test a
paper-only adapter; handle external orders and account changes; connect fixed
strategies and independent controls; then explicitly arm a forward evaluation.
The reserved intraday plan remains unarmed and unchanged. Learning and news
signals are not promoted by these engineering tests. No profitable edge has
been established in the historical research.

Automatic Windows startup remains a separate local installation requirement
that needs the appropriate administrator approval and correct Windows user.
This release does not change task registration, account access restrictions,
Windows security settings, Tailscale permissions or stored credentials.

## Sources

- Alpaca order examples and timeout caution: https://docs.alpaca.markets/us/docs/working-with-orders
- Order IDs, buying power and lifecycle: https://docs.alpaca.markets/us/docs/orders-at-alpaca
- Lookup by client ID: https://docs.alpaca.markets/us/reference/getorderbyclientorderid
- SQLite transaction behavior: https://docs.python.org/3.14/library/sqlite3.html

Alpaca warns that a timeout does not prove an order was not submitted and
advises checking with the provider before taking further action. The core's
unresolved state is deliberately conservative; it does not assume that a
not-found response makes a resend safe.
