"""Deterministic integration tests. All broker and market responses are fixtures."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import io
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from execution_core import CoreError, Engine, stamp
from operator_broker import AdapterError, DATA, MAX_BODY, PAPER, PaperBroker, PaperEngine, PaperIntent
from operator_server import hostname, make_server, prepare_boot
from operator_worker import Controls, PROFILES, Worker, period_key


class Fixture:
    def __init__(self):
        self.time = datetime(2026, 1, 5, 15, 0, tzinfo=timezone.utc)
        self.controls = Controls(True)
        self.broker = PaperBroker('fixture-key', 'fixture-secret', self.controls.enabled,
                                  lambda: self.controls.capability)
        self.broker.request = self.request
        self.broker.now = lambda: self.time
        self.broker.local_now = lambda: self.time.astimezone(timezone(timedelta(hours=-5)))
        self.broker.read_clock = self.clock
        self.rows, self.orders, self.calls = [], {}, []
        self.extra_positions = []
        self.fail_after_accept = False
        day = self.time.date() - timedelta(days=1)
        days = []
        while len(days) < 220:
            if day.weekday() < 5:
                days.append(day)
            day -= timedelta(days=1)
        for i, day in enumerate(reversed(days)):
            close = 100 + i / 10
            self.rows.append(dict(t=day.isoformat()+'T05:00:00Z', o=close, c=close, h=close+1, l=close-1, v=100))

    def clock(self):
        local = self.broker.local_now()
        self.broker.clock = dict(timestamp=local.isoformat(), is_open=True,
                                 next_open=stamp(local.replace(hour=9, minute=30)),
                                 next_close=stamp(local.replace(hour=16, minute=0)))
        self.broker._anchor = (self.time, time.monotonic())
        return self.broker.clock

    def request(self, service, method, path, params=None, body=None):
        self.calls.append((service, method, path, params, body))
        if path == '/account':
            return dict(id='fixture-account', status='ACTIVE', cash='10000', trading_blocked=False, account_blocked=False)
        if path == '/positions':
            held = {}
            for order in self.orders.values():
                held[order['symbol']] = held.get(order['symbol'], Decimal(0)) + Decimal(order['filled_qty']) * (1 if order['side'] == 'buy' else -1)
            return [dict(symbol=s, qty=str(q)) for s,q in held.items() if q] + self.extra_positions
        if path == '/orders' and method == 'GET':
            return [o for o in self.orders.values() if o['status'] not in ('filled','canceled','rejected','expired')]
        if path == '/stocks/quotes/latest':
            return dict(quotes={s: dict(bp=100, ap=100.01, t=stamp(self.time)) for s in ('SPY','QQQ','IWM')})
        if path == '/calendar':
            days = [stamp(r['t'])[:10] for r in self.rows]
            days.append(self.broker.local_now().date().isoformat())
            return [dict(date=d, open='09:30', close='16:00') for d in sorted(set(days)) if params['start'] <= d <= params['end']]
        if path.endswith('/bars'):
            return dict(symbol=path.split('/')[2], bars=list(self.rows), next_page_token=None)
        if path.startswith('/assets/'):
            return dict(symbol=path.split('/')[-1], status='active', tradable=True, **{'class':'us_equity'})
        if path == '/orders' and method == 'POST':
            if not self.controls.enabled():
                raise AdapterError('PAPER_SUBMISSION_DISABLED')
            value = dict(body, id='12345678-1234-1234-1234-123456789abc', status='new', filled_qty='0', filled_avg_price=None)
            self.orders[value['client_order_id']] = value
            if self.fail_after_accept:
                raise TimeoutError('fixture-secret must never be emitted')
            return value
        if path == '/orders:by_client_order_id':
            value = self.orders.get(params['client_order_id'])
            if value is None:
                raise AdapterError('HTTP_404')
            return dict(value)
        if path.startswith('/orders/') and method == 'DELETE':
            if not self.controls.capability:
                raise AdapterError('PAPER_CANCELLATION_DISABLED')
            for order in self.orders.values():
                if order['id'] == path.split('/')[-1]:
                    order['status'] = 'canceled'
            return None
        raise AssertionError('Unimplemented fixture endpoint')

    def post_count(self):
        return sum(m == 'POST' for _,m,_,_,_ in self.calls)


class BrokerTests(unittest.TestCase):
    def setUp(self):
        self.f = Fixture()

    def test_history_requires_completed_calendar_sessions_and_explicit_feed(self):
        rows = self.f.broker.daily_history('SPY')
        self.assertEqual(len(rows),220)
        params = [p for _,_,path,p,_ in self.f.calls if path.endswith('/bars')][0]
        self.assertEqual((params['feed'],params['adjustment']),('iex','split'))
        self.f.rows.pop(-2)
        # Calendar and data must be independently supplied for a missing-data test.
        original = self.f.request
        self.f.broker.request = lambda s,m,p,params=None,body=None: (
            [dict(date=stamp(r['t'])[:10],open='09:30',close='16:00') for r in rows]
            if p == '/calendar' else original(s,m,p,params,body))
        with self.assertRaisesRegex(AdapterError,'MISSING_COMPLETED'):
            self.f.broker.daily_history('SPY')

    def test_pagination_is_followed_and_duplicates_refused(self):
        calls = []
        def paged(s,m,p,params=None,body=None):
            calls.append(dict(params))
            if 'page_token' not in params:
                return dict(symbol='SPY',bars=self.f.rows[:100],next_page_token='page2')
            return dict(symbol='SPY',bars=self.f.rows[100:],next_page_token=None)
        self.f.broker.request = paged
        self.assertEqual(len(self.f.broker.bars('SPY','1Day','a','b')),220)
        self.assertEqual(calls[1]['page_token'],'page2')
        self.f.broker.request = lambda *args: dict(symbol='SPY',bars=[self.f.rows[0]]*2,next_page_token=None)
        with self.assertRaisesRegex(AdapterError,'DUPLICATE'):
            self.f.broker.bars('SPY','1Day','a','b')

    def test_bad_ohlc_is_refused(self):
        self.f.rows[-1]['l'] = 999
        with self.assertRaisesRegex(AdapterError,'OHLCV'):
            self.f.broker.daily_history('SPY')

    def test_fixed_hosts_methods_body_bounds_and_no_live_configuration(self):
        broker = PaperBroker('key','secret')
        captured = []
        class Response(io.BytesIO):
            pass
        class Opener:
            def open(self,request,timeout):
                captured.append(request)
                return Response(b'{}')
        broker._opener = Opener()
        broker.request('paper','GET','/account')
        broker.request('data','GET','/stocks/SPY/bars',{'feed':'iex'})
        self.assertTrue(captured[0].full_url.startswith(PAPER+'/'))
        self.assertTrue(captured[1].full_url.startswith(DATA+'/'))
        for service,method,path in [('live','GET','/account'),('paper','GET','https://evil.test'),
                                    ('data','POST','/orders'),('paper','DELETE','/orders')]:
            with self.assertRaisesRegex(AdapterError,'ENDPOINT'):
                broker.request(service,method,path)
        with self.assertRaisesRegex(AdapterError,'DISABLED'):
            broker.request('paper','POST','/orders',body={})
        with patch.object(broker._opener,'open',return_value=Response(b'x'*(MAX_BODY+1))):
            with self.assertRaisesRegex(AdapterError,'TOO_LARGE'):
                broker.request('paper','GET','/account')

    def test_errors_are_redacted_and_redirects_not_retried(self):
        broker = PaperBroker('key','fixture-secret')
        error = HTTPError(PAPER+'/account',302,'fixture-secret',{},io.BytesIO(b'fixture-secret'))
        with patch.object(broker._opener,'open',side_effect=error) as request:
            with self.assertRaisesRegex(AdapterError,'^HTTP_302$'):
                broker.request('paper','GET','/account')
            self.assertEqual(request.call_count,1)

    def test_foreign_lookup_or_cancel_never_reaches_transport(self):
        with self.assertRaisesRegex(AdapterError,'FOREIGN'):
            self.f.broker.cancel('someone-elses-order')
        self.assertEqual(self.f.calls,[])

    def test_clock_skew_or_utc_offset_refuses_execution(self):
        broker = PaperBroker('key','secret')
        now = datetime.now(timezone.utc)
        broker.request = lambda *args: dict(timestamp=stamp(now-timedelta(minutes=2)),is_open=True,next_open=stamp(now),next_close=stamp(now))
        with self.assertRaisesRegex(AdapterError,'SKEW'):
            broker.read_clock()
        broker.request = lambda *args: dict(timestamp=stamp(now),is_open=True,next_open=stamp(now),next_close=stamp(now))
        with self.assertRaisesRegex(AdapterError,'OFFSET'):
            broker.read_clock()

    def test_simulated_engine_still_rejects_paper_adapter(self):
        with tempfile.TemporaryDirectory() as root:
            with self.assertRaisesRegex(CoreError,'SIMULATED'):
                Engine(Path(root)/'orders.sqlite',self.f.broker)


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.f = Fixture()
        self.worker = Worker(self.tmp.name,self.f.broker,self.f.controls)
        self.worker.open()

    def tearDown(self):
        self.worker.close()
        self.tmp.cleanup()

    def arm(self):
        self.worker.enqueue(dict(action='arm',confirm='PAPER ONLY'))
        self.worker.tick()

    def test_default_collects_all_horizons_without_submitting(self):
        self.worker.tick()
        self.assertTrue(self.worker.public_status()['connected'])
        self.assertEqual(self.f.post_count(),0)
        count = self.worker.db.execute("SELECT COUNT(*) FROM decisions WHERE profile!='intraday'").fetchone()[0]
        self.assertEqual(count,3*len(PROFILES))

    def test_explicit_local_flag_and_phone_arm_are_both_required(self):
        self.worker.tick()
        self.f.controls.capability=False
        self.arm()
        self.assertEqual(self.f.post_count(),0)
        self.f.controls.capability=True
        self.arm()
        self.assertEqual(self.f.post_count(),1)
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'OPEN')

    def test_repeated_ticks_and_restart_never_duplicate_orders(self):
        self.worker.tick();self.arm()
        self.worker.tick()
        self.assertEqual(self.f.post_count(),1)
        self.worker.close()
        self.worker = Worker(self.tmp.name,self.f.broker,self.f.controls)
        self.worker.open();self.worker.tick()
        self.assertFalse(self.f.controls.enabled())
        self.assertEqual(self.f.post_count(),1)

    def test_pause_is_immediate_and_can_rearm_without_clearing_review_latches(self):
        self.worker.tick()
        self.f.controls.arm()
        self.worker.enqueue(dict(action='pause'))
        self.assertFalse(self.f.controls.enabled())
        self.worker.tick()
        self.assertEqual(self.f.post_count(),0)
        self.arm()
        self.assertEqual(self.f.post_count(),1)

    def test_timeout_after_acceptance_recovers_without_a_second_post(self):
        self.worker.tick();self.f.fail_after_accept=True;self.arm()
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'UNKNOWN')
        self.worker.tick()
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'OPEN')
        self.assertEqual(self.f.post_count(),1)

    def test_ownership_blocks_manually_added_positions(self):
        self.worker.tick();self.f.extra_positions=[dict(symbol='SPY',qty='1')];self.arm()
        self.assertEqual(self.f.post_count(),0)
        self.assertFalse(self.f.controls.enabled())

    def test_account_change_disarms_and_never_rebinds_ledger(self):
        self.worker.tick()
        first = self.worker.setting('account_ref')
        request = self.f.broker.request
        def changed(s,m,p,params=None,body=None):
            value=request(s,m,p,params,body)
            if p=='/account':value['id']='different-fixture-account'
            return value
        self.f.broker.request=changed
        self.arm()
        self.assertEqual(self.worker.setting('account_ref'),first)
        self.assertFalse(self.worker.public_status()['connected'])
        self.assertEqual(self.f.post_count(),0)

    def test_partial_fill_cancel_is_own_only_and_preserves_position(self):
        self.worker.tick();self.arm()
        order = next(iter(self.f.orders.values()))
        order.update(filled_qty='0.5',filled_avg_price=order['limit_price'],status='partially_filled')
        self.worker.enqueue(dict(action='cancel'));self.worker.tick()
        self.assertEqual(self.worker.engine.summary()['intents'][0]['state'],'CANCELED')
        self.assertEqual(self.worker.owned_positions()['SPY'],Decimal('.5'))
        self.arm()
        self.assertTrue(self.worker.engine.summary()['paused'])
        self.assertEqual(self.f.post_count(),1)

    def test_profile_change_requires_flat_and_disarms(self):
        self.worker.tick()
        self.worker.enqueue(dict(action='select',profile='monthly',symbol='QQQ'));self.worker.tick()
        self.assertEqual(self.worker.setting('profile'),'monthly')
        self.arm()
        self.worker.enqueue(dict(action='select',profile='yearly',symbol='IWM'));self.worker.tick()
        self.assertEqual(self.worker.setting('profile'),'monthly')

    def test_data_revision_freezes_learner_and_execution(self):
        self.worker.tick();self.f.rows[-1]['c']+=.01
        self.worker.tick()
        self.assertEqual(self.worker.setting('data_revision'),'1')
        self.arm()
        self.assertEqual(self.f.post_count(),0)

    def test_feedback_waits_for_future_closes_and_is_idempotent(self):
        self.worker.tick()
        self.assertEqual(self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0],0)
        for _ in range(3):
            self.f.time += timedelta(days=1)
            day=self.f.time.date()-timedelta(days=1)
            self.f.rows.append(dict(t=day.isoformat()+'T05:00:00Z',o=123,c=123,h=124,l=122,v=100))
            self.worker.tick()
        count=self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0]
        self.assertGreater(count,0)
        self.worker.tick()
        self.assertEqual(self.worker.db.execute('SELECT COUNT(*) FROM feedback').fetchone()[0],count)
        self.assertTrue(all(.1 <= r['trend_weight'] <= .9 for r in self.worker.db.execute('SELECT * FROM model')))

    def test_review_latch_cannot_be_cleared_from_phone(self):
        self.worker.tick();self.worker.engine.pause(True);self.arm()
        self.assertEqual(self.f.post_count(),0)
        self.assertTrue(self.worker.engine.summary()['paused'])

    def test_weekend_research_does_not_skip_first_armed_weekday_of_month(self):
        self.worker.tick()
        self.worker.enqueue(dict(action='select',profile='monthly',symbol='SPY'));self.worker.tick()
        self.worker.db.execute("UPDATE decisions SET observed_at='2026-01-04T15:00:00+00:00' WHERE profile='monthly'")
        self.arm()
        self.assertEqual(self.f.post_count(),1)
        payload=self.worker.db.execute("SELECT execution_payload FROM decisions WHERE symbol='SPY' AND profile='monthly'").fetchone()[0]
        self.assertEqual(json.loads(payload)['decided_at'],stamp(self.f.time))

    def test_crash_after_freezing_execution_payload_recovers_without_rewriting_it(self):
        self.worker.tick()
        self.worker.enqueue(dict(action='arm',confirm='PAPER ONLY'))
        with patch.object(self.worker.engine,'process',side_effect=SystemExit()):
            with self.assertRaises(SystemExit):self.worker.tick()
        frozen=self.worker.db.execute("SELECT execution_payload FROM decisions WHERE symbol='SPY' AND profile='weekly'").fetchone()[0]
        self.worker.close()
        self.f.time+=timedelta(seconds=2)
        self.worker=Worker(self.tmp.name,self.f.broker,self.f.controls);self.worker.open()
        self.worker.tick();self.arm()
        after=self.worker.db.execute("SELECT execution_payload FROM decisions WHERE symbol='SPY' AND profile='weekly'").fetchone()[0]
        self.assertEqual(frozen,after)
        self.assertEqual(self.f.post_count(),1)

    def test_no_history_overlap_stops_feedback_and_execution(self):
        self.worker.tick()
        rows=self.f.rows
        later=[]
        for row in rows:
            value=dict(row)
            value['t']=stamp(datetime.fromisoformat(row['t'].replace('Z','+00:00'))+timedelta(days=600))
            later.append(value)
        self.f.time+=timedelta(days=600)
        self.worker.collect_research('SPY',later)
        self.assertEqual(self.worker.setting('data_revision'),'1')

    def test_intraday_history_is_not_treated_as_a_mature_daily_reward(self):
        self.worker.tick()
        self.worker.db.execute("INSERT INTO decisions(symbol,profile,period,observed_at,signal) VALUES ('SPY','intraday','fixture',?,?)",
                               (stamp(self.f.time),'{}'))
        self.worker.tick()
        self.assertTrue(self.worker.public_status()['connected'])

    def test_stale_worker_evidence_disarms_phone_controls(self):
        self.worker.tick();self.f.controls.arm()
        self.worker.last_publish=time.monotonic()-200
        self.assertFalse(self.worker.public_status()['connected'])
        self.assertFalse(self.f.controls.enabled())

    def test_known_error_code_is_actionable_but_no_raw_text_escapes(self):
        self.f.broker.request=lambda *args: (_ for _ in ()).throw(AdapterError('HTTP_401'))
        self.worker.tick()
        self.assertEqual(self.worker.public_status()['code'],'HTTP_401')

    def test_failed_read_never_leaks_error_details(self):
        self.f.broker.request=lambda *args: (_ for _ in ()).throw(RuntimeError('fixture-secret account-id'))
        self.worker.tick()
        status=json.dumps(self.worker.public_status())
        self.assertNotIn('fixture-secret',status)
        self.assertNotIn('account-id',status)
        self.assertFalse(self.worker.public_status()['connected'])


class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.f=Fixture()
        self.worker=Worker('unused',self.f.broker,self.f.controls)
        self.token='a'*43
        # Bind a real loopback port; this server never calls the broker.
        self.server=make_server(self.worker,self.token,'example.tail123.ts.net',port=0)
        self.port=self.server.server_address[1]
        # port=0 is for test allocation, while Host validation expects the
        # declared zero port. Send that header explicitly in tests.
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()

    def request(self,path='/api/status',method='GET',body=None,headers=None):
        heads={'Host':'127.0.0.1:0','Authorization':'Bearer '+self.token}
        heads.update(headers or {})
        data=body.encode() if isinstance(body,str) else body
        req=Request(f'http://127.0.0.1:{self.port}'+path,data=data,headers=heads,method=method)
        try:
            return urlopen(req,timeout=3)
        except HTTPError as e:
            return e

    def test_status_requires_token_and_does_not_echo_it(self):
        with self.request(headers={'Authorization':'Bearer wrong'}) as response:
            self.assertEqual(response.status,401)
        with self.request() as response:
            self.assertEqual(response.status,200)
            self.assertNotIn(self.token.encode(),response.read())
            self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])

    def test_redacted_download_requires_pairing_and_rejects_cross_site_reads(self):
        with self.request('/api/evidence',headers={'Authorization':'wrong'}) as response:
            self.assertEqual(response.status,401)
        with self.request('/api/evidence',headers={'Sec-Fetch-Site':'cross-site'}) as response:
            self.assertEqual(response.status,401)
        with self.request('/api/evidence') as response:
            self.assertEqual(response.status,200)
            value=json.load(response)
            self.assertEqual(value['report'],'PRAXIS_PAPER_OPERATOR_REDACTED_EVIDENCE')
            self.assertNotIn(self.token,json.dumps(value))

    def test_research_download_requires_pairing_and_has_no_broker_account_values(self):
        with self.request('/api/research',headers={'Authorization':'wrong'}) as response:
            self.assertEqual(response.status,401)
        with self.request('/api/research') as response:
            self.assertEqual(response.status,200)
            value=json.load(response)
            self.assertFalse(value['broker_account_values_included'])
            self.assertEqual(value['orders_submitted_by_research'],0)

    def test_valid_phone_command_is_queued_not_reported_executed(self):
        with self.request('/api/control','POST','{"action":"pause"}',
                          {'Origin':'https://example.tail123.ts.net','Content-Type':'application/json'}) as response:
            self.assertEqual(response.status,202)
            self.assertEqual(json.load(response)['code'],'QUEUED_NOT_YET_EXECUTED')
        self.assertEqual(self.worker.commands.qsize(),1)

    def test_cross_origin_host_and_content_type_are_refused(self):
        for headers,code in [({'Origin':'https://evil.test','Content-Type':'application/json'},403),
                             ({'Host':'evil.test','Origin':'http://127.0.0.1:0','Content-Type':'application/json'},403),
                             ({'Origin':'http://127.0.0.1:0','Content-Type':'text/plain'},400)]:
            with self.request('/api/control','POST','{"action":"pause"}',headers) as response:
                self.assertEqual(response.status,code)
        self.assertTrue(self.worker.commands.empty())

    def test_query_tokens_large_bodies_unknown_fields_and_actions_refused(self):
        with self.request('/api/status?token='+self.token) as response:
            self.assertEqual(response.status,404)
        for body,code in [('x'*2049,400),('{"action":"pause","key":"secret"}',400),
                          ('{"action":"live"}',409),('{"action":"arm"}',409)]:
            with self.request('/api/control','POST',body,{'Origin':'http://127.0.0.1:0','Content-Type':'application/json'}) as response:
                self.assertEqual(response.status,code)

    def test_static_assets_do_not_expose_files_or_accept_mutations(self):
        with self.request('/') as response:
            self.assertEqual(response.status,200)
        with self.request('/operator_private/operator_config.dpapi') as response:
            self.assertEqual(response.status,404)
        with self.request('/api/status','DELETE') as response:
            self.assertEqual(response.status,405)
        self.assertEqual(self.f.calls,[])


class SetupTests(unittest.TestCase):
    def test_boot_xml_defaults_to_disarmed_shadow_capability(self):
        with tempfile.TemporaryDirectory() as root:
            path=prepare_boot(root,'S-1-5-21-123')
            xml=path.read_text(encoding='utf-16')
            self.assertIn('BootTrigger',xml)
            self.assertIn('--run',xml)
            self.assertNotIn('--paper-orders',xml)
            self.assertNotIn('HighestAvailable',xml)
            self.assertIn('<LogonType>Password</LogonType>',xml)

    def test_host_validation(self):
        self.assertEqual(hostname('desktop.tail123.ts.net'),'desktop.tail123.ts.net')
        for host in ('evil.test','example.ts.net/evil','example.ts.net:443','user@example.ts.net'):
            with self.assertRaises(CoreError):hostname(host)


if __name__=='__main__':unittest.main()
