# Operator v3 — publication verification

Verified November 30, 2026. Source commit:
[`15eab0c8c6d38d47fdc18b217f06a608dca368b6`](https://github.com/Gabriel-Praxis/praxis-market-lab/commit/15eab0c8c6d38d47fdc18b217f06a608dca368b6).
The later verification update changes reports and evidence only.

## Native-platform checks

[Exact GitHub Actions run](https://github.com/Gabriel-Praxis/praxis-market-lab/actions/runs/46430238492)
completed successfully on both Python 3.14 systems:

| System | Run | Passed | Skipped | Native Windows DPAPI |
| --- | ---: | ---: | ---: | --- |
| Windows | 159 | 159 | 0 | Passed |
| Linux | 159 | 158 | 1 | Explicit Windows-only skip |

The six-stage operator replay and five-observation-stage comparison/news replay
also passed on both systems. The extracted published ZIP passed the same local
suite, all 59 manifest file hashes verified, and its two observation replays
matched the bundled observations exactly. Both previous release ZIPs are intact.

Archive SHA-256:
`82234f12171637ac7451860490805094a95b10bb98efb4f16661e84bfd421202`

## First actual hosted news observation

The [first hosted run](https://github.com/Gabriel-Praxis/praxis-market-lab/actions/runs/46430238430)
succeeded at **08:37 EST / 13:37 UTC**, November 30. The Federal Reserve feed
yielded 20 approved records, and BEA yielded 49. The summary retains the newest
40 items across both. These are retrieved records, not 69 newly released events.
Both actual receipt times are preserved separately from publication times.

The public artifact's downloaded bytes matched GitHub's SHA-256 digest:
`136bfdf16a107feb2622a23fc7588b3dd340aa5fccf6ee85f505f1becf455dd7`.
It contains HTML, JSON and a public-only SQLite journal; scheduled artifact
expiry is December 7, 2026. No broker keys, account access or orders were involved.

This first run was triggered by publishing. The recurring `:23`/`:53` hourly
schedule is configured; its first scheduled execution has not yet been observed
in this verification. Schedules may be delayed or dropped. Each run is a separate
snapshot and does not maintain a cross-run first-ever-observation history.

## Published interface

The [v3 preview](https://gabriel-praxis.github.io/praxis-market-lab/Operator_Preview_v3.html)
loaded its matched versioned script and stylesheet. Changing the research
symbol, horizon and cost left the execution selection unchanged. Four policy
rows rendered; arming and pausing affected the demo fixture only. The research
download explicitly identified itself as a demo with 216 placeholder books.
The public ZIP and published source-check/preview/report assets matched the
local release bytes. None of these public pages controls Windows or a broker.

## Still outstanding

- Installing v3 under the user's actual Windows account and verifying real
  paper-account/IEX reads, fresh shadow observations and local news collection.
- Deliberate activation and reconciliation of a bounded virtual-money experiment.
- Parent/administrator registration of the correct-user boot task and a real
  before-login phone check after reboot.
- Sufficient prospective outcomes to assess any strategy. No profitable edge
  or credible positive profit estimate is established.

Passing native CI verifies the code on a Windows runner. It does not verify the
user's PC, encrypted local configuration, parental authorization or uptime.
The existing confirmed installation remains the earlier read-only monitor.

[Structured verification](operator_ci_verification_v3.json) ·
[Full v3 methods](OPERATOR_V3_CHANGES.md) ·
[Current public-news runs](https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/news-research.yml)
