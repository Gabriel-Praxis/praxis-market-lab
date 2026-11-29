# Weekly and intraday research — November 29, 2026

Both modules were implemented and replayed against historical snapshots. No simulator orders or ongoing worker were started. No algorithm was promoted.

## Intraday finding

The frozen opening-range breakout lost money in all nine asset/cost cases (three ETFs × three costs). It beat the session-hold control in all nine, but staying in cash beat both trading rules. Less loss than a losing control is insufficient evidence of an investing edge.

The eligible sample covers September 3–November 25, 2026: 59 complete regular sessions for each ETF. Each source returned 4,645 timestamps (13,935 total); one irregular/incomplete November 27 grid was excluded per asset. Extended-hours rows, if present, were not traded. Eligibility is determined from observed bars, not an independently sourced exchange calendar; missing whole sessions may go undetected. Results apply only to retained full-length sessions.

At 5 basis points per side (modeled combined spread/slippage/fees, not a broker fee quote), starting with $10,000:

| ETF | Breakout return | Session-hold control | Breakout drawdown |
|---|---:|---:|---:|
| SPY | -3.54% | -14.04% | -6.24% |
| QQQ | -5.86% | -15.74% | -8.21% |
| IWM | -2.48% | -16.41% | -5.31% |

The first six five-minute bars define the opening range. A later completed close above that high triggers entry at the next bar's open. There is at most one long entry per day, with a scheduled 15:55 open exit, zero overnight holdings and a 95% allocation target. Latest signal is the 15:45 bar; entry is at 15:50. The controls are cash and a 09:30-to-15:55 session hold. There are no stops, shorts, leverage, news features or intraday learning.

The 27 intraday rows include all three rules at 1, 5 and 10 basis points per side on SPY, QQQ and IWM. No annualized return or Sharpe is reported for this short sample. Bar-close drawdown can miss losses within a five-minute interval.

## Weekly finding

Weekly replay uses the original daily indicators and a first-session-of-ISO-week rebalance. It does not implement a newly trained weekly predictor, a fixed seven-day holding period or a weekly learner. The 108 rows cover three ETFs, two reused windows, two costs and nine original strategies/controls. Windows are 2018–2025 and January–September 2026; cash uses the previously defined lagged monthly risk-free proxy.

For SPY in 2018–2025 at 10 basis points per side, weekly SMA timing earned 9.42% annualized versus 8.86% for its archived monthly version. Weekly generated 338 trades versus 84 monthly. The weekly reinvested buy-and-hold control earned 13.75% annualized. This is mixed retrospective evidence, not proof weekly trading is superior. The explorer retains every rule and cost, including failures; short windows display total return rather than annualizing them.

## Evidence and limitations

The test plan was fixed before this campaign, after earlier daily research. The weekly dates are reused history. The recent intraday sample is exploratory and not a pre-registered forward holdout. The asset/cost cases overlap, so they are not independent experiments. No threshold or lookback search was performed.

All 50 software tests passed in the full archived validation layout, including 11 new tests for next-bar execution, an independent trade ledger, weekly timing, cost effects, invalid input, session gaps and future-data isolation. Separately, 36 SPY monthly comparisons reproduced archived CAGRs to within 9.8e-17. Passing software checks establishes implementation properties, not profitability.

The intraday source is the public Yahoo chart endpoint; the raw responses, request URLs, retrieval times and hashes are retained. It is not an execution-grade feed or immutable point-in-time database. A diagnostic cross-resolution audit compared 19 overlapping sessions per asset with the older daily snapshot. Largest open discrepancy was about 3.36 basis points and largest close discrepancy about 3.15 basis points; these were retained, not reconciled away. Intraday last-bar closes and daily official auction closes need not match. This is one provider, not independent vendor verification.

Fills at recorded bar opens are a simulation. There is no bid/ask depth, queue model, liquidity capacity, actual latency or guaranteed next-open execution. Costs are constant scenarios. Flat-overnight intraday rules earn zero cash interest and receive no distributions. Weekly results retain the earlier daily model's current-vintage data, ex-date dividend credit/reinvestment, fractional units, simplified cash interest and omission of taxes, settlement restrictions and execution constraints. The cap is an allocation target under the original fee convention.

## Next work

Do not tune this failed breakout until it wins the same 59 sessions. First obtain a longer, better-audited intraday dataset spanning different market conditions, and reserve an untouched evaluation block. Compare any new idea under its own recorded plan with exposure-appropriate controls. The paper connection remains a separate local-computer setup task. Keep monthly, weekly and intraday evaluations separate; a single learner has not earned the ability to switch among them.

Yearly and multiyear investing remain outside this new campaign. They require separate portfolio hypotheses and long historical evaluation, not annualized results from this short day-trading sample.

## Reproduce on Windows later

Extract the campaign ZIP and open PowerShell in its root:

```powershell
py -m pip install -r requirements.txt
py -m unittest discover -s src -v
py src/run_horizon_campaign.py --data data --out rerun
```

The compact package includes 22 directly runnable tests (11 existing core tests and 11 horizon tests). The separate 50-test validation log uses the full earlier v3 layout plus subsequent tests. No credentials or network fetch are needed to replay the saved inputs. The intraday time zone dependency is included for Windows.

Providers retain rights to their datasets; this archive grants no new redistribution or commercial-use license. Source and prior campaign conventions remain available in the original v3/v4 research packages.
