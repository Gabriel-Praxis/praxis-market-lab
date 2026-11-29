import copy
from datetime import date, timedelta
import math
from pathlib import Path
import tempfile
import unittest
from research_engine import Settings, indices, features, rebalance, run, load_csv


def make_rows(count=100):
    rows = []
    day = date(2023, 1, 2)
    previous = 100
    for i in range(count):
        while day.weekday() > 4:
            day += timedelta(days=1)
        close = 100 * math.exp(.001*i + .08*math.sin(i/6))
        rows.append(dict(date=day, open=previous, close=close, dividend=0, cash_return=0))
        previous = close
        day += timedelta(days=1)
    return rows


SMALL = Settings(horizons=(2, 3, 4), sma_window=3, vol_window=3)


class ResearchTests(unittest.TestCase):
    def test_future_prices_cannot_change_earlier_account_values(self):
        rows = make_rows()
        _, before, _, _ = run(rows[:50], SMALL)
        altered = copy.deepcopy(rows)
        for r in altered[50:]:
            r['open'] *= .2
            r['close'] *= .2
        _, after, _, _ = run(altered, SMALL)
        self.assertEqual(before, after[:len(before)])

    def test_signal_excludes_execution_day_price(self):
        rows = make_rows()
        equity, cash = indices(rows)
        before = features(rows, equity, cash, 20, SMALL)
        rows[20]['close'] = 999999
        equity, cash = indices(rows)
        after = features(rows, equity, cash, 20, SMALL)
        self.assertEqual(before, after)

    def test_lag_uses_older_timestamp(self):
        rows = make_rows()
        equity, cash = indices(rows)
        c = Settings(horizons=(2,), sma_window=3, vol_window=3, signal_lag=2)
        f = features(rows, equity, cash, 20, c)
        self.assertEqual(f['signal_date'], rows[18]['date'].isoformat())

    def test_cost_accounting_with_no_available_cash(self):
        cash, units, _, fee = rebalance(1000, 0, 10, 1, .01)
        self.assertAlmostEqual(cash, 0)
        self.assertAlmostEqual(units, 1000/10/1.01)
        self.assertAlmostEqual(fee, 1000/1.01*.01)

    def test_band_skips_small_trade_but_never_blocks_full_exit(self):
        self.assertEqual(rebalance(500,50,10,.51,.001,.05), (500,50,0,0))
        cash, units, delta, fee = rebalance(10,1,10,0,.001,1)
        self.assertEqual(units, 0)
        self.assertEqual(delta, -10)
        self.assertAlmostEqual(cash, 19.99)

    def test_dividend_features_do_not_double_count_adjustments(self):
        rows = make_rows(3)
        rows[0]['close'] = 100
        rows[1]['close'], rows[1]['dividend'] = 98, 2
        equity, _ = indices(rows)
        self.assertEqual(equity[1], 1)

    def test_dividend_accounting_prior_holders_only(self):
        rows = make_rows(8)
        for r in rows:
            r.update(open=10, close=10, dividend=0)
        rows[5]['dividend'] = 3  # Entry session: benchmark has no entitlement.
        rows[6].update(open=9,close=9,dividend=1)
        rows[7].update(open=9,close=9)
        cfg = Settings(horizons=(2,3,4),sma_window=3,vol_window=3,cost_bps=0)
        report, _, _, _ = run(rows, cfg)
        self.assertAlmostEqual(report['comparisons']['buy_hold_95']['final_value'],10000)

    def test_cash_control_compounds_supplied_cash_return(self):
        rows = make_rows(10)
        for r in rows:
            r['cash_return'] = .01
        report, points, _, _ = run(rows, SMALL)
        self.assertAlmostEqual(report['comparisons']['cash']['final_value'],10000*1.01**len(points))

    def test_sizing_cap_and_cash_invariants_during_extreme_market(self):
        rows = make_rows(100)
        for i, r in enumerate(rows):
            r['close'] = 200 if i % 2 else 20
            r['open'] = 200 if (i-1) % 2 else 20
        report, points, _, signals = run(rows, SMALL)
        self.assertTrue(all(0 <= s['risk_weight'] <= .95 for s in signals))
        self.assertTrue(all(p[n] > 0 for p in points for n in report['comparisons']))
        self.assertTrue(any(s['risk_weight'] < .95 for s in signals))

    def test_invalid_settings_rejected(self):
        for c in [Settings(capital=float('nan')),Settings(signal_lag=0),Settings(cost_bps=-1)]:
            with self.assertRaises(ValueError):
                c.validate()

    def test_duplicate_dates_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/'bad.csv'
            p.write_text('date,open,close,dividend,cash_return\n2024-01-01,10,10,0,0\n2024-01-01,11,11,0,0\n')
            with self.assertRaises(ValueError):
                load_csv(p)


if __name__ == '__main__':
    unittest.main()
