"""Run all declared cost/stale-signal scenarios; never select a winner."""
import argparse
from dataclasses import replace
from datetime import date
import hashlib
import json
from pathlib import Path
from research_engine import Settings, load_csv, run, write_csv


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    p.add_argument('--start',type=date.fromisoformat)
    p.add_argument('--end',type=date.fromisoformat)
    p.add_argument('--out',default='cost_stress_results')
    a=p.parse_args()
    rows=load_csv(a.csv)
    warmup=max(max(Settings().horizons),Settings().vol_window,Settings().sma_window-1)+2
    if len(rows)<warmup+2:
        raise ValueError('Insufficient data for a shared evaluation window')
    common_start=max(a.start or rows[warmup]['date'],rows[warmup]['date'])
    reports=[]
    table=[]
    for cost in (10,25,50):
        for lag in (1,2):
            report,_,_,_=run(rows,replace(Settings(),cost_bps=cost,signal_lag=lag),common_start,a.end)
            reports.append(report)
            for name,stats in report['comparisons'].items():
                table.append(dict(strategy=name,cost_bps=cost,signal_lag=lag,
                                  start=report['start'],end=report['end'],**stats))
    output=Path(a.out)
    output.mkdir(parents=True,exist_ok=True)
    manifest=dict(status='All scenarios retained. No automatic ranking or parameter selection.',
                  input_sha256=hashlib.sha256(Path(a.csv).read_bytes()).hexdigest(),
                  scenario_count=len(reports),strategy_scenario_comparisons=len(table),
                  requested_start=a.start.isoformat() if a.start else None,
                  effective_common_start=common_start.isoformat(),
                  note='All scenarios use a shared evaluation start after the longest warm-up.',
                  reports=reports)
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
    write_csv(output/'comparison.csv',table,['strategy'])
    print(f'Saved {len(table)} comparisons, including controls. No winner selected.')


if __name__=='__main__':
    main()
