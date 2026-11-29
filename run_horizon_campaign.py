"""Replay the fixed weekly/intraday plan from archived snapshots, without network."""
import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
from research_engine import Settings, load_csv, run, write_csv
from intraday_research import replay


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    plan=json.loads(Path(__file__).with_name('HORIZON_TEST_PLAN.json').read_text())
    weekly=[];intraday=[];audit=[];hashes={}
    for asset in plan['assets']:
        daily=args.data/'daily'/f'{asset}_lagged_monthly_rf.csv'
        hashes[daily.name]=hashlib.sha256(daily.read_bytes()).hexdigest()
        rows=load_csv(daily)
        for label,start,end in plan['weekly']['windows']:
            for cost in plan['weekly']['cost_bps']:
                settings=Settings(cost_bps=cost,rebalance_frequency='weekly')
                report,curve,orders,signals=run(rows,settings,date.fromisoformat(start),date.fromisoformat(end))
                for name,metrics in report['comparisons'].items():
                    weekly.append(dict(asset=asset,window=label,cost_bps=cost,start=report['start'],end=report['end'],strategy=name,**metrics))
                case=args.out/f'weekly_{asset}_{label}_{cost}';case.mkdir(exist_ok=True)
                for name,items in [('equity',curve),('orders',orders),('signals',signals)]:write_csv(case/f'{name}.csv',items,['date'])
        source=args.data/'raw'/f'{asset}_5m.json'
        hashes[source.name]=hashlib.sha256(source.read_bytes()).hexdigest()
        data=json.loads(source.read_text())['chart']['result'][0]
        quote=data['indicators']['quote'][0]
        bars=[dict(timestamp=datetime.fromtimestamp(stamp,timezone.utc),
              **{k:quote[k][i] for k in ('open','high','low','close','volume')})
              for i,stamp in enumerate(data['timestamp'])]
        for cost in plan['intraday']['cost_bps']:
            report,curve,orders,signals=replay(bars,cost_bps=cost)
            for name,metrics in report['comparisons'].items():
                intraday.append(dict(asset=asset,cost_bps=cost,start=report['start'],end=report['end'],sessions=report['sessions'],strategy=name,**metrics))
            if cost==plan['intraday']['cost_bps'][0]:
                audit.append(dict(asset=asset,raw_rows=len(bars),eligible_sessions=report['sessions'],excluded=report['excluded']))
            case=args.out/f'intraday_{asset}_{cost}';case.mkdir(exist_ok=True)
            for name,items in [('equity',curve),('orders',orders),('signals',signals)]:write_csv(case/f'{name}.csv',items,['timestamp'])
        print('Completed',asset,flush=True)
    write_csv(args.out/'weekly_comparison.csv',weekly,['asset'])
    write_csv(args.out/'intraday_comparison.csv',intraday,['asset'])
    (args.out/'manifest.json').write_text(json.dumps(dict(status='Historical research only; no policy promoted',
        weekly_rows=len(weekly),intraday_rows=len(intraday),data_audit=audit,input_sha256=hashes),indent=2))


if __name__=='__main__':main()
