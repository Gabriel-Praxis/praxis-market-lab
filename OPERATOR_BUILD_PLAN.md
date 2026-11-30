# Operator build checkpoint — November 30, 2026

The v2 operator code, offline integration checks, six-stage replay, Windows
package, phone preview, setup guide and implementation methods are complete.
See OPERATOR_METHODS.md for the actual design and OPERATOR_SETUP.md for use.

Verification covers mocked broker/data responses, real loopback HTTP,
durable SQLite recovery, partial fills, stale reads and phone controls.
Native Windows DPAPI is explicitly skipped on Linux. Actual user-PC
installation, authenticated new data/orders and reboot recovery remain
unverified. The prior connected monitor is still read-only. No paper or live
orders have been submitted by the project. No profitable edge is established.

The new service starts disarmed. A local capability plus authenticated phone
arming is required for paper orders. No phone command bypasses family controls,
clears evidence latches or promotes research weights into execution.

V2 corrects pause/queued-arm precedence, expires delayed controls, separates
account recovery from quote access, freezes observation market dates and
uses strictly later sessions for feedback. See OPERATOR_V2_CHANGES.md.
