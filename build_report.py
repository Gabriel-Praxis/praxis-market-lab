"""Build a self-contained results report from saved outputs, without fitting models."""
import base64
from datetime import date
import html
import json
from pathlib import Path
import re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]
REPORTS=ROOT/'reports'


def chart():
    fixed=pd.read_csv(ROOT/'results/SPY_later_evaluation/fixed_equity.csv',parse_dates=['date']).set_index('date')
    adaptive=pd.read_csv(ROOT/'results/SPY_later_evaluation/adaptive_equity.csv',parse_dates=['date']).set_index('date')
    frame=fixed.join(adaptive[['adaptive','equal_mixture']])
    labels={'buy_hold_reinvest':'Buy and hold, dividends reinvested','constant_50':'Static 50% equity / 50% cash',
            'sma_200':'200-day trend','equal_mixture':'Fixed mixture','adaptive':'Adaptive learner'}
    colors={'buy_hold_reinvest':'#285e8e','constant_50':'#a17c30','sma_200':'#3a8467',
            'equal_mixture':'#6b6f78','adaptive':'#98526e'}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,
                         'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(3,1,figsize=(12,13),gridspec_kw={'height_ratios':[1.2,1,1]},layout='constrained')
    for key,label in labels.items():
        series=frame[key]
        axes[0].plot(series.index,series,label=label,color=colors[key],linewidth=1.5)
        peak=np.maximum.accumulate(np.r_[10000,series.to_numpy()])[1:]
        axes[1].plot(series.index,100*(series.to_numpy()/peak-1),color=colors[key],linewidth=1.2)
    axes[0].set_title('SPY retrospective evaluation: January 2018–December 2025',loc='left',fontweight='bold')
    axes[0].set_ylabel('Simulated account value ($)')
    axes[0].legend(loc='upper left',frameon=False,fontsize=8,ncol=2)
    axes[1].set_ylabel('Drawdown from daily peak (%)')
    for axis in axes[:2]:axis.grid(alpha=.15)
    rows=[r for r in json.loads((ROOT/'results/bootstrap.json').read_text()) if r.get('block_months')==6]
    means=np.array([r['annualized_arithmetic_mean_return_difference']*100 for r in rows])
    low=np.array([r['confidence_interval_95'][0]*100 for r in rows])
    high=np.array([r['confidence_interval_95'][1]*100 for r in rows])
    axes[2].errorbar(means,np.arange(len(rows)),xerr=np.vstack([means-low,high-means]),
                     fmt='o',color='#98526e',capsize=4)
    axes[2].set_yticks(np.arange(len(rows)),[r['asset']+' '+r['window'].replace('_',' ') for r in rows],fontsize=9)
    axes[2].invert_yaxis();axes[2].axvline(0,color='#444',linewidth=1)
    axes[2].set_xlabel('Annualized mean return difference (percentage points)')
    axes[2].set_title('Adaptive minus fixed mixture: exploratory 95% block-bootstrap intervals',loc='left',fontsize=11)
    axes[2].grid(axis='x',alpha=.15)
    fig.suptitle('First empirical campaign — current learning policy has no established advantage',fontsize=14,fontweight='bold')
    fig.text(.02,-.035,'Research simulation. 10 bps one-way costs, Treasury-bill proxy cash. Intervals use 6-month blocks and are not selection-adjusted.\nOpen-price fills, dividend/cash timing and historical data vintages are approximations. No actual trades.',fontsize=8)
    fig.savefig(REPORTS/'market_testing_summary.png',dpi=150,bbox_inches='tight')
    plt.close(fig)


def main():
    REPORTS.mkdir(exist_ok=True)
    chart()
    original=pd.read_csv(ROOT/'results/comparison.csv')
    sensitivity=pd.read_csv(ROOT/'results/cash_precision_sensitivity.csv')
    news=pd.read_csv(ROOT/'results/news/descriptive_summary.csv')
    audit=json.loads((ROOT/'data/DATA_AUDIT.json').read_text())
    news_audit=json.loads((ROOT/'results/news/audit.json').read_text())
    checks=json.loads((ROOT/'results/independent_ledger_checks.json').read_text())
    bootstraps=json.loads((ROOT/'results/bootstrap.json').read_text())
    base=original[(original.cash_mode=='rf')&(original.cost_bps==10)&(original.signal_lag==1)]
    def learning_delta(frame):
        keys=['asset','cash_mode','window','cost_bps','signal_lag']
        return (frame[frame.strategy=='adaptive'].set_index(keys).cagr-
                frame[frame.strategy=='equal_mixture'].set_index(keys).cagr)
    d1,d2=learning_delta(original),learning_delta(sensitivity)
    labels={'cash':'Cash proxy','buy_hold_95':'Buy and hold; dividends to cash',
            'buy_hold_reinvest':'Buy and hold; dividends reinvested','constant_50':'Static 50% equity / 50% cash',
            'sma_200':'200-day trend','trend_ensemble':'Trend ensemble','vol_only':'Volatility sizing only',
            'ensemble_vol':'Trend + volatility sizing','ensemble_vol_band':'Trend + volatility + trade band',
            'adaptive':'Adaptive learner','equal_mixture':'Fixed equal mixture'}
    md=['# Stock algorithm: first historical testing results\n\nCompleted November 29, 2026.']
    body=['<header><p class="eyebrow">RESEARCH RECORD · 29 NOVEMBER 2026</p><h1>What survived the first market test?</h1><p class="subtitle">Historical strategy comparisons, continual-learning replay and a public-disclosure pipeline test.</p></header>']
    def section(title,paragraphs,table=None):
        md.append('\n## '+title+'\n')
        body.append('<section><h2>'+html.escape(title)+'</h2>')
        for paragraph in paragraphs:
            md.append(paragraph+'\n')
            body.append('<p>'+html.escape(paragraph)+'</p>')
        if table is not None:
            # Basic Markdown table avoids a dependency on a separate table renderer.
            columns=list(table.columns)
            md.append('| '+' | '.join(columns)+' |\n| '+' | '.join('---' for _ in columns)+' |')
            md.extend('| '+' | '.join(str(value) for value in row)+' |' for row in table.itertuples(index=False,name=None))
            body.append('<div class="table-wrap">'+table.to_html(index=False,border=0,escape=True)+'</div>')
        body.append('</section>')
    section('Decision: keep the learner as an unproven challenger',[
        f'The adaptive policy produced lower compound annual returns than the non-learning equal-mixture control in {int((d1<0).sum())} of {len(d1)} original matched scenarios and {int((d2<0).sum())} of {len(d2)} additional cash-precision scenarios. It slightly reduced drawdown in several cases. These scenarios overlap and are not independent statistical experiments.',
        'No model parameters were selected to improve the observed results. The original comparison set was frozen before the first empirical strategy output. A later cash-data precision sensitivity is explicitly identified as post hoc. No candidate was promoted to real-money trading.',
        'The current evidence favors retaining simpler controls while investigating whether a better specified learning objective can justify its complexity. It does not prove that learning cannot work, and it does not establish any deployable investing edge.'
    ])
    chosen=base[(base.asset=='SPY')&(base.window=='later_evaluation')].copy()
    table=pd.DataFrame({'Strategy':chosen.strategy.map(labels),
        'Annualized return':chosen.cagr.map(lambda x:f'{x:.2%}'),
        'Largest daily-close drawdown':chosen.max_close_drawdown.map(lambda x:f'{x:.2%}'),
        'Ending $10,000':chosen.final_value.map(lambda x:f'${x:,.0f}'),
        'Average equity weight':chosen.average_close_equity_weight.map(lambda x:f'{x:.1%}')})
    section('SPY, January 2, 2018–December 31, 2025',[
        'Base assumptions: 10 basis points per one-way trade, prior completed-session signals, and the daily Treasury-bill return proxy. Figures are simulated before tax and before unmodeled execution/subscription costs. The reinvesting benchmark begins at 95% equity; its weight subsequently drifts. The 50/50 control rebalances monthly.',
        'The learner returned about 7.17% annually versus 7.52% for its fixed mixture. A static 50/50 equity/cash control returned about 8.73%, with a somewhat deeper drawdown. Buy-and-hold returned more while bearing substantially more equity risk; a return-only comparison would hide that difference.'
    ],table)
    image_bytes=(REPORTS/'market_testing_summary.png').read_bytes()
    body.append('<figure><img alt="Historical wealth, drawdowns and exploratory learning contribution intervals" src="data:image/png;base64,'+base64.b64encode(image_bytes).decode()+'"><figcaption>All figures use the same declared base assumptions. Confidence intervals concern annualized arithmetic mean monthly-return differences, not CAGR.</figcaption></figure>')
    md.append('\n![Historical results](market_testing_summary.png)\n')
    rows=[]
    for asset,window in [('SPY','development'),('SPY','validation'),('SPY','later_evaluation'),('SPY','full'),('QQQ','cross_asset'),('IWM','cross_asset')]:
        sample=base[(base.asset==asset)&(base.window==window)].set_index('strategy')
        rows.append({'Asset / period':asset+' / '+window.replace('_',' '),
            'Dates':sample.iloc[0]['start']+' to '+sample.iloc[0]['end'],
            'Reinvesting buy & hold':f'{sample.loc["buy_hold_reinvest","cagr"]:.2%}',
            '200-day trend':f'{sample.loc["sma_200","cagr"]:.2%}',
            'Fixed mixture':f'{sample.loc["equal_mixture","cagr"]:.2%}',
            'Adaptive':f'{sample.loc["adaptive","cagr"]:.2%}'})
    section('Results across periods and ETFs',[
        'Early SPY history includes the dot-com decline and financial crisis; later history includes different market conditions. The trend control looks stronger in the early period and weaker in later periods. No single early-period success is treated as universal evidence.',
        'All entries below are CAGR. The 2026 January–September interval was also evaluated, but its short-window annualization is excluded from this main comparison. It is now consumed data, not an untouched holdout. QQQ/IWM checks cover existing surviving ETFs, not a representative universe of individual stocks.'
    ],pd.DataFrame(rows))
    stats=[]
    for row in bootstraps:
        if row.get('block_months')==6:
            low,high=row['confidence_interval_95']
            stats.append({'Asset / period':row['asset']+' / '+row['window'].replace('_',' '),
                          'Annualized mean difference':f'{row["annualized_arithmetic_mean_return_difference"]*100:+.3f} pp',
                          'Exploratory 95% interval':f'{low*100:+.3f} to {high*100:+.3f} pp',
                          'Monthly observations':row['months']})
    section('Does the learning contribution survive uncertainty checks?',[
        'Paired circular-block bootstraps use 4,000 repetitions with a fixed seed. Blocks of 3, 6 and 12 months were retained. For 2018–2025 SPY, the exploratory intervals for the learner-minus-fixed mean return are negative under all three block lengths.',
        'These intervals preserve some dependence but do not correct for the complete model-selection process, historical knowledge, overlapping scenarios or provider revisions. They are diagnostic evidence, not a formal guarantee or a claim of independent repeated success/failure.',
        'The learner had a larger average cash-expert weight than the fixed 25% allocation and slightly less equity exposure. Its asymmetric downside penalty could contribute to that conservatism, but this is an interpretation requiring a separately declared ablation. The code was not changed to remove the penalty after seeing losses.'
    ],pd.DataFrame(stats))
    extra=sensitivity[(sensitivity.asset=='SPY')&(sensitivity.window=='later_evaluation')&
                      (sensitivity.cost_bps==10)&(sensitivity.signal_lag==1)].set_index('strategy')
    section('Costs, signal age and cash-data precision',[
        'The original campaign varied one-way modeled costs across 10/25/50 basis points, signal age across 1/2 completed sessions, and cash between the daily Treasury-bill proxy and zero interest. Signal age is stale information, not a simulated order-routing delay.',
        'The daily RF file reports rates at two decimal percentage points, which can round low daily returns to zero. To test this limitation, an additional proxy applies the previous completed month\'s RF-equivalent daily rate to the current month. It uses no future month return, but it is still a backward-looking proxy, not an actual broker yield or a verified historical publication schedule.',
        f'With that higher-precision sensitivity, SPY 2018–2025 adaptive CAGR is {extra.loc["adaptive","cagr"]:.2%}, versus {extra.loc["equal_mixture","cagr"]:.2%} for the fixed mixture. The qualitative learning result is unchanged. All 462 additional comparisons are retained separately; none is relabeled as predeclared.'
    ])
    audit_table=pd.DataFrame([{'Asset':r['symbol'],'Daily bars':r['rows'],'First':r['first'],'Last':r['last'],
        'Missing reference sessions':len(r['missing_french_sessions']),
        'OHLC failures':len(r['ohlc_invariant_failures']),
        'Cumulative growth discrepancy':f'{r["relative_total_growth_difference"]:.3%}'} for r in audit])
    section('Data and accounting audit',[
        'Explicit-date Yahoo Finance requests returned daily bars; the range=max probe returned monthly bars despite interval=1d and was rejected. The original payload is preserved so this retrieval failure remains visible. A separate Stooq probe returned HTML and was not used as price data.',
        'Across the three ETF datasets, no duplicate dates, missing French-reference sessions or OHLC ordering violations were found. Reference-session agreement is not an independent exchange-calendar certification. Split neighborhoods and reconstructed dividend-inclusive growth were checked against provider adjusted-close growth.',
        'The primary issuer source reports SPY\'s September 2026 distribution as $1.888834; the price provider rounds it to $1.889. Yahoo adjusted-close one-year growth to September 30, 2026 is 15.713%, versus the issuer\'s 15.66% market-value total return. The issuer uses a closing bid/ask midpoint and its reinvestment convention, so this is a limited consistency check, not exact tick-level validation.',
        f'A separate cash-flow ledger matched both buy-and-hold conventions in {len(checks)} base cases. The largest absolute difference was ${max(r["max_absolute_dollar_discrepancy"] for r in checks):.2e}. Twenty-six software checks passed, including future-price invariance on real data, duplicate feedback rejection and non-backdated news observation.'
    ],audit_table)
    allnews=news[news.ticker=='ALL']
    news_table=pd.DataFrame({'Holding sessions':allnews.horizon_sessions,
        'Event windows':allnews.n,
        'Mean stock minus SPY':allnews.mean_market_adjusted.map(lambda x:f'{x:.3%}'),
        'Mean less 20 bps illustration':allnews.mean_less_illustrative_20bps.map(lambda x:f'{x:.3%}'),
        'Fraction above SPY':allnews.positive_fraction.map(lambda x:f'{x:.1%}')})
    section('News/OSINT pipeline: 208 real disclosure events',[
        'The illustrative universe was fixed as AAPL, MSFT, NVDA, JPM and XOM before inspecting news outcomes. SEC recent submissions and 62 overlapping historical metadata archives were processed. Original Form 8-K records containing Item 2.02 were collected for 2016–2025; amendments were excluded.',
        f'{news_audit["source_events"]} distinct issuer/date events produced {news_audit["outcome_rows"]} resolved 1/5/20-session windows. Entry is the first session strictly after the later of the filing date and reported New York acceptance-calendar date. Adjusted opening prices and subsequent adjusted closes define returns; SPY is the market comparison.',
        'The event evidence ledger records actual current retrieval times. A 2025 as-of query returns no events because this system did not observe them then. The historical study instead uses an explicitly retrospective filing-date proxy. SEC acceptance is not guaranteed first public availability, and the original earnings release may precede the filing.',
        'This table describes unsigned post-filing behavior. It is not a prediction score, a profitable strategy, sector/beta-adjusted alpha or a causal estimate. Five surviving firms are not a representative universe; overlapping windows and repeated issuers are dependent. Item 2.02 metadata do not quantify earnings or guidance surprise. No best stock or holding period was selected from these outputs.'
    ],news_table)
    section('What the market diagnostics show',[
        'On the downloaded SPY history, lag-one daily-return autocorrelation is about -0.082, while lag-one absolute-return autocorrelation is about +0.275. Sample excess kurtosis is about 11.85. These descriptions are consistent with weak short-horizon directional structure and persistent changing risk, but do not establish a net trading edge.',
        'The diagnostics are retained for SPY, QQQ and IWM. A new signal chosen after examining them would be another post hoc hypothesis requiring fresh validation. No indicator or lookback was optimized from these sample statistics.'
    ])
    section('Limits that affect the investment conclusion',[
        'This is retrospective research using current-vintage provider records, not a pristine point-in-time institutional database. The original parameters were frozen before this campaign, but the historical periods and broad market events were already known. Historical knowledge can influence design even without a formal parameter sweep.',
        'Orders fill completely at the daily open with a constant notional cost. Actual spreads, opening-auction access, partial fills, impact, latency, missed trades and capacity are not reconstructed. The model permits fractional split-normalized units; these are not quantities that can be copied directly into live orders.',
        'Cash distributions become available on ex-date rather than payment date. The reinvesting benchmark reinvests at ex-date close as an explicit research convention. Cash interest is credited using a simplified session convention. These approximations need correction or sensitivity analysis before brokerage use.',
        'No taxes, tax-lot selection, subscription costs or actual broker cash yields are modeled. Ending positions are marked to close without a forced sale/exit fee. Drawdowns use daily closes and can understate intraday loss. CAGR and approximate annualized Sharpe over short intervals are unstable.',
        'Each period resets capital and learner state. Independently reset windows must not be stitched into a fictitious continuous portfolio. Raw snapshots, decisions and hashes permit reproduction, not independent certification of every provider value.'
    ])
    section('Next technical checkpoint',[
        'Retain the simpler baselines and the failed adaptive version as a documented challenger. First agree on the objective: higher wealth, a lower drawdown, or an explicit utility tradeoff. The current reward intentionally penalizes downside and therefore cannot be judged by win rate alone.',
        'For a second, separately registered learning experiment, test one economically justified reward/learning-policy change against the fixed mixture and static exposure controls. Preserve the first campaign as used data; do not call its periods untouched again.',
        'For news, extract original release content and a defensible prior expectation or guidance baseline before fitting a signed signal. Quantify surprise, financial materiality and entity exposure. Geopolitical or sanctions event families remain research designs, not empirically validated trading modules.',
        'A forward paper system still needs a reliable feed, durable host, broker simulator, reconciliation, actual collection timestamps and operational monitoring. No brokerage account was created and no continuing process is running after these batch scripts finish.'
    ])
    section('Sources and reproducible evidence',[
        'Market data: Yahoo Finance chart payloads, original URLs and hashes in data/raw/download_manifest.json and news_download_manifest.json. Yahoo adjustment-method documentation is linked below. Raw quotes and adjusted prices remain provider data, not exchange-certified execution records.',
        'Cash data: Kenneth French daily and monthly Fama/French factor files. The RF documentation distinguishes its source transition in June 2024. Both original files and the cash-precision amendment are retained.',
        'Corporate disclosure data: SEC submissions API snapshots, archived metadata payloads, event URLs and original record hashes. Form 8-K Item 2.02 and SEC timestamp/dissemination documentation informed the event definitions.',
        'Evidence files: TEST_PLAN.json; AMENDMENT_RF_PRECISION.json; results/comparison.csv; results/cash_precision_sensitivity.csv; results/bootstrap.json; results/independent_ledger_checks.json; results/software_checks.txt; results/news/audit.json. Source, code and result files are supplied in the complete research archive.'
    ])
    links=[('Yahoo adjusted-close methodology','https://in.help.yahoo.com/kb/adjusted-close-sln28256.html'),
        ('Kenneth French factor definitions','https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library/f-f_factors.html'),
        ('Kenneth French data library','https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html'),
        ('SPY issuer fund information and returns','https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy'),
        ('Issuer distribution records','https://www.ssga.com/us/en/individual/resources/documents/etf-dividend-distributions'),
        ('SEC submissions API documentation','https://www.sec.gov/search-filings/edgar-application-programming-interfaces'),
        ('Official Form 8-K','https://www.sec.gov/files/form8-k.pdf'),
        ('SEC timestamp and dissemination FAQ','https://www.sec.gov/about/webmaster-frequently-asked-questions')]
    body.append('<ul>'+''.join('<li><a href="'+html.escape(url)+'">'+html.escape(label)+'</a></li>' for label,url in links)+'</ul>')
    md.extend('- ['+label+']('+url+')' for label,url in links)
    (REPORTS/'Stock_Test_Results.md').write_text('\n'.join(md)+'\n')
    css='''body{margin:0;background:#f7f5ef;color:#242a30;font:17px/1.65 Georgia,serif}main{max-width:1100px;margin:0 auto;padding:48px 28px}header{border-bottom:3px solid #263b4b;padding-bottom:28px}.eyebrow{font:12px/1.4 Arial,sans-serif;letter-spacing:2px;color:#546572}h1{font-size:44px;line-height:1.13;max-width:850px}h2{font:700 23px/1.3 Arial,sans-serif;margin-top:44px;color:#263b4b}.subtitle{font-size:21px;color:#596069}p{max-width:940px}table{border-collapse:collapse;width:100%;font:13px/1.5 Arial,sans-serif}th{text-align:left;border-bottom:2px solid #8995a0;padding:12px 9px;background:#e9edf0}td{padding:11px 9px;border-bottom:1px solid #d8dbda}tr:nth-child(even){background:#eeeee8}.table-wrap{overflow-x:auto;margin:24px 0}figure{margin:40px 0}img{width:100%;height:auto}figcaption{font:12px/1.5 Arial,sans-serif;color:#58636c}a{color:#285e8e}li{margin:7px 0}@media(max-width:640px){main{padding:24px 17px}h1{font-size:33px}body{font-size:16px}}@media print{body{background:white}main{padding:0}h2{break-after:avoid}table{font-size:10px}figure{break-inside:avoid}}'''
    document='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Stock algorithm — first historical testing results</title><style>'+css+'</style></head><body><main>'+''.join(body)+'</main></body></html>'
    (REPORTS/'Stock_Test_Results.html').write_text(document)
    summary=dict(original_runs=len(d1),original_comparisons=len(original),original_adaptive_cagr_losses=int((d1<0).sum()),
        additional_runs=len(d2),additional_comparisons=len(sensitivity),additional_adaptive_cagr_losses=int((d2<0).sum()),
        passing_software_tests=26,independent_ledger_checks=len(checks),real_news_events=news_audit['source_events'],
        resolved_news_windows=news_audit['outcome_rows'],no_live_trading=True,no_parameter_selection=True)
    (ROOT/'results/EXECUTIVE_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
