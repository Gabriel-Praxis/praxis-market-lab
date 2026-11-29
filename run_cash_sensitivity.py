"""Post hoc RF-precision robustness check; no changes to policy settings."""
from dataclasses import replace
from datetime import date
import json
from pathlib import Path
from research_engine import Settings,load_csv,run,write_csv
from adaptive_backtest import replay

ROOT=Path(__file__).resolve().parents[1]


def main():
    plan=json.loads((ROOT/'TEST_PLAN.json').read_text())
    summaries=[]
    for symbol,windows in plan['windows'].items():
        bars=load_csv(ROOT/'data/processed'/f'{symbol}_lagged_monthly_rf.csv')
        for window,start,end in windows:
            for cost in plan['costs_bps']:
                for lag in plan['signal_lags']:
                    cfg=replace(Settings(),cost_bps=cost,signal_lag=lag)
                    fixed,_,_,_=run(bars,cfg,date.fromisoformat(start),date.fromisoformat(end))
                    adaptive,_,_,_,_=replay(bars,cfg,date.fromisoformat(start),date.fromisoformat(end))
                    for name,stats in {**fixed['comparisons'],**adaptive['comparisons']}.items():
                        summaries.append(dict(asset=symbol,cash_mode='lagged_monthly_rf',window=window,
                            cost_bps=cost,signal_lag=lag,start=fixed['start'],end=fixed['end'],strategy=name,**stats))
            print('Completed RF precision sensitivity',symbol,window,flush=True)
    write_csv(ROOT/'results/cash_precision_sensitivity.csv',summaries,['asset'])
    print('Additional comparisons',len(summaries))


if __name__=='__main__':main()
