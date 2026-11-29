# Market behavior: evidence and algorithm research decisions

Research completed November 29, 2026. Scope: a small, unlevered US-equity/ETF paper-trading research project. See OSINT.md for the added news and public-intelligence workstream.

## Decision

Build a transparent research system around slow trends, realistic cash alternatives, volatility-aware sizing, and implementation costs. Treat every improvement as a hypothesis that must survive comparison with simpler rules. There is no verified profitable algorithm in this package, and no historical market backtest has been run here.

The main change from version 1 is experimental discipline: eight fixed comparisons, separate component tests, common evaluation dates, explicit data timing, cost scenarios, and an event evidence record. The software has been exercised on synthetic data only. Literature findings support studying these ideas; they do not certify this implementation.

## 1. What makes markets fluctuate

**Economic mechanism, not a fitted forecasting model:** a share represents a claim on uncertain future cash flows. Its value changes when expected cash generation, required returns, financing conditions, or the share count change. Fama and French use the dividend-discount identity to connect valuation, profitability and investment to expected returns [S19]. This is a useful organizing framework, not a reliable formula for tomorrow's price.

- **Cash-flow revisions:** demand, prices, margins, input costs, competition, taxes, supply disruptions, defaults, and guidance.
- **Discount-rate revisions:** safe interest rates plus compensation for risk. A business can improve while its share price falls if investors demand a larger return.
- **Trading pressure and available liquidity:** an order moves price according to the prices and quantities counterparties will offer. The same order can be harder to execute in stressed conditions.
- **Information and positioning:** announcements matter relative to prior beliefs; crowded exposure and financing constraints can amplify adjustments.

A 2026 Fed working paper distinguishes monetary-policy surprises, information about policymakers' reaction function, and information about the economy. Its evidence implicates yields and equity premia in stock-market responses [S13]. Therefore, a rule such as 'rate cut means buy' confuses a policy action with the information that action conveys. That conclusion is our research interpretation.

Separate the **reason a price changed**, the **ability to forecast the change before it happened**, and the **ability to profit after execution costs**. An excellent explanation can have no trading value.

## 2. Patterns with an evidence base, and their limits

| Phenomenon | What the evidence supports | What it does not establish | Project decision |
| --- | --- | --- | --- |
| Medium-term time-series momentum | Past own-asset returns predicted subsequent returns in a broad futures sample [S01] | A single long-only equity ETF must outperform buy-and-hold | Test a fixed slow trend ensemble |
| Long historical trend evidence | A diversified reconstruction spans many markets and economic periods [S02] | Reconstructed historic fills or future profits are guaranteed | Use it as a prior, not our track record |
| Volatility clustering and heavy tails | Financial returns exhibit changing risk and extreme observations [S03] | Large moves imply a known next direction | Size exposure and stress gaps; do not predict direction from volatility alone |
| Volatility management | Promising original factor results face substantial implementation and out-of-sample qualifications [S04–S06] | A 12% target improves every strategy | Test vol-only and trend-plus-vol separately |
| Short-run reversals | Liquidity and inventory risk help explain return reversals [S07–S08] | Every price drop is a dip worth buying | Defer high-turnover reversal trading |
| Earnings drift | Historical research finds continued adjustment after certain earnings/revenue surprises [S09] | Public earnings headlines are unexploited today | Establish timestamped expectations data before testing |
| Chart formations | A systematic study found incremental distributional information for some patterns [S10] | Named shapes reliably deliver net modern profits | No discretionary pattern labels or indicator shopping |
| Fundamental factors | Size, valuation, profitability and investment help describe average stock returns [S19] | Low nominal share prices are bargains | Later stock-selection project with point-in-time accounts |
| Machine learning | A major study found forecasting gains from nonlinear interactions [S20] | A chatbot or pretrained model supplies a deployable trading edge | Defer until data and simple benchmarks work |

### Trend: continuation depends on horizon

Moskowitz, Ooi and Pedersen studied 58 futures/forward instruments and documented continuation over roughly one to twelve months, with partial reversal over longer horizons [S01]. Distinguish this from cross-sectional momentum, which ranks winners against other securities. Neither concept means 'buy anything that went up yesterday.'

The long-run study combines different horizons and markets [S02]. Our 63/126/252-session voting rule is an engineering adaptation, not its portfolio. It is long-only, uses one ETF, has capped exposure, and compares equity total returns with cash. There is no justification for transferring the original portfolio's reported returns or Sharpe ratio to our version.

**Likely failure cases, to test:** sideways markets generate repeated false switches; sudden rebounds outrun slow reentry; prolonged cash periods can lag a rising market. These are implications of the rule, not measured performance here. Diversified futures trend results also do not prove that a stock-only timing filter will hedge every crash.

### Volatility: a risk forecast is not a return forecast

Cont summarizes volatility persistence and non-normal tails [S03]. Our interpretation is to make risk measurement conditional and to include extreme losses rather than treating all days as identical independent draws.

Moreira and Muir's published strategy scales factor exposure by inverse estimated variance [S04]. Cederburg and coauthors find that the attractive regression results do not translate into systematic real-time outperformance across their comparison set [S05]. A 2024 multifactor study also emphasizes costs and trade netting; its stronger combined portfolio findings do not validate a single-ETF volatility overlay [S06].

Our unlevered rule, target volatility divided by realized volatility, is **different from inverse-variance scaling**. Its cap prevents intentional leverage, not loss. The realized risk can exceed its target, especially between monthly decisions and during price gaps. Zero observed volatility results in capped exposure rather than an infinite position.

### Reversal and momentum can coexist

A temporary liquidity shock can reverse; new information can instead justify a lasting repricing. Nagel connects reversal returns to liquidity provision [S07]. Dai and coauthors distinguish effects of volatility and turnover and explicitly separate news-related components [S08]. Consequently, identifying a large negative return alone does not distinguish bargain, liquidity compensation, and deteriorating business conditions.

A future reversal study needs bid/ask or trade-quality data and a carefully defined holding period. A daily-close simulation with free fills is insufficient.

### Technical and AI patterns need precise hypotheses

Lo, Mamaysky and Wang's result warrants testing mathematically defined patterns, not declaring all chart reading useless [S10]. It also does not justify a collection of RSI, MACD and candlestick filters selected because their historical combination looks good.

Gu, Kelly and Xiu show that nonlinear forecasting methods can add value in a structured research setting [S20]. Our next step remains better data and valid evaluation; a more flexible learner increases the burden of controlling leakage and selection. A language model trained after a historic event may already encode the outcome. Fresh forward paper logs are especially important for any later language-model feature.

## 3. Why paper profits disappear

**Costs:** commissions are only one component. Spreads, adverse selection, latency, impact and missed fills matter. Novy-Marx and Velikov find that turnover and buy/hold distinctions materially affect implementability [S11]. We adapt that insight into a portfolio-weight no-trade band; we do not claim their stock-ranking method proved this exact band optimal.

**Publication and data mining:** Chen and Velikov's study of 120 anomalies estimates much weaker expected returns after several realistic adjustments [S12]. This is evidence against assuming that an academic anomaly transfers intact to an account. Their number is not an estimate of our strategy's future return.

**Selection across attempts:** Novy-Marx shows that combining selected signals can create strongly misleading backtests [S14]. Bailey and coauthors examine the probability that a selected in-sample winner underperforms out of sample [S15]. A holdout is necessary but can be contaminated by repeatedly inspecting it. Keeping failed trials is part of the evidence.

**Execution under stress:** the SEC's report discusses both normal-market benefits and stress-period risks of algorithmic trading [S16]. Our interpretation is that execution assumptions must get worse in adverse scenarios; a backtest cannot assume normal liquidity exactly when a strategy urgently exits.

## 4. What changed in the algorithm

The code declares these settings before looking at actual market results:

1. **Control accounts:** cash, 95% initial buy-and-hold, and monthly 50/50 equity/cash. The last helps identify whether lower drawdown simply comes from less equity exposure.
2. **Original strategy control:** the 200-completed-close price average, held at 95% or zero.
3. **Trend-only experiment:** equal votes for positive 63-, 126-, and 252-session equity-over-cash total returns. Exposure is 95% times the positive-vote fraction.
4. **Vol-only experiment:** min(95%, 12% divided by 63-session annualized realized volatility).
5. **Combined experiment:** volatility weight times the trend vote fraction.
6. **Trading-cost experiment:** the combined target with a five-percentage-point no-trade band; full exits bypass the band.

12%, 95%, five points and those windows are illustrative fixed settings. They have not been fitted, proven optimal, or matched to Gabriel's finances. Comparisons share dates and capital. The stress runner retains all eight comparisons across three one-way cost assumptions and two signal ages: 48 outputs, not 48 discoveries.

The engine records total return, close drawdown, realized volatility, approximate Sharpe, transaction counts, cost, gross traded notional, and average equity exposure. It retains the input hash and signal timestamps. It does not select or deploy a winning model.

The new diagnostics describe return and absolute-return autocorrelation, tails, and overnight price gaps. These are sample descriptions. Any signal derived from examining them would be another trial that must be logged and validated.

## 5. Data required before optimization is legitimate

For a broad ETF, acquire verified daily opens/closes, splits, cash distributions, and an achievable cash-return alternative. Use a long record covering multiple market environments; if choosing an ETF introduced later, do not silently fabricate its earlier prices from a different asset. The engine requires consistent split-adjusted prices without dividend adjustment plus compatible cash distributions.

For individual stocks add historical security identifiers, constituent membership, delisting returns, share counts, and financial reporting availability. A list of today's successful companies is not a historical universe. For fundamentals, the fiscal-period end is not the public release date. Retrospectively revised accounts must not appear in an earlier signal.

French's research-return library supplies factor benchmarks, but factor returns are not executable ETF quotes. Its documented 2025 change in CRSP processing affects return construction and distribution reinvestment conventions [S17]. Record provider vintage and methodology rather than silently merging different series.

For macro inputs use the version available at the time. ALFRED records original and revised data vintages [S18]. A revised unemployment or GDP value cannot be substituted into an earlier decision without checking availability.

## 6. Evaluation protocol and rejection conditions

**First define the objective.** Higher absolute wealth, higher return per unit of risk, and a lower loss profile are different objectives. Use a provisional research objective of improving the return/drawdown tradeoff relative to buy-and-hold and the static exposure control. Gabriel's actual risk limit remains unspecified; no personal allocation is inferred.

**Freeze a small comparison set.** Store the hypothesis, settings, data version, benchmarks, decision time, execution time and all failed attempts. The included experiment settings are fixed, not a giant parameter search.

**Use chronological development, validation and a final reserved interval.** Earlier observations may initialize features; future observations cannot select parameters. Repeated development/validation windows can assess stability. These code runs are fixed-policy evaluations, not an implemented walk-forward optimizer. Each run resets positions and must not be stitched into a fake continuous portfolio.

**Check risk and return together.** Inspect market exposure, drawdown, recovery time, turnover, cash drag and cost sensitivity. Lower drawdown from keeping half the account in cash is not by itself predictive skill. Include trade timing sensitivity, bull markets, sustained declines, abrupt recoveries and sideways periods without choosing dates to flatter the model.

**Use uncertainty appropriate to dependence.** Before making statistical claims, add paired block-bootstrap intervals and a selection-aware analysis if many variants have been tried. Overlapping horizon returns and repeated stress runs are not independent observations. The current software computes no confidence intervals or significance tests.

**Reject or simplify a candidate when** its advantage disappears at plausible costs; one episode explains nearly everything; a small rule change reverses the conclusion; the return benefit is explained by a different risk exposure; the final holdout fails; or required data were unavailable in real time. These are research recommendations, not empirically established thresholds.

**Forward testing:** run frozen rules without capital at risk, check expected versus actual signals, reject duplicate orders, reconcile positions and simulate outages. A monthly strategy produces few decisions; several months can expose operational bugs but cannot establish durable economic profitability.

## 7. What this work has and has not accomplished

Completed: source-grounded hypotheses; counterevidence; controlled code comparisons; point-in-time event infrastructure; software tests and synthetic demonstrations.

Not completed: verified ETF dataset, empirical optimization, calibrated execution costs, stock selection, a historical news archive, a live news collector, statistical validation, paper brokerage integration, tax modeling or live deployment.

The next authorized research milestone is data validation followed by the fixed historical comparisons and a separate event-study dataset. Do not describe this package as a money-making system until that evidence exists.

## Evidence ledger: primary sources and access limits

Descriptions below are deliberately narrow. Research institutions' working papers express their authors' conclusions, not necessarily the institution's policy or an official endorsement. Several authors work for investment managers; treat that incentive as context and seek independent replication.

| ID | Primary source | Access and use in this research |
| --- | --- | --- |
| S01 | Moskowitz, Ooi & Pedersen (2012), [Time Series Momentum](https://w4.stern.nyu.edu/facdir/lpederse/papers/TimeSeriesMomentum.pdf) | Full paper opened; trend horizons and distinction from cross-sectional momentum |
| S02 | Hurst, Ooi & Pedersen (2017), [A Century of Evidence on Trend-Following Investing](https://www.aqr.com/-/media/AQR/Documents/Insights/Journal-Article/AQR-JPM-Fall-2017.pdf) | Full paper opened; diversified, reconstructed historical trend evidence; investment-manager affiliation |
| S03 | Cont (2010), [Stylized Properties of Asset Returns](https://onlinelibrary.wiley.com/doi/abs/10.1002/9780470061602.eqf19027) | Publisher abstract and references; full chapter not retrieved; only broad stylized facts used |
| S04 | Moreira & Muir (2017), [Volatility-Managed Portfolios](https://amoreira2.github.io/alan-moreira.github.io/VolPortfolios_published.pdf) | Published full paper opened; inverse-variance factor management, not our inverse-volatility rule |
| S05 | Cederburg et al. (2020), [On the Performance of Volatility-Managed Portfolios](https://experts.arizona.edu/en/publications/on-the-performance-of-volatility-managed-portfolios/) | Author institution's abstract; full article not retrieved; real-time and stability counterevidence |
| S06 | DeMiguel et al. (2024), [A Multifactor Perspective on Volatility-Managed Portfolios](https://onlinelibrary.wiley.com/doi/10.1111/jofi.13395) | Publisher article opened, including cost and out-of-sample discussion; benefits depend on construction |
| S07 | Nagel (2011 working paper; 2012 publication), [Evaporating Liquidity](https://www.nber.org/system/files/working_papers/w17653/w17653.pdf) | Full working paper opened; reversals as liquidity provision |
| S08 | Dai et al. (2023), [Reversals and the Returns to Liquidity Provision](https://www.nber.org/system/files/working_papers/w30917/w30917.pdf) | Full working paper opened; distinct volatility and turnover roles |
| S09 | Jegadeesh & Livnat (2006), [Post-Earnings-Announcement Drift: The Role of Revenue Surprises](https://rpc.cfainstitute.org/research/financial-analysts-journal/2006/post-earnings-announcement-drift-the-role-of-revenue-surprises) | Publisher research summary; full article requires access; earnings/revenue-surprise relationship only |
| S10 | Lo, Mamaysky & Wang (2000), [Foundations of Technical Analysis](https://web.mit.edu/alo/OldFiles/www/Papers/1705-1765.pdf) | Full paper opened through author's MIT publication list; conditional information is not net profitability |
| S11 | Novy-Marx & Velikov (2014 working paper), [A Taxonomy of Anomalies and Their Trading Costs](https://www.nber.org/system/files/working_papers/w20721/w20721.pdf) | Full paper opened; turnover and cost mitigation |
| S12 | Chen & Velikov (2020), [Zeroing in on the Expected Returns of Anomalies](https://www.federalreserve.gov/econres/feds/files/2020039pap.pdf) | Full working paper opened; costs, publication effects and modern-era robustness |
| S13 | Knox & Vissing-Jorgensen, [The Effect of the Federal Reserve on the Stock Market](https://www.federalreserve.gov/econres/feds/the-effect-of-the-federal-reserve-on-the-stock-market-magnitudes-channels-and-shocks.htm) | 2026 posting and linked paper opened; linked manuscript internally dated August 2025; policy-news channels |
| S14 | Novy-Marx (2015), [Backtesting Strategies Based on Multiple Signals](https://www.nber.org/system/files/working_papers/w21329/w21329.pdf) | Full working paper opened; multiple-signal selection bias |
| S15 | Bailey et al., [The Probability of Backtest Overfitting](https://carmamaths.org/resources/jon/backtest2.pdf) | Full 2014 preprint opened; later published 2017; selection reliability; PBO is not implemented here |
| S16 | SEC (2020), [Staff Report on Algorithmic Trading in US Capital Markets](https://www.sec.gov/files/algo_trading_report_2020.pdf) | Official 99-page report opened; normal/stress execution distinctions |
| S17 | Kenneth French, [Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html) | Official documentation opened; methodology change and benchmark availability; no return files downloaded |
| S18 | Federal Reserve Bank of St. Louis, [ALFRED documentation](https://fred.stlouisfed.org/docs/api/fred/alfred.html) | Official documentation opened; historical data vintages |
| S19 | Fama & French (2015), [A Five-Factor Asset Pricing Model](https://www.aea.ru/data/pdf/fama2015.pdf) | Full original research paper via mirror; valuation identity and factor framework |
| S20 | Gu, Kelly & Xiu, [Empirical Asset Pricing via Machine Learning](https://www.nber.org/system/files/working_papers/w25398/w25398.pdf) | Full 2019-revised working paper opened; nonlinear forecasting evidence and research setting; not a live implementation |
