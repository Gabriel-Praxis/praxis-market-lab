from datetime import datetime,timedelta,timezone
from decimal import Decimal
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from execution_core import CoreError,stamp
from trial_scorecard import PLAN_FILE,ShadowTrial,paper_accounting


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:',isolation_level=None);self.db.row_factory=sqlite3.Row
        self.trial=ShadowTrial(self.db,mode='OFFLINE_FIXTURE')
        self.now=datetime(2026,1,5,15,tzinfo=timezone.utc)
        self.signals={s:dict(trend=1,momentum=0,source_date='2026-01-02') for s in ('SPY','QQQ','IWM')}
        self.weights={s:.5 for s in self.signals}
        self.history={s:['2026-01-02'] for s in self.signals}

    def tearDown(self):self.db.close()

    def tick(self,seconds=0,price='100',quote_at=None,is_open=True):
        self.now+=timedelta(seconds=seconds)
        quote=dict(bid=price,ask=str(Decimal(price)+Decimal('.01')),at=stamp(quote_at or self.now))
        quotes={s:dict(quote) for s in self.signals}
        self.trial.tick(self.now,self.now.date().isoformat(),quotes,self.signals,self.weights,self.history,is_open)

    def row(self,policy='fixed_trend',cost=5,profile='daily'):
        return next(r for r in self.trial.summary()['books'] if r['symbol']=='SPY' and r['profile']==profile and r['cost_bps']==cost and r['policy']==policy)

    def test_no_same_observation_fill_and_all_frozen_controls_are_retained(self):
        self.tick()
        summary=self.trial.summary()
        self.assertEqual(len(summary['books']),216)
        self.assertTrue(all(r['modeled_actions']==0 for r in summary['books']))
        self.assertTrue(all(r['verdict']=='INSUFFICIENT_OBSERVATIONS' for r in summary['cohorts']))
        self.assertFalse(summary['automatic_promotion'])

    def test_next_quote_uses_ask_and_cost_while_cash_remains_flat(self):
        self.tick();self.tick(60)
        row=self.row()
        expected=Decimal(1000)-8*Decimal('100.01')*(1+Decimal(5)/10000)+8*Decimal('100')
        self.assertEqual(Decimal(row['equity']),expected)
        self.assertEqual(self.row('cash')['equity'],'1000')
        self.assertEqual(row['modeled_actions'],1)

    def test_frozen_weight_is_not_replaced_by_a_later_weight(self):
        self.tick();self.weights={s:.9 for s in self.signals};self.tick(60)
        adaptive=self.row('adaptive_challenger')
        self.assertEqual(Decimal(adaptive['turnover_multiple']),4*Decimal('100.01')/1000)

    def test_cost_sensitivities_share_dates_and_higher_cost_cannot_improve_flat_price_result(self):
        self.tick();self.tick(60)
        rows=[self.row(cost=c) for c in (5,10,25)]
        self.assertGreater(Decimal(rows[0]['equity']),Decimal(rows[1]['equity']))
        self.assertGreater(Decimal(rows[1]['equity']),Decimal(rows[2]['equity']))
        self.assertEqual(len({r['first_at'] for r in rows}),1)

    def test_unchanged_quote_cannot_be_reused_as_a_later_fill(self):
        self.tick();old=self.now;self.tick(20,quote_at=old)
        self.assertEqual(self.row()['modeled_actions'],0)

    def test_duplicate_tick_is_idempotent(self):
        self.tick();self.tick(60)
        before=self.trial.summary();self.tick()
        self.assertEqual(before,self.trial.summary())

    def test_missing_next_quote_expires_without_backfilling_a_model_fill(self):
        self.tick();self.tick(301)
        self.assertEqual(self.row()['modeled_actions'],0)
        self.assertEqual(self.row()['skipped_decisions'],1)
        self.assertTrue(self.trial.summary()['cohorts'][0]['review_required'])

    def test_stale_future_and_regressed_quotes_do_not_create_false_marks(self):
        self.tick(quote_at=self.now-timedelta(seconds=61))
        self.assertEqual(self.trial.summary()['books'],[])
        self.tick(quote_at=self.now+timedelta(seconds=1))
        self.assertEqual(self.trial.code,'FUTURE_QUOTE')
        self.tick();self.tick(60)
        rows=self.trial.summary()['books']
        self.tick(1,quote_at=self.now-timedelta(seconds=10))
        self.assertEqual(self.trial.code,'QUOTE_TIME_REGRESSION')
        self.assertEqual(rows,self.trial.summary()['books'])

    def test_market_closed_does_not_enrol(self):
        self.tick(is_open=False)
        self.assertEqual(self.trial.code,'MARKET_CLOSED')
        self.assertEqual(self.trial.summary()['books'],[])

    def test_actual_prospective_mode_cannot_use_fixture_dates_before_the_freeze(self):
        self.db.close();self.db=sqlite3.connect(':memory:',isolation_level=None);self.db.row_factory=sqlite3.Row
        self.trial=ShadowTrial(self.db)
        self.tick()
        self.assertEqual(self.trial.code,'BEFORE_PLAN_FREEZE')
        self.assertEqual(self.trial.summary()['books'],[])

    def test_plan_or_mode_change_cannot_reuse_a_book(self):
        with self.assertRaisesRegex(CoreError,'TRIAL_PLAN_OR_MODE_CHANGED'):ShadowTrial(self.db)

    def test_sampled_drawdown_uses_marked_equity_and_retains_losses(self):
        self.tick();self.tick(60);self.tick(60,price='90')
        self.assertLess(Decimal(self.row()['sampled_drawdown']),0)
        self.assertLess(Decimal(self.row()['net_modeled_return']),0)
        self.assertEqual(self.row('cash')['sampled_drawdown'],'0')

    def test_passive_control_is_not_rebalanced_with_the_active_policy(self):
        self.tick();self.tick(60)
        self.now=datetime(2026,1,6,15,tzinfo=timezone.utc)
        self.signals={s:dict(trend=0,momentum=0,source_date='2026-01-05') for s in self.signals}
        self.history={s:['2026-01-02','2026-01-05'] for s in self.signals}
        self.tick();self.tick(60)
        self.assertEqual(self.row('buy_and_hold')['modeled_actions'],1)
        self.assertEqual(self.row('fixed_trend')['modeled_actions'],2)


class AccountingTests(unittest.TestCase):
    def setUp(self):self.now=datetime(2026,1,5,15,tzinfo=timezone.utc)

    def journal(self):
        rows=[]
        for cid,side,qty,amount in [('a','buy','2','200'),('b','sell','1','110')]:
            rows.append(dict(client_id=cid,payload=json.dumps(dict(symbol='SPY',side=side)),
                             state='FILLED',filled_qty=qty,filled_notional=amount))
        return dict(paused=False,intents=rows,events=[])

    def score(self,journal=None,quote_age=0,verified=True):
        q=dict(bid='120',ask='120.01',at=stamp(self.now-timedelta(seconds=quote_age)))
        return paper_accounting(journal or self.journal(),{'SPY':q},self.now,verified)

    def test_realized_unrealized_and_total_pnl_reconcile_without_broker_balances(self):
        score=self.score()
        self.assertEqual(Decimal(score['realized_gross_pnl']),10)
        self.assertEqual(Decimal(score['unrealized_gross_pnl']),20)
        self.assertEqual(Decimal(score['marked_gross_pnl']),30)
        self.assertEqual(Decimal(score['turnover_multiple']),Decimal('.31'))

    def test_unobserved_fees_cashflows_and_net_returns_stay_unknown(self):
        score=self.score()
        self.assertIsNone(score['actual_fees']);self.assertIsNone(score['net_pnl'])
        self.assertIsNone(score['cashflow_adjusted_account_return'])

    def test_stale_quote_unknown_order_or_unverified_account_cannot_claim_a_valid_profit_mark(self):
        self.assertIsNone(self.score(quote_age=61)['marked_gross_pnl'])
        self.assertIsNone(self.score(verified=False)['marked_gross_pnl'])
        journal=self.journal();journal['intents'][0]['state']='UNKNOWN'
        self.assertIsNone(self.score(journal)['marked_gross_pnl'])

    def test_partial_cumulative_fill_is_counted_once(self):
        journal=dict(paused=False,intents=[dict(client_id='a',state='CANCELED',
                     payload=json.dumps(dict(symbol='SPY',side='buy')),filled_qty='.5',filled_notional='50')],events=[])
        score=self.score(journal)
        self.assertEqual(Decimal(score['marked_gross_pnl']),10)
        self.assertEqual(score['orders_with_fills'],1)

    def test_invalid_oversell_requires_review(self):
        journal=self.journal();journal['intents']=journal['intents'][1:]
        self.assertFalse(self.score(journal)['valid_mark'])

    def test_decision_shortfall_is_not_fabricated_as_arrival_slippage(self):
        q=dict(bid='120',ask='120.01',at=stamp(self.now))
        score=paper_accounting(self.journal(),{'SPY':q},self.now,True,
                               references={'a':dict(bid='99',ask='101'),'b':dict(bid='109',ask='111')})
        self.assertEqual(Decimal(score['decision_price_shortfall_bps']),0)
        self.assertIn('arrival-price slippage',score['limits'])


if __name__=='__main__':unittest.main()
