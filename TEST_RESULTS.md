# Stock algorithm: first historical testing results

Completed November 29, 2026.

## Decision: keep the learner as an unproven challenger

The adaptive policy produced lower compound annual returns than the non-learning equal-mixture control in 72 of 84 original matched scenarios and 36 of 42 additional cash-precision scenarios. It slightly reduced drawdown in several cases. These scenarios overlap and are not independent statistical experiments.

No model parameters were selected to improve the observed results. The original comparison set was frozen before the first empirical strategy output. A later cash-data precision sensitivity is explicitly identified as post hoc. No candidate was promoted to real-money trading.

The current evidence favors retaining simpler controls while investigating whether a better specified learning objective can justify its complexity. It does not prove that learning cannot work, and it does not establish any deployable investing edge.


## SPY, January 2, 2018–December 31, 2025

Base assumptions: 10 basis points per one-way trade, prior completed-session signals, and the daily Treasury-bill return proxy. Figures are simulated before tax and before unmodeled execution/subscription costs. The reinvesting benchmark begins at 95% equity; its weight subsequently drifts. The 50/50 control rebalances monthly.

The learner returned about 7.17% annually versus 7.52% for its fixed mixture. A static 50/50 equity/cash control returned about 8.73%, with a somewhat deeper drawdown. Buy-and-hold returned more while bearing substantially more equity risk; a return-only comparison would hide that difference.

| Strategy | Annualized return | Largest daily-close drawdown | Ending $10,000 | Average equity weight |
| --- | --- | --- | --- | --- |
| Cash proxy | 2.79% | 0.00% | $12,457 | 0.0% |
| Buy and hold; dividends to cash | 13.12% | -31.30% | $26,795 | 91.7% |
| Buy and hold; dividends reinvested | 13.76% | -32.35% | $28,032 | 96.5% |
| Static 50% equity / 50% cash | 8.73% | -17.59% | $19,528 | 50.1% |
| 200-day trend | 8.91% | -23.94% | $19,796 | 75.3% |
| Trend ensemble | 8.27% | -25.18% | $18,874 | 71.6% |
| Volatility sizing only | 9.52% | -27.57% | $20,686 | 76.6% |
| Trend + volatility sizing | 7.17% | -22.12% | $17,395 | 62.9% |
| Trend + volatility + trade band | 7.16% | -22.09% | $17,382 | 62.8% |
| Adaptive learner | 7.17% | -15.47% | $17,400 | 54.2% |
| Fixed equal mixture | 7.52% | -16.26% | $17,862 | 55.9% |

![Historical results](market_testing_summary.png)


## Results across periods and ETFs

Early SPY history includes the dot-com decline and financial crisis; later history includes different market conditions. The trend control looks stronger in the early period and weaker in later periods. No single early-period success is treated as universal evidence.

All entries below are CAGR. The 2026 January–September interval was also evaluated, but its short-window annualization is excluded from this main comparison. It is now consumed data, not an untouched holdout. QQQ/IWM checks cover existing surviving ETFs, not a representative universe of individual stocks.

| Asset / period | Dates | Reinvesting buy & hold | 200-day trend | Fixed mixture | Adaptive |
| --- | --- | --- | --- | --- | --- |
| SPY / development | 1994-02-01 to 2009-12-31 | 7.15% | 10.70% | 7.81% | 7.85% |
| SPY / validation | 2010-01-04 to 2017-12-29 | 13.26% | 9.39% | 7.32% | 7.26% |
| SPY / later evaluation | 2018-01-02 to 2025-12-31 | 13.76% | 8.91% | 7.52% | 7.17% |
| SPY / full | 1994-02-01 to 2026-09-30 | 10.61% | 9.80% | 7.63% | 7.54% |
| QQQ / cross asset | 2004-01-02 to 2025-12-31 | 14.30% | 10.07% | 8.14% | 7.94% |
| IWM / cross asset | 2004-01-02 to 2025-12-31 | 8.23% | 4.88% | 4.33% | 4.08% |

## Does the learning contribution survive uncertainty checks?

Paired circular-block bootstraps use 4,000 repetitions with a fixed seed. Blocks of 3, 6 and 12 months were retained. For 2018–2025 SPY, the exploratory intervals for the learner-minus-fixed mean return are negative under all three block lengths.

These intervals preserve some dependence but do not correct for the complete model-selection process, historical knowledge, overlapping scenarios or provider revisions. They are diagnostic evidence, not a formal guarantee or a claim of independent repeated success/failure.

The learner had a larger average cash-expert weight than the fixed 25% allocation and slightly less equity exposure. Its asymmetric downside penalty could contribute to that conservatism, but this is an interpretation requiring a separately declared ablation. The code was not changed to remove the penalty after seeing losses.

| Asset / period | Annualized mean difference | Exploratory 95% interval | Monthly observations |
| --- | --- | --- | --- |
| SPY / development | +0.037 pp | -0.122 to +0.210 pp | 190 |
| SPY / validation | -0.061 pp | -0.190 to +0.071 pp | 95 |
| SPY / later evaluation | -0.352 pp | -0.562 to -0.149 pp | 95 |
| SPY / full | -0.087 pp | -0.193 to +0.024 pp | 391 |
| QQQ / cross asset | -0.197 pp | -0.357 to -0.035 pp | 263 |
| IWM / cross asset | -0.278 pp | -0.505 to -0.061 pp | 263 |

## Costs, signal age and cash-data precision

The original campaign varied one-way modeled costs across 10/25/50 basis points, signal age across 1/2 completed sessions, and cash between the daily Treasury-bill proxy and zero interest. Signal age is stale information, not a simulated order-routing delay.

The daily RF file reports rates at two decimal percentage points, which can round low daily returns to zero. To test this limitation, an additional proxy applies the previous completed month's RF-equivalent daily rate to the current month. It uses no future month return, but it is still a backward-looking proxy, not an actual broker yield or a verified historical publication schedule.

With that higher-precision sensitivity, SPY 2018–2025 adaptive CAGR is 7.09%, versus 7.44% for the fixed mixture. The qualitative learning result is unchanged. All 462 additional comparisons are retained separately; none is relabeled as predeclared.


## Data and accounting audit

Explicit-date Yahoo Finance requests returned daily bars; the range=max probe returned monthly bars despite interval=1d and was rejected. The original payload is preserved so this retrieval failure remains visible. A separate Stooq probe returned HTML and was not used as price data.

Across the three ETF datasets, no duplicate dates, missing French-reference sessions or OHLC ordering violations were found. Reference-session agreement is not an independent exchange-calendar certification. Split neighborhoods and reconstructed dividend-inclusive growth were checked against provider adjusted-close growth.

The primary issuer source reports SPY's September 2026 distribution as $1.888834; the price provider rounds it to $1.889. Yahoo adjusted-close one-year growth to September 30, 2026 is 15.713%, versus the issuer's 15.66% market-value total return. The issuer uses a closing bid/ask midpoint and its reinvestment convention, so this is a limited consistency check, not exact tick-level validation.

A separate cash-flow ledger matched both buy-and-hold conventions in 14 base cases. The largest absolute difference was $5.82e-11. Twenty-six software checks passed, including future-price invariance on real data, duplicate feedback rejection and non-backdated news observation.

| Asset | Daily bars | First | Last | Missing reference sessions | OHLC failures | Cumulative growth discrepancy |
| --- | --- | --- | --- | --- | --- | --- |
| SPY | 8475 | 1993-01-29 | 2026-09-30 | 0 | 0 | 0.073% |
| QQQ | 6933 | 1999-03-10 | 2026-09-30 | 0 | 0 | 0.000% |
| IWM | 6625 | 2000-05-26 | 2026-09-30 | 0 | 0 | 0.098% |

## News/OSINT pipeline: 208 real disclosure events

The illustrative universe was fixed as AAPL, MSFT, NVDA, JPM and XOM before inspecting news outcomes. SEC recent submissions and 62 overlapping historical metadata archives were processed. Original Form 8-K records containing Item 2.02 were collected for 2016–2025; amendments were excluded.

208 distinct issuer/date events produced 624 resolved 1/5/20-session windows. Entry is the first session strictly after the later of the filing date and reported New York acceptance-calendar date. Adjusted opening prices and subsequent adjusted closes define returns; SPY is the market comparison.

The event evidence ledger records actual current retrieval times. A 2025 as-of query returns no events because this system did not observe them then. The historical study instead uses an explicitly retrospective filing-date proxy. SEC acceptance is not guaranteed first public availability, and the original earnings release may precede the filing.

This table describes unsigned post-filing behavior. It is not a prediction score, a profitable strategy, sector/beta-adjusted alpha or a causal estimate. Five surviving firms are not a representative universe; overlapping windows and repeated issuers are dependent. Item 2.02 metadata do not quantify earnings or guidance surprise. No best stock or holding period was selected from these outputs.

| Holding sessions | Event windows | Mean stock minus SPY | Mean less 20 bps illustration | Fraction above SPY |
| --- | --- | --- | --- | --- |
| 1 | 208 | -0.075% | -0.275% | 44.7% |
| 5 | 208 | 0.172% | -0.028% | 49.5% |
| 20 | 208 | 0.354% | 0.154% | 53.4% |

## What the market diagnostics show

On the downloaded SPY history, lag-one daily-return autocorrelation is about -0.082, while lag-one absolute-return autocorrelation is about +0.275. Sample excess kurtosis is about 11.85. These descriptions are consistent with weak short-horizon directional structure and persistent changing risk, but do not establish a net trading edge.

The diagnostics are retained for SPY, QQQ and IWM. A new signal chosen after examining them would be another post hoc hypothesis requiring fresh validation. No indicator or lookback was optimized from these sample statistics.


## Limits that affect the investment conclusion

This is retrospective research using current-vintage provider records, not a pristine point-in-time institutional database. The original parameters were frozen before this campaign, but the historical periods and broad market events were already known. Historical knowledge can influence design even without a formal parameter sweep.

Orders fill completely at the daily open with a constant notional cost. Actual spreads, opening-auction access, partial fills, impact, latency, missed trades and capacity are not reconstructed. The model permits fractional split-normalized units; these are not quantities that can be copied directly into live orders.

Cash distributions become available on ex-date rather than payment date. The reinvesting benchmark reinvests at ex-date close as an explicit research convention. Cash interest is credited using a simplified session convention. These approximations need correction or sensitivity analysis before brokerage use.

No taxes, tax-lot selection, subscription costs or actual broker cash yields are modeled. Ending positions are marked to close without a forced sale/exit fee. Drawdowns use daily closes and can understate intraday loss. CAGR and approximate annualized Sharpe over short intervals are unstable.

Each period resets capital and learner state. Independently reset windows must not be stitched into a fictitious continuous portfolio. Raw snapshots, decisions and hashes permit reproduction, not independent certification of every provider value.


## Next technical checkpoint

Retain the simpler baselines and the failed adaptive version as a documented challenger. First agree on the objective: higher wealth, a lower drawdown, or an explicit utility tradeoff. The current reward intentionally penalizes downside and therefore cannot be judged by win rate alone.

For a second, separately registered learning experiment, test one economically justified reward/learning-policy change against the fixed mixture and static exposure controls. Preserve the first campaign as used data; do not call its periods untouched again.

For news, extract original release content and a defensible prior expectation or guidance baseline before fitting a signed signal. Quantify surprise, financial materiality and entity exposure. Geopolitical or sanctions event families remain research designs, not empirically validated trading modules.

A forward paper system still needs a reliable feed, durable host, broker simulator, reconciliation, actual collection timestamps and operational monitoring. No brokerage account was created and no continuing process is running after these batch scripts finish.


## Sources and reproducible evidence

Market data: Yahoo Finance chart payloads, original URLs and hashes in data/raw/download_manifest.json and news_download_manifest.json. Yahoo adjustment-method documentation is linked below. Raw quotes and adjusted prices remain provider data, not exchange-certified execution records.

Cash data: Kenneth French daily and monthly Fama/French factor files. The RF documentation distinguishes its source transition in June 2024. Both original files and the cash-precision amendment are retained.

Corporate disclosure data: SEC submissions API snapshots, archived metadata payloads, event URLs and original record hashes. Form 8-K Item 2.02 and SEC timestamp/dissemination documentation informed the event definitions.

Evidence files: TEST_PLAN.json; AMENDMENT_RF_PRECISION.json; results/comparison.csv; results/cash_precision_sensitivity.csv; results/bootstrap.json; results/independent_ledger_checks.json; results/software_checks.txt; results/news/audit.json. Source, code and result files are supplied in the complete research archive.

- [Yahoo adjusted-close methodology](https://in.help.yahoo.com/kb/adjusted-close-sln28256.html)
- [Kenneth French factor definitions](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library/f-f_factors.html)
- [Kenneth French data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)
- [SPY issuer fund information and returns](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy)
- [Issuer distribution records](https://www.ssga.com/us/en/individual/resources/documents/etf-dividend-distributions)
- [SEC submissions API documentation](https://www.sec.gov/search-filings/edgar-application-programming-interfaces)
- [Official Form 8-K](https://www.sec.gov/files/form8-k.pdf)
- [SEC timestamp and dissemination FAQ](https://www.sec.gov/about/webmaster-frequently-asked-questions)
