# News, public-source intelligence and stock-price effects

Research date: November 29, 2026. This extends the market research in RESEARCH.md.

## 1. Define price, size, liquidity and cost separately

| Quantity | Meaning | Why the algorithm needs it |
| --- | --- | --- |
| Share price | Price of one unit of equity | Needed to size an order; not a measure of cheapness |
| Market capitalization | Share price times shares outstanding [N01] | Equity market value; distinguish company size from price per share |
| Valuation | Price relative to cash flows, earnings, assets or another justified benchmark | A low price/earnings multiple can reflect deteriorating prospects or risk |
| Float | Shares available for public trading under the chosen definition | Limited float can affect trading pressure; source definitions differ |
| Liquidity | Ability to trade size with limited price concession | Requires spreads, dollar volume and actual execution evidence |
| Trading cost | Commissions, spread, slippage, impact and other implementation costs | An economically meaningful prediction can still be unprofitable |

A $5 share is not automatically cheaper than a $500 share. Illustrative arithmetic: $5 times two billion shares gives $10 billion of equity value; $500 times ten million shares gives $5 billion. Both the numbers and companies in this example are invented. Neither capitalization establishes fair value.

A split changes the unit count and price per unit without automatically changing the holder's total value [N02]. New issuance, buybacks and dilution require separate analysis: the use of proceeds, price paid or received, and operating consequences matter. Do not teach the algorithm that a split-generated price drop was an economic crash.

## 2. Convert events into economic exposure, not generic sentiment

The following table is a set of **mechanisms and research hypotheses**, not measured directional signals or universal trading rules. For each story, identify the affected issuer, business exposure, surprise relative to prior beliefs, likely horizon, and what would invalidate the interpretation.

| Event | Potential transmission channel | What must be checked before forming a hypothesis |
| --- | --- | --- |
| Earnings and forward guidance | Future revenue, margins, cash generation and uncertainty | Point-in-time expectations, prior guidance, accounting adjustments and what management changed |
| Interest-rate, inflation or employment releases | Discount rates, funding costs, demand and expected policy | Actual minus expectation; release timestamp; whether news improves growth expectations or raises required returns |
| New contract or government award | Backlog, future sales and operating capacity | Recipient/subsidiary mapping, new versus existing work, obligations versus potential amount, duration, margins and cancellation terms |
| Sanctions or export restrictions | Loss of customers, suppliers, payment access or market access | Exact entity and measure; effective date; verified revenue/supplier exposure; substitution options |
| War, shipping interruption or energy shock | Input prices, delivery times, demand and risk premia | Revenue and cost geography, hedges, inventories, alternate routes and transmission to each firm |
| Cyber incident or outage | Lost revenue, remediation costs, liabilities and trust | Confirmed incident versus allegation; service scope, duration and insurance; whether counterparties are affected |
| Product approval, rejection or recall | Probability and timing of future product cash flows | Regulator's original release; scope; remaining milestones; prior market expectations |
| Lawsuit, fine or antitrust action | Expected liability, constraints and financing uncertainty | Filing versus allegation, probability-weighted outcome, legal entity and financial materiality |
| Equity offering, convertible issuance or buyback | Share count, financing risk and per-share claims | Terms, actual execution, use of proceeds; authorization is not completed repurchase |
| Management departure, auditor concern or restatement | Forecast credibility, control quality and uncertainty | Original filing, cause, timing, replacement and whether prior numbers are revised |
| Rumor or viral social post | Attention, temporary order flow or misinformation | Original source, independent verification, repeated story versus new event; never equate attention with truth |

An earnings beat with a guidance cut can have different implications from an earnings beat with expanding margins. A positive contract headline can be financially small for a large company. A commodity price increase may improve one producer's prospects while raising another firm's costs. These examples illustrate why a single positive/negative label is inadequate.

## 3. Where to obtain the underlying evidence

**Company filings first.** SEC 10-K/10-Q disclosures describe businesses, risks and financial results [N03]. Form 8-K covers significant current events [N04]. The company files these documents; SEC availability is not SEC endorsement of their accuracy. Filing timestamps are useful, but an earnings release may have become public before the filing. Preserve both sources when available.

**Machine-readable filings.** EDGAR APIs expose submissions and extracted XBRL without an API key [N05]. Entity linking should use CIK plus a historically valid security mapping. A current ticker table does not resolve renamed companies, subsidiaries or historical ownership on its own. Treat XBRL facts as versioned records with filing/acceptance timing, not simply fiscal-period-end values. For a future collector, follow SEC declared-agent and fair-access requirements [N06]; no collector was activated in this package.

**Sanctions and restrictions.** OFAC provides downloadable lists and change archives [N07]. Name matches identify candidates, not proven exposures or price forecasts. The economic question is what restrictions mean for the issuer and its counterparties. Any future trading eligibility decision needs current authoritative rules beyond this research taxonomy; the package makes no sanctions-law determination.

**Government spending.** USAspending supplies official contract data and an API [N08]. It distinguishes award spending fields and potential amounts. An award record is not the same thing as immediate recognized revenue, cash received or profit. Match recipients to listed parents, preserve reporting lag, distinguish new awards from modifications, and avoid double-counting transactions and award totals.

**Broad news discovery.** GDELT supplies global news/event and knowledge-graph data [N09]. It can identify sources and coverage; it cannot establish the truth of a claim or the tradability of a sentiment measure. Entity ambiguity, copied articles, translation, retrieval changes and backfilled coverage require independent checks. Store discovery time separately from publisher time.

**Macro and geopolitical research.** Use original agency releases and point-in-time vintages for macro data, as discussed in RESEARCH.md. For geopolitical events, map actual issuer exposure rather than giving every stock in one sector the same score. Public intelligence is useful where it improves that mapping and its verification.

## 4. What the empirical news evidence actually establishes

Caldara and Iacoviello construct a news-based geopolitical-risk measure and relate heightened risk to economic downside and investment outcomes [N10]. This supports studying exposure and uncertainty. It does not establish an automatically profitable rule based on the current headline count.

A 2026 Fed bank study finds meaningful differences among institutions and notes exposure, earnings and liquidity characteristics [N11]. Crucially, its analysis relates returns to next-day index changes to reflect newspaper-reporting delays. That is a valid descriptive research choice, but the future index cannot be an input to a live prediction for the earlier day. This is a specific look-ahead trap our research must avoid.

Heston and Sinha study more than 900,000 stories and find horizon-dependent return relationships [N12]. Their dataset, sentiment system and historical period differ from an open-source feed or modern language model. We can use their result to motivate a test of persistence and timing; we cannot import their reported predictability as our expected return.

The earnings/revenue-surprise research [S09 in RESEARCH.md] also motivates measuring surprise rather than headline tone. It is not a fresh estimate of present-day large-cap trading profits.

## 5. An evidence pipeline we can test

Proposed sequence:

1. **Collect originals:** filing, company release, agency notice or identifiable news item. Keep stable URL, original content hash and version. Discovery summaries alone are not enough evidence for a trade.
2. **Establish availability:** store source publication, our first observation, and processing completion, all with time zones. A historical decision cannot occur before the last of those required times. If original timing is uncertain, flag uncertainty rather than backdating access.
3. **Resolve the entity:** identify issuer, security, subsidiary and country, using historical ownership information. Keep direct versus indirect exposure separate. A mention of a country is not proof of company exposure.
4. **Cluster the underlying event:** twenty syndicated articles are not twenty independent confirmations. Preserve source records but group them under one event with explicit revisions and corrections.
5. **Extract claims and mechanism:** confirmed facts, allegations, numerical changes and possible economic effects. Distinguish expected from unexpected information; preserve a missing-expectations flag.
6. **Measure market response separately:** market/sector-adjusted returns and volume after the earliest executable decision. The response is an outcome for evaluation, not an input available before it happens.
7. **Evaluate a frozen policy:** compare price-only rules against the same rules plus the new feature. Keep costs, dates, universe and risk limits comparable.

The included `event_log.py` implements only the **offline as-of evidence view** in steps 2 and 4. It does not fetch news, verify facts, perform entity linking, assess materiality, calculate sentiment, or place orders. A `confirmed` label is supplied by the record author; code validation does not establish that the claim is true. The hash is a supplied evidence identifier; the script does not independently fetch content and verify the bytes.

Each event version includes event/entity identifiers, ticker, type, source URL, evidence summary, claim status, content hash and three timestamps. The as-of function hides future events and future corrections, rejects ambiguous revision ordering, and requires time zones. Real collection systems also need immutable source storage, extraction/model versions and access logs.

```sh
python3 event_log.py SYNTHETIC_EVENTS.jsonl --as-of 2026-01-05T14:00:00Z
```

The supplied events concern invented entities. They are demonstrations, not investment intelligence.

## 6. How to test a news feature without fooling ourselves

**Begin with one narrow question.** Candidate first study: does a clearly defined earnings-and-guidance change predict returns after a conservative availability delay, beyond market and sector movement? This is a proposed study, not a proven best signal.

Required fields include the original announcement, timestamped prior expectations or guidance, issuer mapping, forward price path, corporate actions, and spreads/cost estimates. If consensus expectations are unavailable, compare against documented prior guidance or another frozen proxy and call it that. Do not silently invent an analyst-consensus surprise score.

Use one prespecified forecast horizon, then a small declared robustness set. Aggregate by underlying issuer/event, handle simultaneous news, and avoid treating overlapping return windows or syndicated stories as independent observations. Evaluate on later events and previously unused issuers/sectors when the sample supports it. Estimate uncertainty with event/issuer/time dependence in mind.

Start a signal only at an executable price after collection and processing. A 4:05 PM announcement cannot generate a 4:00 PM closing fill; a next-open test captures a different opportunity from reacting seconds after release. Daily bars are suitable for deliberately delayed hypotheses, not for proving a subsecond news edge.

Compare at least price-only, price-plus-event, and a static benchmark. Report incremental return at comparable risk, turnover, missing data, adverse gaps and worst event losses. Control for multiple hypothesis testing before presenting significance. A model that correctly explains headlines but loses after costs fails the investment test.

For geopolitical OSINT, a second candidate study is a **documented exposure interaction**: compare firms with different verified revenue/supplier/geographic exposure after one defined class of public shock. Sector labels alone are too coarse. Historical exposure must be available before the shock; current company reports cannot rewrite the past.

## 7. Priorities and explicit limits

1. Gather and validate a daily equity dataset and the original small comparison set.
2. In parallel, establish a timestamped public-event evidence ledger for a defined universe.
3. Test one structured news feature independently. Use text extraction as an aid to reading originals, with uncertain or ambiguous cases reviewable by a person.
4. Add more sources only when they answer a specific missing question. More headlines create more noise, duplicate evidence and selection opportunities.
5. Integrate a news feature into paper trading only after it shows incremental value under realistic timing and costs.

There is no live news monitoring, connected news trading, calibrated news score or claimed OSINT edge yet. The initial role of this workstream is to make information traceable and testable. Gabriel should be able to explain an event's mechanism and strongest alternative interpretation before accepting an algorithm's conclusion.

## Additional primary-source ledger

| ID | Source | What was checked |
| --- | --- | --- |
| N01 | Investor.gov, [Market Capitalization](https://www.investor.gov/introduction-investing/investing-basics/glossary/market-capitalization) | Official definition |
| N02 | SEC, [Stock Splits](https://www.sec.gov/answers/stocksplit.htm) | Official explanation of shares and per-share adjustment |
| N03 | Investor.gov, [How to Read a 10-K/10-Q](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins/how-read) | Official filing guide and company-versus-SEC roles |
| N04 | Investor.gov, [How to Read an 8-K](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-bulletins/how-read-8) | Official current-event filing guide |
| N05 | SEC, [EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) | Official API scope, authentication and update documentation |
| N06 | SEC, [Accessing EDGAR Data](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) | Official automated access documentation; no requests/collector activated |
| N07 | OFAC, [Sanctions List Service](https://ofac.treasury.gov/sanctions-list-service) | Official downloads, search and archives; no legal determination or actual issuer screening |
| N08 | USAspending, [Analyst Guide](https://www.usaspending.gov/federal-spending-guide) and [API documentation](https://api.usaspending.gov/docs/) | Guide indexed text and API index; guide web app has limited readable rendering; no award records downloaded |
| N09 | GDELT, [Data Documentation](https://gdeltproject.org/data.html) | Provider's official description; no news feed ingested |
| N10 | Caldara & Iacoviello, [Measuring Geopolitical Risk](https://www.federalreserve.gov/econres/ifdp/measuring-geopolitical-risk.htm) | Official revised-2022 paper abstract; this report uses only its broad findings |
| N11 | Niepmann, Shen & Walker (2026), [How US Bank Stock Prices Respond to Geopolitical Risk](https://www.federalreserve.gov/econres/notes/feds-notes/how-u-s-bank-stock-prices-respond-to-geopolitical-risk-20260602.html) | Full official research note, including use of one-day-ahead index observations |
| N12 | Heston & Sinha (2016), [News versus Sentiment](https://www.federalreserve.gov/econres/feds/news-versus-sentiment-predicting-stock-returns-from-news-stories.htm) | Official research abstract; full paper link unavailable through retrieval; no direct performance transfer |
