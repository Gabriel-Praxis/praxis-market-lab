# Praxis Market Lab

A static GitHub Pages workspace for the investing algorithm research and its evidence.

The site contains an interactive explorer for 1,386 historical strategy/scenario
comparisons, an SEC event-study sample, historical learning decisions, research
notes and downloadable reproduction packages. It does not place trades, fetch
live quotes, or run a continuing learning service. A separate Windows operator
build provides a paper-only adapter and private phone controls; installation
and authenticated execution verification are still outstanding.

## V3.1 setup correction — November 30, 2026

[Fix report](Operator_Setup_Fix_v3_1.html), [update instructions](OPERATOR_SETUP_FIX_V3_1.md),
[corrected server module](operator_server_v3_1.py) and
[complete Windows package](Praxis_Paper_Operator_Windows_v3_1.zip).
V3 incorrectly required a valid live quote before saving authenticated paper
credentials. The correction verifies account reads and local encryption first;
the running worker still requires acceptable quotes/history before orders.
Startup errors now expose fixed diagnostic codes without arbitrary exception
text or secrets. Preserve all private journals/configuration during an update.
The historical v3 evidence and ZIP remain unchanged. Local activation and
broker execution remain separate from software checks.

## Phone-controlled paper operator — November 30, 2026

[Interactive v3 preview](Operator_Preview_v3.html), [build report](Operator_Build_Report_v3.html),
[Windows setup](OPERATOR_SETUP.md) and [complete v3 package](Praxis_Paper_Operator_Windows_v3.zip).
The preview uses invented fixtures and cannot connect to an account.
[V3 methods and upgrade boundaries](OPERATOR_V3_CHANGES.md) document the private
fill scorecard, frozen controls and timestamped official-source news journal.

The [public-news brief workflow](https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/news-research.yml)
can collect Federal Reserve and BEA headlines while the Windows PC is off.
Open a completed run's summary on a phone; saved artifacts last seven days.
It has no broker credentials or order capability. Each run is a separate
snapshot, and scheduled execution may be delayed. A [dated source check](News_Brief_Snapshot_v3.html)
is preserved separately from the latest run.

The Windows worker retains fixed-host paper orders, explicit IEX data,
SQLite journals, one selected ETF trend schedule, delayed shadow feedback,
DPAPI preparation and token-authenticated phone controls. It starts disarmed;
orders require both the local `--paper-orders` flag and deliberate phone arming.
Research weights and news cannot change the execution policy. Day trading
remains shadow-only; long-horizon labels need actual future sessions.

The v3 targeted software suite contains 159 checks; local Linux verification
passes 158 and explicitly skips the native Windows DPAPI test. The separate
Windows/Linux [CI jobs](https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/operator-checks.yml)
passed on both systems: Windows passed all 159 checks, including native DPAPI;
Linux passed 158 with one Windows-only skip. [Exact verification](OPERATOR_V3_VERIFICATION.md)
links the run and first hosted public-news observation. Six integration replay stages and five research
observation stages use fixtures, with zero actual broker requests. No actual
broker order or profitable edge is established. Successful local activation
of the corrected worker still requires verification.
Boot recovery remains unverified. Earlier [v2 changes](OPERATOR_V2_CHANGES.md)
and [v2 report](Operator_Build_Report_v2.html) remain archived.

## Research finding

The adaptive learner trailed its fixed equal-mixture control in 72 of 84
original matched scenarios. The 42 post hoc cash-precision checks did not
reverse that conclusion. These are overlapping retrospective comparisons,
not independent experiments. No profitable trading edge has been established.

## Site

GitHub Pages publishes the root of `main`. No build system or external chart
library is required. All explorer values come from the saved campaign snapshot.

- `index.html`, `style.css`, `app.js`: the static interface.
- `lab.js`: exact metrics plus weekly history snapshots.
- `RESEARCH.md`, `OSINT.md`, `LEARNING_LOOP.md`, `TEST_RESULTS.md`: research notes.
- Root ZIP files and `Stock_Test_Results.html`: complete archives and report.
- Root Python files: browsable source from the historical testing campaign.

## Reproduce the research

Download `Stock_Testing_Results_v3.zip` from the site and extract it. Its full
directory includes original source data, processed scenarios, results, tests
and scripts. Follow the README inside the extracted package. The browsable
Python files here are source references; the full snapshot package is
the supported reproduction layout.

The data snapshot ends September 30, 2026. Research/news observation and
publication timing are distinguished in the reports. Neither a saved model
checkpoint nor this static website implies a live process is operating.

## Maintain

Update the campaign data and regenerate the site data intentionally. Preserve
the date, test plan, all failed comparisons and material limitations. GitHub
Pages serves committed changes; it does not run the Python learner.

No license is granted here for third-party market datasets beyond their
providers' terms. Source URLs and hashes are retained in the research archive.

## Reward-rule follow-up — November 29, 2026

See [REWARD_ABLATION_REPORT.md](REWARD_ABLATION_REPORT.md) and the fixed
[plan](REWARD_ABLATION_PLAN.json). The 120 follow-up rows are separate from the
original explorer. No policy has been promoted. Copy reward_ablation.py,
REWARD_ABLATION_PLAN.json and the updated learner/replay modules into the
extracted archive's src directory to run the follow-up there.

## Paper connection

The user supplied a successful authenticated paper diagnostic and confirmed
the continuing Windows monitor connected. Private phone access was also
verified through the user's screenshot and confirmation. Automated trading
is not running. See [PAPER_CONNECTION.md](PAPER_CONNECTION.md) for the evidence,
manual startup requirements and remaining execution work.

For a continuing read-only monitor on Windows and private phone access, use
[WINDOWS_PHONE_SETUP.md](WINDOWS_PHONE_SETUP.md) and
[the small Windows package](Praxis_Paper_Dashboard_Windows_v5.zip).
It requires only Python's standard library. That monitor remains read-only;
the separate operator build is described above. [Windows boot setup](WINDOWS_AUTOSTART.md)
provides an encrypted credential loader and an importable scheduled task;
installation and a real reboot test are still required on the user PC.

## Execution-safety foundation — November 29, 2026

[Report](Execution_Foundation_Report.html) and [methods](EXECUTION_FOUNDATION.md)
cover the durable SQLite intent journal, duplicate prevention, risk limits,
partial-fill accounting and interruption recovery. The separate
[offline package](Execution_Safety_Foundation_v1.zip) needs no credentials.
27 new software checks and eight deterministic fixtures test behavior; they
do not establish profitability. The archived foundation has no network transport.
The separate operator adds an adapter and worker in source; neither is connected
on the user PC. The existing account monitor is unchanged.

## Weekly and intraday campaign — November 29, 2026

See [HORIZON_RESEARCH_REPORT.md](HORIZON_RESEARCH_REPORT.md) and
[the interactive report](Horizon_Research_Report.html). The independent v5
package preserves 108 weekly and 27 intraday comparisons, all inputs and
reproduction code. The breakout lost in all nine asset/cost cases. No strategy
is promoted; no paper orders or running worker are implied.

## Data and execution audit — November 29, 2026

[Full findings](DATA_EXECUTION_REPORT.md) and [interactive report](Data_Execution_Report.html)
retain the 81-row delay follow-up (27 repeated v5 baselines, 54 new rows), calendar
checks and null bars. All 27 breakout cases lost. The v6 package replays offline.
Longer history still needs authenticated access; the prospective design is not
armed and no worker or simulated order has been started.

## Structured guidance news pilot — November 29, 2026

[Source-linked report](Guidance_Research_Report.html) and [full methods](GUIDANCE_RESEARCH_REPORT.md)
cover 16 original releases and eight eligible annual-revenue comparisons. No
eligible midpoint cuts occur, so the news cut-veto is identical to the price-only
control; this sample cannot identify incremental news value. The v7 archive
retains factual fields, source hashes, exclusions and offline reproduction.
That historical pilot establishes no trained predictor or paper orders.
The separate v3 public-news observation service is described above.
