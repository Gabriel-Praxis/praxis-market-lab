# Reward-rule experiment — November 29, 2026

The extra downside penalty explains part of the original learner's cash bias. Removing it increased returns, stock exposure and drawdown magnitude in all 24 matched scenarios. It beat the fixed equal mixture in 13 of 24. This does not establish predictive skill or justify promoting the revised learner.

## What changed

Only the reward's extra downside penalty changed from 1 to 0. The original rule doubles negative log returns relative to cash; the alternative applies symmetric log excess returns. Experts, learning speed, decay, reward clipping, limits and timing stayed fixed. The default still uses the original rule; archived checkpoints remain compatible.

The plan was fixed before this run, after seeing the first campaign. These are overlapping, reused historical periods, not independent trials or an untouched holdout. There was no parameter search.

## Results

Six asset/time windows × two cash proxies × two cost assumptions produced 24 matched scenarios and 120 strategy rows. The revised learner earned higher returns than the original in 24/24, held more equities in 24/24, and had a larger maximum drawdown in 24/24. These counts describe this snapshot, not statistical significance.

SPY, January 2, 2018–December 31, 2025, daily risk-free cash proxy, 10 basis points one-way costs:

| Strategy | CAGR | Maximum close drawdown | Average equity exposure |
|---|---:|---:|---:|
| original_adaptive | 7.17% | -15.47% | 54.19% |
| neutral_reward_adaptive | 7.52% | -16.37% | 57.03% |
| equal_mixture | 7.52% | -16.26% | 55.93% |
| constant_50 | 8.73% | -17.59% | 50.09% |
| buy_hold_reinvest | 13.76% | -32.35% | 96.48% |

The two mixture returns round to the same 7.52%; exact CSV values differ. Average close exposure is not a complete risk measure. Returns and drawdown comparisons alone cannot isolate timing skill. In this example, the simpler 50% equity control still earned more than either learner.

## Verification and limits

All 31 software tests passed, including five new tests for reward compatibility, checkpoint persistence and future-data isolation. Original-policy CAGRs reproduced the preserved campaign to within 9.1e-17. Input hashes and all comparisons are retained. Software correctness does not validate the economic hypothesis.

Retain the original data conventions: current-vintage historical prices, simulated next-open execution, constant costs, simplified cash interest, ex-date dividend cash and no taxes. No live fills, fresh news forecasting, ongoing learning service, or deployable edge have been established. The learner allocates one ETF versus cash; it does not select individual stocks.

## Next experiment

Freeze the original, revised and fixed-mixture policies side by side for prospective shadow records. Record the information available, intended action and timestamp before its outcome. Use an exposure-matched fixed allocation as an additional control, set from past data before observation begins. Do not select it using future realized exposure. Evaluate net excess return, drawdown, turnover and calibration on complete future observations. Keep variants frozen for the evaluation block; log changes as new experiments.

News work needs point-in-time first-seen timestamps and measures of surprises relative to expectations. An unsigned SEC filing-event return sample cannot supply those features by itself. Build that dataset before claiming a news-based signal.

## Reproduce

Use the complete campaign layout in the accompanying package. From its root:

```sh
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s src -v
python3 src/reward_ablation.py --campaign . --out results/reward_ablation_rerun
```

The original campaign files and first results are preserved. The site explorer's existing 1,386 comparisons are separate from these 120 follow-up rows.
