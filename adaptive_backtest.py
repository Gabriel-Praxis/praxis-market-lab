"""Sequential monthly feedback replay versus a fixed equal-weight mixture."""
import argparse
from datetime import date,datetime,time
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from online_learning import Learner,EXPERTS
from research_engine import Settings,load_csv,run,rebalance,target,summarize,write_csv


def replay(rows,config=Settings(),start=None,end=None,learner=None):
    base,points,_,signals=run(rows,config,start,end)
    signal_by_date={s['execution_date']:s for s in signals}
    row_by_date={r['date'].isoformat():r for r in rows}
    learner=learner if learner is not None else Learner()
    accounts={n:[config.capital,0.0] for n in ('adaptive','equal_mixture')}
    curve,orders,decisions=[],[],[]
    month_start_values={k:config.capital for k in EXPERTS}
    prior_month=None
    first_period=True
    ny=ZoneInfo('America/New_York')
    for index,point in enumerate(points):
        key=point['date']
        month=key[:7]
        row=row_by_date[key]
        if month!=prior_month:
            if index:
                previous=points[index-1]
                # First partial month is excluded; later complete months supply feedback.
                if not first_period:
                    observation=dict(period=prior_month,complete=True,
                        closed_at=datetime.combine(date.fromisoformat(previous['date']),time(16),ny).isoformat(),
                        expert_net_returns={k:previous[k]/month_start_values[k]-1 for k in EXPERTS},
                        cash_return=previous['cash']/month_start_values['cash']-1)
                    learner.update(observation,datetime.combine(row['date'],time(9,30),ny).isoformat())
                first_period=False
                month_start_values={k:previous[k] for k in EXPERTS}
            prior_month=month
        f=signal_by_date.get(key)
        output=dict(date=key,cash_return=row['cash_return'])
        for name,(cash,units) in accounts.items():
            cash+=units*row['dividend']
            if f:
                weights=learner.weights() if name=='adaptive' else {k:1/len(EXPERTS) for k in EXPERTS}
                weight=sum(weights[k]*target(k,f,config) for k in EXPERTS)
                cash,units,delta,fee=rebalance(cash,units,row['open'],weight,config.cost_bps/10000)
                decisions.append(dict(date=key,strategy=name,target_equity_weight=weight,
                                      last_feedback_period=learner.last_period,expert_weights=weights))
                if delta:
                    orders.append(dict(date=key,strategy=name,signal_date=f['signal_date'],notional=delta,fee=fee))
            cash*=1+row['cash_return']
            value=cash+units*row['close']
            output[name]=value
            output[name+'_weight']=units*row['close']/value
            accounts[name]=[cash,units]
        curve.append(output)
    report=dict(status='PAPER RESEARCH REPLAY; no learned profitability established',
                settings=base['settings'],start=curve[0]['date'],end=curve[-1]['date'],
                feedback_updates=len(learner.history),
                note='Frozen shadow experts supply net outcomes; allocator execution costs modeled separately.',
                comparisons={name:summarize(curve,name,config,orders) for name in accounts})
    return report,curve,orders,decisions,learner


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    p.add_argument('--start',type=date.fromisoformat)
    p.add_argument('--end',type=date.fromisoformat)
    p.add_argument('--out',default='adaptive_results')
    a=p.parse_args()
    report,curve,orders,decisions,learner=replay(load_csv(a.csv),start=a.start,end=a.end)
    folder=Path(a.out)
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    (folder/'learner_state.json').write_text(json.dumps(learner.state(),indent=2,allow_nan=False)+'\n')
    (folder/'decisions.json').write_text(json.dumps(decisions,indent=2,allow_nan=False)+'\n')
    write_csv(folder/'equity.csv',curve,['date'])
    write_csv(folder/'orders.csv',orders,['date'])
    print(json.dumps(report,indent=2,allow_nan=False))
