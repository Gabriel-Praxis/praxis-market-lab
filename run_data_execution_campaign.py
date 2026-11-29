"""Calendar audit and predeclared delay stress of preserved v5 market data."""
import argparse
from datetime import datetime,date,timezone
import hashlib
import json
from pathlib import Path
import csv
from intraday_data_audit import audit,load_schedule
from intraday_research import replay
from research_engine import write_csv


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--v5',type=Path,required=True)
    parser.add_argument('--schedule',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    plan=json.loads(Path(__file__).with_name('DATA_EXECUTION_PLAN.json').read_text())
    schedule=load_schedule(args.schedule);summaries=[];audits=[];errors=[]
    normalized=args.out/'normalized';normalized.mkdir(exist_ok=True)
    reference=list(csv.DictReader((args.v5/'results/intraday_comparison.csv').open()))
    hashes={args.schedule.name:hashlib.sha256(args.schedule.read_bytes()).hexdigest()}
    for asset in plan['assets']:
        raw=args.v5/'data/raw'/f'{asset}_5m.json'
        hashes[raw.name]=hashlib.sha256(raw.read_bytes()).hexdigest()
        result=json.loads(raw.read_text())['chart']['result'][0];quote=result['indicators']['quote'][0]
        bars=[dict(timestamp=datetime.fromtimestamp(t,timezone.utc),**{k:quote[k][i] for k in ('open','high','low','close','volume')}) for i,t in enumerate(result['timestamp'])]
        # CSV is an interchange format for later longer data; preserve source/feed metadata separately.
        write_csv(normalized/f'{asset}_5m.csv',[dict(r,timestamp=r['timestamp'].isoformat()) for r in bars],['timestamp'])
        record=audit(bars,schedule,*map(date.fromisoformat,plan['audit_interval']))
        audits.append(dict(asset=asset,**record))
        for delay in plan['entry_delay_bars']:
            for cost in plan['cost_bps']:
                report,curve,orders,signals=replay(bars,cost_bps=cost,entry_delay_bars=delay)
                for name,metrics in report['comparisons'].items():
                    summaries.append(dict(asset=asset,entry_delay_bars=delay,cost_bps=cost,strategy=name,**metrics))
                    if delay==1:
                        match=[r for r in reference if r['asset']==asset and int(r['cost_bps'])==cost and r['strategy']==name]
                        if len(match)!=1:raise ValueError('Missing v5 baseline')
                        errors.append(abs(metrics['final_value']-float(match[0]['final_value'])))
                folder=args.out/f'{asset}_delay{delay}_cost{cost}';folder.mkdir(exist_ok=True)
                for name,rows in [('orders',orders),('signals',signals)]:write_csv(folder/f'{name}.csv',rows,['timestamp'])
        print('Completed',asset,flush=True)
    if max(errors)>1e-8:raise AssertionError('Default intraday replay changed')
    write_csv(args.out/'execution_stress.csv',summaries,['asset'])
    (args.out/'calendar_audit.json').write_text(json.dumps(audits,indent=2))
    (args.out/'manifest.json').write_text(json.dumps(dict(strategy_rows=len(summaries),
        repeated_v5_rows=sum(r['entry_delay_bars']==1 for r in summaries),
        new_stress_rows=sum(r['entry_delay_bars']!=1 for r in summaries),
        maximum_v5_account_value_error=max(errors),input_sha256=hashes,
        status='Diagnostic reused sample; no policy promotion, new long history or forward trading'),indent=2))


if __name__=='__main__':main()
