# Data quality and execution audit — November 29, 2026

The calendar audit and delayed-entry follow-up are complete. This campaign does not claim a longer intraday history, an active forward test or a profitable strategy. It improves the evidence around the preserved v5 sample.

## Findings

Across SPY, QQQ and IWM, the schedule expects 60 sessions from September 3–November 27, 2026: 59 full sessions and one scheduled early close. There are no wholly missing sessions, missing timestamps on the expected grid or off-grid timestamps in that interval. There are still data defects: SPY and IWM each have null OHLCV fields at 12:50 and 12:55 Eastern on November 27. QQQ's early session has usable values on its entire 42-bar grid.

Each asset also has one record at exactly the November 27 13:00 close boundary. It is counted separately, not treated as a new tradable five-minute bar. This avoids misclassifying the known early close as 36 missing afternoon bars. All early sessions remain outside the unchanged v5 full-session trading rule. The 59 retained full sessions per asset have no grid or OHLCV failures under the implemented checks.

These checks are not proof prices are correct: there is no independent quote vendor, halt feed, spread or executable liquidity verification. A calendar model can miss unscheduled closures. Null fields are retained and flagged, not imputed or silently removed. A CSV-normalization round trip reproduced the audit findings exactly, including the nulls.

## Delayed-entry results

The breakout still loses in all 27 asset/cost/delay cases. The full table has 81 strategy rows: 27 repeat the v5 baselines and 54 add delay scenarios. They are overlapping comparisons of reused data, not independent trials or new holdout evidence.

At five basis points per side, over the same 59 eligible full sessions:

| ETF | Earliest next-bar open | 5 minutes later | 10 minutes later |
|---|---:|---:|---:|
| SPY | -3.54% | -3.68% | -3.43% |
| QQQ | -5.86% | -6.64% | -7.00% |
| IWM | -2.48% | -2.60% | -3.27% |

Delay changes the simulated fill time, not the signal. The first column uses the v5 assumption: fill at the next bar open, exactly when the signal bar ends. The other columns wait another five or ten minutes. These are coarse processing-delay stress cases, not calibrated latency estimates. The 15:55 scheduled exit remains unchanged. An entry delayed to or beyond that exit is skipped, which also changes trade count in some cases. Cash and session-hold controls do not receive delayed entries.

The original no-extra-delay cases reproduce all 27 v5 final values exactly. No delay was selected as a winner and no policy is promoted. No quote-depth, capacity, queue or broker-fill model has been added.

## Longer-history acquisition route

No longer intraday history has been acquired in this campaign. The old 59-session sample cannot establish robustness across years.

The preferred first access check is Alpaca using paper credentials privately on the user's own Windows computer. Current documentation lists stock history since 2016 and a free Basic tier. Its IEX feed is a single-exchange feed, distinct from consolidated SIP data. Available history and permissions still need an authenticated probe for this account. We will explicitly record provider, feed, adjustment settings, timestamps and missingness rather than blend IEX with Yahoo or call it consolidated data.

Alpha Vantage documents historical intraday access back to 2000 but marks historical intraday access as premium. It is an alternative to evaluate if the accessible Alpaca data cannot support the study. No subscription, purchase, new credential or broader account permission has been created.

Before any paid recommendation, establish available dates, symbols, granularity, entitlements, total cost and permissible use. Keep any licensed raw data private unless its terms authorize publication. The offline audit now accepts normalized CSV with timestamp,open,high,low,close,volume columns; this validates structure and calendar coverage, not feed provenance or licensing.

Proposed longer-history investigation: 2018–2022 for development, 2023–2024 for checking frozen rules, and 2025–September 2, 2026 as a later unqueried intraday block if access is available. These dates overlap already studied daily market history; do not describe them as a completely untouched market holdout. Freeze each new experiment before viewing its designated intraday outcomes.

## Prospective evaluation reservation

PROSPECTIVE_EVALUATION_PLAN.json reserves a 60-full-session shadow evaluation design. It is NOT armed or collecting. After the Windows worker, private credentials, feed and recovery checks are verified, record readiness and fix the next 60 scheduled full-session dates before the first decision. Earliest possible start is November 30, 2026. No missed day may be enrolled retrospectively as a forward decision.

The failed breakout remains a shadow benchmark under its recorded rules, not a promoted money-making strategy. The primary modeled cost is five basis points per side, with one and ten as declared robustness cases. Source hashes are retained. A changed feed or strategy creates a separate experiment. This local reservation is not third-party preregistration or trusted timestamp attestation.

For an actual forward run, eligibility must come from the calendar known before the session, not knowledge that all future bars will be complete. Missing data discovered later must not erase a day or an earlier trade. Keep outage, missing and unresolved outcomes visible. The existing full-session filter is a retrospective data-quality convention; no streaming execution policy is implemented here.

## Verification

All 63 software tests passed in the full archived validation layout, including 13 new audit/delay tests. The compact v6 package contains 35 directly runnable core, horizon and audit tests. Cases cover whole-session gaps, null fields, early closes, closing prints, duplicate timestamps, UTC/local alignment, delayed fills, and skipped late entries. Twelve official 2026 holiday/early-close date checks passed against the saved modeled schedule; that is not verification of every date from 2018–2027.

The source schedule is generated by exchange_calendars 4.13.4, XNYS. A pinned snapshot is provided, so replay does not require installing the calendar library or contacting a service. The schedule library is an independently maintained model, not the exchange's official API. Prior research archives remain unchanged.

## Reproduce later on Windows

Extract the archive, open PowerShell in its root and run:

```powershell
py -m pip install -r requirements.txt
py -m unittest discover -s src -v
py src/run_data_execution_campaign.py --v5 v5_snapshot --schedule data/us_equity_schedule.csv --out rerun
```

Optional schedule regeneration requires calendar_requirements.txt and build_us_schedule.py. Normal replay uses only the saved calendar and v5 snapshots. No credentials or broker connection are needed. No order is sent.

## Primary sources checked November 29, 2026

- NYSE official core hours, holidays and early closes: https://www.nyse.com/trade/hours-calendars
- Calendar project implementation: https://github.com/gerrymanoim/exchange_calendars
- Alpaca subscription and history coverage: https://docs.alpaca.markets/us/docs/about-market-data-api
- Alpaca feed descriptions: https://docs.alpaca.markets/us/docs/historical-stock-data-1
- Alpaca pagination and bar parameters: https://docs.alpaca.markets/us/reference/stockbars
- Alpha Vantage intraday availability and premium designation: https://www.alphavantage.co/documentation/
