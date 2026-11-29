import copy
from datetime import date, datetime, timedelta, timezone
import unittest
import tempfile
from pathlib import Path
from intraday_data_audit import audit, load_bars
from intraday_research import replay, NY
from test_horizon_research import bars


class DataExecutionTests(unittest.TestCase):
    def test_empty_csv_prices_preserved_for_audit(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bars.csv'
            path.write_text('timestamp,open,high,low,close,volume\n2026-11-23T14:30:00+00:00,,,,,\n')
            rows=load_bars(path)
            self.assertIsNone(rows[0]['open'])
            result=audit(rows,self.schedule((23,)),date(2026,11,23),date(2026,11,23))
            self.assertEqual(result['invalid_bar_count'],1)

    def test_missing_csv_columns_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'bars.csv';path.write_text('timestamp,close\n')
            with self.assertRaises(ValueError):load_bars(path)

    def schedule(self,days=(23,24)):
        return {date(2026,11,d):(datetime(2026,11,d,9,30,tzinfo=NY),datetime(2026,11,d,16,tzinfo=NY)) for d in days}

    def test_whole_missing_session_detected(self):
        result=audit(bars(),self.schedule(),date(2026,11,23),date(2026,11,24))
        self.assertEqual(result['wholly_missing_sessions'],1)
        self.assertEqual(result['missing_bar_count'],78)

    def test_single_missing_bar_detected(self):
        result=audit(bars()[1:],self.schedule((23,)),date(2026,11,23),date(2026,11,23))
        self.assertEqual(result['missing_bar_count'],1)
        self.assertEqual(result['wholly_missing_sessions'],0)

    def test_scheduled_early_close_not_missing_data(self):
        rows=bars()[:42];day=date(2026,11,23)
        schedule={day:(datetime(2026,11,23,9,30,tzinfo=NY),datetime(2026,11,23,13,tzinfo=NY))}
        result=audit(rows,schedule,day,day)
        self.assertEqual(result['scheduled_early_sessions'],1)
        self.assertEqual(result['missing_bar_count'],0)
        self.assertEqual(result['complete_sessions'],1)

    def test_closing_print_not_a_tradable_bar(self):
        rows=bars()[:42];extra=copy.deepcopy(rows[-1]);extra['timestamp']+=timedelta(minutes=5);rows.append(extra)
        day=date(2026,11,23);schedule={day:(rows[0]['timestamp'],extra['timestamp'])}
        result=audit(rows,schedule,day,day)
        self.assertEqual(result['sessions'][0]['close_boundary_rows'],1)
        self.assertEqual(result['sessions'][0]['observed_regular_bars'],42)

    def test_duplicate_rejected(self):
        rows=bars();rows.insert(1,rows[0])
        with self.assertRaises(ValueError):audit(rows,self.schedule(),date(2026,11,23),date(2026,11,24))

    def test_invalid_prices_flagged(self):
        rows=bars();rows[4]['high']=float('nan')
        result=audit(rows,self.schedule((23,)),date(2026,11,23),date(2026,11,23))
        self.assertEqual(result['invalid_bar_count'],1)
        self.assertEqual(result['complete_sessions'],0)

    def test_unexpected_non_session_rows_flagged(self):
        rows=bars();result=audit(rows,{},date(2026,11,23),date(2026,11,23))
        self.assertEqual(len(result['non_session_rows']),78)

    def test_utc_grid_matches_local(self):
        rows=bars()
        for row in rows:row['timestamp']=row['timestamp'].astimezone(timezone.utc)
        result=audit(rows,self.schedule((23,)),date(2026,11,23),date(2026,11,23))
        self.assertEqual(result['complete_sessions'],1)

    def test_delay_changes_fill_not_signal(self):
        rows=bars();rows[8].update(open=106,high=107)
        _,_,a,sa=replay(rows,entry_delay_bars=1)
        _,_,b,sb=replay(rows,entry_delay_bars=2)
        a=[o for o in a if o['strategy']=='opening_range_breakout']
        b=[o for o in b if o['strategy']=='opening_range_breakout']
        self.assertEqual(sa,sb)
        self.assertEqual(b[0]['fill_price'],106)
        self.assertNotEqual(a[0]['timestamp'],b[0]['timestamp'])

    def test_late_signal_does_not_enter_at_exit(self):
        rows=bars()
        for r in rows:r.update(open=100,high=101,low=99,close=100)
        rows[75].update(high=103,close=102)
        _,_,orders,signals=replay(rows,entry_delay_bars=3)
        self.assertEqual(len(signals),1)
        self.assertFalse(any(o['strategy']=='opening_range_breakout' for o in orders))

    def test_invalid_delays_rejected(self):
        for delay in [0,4,1.5,True]:
            with self.assertRaises(ValueError):replay(bars(),entry_delay_bars=delay)


if __name__=='__main__':unittest.main()
