from pathlib import Path
from datetime import date
import copy
import json
import unittest
from research_engine import run,Settings,load_csv
from adaptive_backtest import replay
from test_research_engine import make_rows,SMALL


class EmpiricalChecks(unittest.TestCase):
    def test_dividend_reinvestment_does_not_create_wealth_on_ex_date(self):
        rows=make_rows(8)
        for r in rows:r.update(open=10,close=10,dividend=0)
        rows[6].update(open=9,close=9,dividend=1)
        rows[7].update(open=9,close=9)
        settings=Settings(horizons=(2,3,4),sma_window=3,vol_window=3,cost_bps=0)
        report,_,_,_=run(rows,settings)
        self.assertAlmostEqual(report['comparisons']['buy_hold_reinvest']['final_value'],10000)

    def test_real_data_calendar_and_ranges(self):
        root=Path(__file__).resolve().parents[1]
        audit=json.loads((root/'data/DATA_AUDIT.json').read_text())
        for item in audit:
            self.assertEqual(item['duplicate_dates'],0)
            self.assertEqual(item['missing_french_sessions'],[])
            self.assertEqual(item['ohlc_invariant_failures'],[])
            self.assertLess(abs(item['relative_total_growth_difference']),.002)

    def test_real_future_data_cannot_change_past_adaptation(self):
        root=Path(__file__).resolve().parents[1]
        rows=load_csv(root/'data/processed/SPY_rf.csv')
        start=date(2018,1,1)
        cutoff=date(2019,12,31)
        prefix=[r for r in rows if r['date']<=cutoff]
        _,p1,_,d1,l1=replay(prefix,start=start)
        changed=copy.deepcopy(rows)
        for r in changed:
            if r['date']>cutoff:r['open']*=.25;r['close']*=.25
        _,p2,_,d2,l2=replay(changed,start=start)
        self.assertEqual(p1,p2[:len(p1)])
        self.assertEqual(d1,d2[:len(d1)])
        self.assertEqual(l1.history,l2.history[:len(l1.history)])


if __name__=='__main__':unittest.main()
