"""Execute the predeclared historical evaluation, retaining every comparison."""
from dataclasses import replace
from datetime import date
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
import pandas as pd
from research_engine import Settings,load_csv,run,write_csv
from adaptive_backtest import replay
from diagnostics import describe

ROOT=Path(__file__).resolve().parents[1]


def monthly_bootstrap(curve, left, right, seed=20261129, repetitions=4000, block=6):
    frame=pd.DataFrame(curve)
    frame.index=pd.to_datetime(frame['date'])
    monthly=frame[[left,right]].resample('ME').last().pct_change().dropna()
    # Drop a final partial calendar month if present.
    if len(monthly) and frame.index[-1].month==monthly.index[-1].month and frame.index[-1].day<25:
        monthly=monthly.iloc[:-1]
    delta=(monthly[left]-monthly[right]).to_numpy()
    if len(delta)<12:
        return dict(status='insufficient complete months',months=len(delta))
    rng=np.random.default_rng(seed)
    starts=rng.integers(0,len(delta),size=(repetitions,int(np.ceil(len(delta)/block))))
    indices=(starts[:,:,None]+np.arange(block))%len(delta)
    samples=delta[indices.reshape(repetitions,-1)[:,:len(delta)]]
    stats=samples.mean(axis=1)*12
    lo,hi=np.quantile(stats,[.025,.975])
    return dict(status='Exploratory paired circular-block bootstrap; not selection-adjusted',
                left=left,right=right,months=len(delta),block_months=block,
                repetitions=repetitions,seed=seed,
                annualized_arithmetic_mean_return_difference=float(delta.mean()*12),
                confidence_interval_95=[float(lo),float(hi)])


def save_case(path, report,curve,orders,signals,adaptive_report,adaptive_curve,
              adaptive_orders,decisions,learner):
    path.mkdir(parents=True,exist_ok=True)
    for name,obj in [('fixed_summary',report),('adaptive_summary',adaptive_report),
                     ('learner_state',learner.state()),('decisions',decisions)]:
        (path/(name+'.json')).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    for name,rows in [('fixed_equity',curve),('fixed_orders',orders),('signals',signals),
                      ('adaptive_equity',adaptive_curve),('adaptive_orders',adaptive_orders)]:
        write_csv(path/(name+'.csv'),rows,['date'])


def independent_buy_hold_check(rows,config,report,curve,reinvest):
    # Separate cash-flow ledger; no calls to trading/signal functions.
    selected={p['date'] for p in curve}
    bars=[r for r in rows if r['date'].isoformat() in selected]
    quantity=config.capital*config.cap/bars[0]['open']
    cash=config.capital*(1-config.cap)-config.capital*config.cap*config.cost_bps/10000
    expected=[]
    for index,bar in enumerate(bars):
        distribution=quantity*bar['dividend'] if index else 0
        if reinvest:
            quantity+=distribution/(1+config.cost_bps/10000)/bar['close']
        else:
            cash+=distribution
        cash*=1+bar['cash_return']
        expected.append(cash+quantity*bar['close'])
    name='buy_hold_reinvest' if reinvest else 'buy_hold_95'
    error=max(abs(x-p[name]) for x,p in zip(expected,curve))
    if error>1e-6:
        raise AssertionError(f'Independent benchmark ledger discrepancy: {error}')
    return dict(strategy=name,max_absolute_dollar_discrepancy=error,passed=True)


def main():
    plan=json.loads((ROOT/'TEST_PLAN.json').read_text())
    all_rows=[]
    bootstraps=[]
    audit=[]
    runs=[]
    for symbol,windows in plan['windows'].items():
        for mode in ('rf','zero'):
            source=ROOT/'data/processed'/f'{symbol}_{mode}.csv'
            bars=load_csv(source)
            for window,start,end in windows:
                for cost in plan['costs_bps']:
                    for lag in plan['signal_lags']:
                        config=replace(Settings(),cost_bps=cost,signal_lag=lag)
                        first,last=date.fromisoformat(start),date.fromisoformat(end)
                        report,curve,orders,signals=run(bars,config,first,last)
                        adaptive_report,adaptive_curve,adaptive_orders,decisions,learner=replay(bars,config,first,last)
                        identity=dict(asset=symbol,cash_mode=mode,window=window,cost_bps=cost,signal_lag=lag,
                                      start=report['start'],end=report['end'])
                        for name,stats in {**report['comparisons'],**adaptive_report['comparisons']}.items():
                            all_rows.append(dict(**identity,strategy=name,**stats))
                        runs.append(dict(**identity,input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                         comparisons=11,feedback_updates=len(learner.history)))
                        if mode=='rf' and cost==10 and lag==1:
                            case=ROOT/'results'/f'{symbol}_{window}'
                            save_case(case,report,curve,orders,signals,adaptive_report,adaptive_curve,
                                      adaptive_orders,decisions,learner)
                            for flag in (False,True):
                                audit.append(dict(asset=symbol,window=window,
                                                  **independent_buy_hold_check(bars,config,report,curve,flag)))
                            for block in (3,6,12):
                                bootstraps.append(dict(asset=symbol,window=window,
                                                      **monthly_bootstrap(adaptive_curve,'adaptive','equal_mixture',block=block)))
                print(f'Completed {symbol} {window} {mode}',flush=True)
    write_csv(ROOT/'results/comparison.csv',all_rows,['asset'])
    manifest=dict(status='All predeclared comparisons retained; no parameter selection',
                  run_count=len(runs),strategy_comparisons=len(all_rows),runs=runs)
    for filename,obj in [('trial_manifest.json',manifest),('bootstrap.json',bootstraps),
                         ('independent_ledger_checks.json',audit)]:
        (ROOT/'results'/filename).write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n')
    for symbol in plan['windows']:
        (ROOT/'results'/f'{symbol}_diagnostics.json').write_text(json.dumps(
            describe(load_csv(ROOT/'data/processed'/f'{symbol}_rf.csv')),indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(runs=len(runs),comparisons=len(all_rows),independent_ledger_checks=len(audit))))


if __name__=='__main__':
    main()
