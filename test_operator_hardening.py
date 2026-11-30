"""Regression cases for delayed commands, quote outages and causal feedback."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from execution_core import CoreError, canonical, stamp
from operator_broker import AdapterError
from operator_worker import COMMAND_MAX_AGE, LABEL_PROTOCOL, Worker
from operator_server import diagnose
from test_operator import Fixture


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.f = Fixture()
        self.worker = Worker(self.temp.name, self.f.broker, self.f.controls)
        self.worker.open()

    def tearDown(self):
        self.worker.close()
        self.temp.cleanup()

    def arm(self):
        self.worker.enqueue(dict(action='arm', confirm='PAPER ONLY'))
        self.worker.tick()

    def fail_quotes(self):
        original = self.f.broker.request
        def request(service, method, path, params=None, body=None):
            if service == 'data':
                raise AdapterError('HTTP_403')
            return original(service, method, path, params, body)
        self.f.broker.request = request

    def test_post_freeze_worker_enrols_model_books_and_waits_for_next_quote_without_orders(self):
        # Move the entire fixture by whole weeks, preserving its synthetic calendar.
        self.f.time+=timedelta(weeks=48)
        for row in self.f.rows:row['t']=stamp(datetime.fromisoformat(row['t'].replace('Z','+00:00'))+timedelta(weeks=48))
        self.worker.tick()
        status=self.worker.public_status()
        self.assertEqual(status['code'],'CHECK_SUCCEEDED')
        self.assertEqual(status['comparison']['book_count'],216)
        first=self.worker.research_report()['comparison']
        self.assertEqual(first['mode'],'PROSPECTIVE')
        self.assertTrue(all(row['modeled_actions']==0 for row in first['books']))
        self.f.time+=timedelta(minutes=1)
        self.worker.tick()
        second=self.worker.research_report()['comparison']
        fixed=next(row for row in second['books'] if row['symbol']=='SPY' and row['profile']=='weekly' and row['cost_bps']==5 and row['policy']=='fixed_trend')
        self.assertEqual(fixed['modeled_actions'],1)
        self.assertFalse(self.worker.public_status()['orders_enabled'])
        self.assertEqual(self.f.post_count(),0)

    def test_pause_invalidates_an_earlier_arm_even_if_pause_cannot_enter_full_queue(self):
        self.worker.tick()
        for _ in range(self.worker.commands.maxsize):
            self.worker.enqueue(dict(action='arm', confirm='PAPER ONLY'))
        with self.assertRaisesRegex(CoreError, 'COMMAND_QUEUE_FULL'):
            self.worker.enqueue(dict(action='pause'))
        self.worker.tick()
        self.assertEqual(self.f.post_count(), 0)
        self.assertFalse(self.f.controls.enabled())

    def test_queued_arm_expires_instead_of_starting_after_a_long_delay(self):
        self.worker.tick()
        self.worker.enqueue(dict(action='arm', confirm='PAPER ONLY'))
        command = self.worker.commands.get_nowait()
        command['_issued_at'] -= COMMAND_MAX_AGE + 1
        self.worker.commands.put_nowait(command)
        self.worker.tick()
        self.assertEqual(self.f.post_count(), 0)
        self.assertIn('COMMAND_EXPIRED', self.worker.public_status()['last_command'])

    def test_stale_cancel_does_not_cancel_a_different_later_order(self):
        self.worker.tick(); self.arm()
        self.worker.enqueue(dict(action='cancel'))
        command = self.worker.commands.get_nowait()
        command['_issued_at'] -= COMMAND_MAX_AGE + 1
        self.worker.commands.put_nowait(command)
        self.worker.tick()
        self.assertFalse(any(method == 'DELETE' for _,method,_,_,_ in self.f.calls))
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'], 'OPEN')

    def test_disarm_generation_cannot_be_reused(self):
        version = self.f.controls.version()
        self.f.controls.disarm()
        with self.assertRaisesRegex(CoreError, 'COMMAND_SUPERSEDED_BY_PAUSE'):
            self.f.controls.arm(version)
        self.assertFalse(self.f.controls.enabled())

    def test_quote_outage_still_reconciles_and_cancels_a_known_own_order(self):
        self.worker.tick(); self.arm()
        order = next(iter(self.f.orders.values()))
        order.update(status='partially_filled',filled_qty='1',filled_avg_price=order['limit_price'])
        self.fail_quotes()
        self.worker.enqueue(dict(action='cancel')); self.worker.tick()
        status = self.worker.public_status()
        self.assertTrue(status['account_connected'])
        self.assertFalse(status['market_data_connected'])
        self.assertFalse(status['connected'])
        self.assertFalse(status['orders_enabled'])
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'], 'CANCELED')
        self.assertEqual(self.f.post_count(), 1)
        self.assertEqual(sum(method == 'DELETE' for _,method,_,_,_ in self.f.calls),1)

    def test_fill_during_quote_outage_is_recorded_without_resubmission(self):
        self.worker.tick(); self.arm()
        order = next(iter(self.f.orders.values()))
        order.update(status='filled',filled_qty=order['qty'],filled_avg_price=order['limit_price'])
        self.fail_quotes(); self.worker.tick()
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'FILLED')
        row = self.worker.db.execute("SELECT execution FROM decisions WHERE symbol='SPY' AND profile='weekly'").fetchone()
        self.assertEqual(row['execution'],'FILLED')
        self.assertEqual(self.f.post_count(),1)

    def test_unknown_lookup_continues_during_quote_outage(self):
        self.worker.tick(); self.f.fail_after_accept=True; self.arm()
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'UNKNOWN')
        self.assertFalse(self.f.controls.enabled())
        self.fail_quotes(); self.worker.tick()
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'OPEN')
        self.assertEqual(self.f.post_count(),1)

    def test_account_auth_failure_does_not_authorize_cancellation(self):
        self.worker.tick(); self.arm()
        original = self.f.broker.request
        self.f.broker.request = lambda service,method,path,params=None,body=None: (
            (_ for _ in ()).throw(AdapterError('HTTP_401')) if path == '/account'
            else original(service,method,path,params,body))
        self.worker.enqueue(dict(action='cancel')); self.worker.tick()
        self.assertFalse(any(method == 'DELETE' for _,method,_,_,_ in self.f.calls))
        self.assertFalse(self.worker.public_status()['account_connected'])

    def test_terminal_commit_is_synced_after_research_state_update_was_interrupted(self):
        self.worker.tick(); self.arm()
        order = next(iter(self.f.orders.values()))
        order.update(status='filled',filled_qty=order['qty'],filled_avg_price=order['limit_price'])
        self.worker.engine.reconcile(order['client_order_id'])
        self.worker.db.execute("UPDATE decisions SET execution='SHADOW' WHERE execution_client_id=?",(order['client_order_id'],))
        self.worker.tick()
        row = self.worker.db.execute('SELECT execution FROM decisions WHERE execution_client_id=?',(order['client_order_id'],)).fetchone()
        self.assertEqual(row['execution'],'FILLED')
        self.assertEqual(self.f.post_count(),1)

    def test_after_close_observation_uses_a_later_session_as_its_base(self):
        self.f.time = self.f.time.replace(hour=23)
        self.worker.tick()
        first = self.worker.db.execute("SELECT id FROM decisions WHERE symbol='SPY' AND profile='daily'").fetchone()[0]
        for _ in range(3):
            self.f.time += timedelta(days=1)
            day = self.f.time.date()-timedelta(days=1)
            self.f.rows.append(dict(t=day.isoformat()+'T05:00:00Z',o=123,c=123,h=124,l=122,v=100))
            self.worker.tick()
        label = self.worker.db.execute('SELECT * FROM feedback WHERE decision_id=?',(first,)).fetchone()
        self.assertEqual((label['base_day'],label['target_day']),('2026-01-06','2026-01-07'))
        self.assertEqual(label['protocol'],LABEL_PROTOCOL)

    def summer_observation(self):
        self.f.time = datetime(2026,12,1,15,tzinfo=timezone.utc)
        self.worker.db.execute("INSERT INTO model VALUES ('SPY',0.5,0)")
        for day,close in [('2026-08-03','100'),('2026-08-04','110'),('2026-08-05','120'),('2026-08-06','130')]:
            self.worker.db.execute('INSERT INTO bars VALUES (?,?,?)',('SPY',day,close))
        signal = canonical(dict(trend=1,momentum=0,source_date='2026-08-03'))
        self.worker.db.execute('INSERT INTO decisions(symbol,profile,period,observed_at,signal,observed_market_date,label_protocol) VALUES (?,?,?,?,?,?,?)',
                              ('SPY','daily','2026-08-04','2026-08-04T04:30:00+00:00',signal,'2026-08-04',LABEL_PROTOCOL))

    def test_summer_observation_date_survives_a_winter_clock_offset(self):
        self.summer_observation(); self.worker.feedback('SPY')
        row = self.worker.db.execute('SELECT * FROM feedback').fetchone()
        self.assertEqual((row['base_day'],row['target_day']),('2026-08-05','2026-08-06'))
        self.assertAlmostEqual(row['trend_reward'],130/120-1-.001)

    def test_label_and_weight_audit_are_idempotent(self):
        self.summer_observation(); self.worker.feedback('SPY'); self.worker.feedback('SPY')
        self.assertEqual(self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0],1)
        row = self.worker.db.execute('SELECT * FROM model_updates').fetchone()
        self.assertEqual(row['old_weight'],.5)
        self.assertEqual(row['new_weight'],.55)
        self.assertEqual(self.worker.db.execute('SELECT labels FROM model').fetchone()[0],1)

    def test_today_is_never_a_completed_target_even_if_a_bad_store_contains_it(self):
        self.summer_observation()
        self.f.time = datetime(2026,8,6,15,tzinfo=timezone.utc)
        self.worker.feedback('SPY')
        self.assertEqual(self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0],0)

    def test_legacy_observation_without_a_frozen_market_date_is_excluded(self):
        self.summer_observation()
        self.worker.db.execute('UPDATE decisions SET observed_market_date=NULL,label_protocol=NULL')
        self.worker.feedback('SPY')
        self.assertEqual(self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0],0)

    def test_v1_feedback_and_weights_are_preserved_but_protocol_mixing_is_latched(self):
        self.worker.close()
        path = Path(self.temp.name)/'research.sqlite'
        path.unlink()
        db = sqlite3.connect(path)
        db.executescript("""
          CREATE TABLE feedback(decision_id INTEGER PRIMARY KEY,target_day TEXT,trend_reward REAL,momentum_reward REAL,observed_at TEXT);
          INSERT INTO feedback VALUES(1,'2026-01-02',0.02,0.01,'2026-01-03T00:00:00+00:00');
          CREATE TABLE model(symbol TEXT PRIMARY KEY,trend_weight REAL,labels INTEGER NOT NULL DEFAULT 0);
          INSERT INTO model VALUES('SPY',0.7,3);
        """)
        db.commit(); db.close()
        self.worker = Worker(self.temp.name,self.f.broker,self.f.controls); self.worker.open()
        self.assertEqual(self.worker.setting('data_revision'),'1')
        self.assertEqual(self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0],1)
        row = self.worker.db.execute('SELECT * FROM model').fetchone()
        self.assertEqual((row['trend_weight'],row['labels']),(.7,3))

    def test_evidence_export_omits_credentials_account_ids_and_balances(self):
        self.worker.tick(); self.arm()
        evidence = json.dumps(self.worker.evidence())
        for private in ('fixture-secret','fixture-key','fixture-account','control_token','account_ref','"cash"'):
            self.assertNotIn(private,evidence)
        self.assertIn(LABEL_PROTOCOL,evidence)
        self.assertIn('readiness',evidence)

    def test_one_shot_diagnostic_reads_data_without_starting_orders_or_a_worker(self):
        result = diagnose(self.f.broker)
        self.assertTrue(result['ok'])
        self.assertEqual(len(result['checks']),5)
        self.assertTrue(all(method=='GET' for _,method,_,_,_ in self.f.calls))
        self.assertEqual(self.f.post_count(),0)
        text = json.dumps(result)
        for private in ('fixture-key','fixture-secret','fixture-account','"cash"','account_ref'):
            self.assertNotIn(private,text)

    def test_one_shot_diagnostic_separates_paper_reads_from_data_permission_failure(self):
        self.fail_quotes()
        result = diagnose(self.f.broker)
        self.assertFalse(result['ok'])
        self.assertTrue(result['checks'][0]['ok'])
        self.assertEqual(result['checks'][1]['code'],'HTTP_403')
        self.assertEqual(result['orders_submitted'],0)

    def test_private_paper_mark_is_separate_from_shadow_research_and_redacted_exports(self):
        original=self.f.broker.request
        def account_value(service,method,path,params=None,body=None):
            value=original(service,method,path,params,body)
            if path=='/account':value['equity']='12500'
            return value
        self.f.broker.request=account_value
        self.worker.tick();self.arm()
        order=next(iter(self.f.orders.values()))
        order.update(status='filled',filled_qty=order['qty'],filled_avg_price=order['limit_price'])
        self.worker.tick()
        score=self.worker.public_status()['paper_scorecard']
        self.assertEqual(score['broker_equity'],'12500')
        self.assertEqual(score['marked_gross_pnl'],'-0.08')
        self.assertIsNone(score['net_pnl'])
        for report in (self.worker.evidence(),self.worker.research_report()):
            text=json.dumps(report)
            self.assertNotIn('12500',text)
            self.assertNotIn('broker_equity',text)

    def test_default_comparison_status_is_compact_and_does_not_claim_backdated_enrolment(self):
        self.worker.tick()
        status=self.worker.public_status()
        self.assertNotIn('books',status['comparison'])
        full=self.worker.research_report()['comparison']
        self.assertEqual(full['code'],'BEFORE_PLAN_FREEZE')
        self.assertEqual(full['books'],[])

    def test_ledger_or_research_review_prevents_new_model_enrolment(self):
        self.worker.tick()
        self.worker.db.execute("UPDATE settings SET value='1' WHERE key='data_revision'")
        self.worker.tick()
        self.assertEqual(self.worker.research_report()['comparison']['code'],'RESEARCH_BASIS_REVIEW_REQUIRED')


if __name__=='__main__':unittest.main()
