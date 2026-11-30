# Operator build v3 — methods and limits

## Evidence levels

The user supplied a successful read-only paper probe and a connected phone
screen on November 29, 2026. That evidence belongs to the previous monitor.
The new operator has only offline software verification and mocked integration
replays. Publishing source is not deployment to the user's Windows computer.
No authenticated market-data request or order from this new build has run here.

The historical adaptive policy failed to beat its fixed control in 72 of 84
original matched scenarios. The opening-range pilot lost in all nine original
asset/cost cases. Those results are preserved; this engineering build does not
overturn them or establish a positive expected return.

## Execution boundary

`operator_broker.py` has two fixed HTTPS roots: Alpaca paper `/v2` and market
data `/v2`. No live-account host or user-supplied URL is supported. Redirects
are refused; responses are bounded; exception bodies are not exposed. Only
whole-share, long-only, limit DAY orders for SPY, QQQ and IWM are constructed.
The worker owns one selected profile/symbol at a time. No options, margin
sizing, shorts, leverage, automatic liquidation or concurrent strategy accounts.

The target is $900. The durable engine independently caps one order at $1,000,
one position at $2,000, gross exposure at $3,000 and daily dispatch attempts at
three; a cash reserve is required. A price rise may block a sell above the
order cap, requiring manual review rather than splitting it automatically.
These are engineering limits on virtual money, not risk-optimal allocations.

Submission requires a local capability flag plus a paired-phone arming action.
The gate expires after eight hours, disarms on restart or bad evidence, and is
checked again just before the POST. A request already in flight can still be
accepted after pause. Pause and cancel are different actions; neither closes
filled positions. Cancels are limited to client IDs already in this ledger.

Phone controls other than pause expire after 30 seconds. A generation guard
prevents an older queued arm from reversing a later pause, even if the
command queue is full. Account recovery and known own-order cancellation
can continue during quote-feed outages, using fresh verified account evidence;
new orders remain disarmed.

An intent is frozen in SQLite before submission. A lost response becomes
UNKNOWN. Lookup uses the same client ID; missing evidence never causes an
automatic resend. Invalid fills, regressions, fractional residues or ownership
differences require review. Account binding uses a local hash of the paper
account identifier; changing accounts cannot silently reuse the ledger.
SQLite WAL/FULL sync is not proof of power-loss safety on every filesystem,
and the journal is not tamper-proof. The model does not solve races caused
by an external manual trader changing the account during a request.

## Market data and schedules

Every stock-data request specifies `feed=iex`; there is no fallback to SIP or
Yahoo. IEX is a single exchange, so its quotes and bars can differ from the
consolidated market and the older research dataset. Daily bars are split
adjusted; no dividend total-return model is implied.

The worker requires an aware broker clock within 30 seconds of Windows UTC,
with the market's -04:00/-05:00 offset. It anchors elapsed time to a monotonic
clock for up to 120 seconds. An ambiguous UTC-only broker timestamp blocks
the worker instead of guessing US daylight saving time. Daily-bar timestamps
use Alpaca's session-date convention; all completed dates in the 450-calendar-
day request must match the independently fetched market calendar. Current-day
daily bars are excluded. Pagination, ordering, duplicates and OHLCV are checked.

Execution uses the current eligible daily observation, at most once per
selected calendar period: day, ISO week, month, quarter, year, two-year bucket.
It does not backdate missed periods. Above the completed 200-session average,
the target is $900; otherwise zero. Whole-share sizing leaves residual cash.
The worker does not retry a canceled or risk-blocked decision in the same
period. Limits are based on the IEX ask/bid, not modeled market fills.

Intraday observations require a full 09:30–16:00 session and six complete
opening-range bars. They record later completed-bar closes above that high.
There is no intraday order/exit engine, fill simulation or P&L for this profile.
It is a separate engineering observation, not the reserved 60-session forward
study; that earlier study remains unarmed and cannot be backfilled as live.

## Feedback and research

The v2 observation protocol is `NEXT_SESSION_AFTER_OBSERVATION_V2`. It preserves
the market date at observation rather than reinterpreting an old timestamp
using a later daylight-saving offset. Older unlabeled observations without
this basis are excluded; existing v1 labels/weights are retained and latched
for review rather than mixed into the new protocol.

Each symbol has two frozen experts: a 200-session trend signal and 63-session
momentum. The worker records actual observation times and source hashes.
It preserves future close observations in a separate SQLite table. Horizons
are 1, 5, 21, 63, 252 and 504 sessions; labels cannot exist until future data
arrives. Missing overlap with the fetched history window or revised frozen
closes stops feedback and arming for review.

Rewards use the first completed close strictly after the observation date as the
base and the horizon's later close as the target. An exposed prediction pays
an illustrative 10 basis point round-trip adjustment; cash receives zero.
These are close-to-close approximations, not achievable-entry assertions or
broker profits. Dividends, taxes, subscriptions, fill prices, intraday risk,
overnight cash yields and financing are not modeled. Long-run labels take
years of actual collected future sessions and are not pretrained evidence.

Only daily labels update the two-expert challenger. Its trend weight starts
at 0.5 and changes by the clipped difference in expert rewards, at most 0.05
per label, staying inside [0.1, 0.9]. The momentum weight is its complement.
Weights, label counts and labels persist. Every daily update also stores the
previous and next weight, base/target closes and dates, and protocol. Higher-horizon overlapping labels
do not update weights again. This is bounded reward feedback, not a validated
reinforcement-learning trading policy. It never promotes itself into execution.

V3 adds a persistent official-source RSS observation journal and an independent
public-only GitHub brief. Topic metadata cannot change a policy. The private
paper scorecard and 216 frozen shadow model books have distinct accounting
and availability boundaries. See [the full v3 protocol](OPERATOR_V3_CHANGES.md)
and [frozen plan](PAPER_COMPARISON_PLAN_V1.json). No news edge, statistically
validated winner or automatic promotion is claimed.

## Phone and Windows boundary

The HTTP listener binds loopback only. Private reachability depends on Tailscale
Serve and tailnet access controls. All account-status requests and commands
require a local random bearer token; command requests additionally check
Origin, Host, content type, body size and allowed fields/actions. No CORS is
enabled. Static assets have a strict self-only CSP and no third-party scripts.
The token is kept in tab session storage, not URLs. A paired browser or token
holder is authorized to control this paper worker; it is not a public login
service or a substitute for protecting the Windows/Tailscale accounts.

Current-user DPAPI encrypts local configuration. No Windows password is read
by Python; native Task Scheduler handles any task password. Preparation must
run inside the actual user's Windows profile. A parent/administrator can
register a boot task to run under that user, with the correct account password
and approved Tailscale unattended settings. No family restriction is bypassed.
The prepared task starts shadow mode, and boot recovery still needs a real test.

## Reproduce

Run the commands in OPERATOR_SETUP.md. `run_operator_replay.py --out NEW_FOLDER`
creates six integration stages, SQLite journals and source hashes from fixture
responses. It submits exactly one mock order, observes a lost response, a
quote-feed outage, partial fill, cancellation, a disarmed restart and an authentication failure.
No actual broker requests are made. A Linux skip for real DPAPI is reported,
not counted as a pass. Native Windows, real API and reboot checks remain separate.

Implementation references are linked in OPERATOR_SETUP.md. Read the source
and test limits before allowing even a virtual-money engineering experiment.
