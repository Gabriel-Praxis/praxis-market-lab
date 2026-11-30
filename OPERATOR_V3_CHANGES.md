# Operator v3 — accounting, frozen comparisons and public news

Prepared November 30, 2026. This release has not been installed on the user's
Windows computer. The confirmed installation is still the earlier read-only
monitor. No actual order or profitable strategy is established by this build.

## Three distinct records

| Record | Meaning | Important limit |
| --- | --- | --- |
| Private paper scorecard | Own cumulative broker fills, average-cost realized gross P&L, remaining shares marked to fresh IEX bids, filled notional and sampled drawdown | Net fees, dividends, account cash flows and arrival-price slippage are not established. |
| Frozen shadow comparison | Four model policies with the same $1,000 book capital and $900 allocation budget | Modeled quotes and costs are not actual fills or a broker account return. |
| Public news journal | Official headlines and separate publication, receipt and revision-observation times | Topic tags do not measure surprise, predict direction, or change a trading policy. |

Raw broker equity appears only on the authenticated private page. It is not a
strategy return. Deposits and paper-account resets must never be counted as
profit. Redacted status and research downloads omit broker account values.
The private scorecard withholds a current P&L mark when ownership, quotes,
submission state or the ledger need review. Historical drawdown is sampled
from observed valid marks on a $1,000 strategy-book basis; it can miss losses
between observations. Observed fill updates are not exchange execution counts.
The optional shortfall statistic uses the recorded decision quote midpoint,
not a verified order-arrival price.

## Freeze the question before observing its answer

[`PAPER_COMPARISON_PLAN_V1.json`](PAPER_COMPARISON_PLAN_V1.json) fixes the rules
and is hashed into the persistent journal. Reopening that journal with a changed
plan or fixture/production mode is refused. It is not enrolled by packaging or
by the public preview. The local worker can enroll only on fresh market data
after the plan's freeze timestamp, with completed prior-session signals.

- Symbols: SPY, QQQ, IWM; explicit IEX feed throughout.
- Schedules: daily, ISO weekly, monthly, quarterly, yearly, two-calendar-year.
- Policies: fixed 200-session trend, bounded trend/momentum challenger,
  one-initial-allocation buy-and-hold, and zero-yield cash.
- One-way cost cases: 5, 10 and 25 basis points, with 5 the primary case.
  Costs are added to the observed bid/ask spread, not substituted for it.
- A decision freezes the information and challenger weight then known. It
  waits for a later observed quote whose timestamp is after the decision.
  Whole-share buys use its ask; sells use its bid. No initial-timestamp fill.
- A decision expires after five minutes without an eligible later quote.
  Missed decisions and observation gaps are retained, not backfilled.
- Each modeled book has its own ledger. The 216 books are overlapping views
  of the same three markets, not 216 independent experiments or accounts.

Sixty observed market dates and five scheduled active-policy decisions are
minimum descriptive assessment gates. A date with one observation is not a
fully monitored session. These gates do not establish statistical significance,
and yearly/two-year schedules require years to reach five decisions. Gaps,
skips or sampled drawdown below -10% require review. Every cost case is kept.
An ahead-at-this-mark label is descriptive; it cannot promote the challenger.
No dividends, taxes, cash interest, financing or actual liquidity are modeled.

The existing learner's daily reward labels still use the v2 strict future-session
close basis and illustrative 10 bps round-trip adjustment. The new comparison
uses later observed bid/ask actions and actual modeled turnover with per-side
costs. They answer different questions and must not be presented as identical
returns. News is not an input to either comparison or execution in this plan.

## Research that can run without the PC

The separate [public-news workflow](https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/news-research.yml)
requests Federal Reserve Board and BEA RSS twice an hour. It has read-only
repository permissions, no broker secrets and no order capability. Inspect a
completed run's summary on a phone; its `public-news-observation` artifact
contains HTML, JSON and a public-only SQLite journal, retained for seven days.
Scheduled runs may be delayed or dropped; this is not a real-time delivery SLA.
The static Pages site links to that workflow and a clearly dated saved snapshot.
It does not silently substitute a stale snapshot for a latest successful run.

Each GitHub run is a separate snapshot: its receipt times do not establish the
first time this project ever saw a headline. The Windows collector instead
maintains a persistent `operator_private/news.sqlite`, runs independently of
the paper worker and polls at least five minutes apart. Failures preserve older
items with source status and age. Use `--no-news` to disable this local reader.

The journal preserves first observation and every changed version it observes.
A revision's content becomes available no earlier than its actual receipt.
Unknown publication dates and future publication times are withheld from
research availability. Earlier unseen content or revisions are not reconstructed.
These two macro sources are an initial collection boundary, not complete
issuer coverage or a validated news/OSINT predictor.

Official source directories:
[Federal Reserve feeds](https://www.federalreserve.gov/feeds/feeds.htm),
[BEA developer resources](https://www.bea.gov/resources/for-developers).
[GitHub scheduling limits](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows)
and [Alpaca paper simulation limits](https://docs.alpaca.markets/us/docs/paper-trading)
remain relevant to interpreting any future results.

## Upgrade without losing evidence

Extract v3 to a new folder under the same normal Windows user. Stop the old
operator before copying its complete `operator_private` directory, including
all execution/research databases, encrypted config and any SQLite sidecars.
Never run two copies against the same paper account. Preserve the old folder.
Do not delete a journal to clear a review latch or discard an unresolved order.
The normal-user DPAPI scope still applies; do not configure under another
administrator account. If a copied config changes the program path, regenerate
and review the boot XML before parent-approved task registration.

For an upgrade from the original read-only monitor, use the fresh setup in
[`OPERATOR_SETUP.md`](OPERATOR_SETUP.md); that monitor has no execution journal
to migrate. Orders still require a local flag and deliberate phone arming.
Every restart disarms. The parent's approval and an actual reboot test are
still needed for before-login recovery; this release does not bypass them.

## Reproduce

Run the full software command in the setup guide, then both offline fixtures:

```powershell
py -3 .\run_operator_replay.py --out operator-replay-new
py -3 .\run_research_replay.py --out research-replay-new
```

Use new output folders. The first replay checks submission recovery with a
mock broker; the second checks frozen comparisons, next-quote actions,
accounting, persistence and news revisions. Both submit zero actual orders.
The separately saved official-source check made real public RSS requests,
without credentials. Neither fixtures nor public headlines establish a market
edge, new Windows installation or actual broker execution.
