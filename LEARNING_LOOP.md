# Continual learning: implemented feedback loop and deployment boundary

Updated November 29, 2026.

## What is implemented now

An online, stateful learner changes the mixture of four frozen paper strategies:

- cash;
- the original 200-close trend rule;
- the 63/126/252-session trend ensemble;
- volatility-only sizing.

It starts with equal expert weights. After completed monthly outcomes become available, it updates their scores and weights. It saves the scores, settings, prior observations and weight changes. A subsequent invocation resumes this state instead of learning from scratch.

This is online expert weighting, a simpler feedback-learning setup than deep reinforcement learning. It does not invent new indicators, rewrite its code, infer new news patterns, or optimize a neural network. Those would be separate candidate-generation and validation tasks. The fixed expert set deliberately lets us check whether adaptation helps before adding flexible pattern search.

`adaptive_backtest.py` replays the feedback loop chronologically and compares the adaptive allocation with the exact same expert-target mixture held at fixed equal weights. The original eight fixed strategies remain available separately. `feedback_step.py` resumes a checkpoint and applies one new completed observation for use by a future paper-data pipeline.

## The actual update rule

For expert i in completed month t:

1. Read its net paper return, including modeled trading costs, and the same month's cash return.
2. Compute log excess return: x = log(1 + expert_return) - log(1 + cash_return).
3. Reward = x + min(0, x), clipped to the interval [-0.20, 0.20]. Negative excess results receive twice the penalty before clipping.
4. Update score: score_i = 0.95 * previous_score_i + 2.0 * reward_i.
5. Apply a numerically stable softmax to the four scores.
6. New expert weight = 0.10 + 0.60 * softmax_weight.

Weights sum to one. Every expert retains at least 10%; no expert exceeds 70%. The score-decay factor discounts older outcomes. These settings are declared research defaults, NOT optimized values or a mathematical guarantee of improvement. Changing them creates new trials that need fresh evaluation.

At the next scheduled monthly rebalance, the allocator computes the weighted average of the experts' current equity targets. It trades that target in its own simulated account and pays its own modeled transaction costs. It does not manufacture a portfolio return by averaging backtest equity curves. Shadow experts pay their own hypothetical costs for feedback; those costs are not debited a second time from the allocator.

The cash expert changes the available market exposure. With the 10% cash-expert minimum and a 95% individual target cap, intended aggregate equity exposure cannot exceed 85.5% at rebalancing. It can drift between rebalances. This is a property of the experimental setup, not a recommended personal allocation. The equal-mixture control has the same expert set so that this structural cash allocation does not masquerade as learning skill.

## Outcome timing and attribution

Only completed calendar months are consumed; the initial potentially partial month is excluded in replay. The result used to update weights closes before the following decision. Incomplete, missing or future-dated feedback is rejected. Duplicate or out-of-order periods are rejected. The checkpoint records the raw observation and the before/after weights.

The learner uses outcomes of frozen SHADOW policies. These are observable in a paper simulation but remain counterfactual execution estimates for policies that were not traded. Accurate shadow modeling is essential. A live broker fill for one action does not reveal the real fill the other experts would have obtained.

The current implementation updates monthly, not after every tick. An algorithm can continually record decisions while waiting for a defined outcome horizon to finish. Rewarding an unfinished trade or an event whose forward-return window has not ended would introduce incorrect labels.

## Run the replay

```sh
python3 adaptive_backtest.py SYNTHETIC_EXAMPLE.csv --out adaptive_demo
python3 adaptive_backtest.py VERIFIED.csv --start 2013-01-01 --end 2019-12-31 --out adaptive_validation
```

The first command uses invented data and verifies operation only. Output includes account curves, simulated orders, decision weights, summary statistics and a learner checkpoint. Replay starts a new model each run; it does not silently restore a model trained on later data.

## Resume incremental feedback

```sh
python3 feedback_step.py SYNTHETIC_FEEDBACK.json --state paper_state.json --as-of 2026-02-02T14:30:00Z
```

`SYNTHETIC_FEEDBACK.json` is an invented completed-outcome demonstration, not an actual January trading result. Running the command a second time with the same checkpoint rejects the duplicate. A real observation must contain all four experts' net returns, a matching cash return, a completed period and the timestamp at which its outcomes closed. The consumer must verify the supplied data; the learner cannot establish that a return record is truthful or economically realistic.

The checkpoint is replaced atomically to avoid partial writes. A future continuously running process can call this update after each new completed monthly observation. The package does not currently run such a process, collect market/news data, or connect to a brokerage. Nothing continues to execute after this session merely because these files exist. No money or account credentials are involved.

## How this connects to news and OSINT

The event log establishes what information existed at a decision time. A future prediction model can learn from features such as verified guidance changes or a documented exposure to an event. That requires a separate timestamped event/outcome dataset and a specified forecast horizon. Unresolved event outcomes must remain pending.

Do not feed unverified social claims, later-corrected articles or retrospective language-model knowledge into an earlier decision. Keep original text or legally usable extracts, publication and processing times, entity mapping version, feature-extractor version and missing-value flags.

For probabilistic news forecasts, track calibration and an appropriate score such as Brier score or log loss after outcomes resolve. For trading, separately evaluate net return, drawdown, exposure and costs. The present expert allocator does not output event probabilities; it does not claim to improve a prediction-accuracy metric.

## A research loop that can improve or reject itself

1. Observe and timestamp verified information.
2. Produce a paper decision using the current frozen specification.
3. Record the action, expected mechanism, exposure and execution assumption.
4. Wait until the outcome horizon is complete.
5. Compare the observed result with cash, fixed policies and the non-learning mixture.
6. Update bounded weights; preserve the full audit trail.
7. Periodically assess the adaptive POLICY on untouched sequences, including all updates.
8. Keep it as a challenger if evidence is weak; a losing learner should not promote itself.

Steps 4–6 and chronological replay are implemented for the fixed price/volatility experts. Full ingestion, paper execution, prediction scoring, drift tests and automatic challenger promotion are not implemented. The learning mechanism itself must be frozen before evaluation. Otherwise continual learning becomes continual overfitting.

Do not use win rate alone as the reward: many small wins can be overwhelmed by one large loss. Do not reward increased leverage or hidden tail exposure as if it were new forecasting skill. A drawdown limit is an operational rule, not an assurance that gaps cannot exceed it.

## Research basis and limits

- Arora, Hazan & Kale (2012), [The Multiplicative Weights Update Method](https://theoryofcomputing.org/articles/v008a006/v008a006.pdf). Full survey opened. Supports the expert-weighting framework. Our score decay, clipping, reward and floor are adaptations; its theoretical bounds are not being claimed for our implementation.
- Cover, [Selected Publications on Portfolio Theory](https://isl.stanford.edu/~cover/portfolio-theory.html). Author's overview opened. Universal-portfolio theory studies comparison with a hindsight-selected constant portfolio; asymptotic theory is not a short-term profit promise or a validation of our fee model.
- Besbes, Gur & Zeevi (2015), [Non-Stationary Stochastic Optimization](https://business.columbia.edu/sites/default/files-efs/pubfiles/6022/Besbes_Gur_Zeevi_nonstationary.pdf). Full research paper opened. Formalizes difficulty from changing environments. It does not show that our decay factor adapts optimally to markets.

See the overfitting, costs and out-of-sample sources in RESEARCH.md for the investment-specific reasons to test the entire adaptive policy rather than a favorable historical snapshot of its weights.
