# Structured guidance news pilot — November 29, 2026

The first source-linked news feature pipeline is implemented. It compares full-fiscal-year total revenue guidance with the immediately preceding collected quarterly release for the same issuer and fiscal year. It does not fit a predictive model, measure analyst-consensus surprise or establish a profitable news edge.

## What was collected

The pilot contains 16 corporate earnings releases: four baseline annual forecasts and 12 quarterly update candidates. Salesforce target years are FY2025 and FY2026; Adobe target years are FY2024 and FY2025. Each target year includes the prior fiscal year's Q4 release plus Q1, Q2 and Q3 releases. Companies were selected for recurring annual-guidance source structure, not representative stock coverage. Source discovery informed the choice; no price-outcome selection was used.

Fourteen releases state an annual revenue range. Two Adobe FY2024 releases give next-quarter targets but no annual revenue range. The dataset keeps those values missing. It does not infer unchanged guidance from silence or combine year-to-date actuals with next-quarter guidance to invent an annual forecast.

Every observation retains its original corporate URL, a hash of the fetched source bytes, actual first-seen and processing timestamps, company release date, metric, target fiscal year, units, evidence extracts and contextual notes and a short source excerpt. Full copyrighted press releases are not republished. Fields were selected and checked by the research agent; this is not independent human verification or a general-purpose automatic extractor.

## Comparison eligibility

Eight updates are comparable under the conservative rules:

| Company / target fiscal year | Releases | Eligible updates |
|---|---:|---:|
| CRM FY2025 | 4 | 3 |
| CRM FY2026 | 4 | 2 |
| ADBE FY2024 | 4 | 0 |
| ADBE FY2025 | 4 | 3 |

The other four update candidates remain visible: two omit annual revenue guidance; one has an unresolved immediately preceding quarterly reference; and one includes a material consolidation-scope change. The four initial forecasts are baselines, not revisions.

Salesforce's Q3 FY2026 annual guidance includes approximately 80 basis points of Informatica contribution. Treating its larger reported forecast as a pure improvement in the pre-existing business would be misleading, so this comparison is excluded. The Q1 FY2026 release attributes part of its revision to foreign exchange and states the then-proposed Informatica deal was not expected to affect FY26 guidance. That FX context is retained; no organic-growth claim is made.

A source-completeness amendment was recorded before retrieving price outcomes: require the immediately preceding planned quarterly release to contain the numeric reference. A missing quarter cannot be silently carried through. This is stricter than comparing with any older available range. Earnings calls, interim announcements and every historical correction have not been exhaustively collected, so these are quarterly-release comparisons, not certified latest market expectations.

## Main finding: the intended cut test is not identified

The eight eligible updates contain five midpoint increases, three unchanged midpoints and zero midpoint decreases. A forecast midpoint increase can result merely from raising the lower bound of a range. It is not automatically a consensus beat or a complete range increase.

The planned news rule only vetoes a price-based long position when the annual revenue midpoint decreased. Since this sample contains no eligible decreases, that veto never activates. The news-augmented and price-only policies therefore produce exactly identical exposure and returns in all 64 paired scenarios. This is a lack of information to test the rule, not evidence that news is useless or that the news model works.

## Historical replay

The 12 update candidates produce 48 descriptive price windows (two entry delays and two horizons). Only eight events qualify for paired policy tests, producing 256 policy rows across four controls, two cost levels, two entry delays and two horizons. The counts overlap and do not represent 256 independent observations. No coefficient, classifier, neural network or language-model sentiment score was trained.

The price-only rule holds a 95% target allocation when the stock's prior 20-session adjusted-close return exceeds SPY's. Its feature uses only closes strictly before the release calendar date. The news version uses the same rule with the declared guidance-cut veto. The remaining controls are cash and an always-long event sleeve.

Primary assumption: enter at the first available session's adjusted open strictly after the company release date and exit at the fifth session's adjusted close, with 10 basis points of modeled cost per side. Declared robustness uses one additional session of entry delay, a 20-session horizon and 50 basis points per side. Constant costs are scenarios, not a claim about actual broker fees or fills.

Each event starts in its own hypothetical $10,000 sleeve. The primary mean event return is -1.45% for both price-only and news-veto policies, versus -1.83% always-long and 0% cash. Mean entry exposure is 47.5% for the two price rules and 95% always-long. These are isolated-event averages, not annualized returns or the performance of a continuously funded portfolio. Exposure differences, industry concentration and concurrent information prevent causal or alpha claims.

The replay uses adjusted-open/adjusted-close total-return proxies based on current-vintage daily prices, not an executable split/dividend cash ledger. Market-adjusted event return means stock return minus SPY over the same window; it is not sector/beta-adjusted alpha. Outcomes exclude the announcement-to-next-open move. A news reaction that occurs before our assumed entry is not captured by this delayed strategy.

## Timing and evidence limits

Exact first-publication and SEC acceptance timestamps are unverified in this pilot and remain null. Corporate release dates are used as a deliberately delayed historical entry proxy; they are not represented as exact publication times. Actual source retrieval happened on November 29, 2026, long after these events. The actual-visibility function does not make these records available to a 2024 or 2025 live decision. Historical replay is explicitly retrospective.

Original releases were accessed through current corporate pages/PDFs. Source hashes identify the version retrieved now, not an independently archived original point-in-time version. The feature dataset and source manifest were frozen and hashed before fetching CRM and ADBE price outcomes. This records the work order locally; it is not third-party preregistration or trusted timestamp attestation. The earlier SPY snapshot is reused without changing its bytes.

The study uses two surviving software companies with sparse dependent events and no eligible negative class. It cannot establish generalization, statistical significance or incremental news value. No paper connection, automated monitoring or trade has been started.

## Tests and reproduction

All 82 software tests passed in the full archived validation layout, including 19 new guidance tests. The compact v7 package contains 30 directly runnable tests (19 new plus 11 core accounting tests). Tests cover issuer/year matching, missing values, acquisition scope, duplicate records, decimal midpoint comparisons, actual evidence availability, pre-release feature timing, missing price sessions, unresolved outcomes, an independent trade ledger and the no-cut identity check.

The package contains factual observations, source URLs/hashes and short evidence extracts; original corporate document bodies are intentionally excluded. It includes saved Yahoo price snapshots for deterministic offline replay. Provider rights remain with their owners; no new data redistribution or commercial-use license is granted.

On the personal Windows computer later, extract the ZIP and run from its root:

```powershell
py -m unittest discover -s src -v
py src/run_guidance_campaign.py --data data --out rerun
```

The compact replay requires only Python's standard library. It does not need API credentials or download anything. Reproduction uses the recorded feature dataset; independently rechecking the extraction requires visiting the original sources.

## Next research step

Expand the source set mechanically before examining further price outcomes: collect additional completed fiscal years for these same issuers and retain every qualifying quarterly release, including downward forecasts, withdrawals and missing values. Do not select events because their subsequent returns look favorable. Withdrawal needs an explicit evidence category; it must not be coerced into a numeric cut or unchanged forecast.

A larger, more balanced evidence set and a reserved later evaluation block are prerequisites to testing the cut-veto hypothesis. Keep source extraction review separate from trade-policy evaluation. A model should not get credit for a feature that never changes a decision.
