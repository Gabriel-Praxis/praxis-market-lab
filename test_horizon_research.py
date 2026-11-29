from datetime import datetime, timedelta
import copy
import unittest
from intraday_research import replay, sessions, NY
from research_engine import run, Settings
from test_research_engine import make_rows, SMALL
from dataclasses import replace


def bars():
    start = datetime(2026, 11, 23, 9, 30, tzinfo=NY)
    rows=[]
    for k in range(78):
        close=102 if k >= 6 else 100
        opening=103 if k >= 7 else 100
        rows.append(dict(timestamp=start+timedelta(minutes=5*k),open=opening,
                         high=max(opening,close)+1,low=min(opening,close)-1,
                         close=close,volume=1000))
    return rows


class HorizonTests(unittest.TestCase):
    def test_breakout_uses_next_open_and_independent_ledger(self):
        rows=bars();rows[-1].update(open=110,high=111,low=101,close=102)
        report,_,orders,_=replay(rows, cost_bps=10)
        own=[o for o in orders if o['strategy']=='opening_range_breakout']
        self.assertEqual(own[0]['timestamp'],rows[7]['timestamp'].isoformat())
        self.assertEqual(own[0]['fill_price'],103)
        self.assertEqual(own[1]['timestamp'],rows[77]['timestamp'].isoformat())
        units=9500/103
        expected=10000-9500-9.5+units*110*(1-.001)
        self.assertAlmostEqual(report['comparisons']['opening_range_breakout']['final_value'],expected)

    def test_current_signal_bar_open_cannot_be_used(self):
        rows=bars();rows[6].update(open=50,low=49)
        _,_,orders,_=replay(rows)
        own=[o for o in orders if o['strategy']=='opening_range_breakout']
        self.assertEqual(own[0]['fill_price'],103)

    def test_missing_grid_excludes_session(self):
        valid, excluded=sessions(bars()[:-1])
        self.assertEqual(valid,[])
        self.assertEqual(len(excluded),1)

    def test_invalid_ohlc_excludes_session(self):
        rows=bars();rows[4]['high']=1
        self.assertEqual(len(sessions(rows)[1]),1)

    def test_duplicate_or_naive_timestamps_fail(self):
        rows=bars();rows[1]['timestamp']=rows[0]['timestamp']
        with self.assertRaises(ValueError):sessions(rows)
        rows=bars();rows[0]['timestamp']=rows[0]['timestamp'].replace(tzinfo=None)
        with self.assertRaises(ValueError):sessions(rows)

    def test_costs_reduce_same_strategy_value(self):
        low,*_=replay(bars(),cost_bps=0)
        high,*_=replay(bars(),cost_bps=10)
        for name in ('session_hold','opening_range_breakout'):
            self.assertGreater(low['comparisons'][name]['final_value'],high['comparisons'][name]['final_value'])

    def test_flat_cash_and_no_breakout(self):
        rows=bars()
        for r in rows:r.update(open=100,close=100,high=101,low=99)
        report,_,orders,_=replay(rows)
        self.assertEqual(report['comparisons']['cash']['total_return'],0)
        self.assertEqual(report['comparisons']['opening_range_breakout']['trade_count'],0)

    def test_future_session_cannot_change_prior_decisions(self):
        first=bars();second=copy.deepcopy(first)
        for r in second:r['timestamp']+=timedelta(days=1)
        a,curve,orders,signals=replay(first)
        b,long_curve,long_orders,long_signals=replay(first+second)
        self.assertEqual(curve,long_curve[:len(curve)])
        self.assertEqual(orders,long_orders[:len(orders)])
        self.assertEqual(signals,long_signals[:len(signals)])

    def test_weekly_schedule_and_lag(self):
        rows=make_rows(100)
        _,_,_,signals=run(rows,replace(SMALL,rebalance_frequency='weekly'))
        for signal in signals:
            self.assertLess(signal['signal_date'],signal['execution_date'])
        dates=[datetime.fromisoformat(s['execution_date']).date() for s in signals]
        self.assertEqual(len(dates),len(set(d.isocalendar()[:2] for d in dates)))

    def test_weekly_future_rows_do_not_change_past(self):
        rows=make_rows(100);config=replace(SMALL,rebalance_frequency='weekly')
        _,curve,orders,signals=run(rows[:70],config)
        _,long_curve,long_orders,long_signals=run(rows,config)
        self.assertEqual(curve,long_curve[:len(curve)])
        self.assertEqual(orders,long_orders[:len(orders)])
        self.assertEqual(signals,long_signals[:len(signals)])

    def test_bad_schedule_fails(self):
        with self.assertRaises(ValueError):Settings(rebalance_frequency='hourly').validate()


if __name__=='__main__':unittest.main()
