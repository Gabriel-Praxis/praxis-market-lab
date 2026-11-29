"""Replay a fixed, small guidance dataset; preserve every exclusion and scenario."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
from guidance_features import build_features
from guidance_event_replay import load_prices,event_window,weights,sleeve,POLICIES
from research_engine import write_csv


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    plan=json.loads(Path(__file__).with_name('GUIDANCE_TEST_PLAN.json').read_text())
    freeze=json.loads((args.data.parent/'feature_freeze.json').read_text())
    for name,digest in freeze['files_sha256'].items():
        if hashlib.sha256((args.data/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Frozen feature/source file changed: '+name)
    records=json.loads((args.data/'guidance_observations.json').read_text());features=build_features(records)
    if features!=json.loads((args.data/'guidance_features.json').read_text()):
        raise ValueError('Feature derivation no longer matches frozen evidence')
    metadata={r['record_id']:r for r in records}
    prices={symbol:load_prices(args.data/'prices'/f'{symbol}_daily.json',symbol) for symbol in [*plan['universe'],'SPY']}
    outcomes=[];policies=[]
    for feature in features:
        if feature['sequence']==0:continue
        record=metadata[feature['record_id']]
        for offset in plan['entry_session_offsets']:
            for horizon in plan['outcome_horizons_sessions']:
                window,bars=event_window(prices[feature['ticker']],prices['SPY'],feature['release_date'],offset,horizon)
                identity=dict(record_id=feature['record_id'],ticker=feature['ticker'],release_date=feature['release_date'],
                    entry_session_offset=offset,horizon_sessions=horizon,eligible=feature['eligible'],direction=feature['direction'],exclusion_reason=feature['exclusion_reason'])
                outcomes.append(dict(**identity,**window))
                if not feature['eligible']:continue
                allocation=weights(feature,window['excess_momentum'],plan['cap'])
                for cost in plan['cost_bps_per_side']:
                    for name in POLICIES:
                        metrics=sleeve(bars,allocation[name],cost,plan['capital'])
                        policies.append(dict(**identity,cost_bps=cost,policy=name,entry_date=window['entry_date'],exit_date=window['exit_date'],signal_date=window['signal_date'],**metrics))
    summary=[]
    for offset in plan['entry_session_offsets']:
        for horizon in plan['outcome_horizons_sessions']:
            for cost in plan['cost_bps_per_side']:
                for policy in POLICIES:
                    sample=[r for r in policies if r['entry_session_offset']==offset and r['horizon_sessions']==horizon and r['cost_bps']==cost and r['policy']==policy]
                    if sample:summary.append(dict(entry_session_offset=offset,horizon_sessions=horizon,cost_bps=cost,policy=policy,events=len(sample),mean_event_return=statistics.mean(r['total_return'] for r in sample),median_event_return=statistics.median(r['total_return'] for r in sample),mean_entry_exposure=statistics.mean(r['entry_exposure'] for r in sample),trades=sum(r['trade_count'] for r in sample)))
    directions=Counter(f['direction'] for f in features if f['eligible'])
    write_csv(args.out/'event_outcomes.csv',outcomes,['record_id'])
    write_csv(args.out/'policy_comparisons.csv',policies,['record_id'])
    write_csv(args.out/'policy_summary.csv',summary,['policy'])
    (args.out/'feature_audit.json').write_text(json.dumps(features,indent=2))
    (args.out/'summary.json').write_text(json.dumps(dict(status='Source-linked retrospective pilot; no fitted predictor, paper trades or edge established',source_records=len(records),candidate_updates=sum(f['sequence']>0 for f in features),eligible_updates=sum(f['eligible'] for f in features),eligible_directions=dict(directions),outcome_windows=len(outcomes),policy_rows=len(policies),identification_warning='No eligible midpoint-down cases; the planned cut veto cannot be identified and matches the price-only decisions by construction.' if directions['midpoint_down']==0 else 'Small dependent sample; no generalization established',input_sha256={f'{symbol}_daily.json':hashlib.sha256((args.data/'prices'/f'{symbol}_daily.json').read_bytes()).hexdigest() for symbol in prices}),indent=2))
    print((args.out/'summary.json').read_text())


if __name__=='__main__':main()
