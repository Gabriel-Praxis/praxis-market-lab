"""Run one fixed reward-rule ablation against preserved historical data."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import pandas as pd
from research_engine import Settings,load_csv,run
from adaptive_backtest import replay
from online_learning import Learner


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign',required=True,type=Path)
    parser.add_argument('--out',type=Path,default=Path('reward-ablation-results'))
    args=parser.parse_args()
    plan=json.loads(Path(__file__).with_name('REWARD_ABLATION_PLAN.json').read_text())
    results=[];inputs={}
    for asset,windows in plan['windows'].items():
        for cash in plan['cash_modes']:
            source=args.campaign/'data/processed'/f'{asset}_{cash}.csv'
            inputs[source.name]=hashlib.sha256(source.read_bytes()).hexdigest()
            bars=load_csv(source)
            for window,start,end in windows:
                for cost in plan['costs_bps']:
                    config=Settings(cost_bps=cost)
                    begin,finish=date.fromisoformat(start),date.fromisoformat(end)
                    fixed,_,_,_=run(bars,config,begin,finish)
                    original,_,_,_,_=replay(bars,config,begin,finish,learner=Learner(downside_penalty=1))
                    neutral,_,_,_,_=replay(bars,config,begin,finish,learner=Learner(downside_penalty=0))
                    records={'original_adaptive':original['comparisons']['adaptive'],
                        'neutral_reward_adaptive':neutral['comparisons']['adaptive'],
                        'equal_mixture':original['comparisons']['equal_mixture'],
                        'constant_50':fixed['comparisons']['constant_50'],
                        'buy_hold_reinvest':fixed['comparisons']['buy_hold_reinvest']}
                    for strategy,metrics in records.items():
                        results.append(dict(asset=asset,window=window,cash_mode=cash,cost_bps=cost,
                            start=original['start'],end=original['end'],strategy=strategy,**metrics))
        print('Completed',asset,flush=True)
    frame=pd.DataFrame(results);args.out.mkdir(parents=True,exist_ok=True)
    frame.to_csv(args.out/'reward_ablation_results.csv',index=False)
    keys=['asset','window','cash_mode','cost_bps']
    original=frame[frame.strategy=='original_adaptive'].set_index(keys)
    neutral=frame[frame.strategy=='neutral_reward_adaptive'].set_index(keys)
    equal=frame[frame.strategy=='equal_mixture'].set_index(keys)
    # Protect the old campaign from accidental default behavior changes.
    reference=pd.concat([pd.read_csv(args.campaign/'results/comparison.csv'),
                         pd.read_csv(args.campaign/'results/cash_precision_sensitivity.csv')])
    largest=0
    for row in original.reset_index().to_dict('records'):
        old_window='recent_reserved' if row['window']=='recent_used' else row['window']
        match=reference[(reference.asset==row['asset'])&(reference.window==old_window)&
            (reference.cash_mode==row['cash_mode'])&(reference.cost_bps==row['cost_bps'])&
            (reference.signal_lag==1)&(reference.strategy=='adaptive')]
        if len(match)!=1:raise AssertionError('Missing original comparison')
        largest=max(largest,abs(row['cagr']-float(match.iloc[0].cagr)))
    if largest>1e-10:raise AssertionError('Original policy no longer reproduces archived results')
    summary=dict(status='Retrospective reward ablation; no promotion or new edge established',
        matched_scenarios=len(original),strategy_comparisons=len(frame),
        neutral_cagr_above_original=int((neutral.cagr>original.cagr).sum()),
        neutral_cagr_above_fixed=int((neutral.cagr>equal.cagr).sum()),
        neutral_larger_drawdown_than_original=int((neutral.max_close_drawdown<original.max_close_drawdown).sum()),
        neutral_higher_average_exposure=int((neutral.average_close_equity_weight>original.average_close_equity_weight).sum()),
        original_max_cagr_reproduction_error=largest,input_sha256=inputs,
        no_parameter_search=True,no_live_trading=True)
    (args.out/'reward_ablation_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
