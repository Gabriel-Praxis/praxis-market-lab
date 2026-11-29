import copy
from datetime import date,timedelta
import unittest
from guidance_features import compare,build_features,available_records
from guidance_event_replay import event_window,weights,sleeve


def record(sequence=0,low='10',high='12'):
    return dict(record_id=f'test-{sequence}',ticker='TEST',target_fiscal_year='FY2025',sequence=sequence,
        metric='annual_total_revenue',basis='reported_total_revenue',currency='USD',unit='billion',
        release_date=f'2025-0{sequence+1}-01',guidance_status='numeric',revenue_low=low,revenue_high=high,
        scope_change=False,source_url='https://example.test/release',source_sha256='a'*64,
        first_seen_at='2026-11-29T20:00:00Z',processed_at='2026-11-29T20:01:00Z',evidence_excerpt='Synthetic test evidence')


def prices():
    return [dict(date=date(2025,1,1)+timedelta(days=i),open=100+i,close=101+i) for i in range(100)]


class GuidanceTests(unittest.TestCase):
    def test_same_year_midpoint_change(self):
        result=compare(record(1,'12','14'),record())
        self.assertEqual(result['direction'],'midpoint_up')
        self.assertAlmostEqual(result['midpoint_change_fraction'],2/11)

    def test_decimal_equal_midpoints_are_unchanged(self):
        result=compare(record(1,'10.1','11.9'),record())
        self.assertEqual(result['direction'],'unchanged')

    def test_next_year_is_not_revision(self):
        prior=record();prior['target_fiscal_year']='FY2024'
        self.assertFalse(compare(record(1),prior)['eligible'])

    def test_different_issuer_is_not_prior(self):
        prior=record();prior['ticker']='OTHER'
        self.assertFalse(compare(record(1),prior)['eligible'])

    def test_missing_is_not_unchanged_or_carried_forward(self):
        missing=record(1);missing.update(guidance_status='not_stated',revenue_low=None,revenue_high=None)
        features=build_features([record(),missing,record(2,'11','13')])
        self.assertEqual(features[1]['exclusion_reason'],'annual_revenue_not_stated_in_this_release')
        self.assertEqual(features[2]['exclusion_reason'],'prior_quarter_reference_unresolved')

    def test_scope_change_is_excluded(self):
        current=record(1);current['scope_change']=True
        self.assertEqual(compare(current,record())['exclusion_reason'],'material_consolidation_scope_change')

    def test_duplicate_quarter_rejected(self):
        with self.assertRaises(ValueError):build_features([record(),record()])

    def test_currency_and_nonfinite_range_fail_closed(self):
        for field,value in [('currency','EUR'),('revenue_low','NaN')]:
            current=record(1);current[field]=value
            with self.assertRaises(ValueError):compare(current,record())

    def test_live_visibility_does_not_backdate_first_seen(self):
        self.assertEqual(available_records([record()],'2025-12-31T23:59:59Z'),[])
        self.assertEqual(len(available_records([record()],'2026-11-29T20:02:00Z')),1)

    def test_processing_must_finish_before_visibility(self):
        self.assertEqual(available_records([record()],'2026-11-29T20:00:30Z'),[])

    def test_future_release_is_not_earlier_prior(self):
        prior=record();prior['release_date']='2025-03-01'
        with self.assertRaises(ValueError):compare(record(1),prior)

    def test_prices_strictly_before_release_and_entry_after(self):
        data=prices();window,_=event_window(data,data,'2025-02-05')
        self.assertLess(window['signal_date'],'2025-02-05')
        self.assertGreater(window['entry_date'],'2025-02-05')

    def test_unresolved_horizon_rejected(self):
        with self.assertRaises(ValueError):event_window(prices(),prices(),'2025-04-05',horizon=20)

    def test_missing_calendar_session_rejected(self):
        stock=prices();del stock[36]
        with self.assertRaises(ValueError):event_window(stock,prices(),'2025-02-05')

    def test_future_outcomes_cannot_change_momentum(self):
        data=prices();changed=copy.deepcopy(data)
        for r in changed[35:]:r['open']*=2;r['close']*=2
        first,_=event_window(data,data,'2025-02-05');second,_=event_window(changed,data,'2025-02-05')
        self.assertEqual(first['excess_momentum'],second['excess_momentum'])

    def test_negative_guidance_veto_changes_only_news_policy(self):
        w=weights(dict(eligible=True,direction='midpoint_down'),.02)
        self.assertEqual(w['price_only_positive_momentum'],.95)
        self.assertEqual(w['price_plus_guidance_cut_veto'],0)
        self.assertEqual(w['always_long'],.95)

    def test_no_cut_means_identical_paired_policies(self):
        for direction in ('unchanged','midpoint_up'):
            w=weights(dict(eligible=True,direction=direction),.02)
            self.assertEqual(w['price_only_positive_momentum'],w['price_plus_guidance_cut_veto'])

    def test_sleeve_independent_cash_flow_ledger(self):
        bars=[dict(open=100,close=105),dict(open=105,close=110)]
        result=sleeve(bars,.95,10)
        expected=10000-9500-9.5+95*110*(1-.001)
        self.assertAlmostEqual(result['final_value'],expected)
        self.assertEqual(result['trade_count'],2)

    def test_cash_sleeve_has_no_trades_or_cost(self):
        result=sleeve([dict(open=100,close=150)],0,50)
        self.assertEqual(result['total_return'],0)
        self.assertEqual(result['modeled_costs'],0)


if __name__=='__main__':unittest.main()
