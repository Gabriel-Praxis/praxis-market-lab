from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import tempfile
import threading
import unittest

from execution_core import CoreError, Engine, Intent, Limits, stamp
from execution_simulator import SimBroker


class ExecutionCoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'ledger.sqlite'
        self.time = datetime(2026, 11, 29, 15, 0, tzinfo=timezone.utc)
        self.now = lambda: self.time
        self.broker = SimBroker(self.now)
        self.engine = Engine(self.path, self.broker, now=self.now)

    def tearDown(self):
        self.engine.close()
        self.temp.cleanup()

    def intent(self, key='decision-1', **changes):
        values = dict(strategy='fixture', decision_key=key, symbol='SPY', side='buy',
                      qty=2, limit_price='100', decided_at=stamp(self.now()))
        values.update(changes)
        return Intent(**values)

    def test_ledger_survives_restart_and_duplicate_decision_is_not_resubmitted(self):
        intent = self.intent()
        self.assertEqual(self.engine.process(intent)['state'], 'OPEN')
        self.engine.close()
        self.engine = Engine(self.path, self.broker, now=self.now)
        self.assertEqual(self.engine.process(intent)['state'], 'OPEN')
        self.assertEqual(self.broker.submit_calls, 1)
        self.assertEqual(len(self.engine.summary()['intents']), 1)

    def test_changed_payload_for_same_decision_is_a_conflict(self):
        self.engine.process(self.intent())
        with self.assertRaisesRegex(CoreError, 'DECISION_PAYLOAD_CONFLICT'):
            self.engine.process(self.intent(qty=3))
        self.assertEqual(self.broker.submit_calls, 1)

    def test_timeout_after_acceptance_recovers_by_lookup_without_resending(self):
        self.broker.fault = 'timeout_after_accept'
        intent = self.intent()
        self.assertEqual(self.engine.process(intent)['state'], 'UNKNOWN')
        self.engine.close()
        self.engine = Engine(self.path, self.broker, now=self.now)
        self.assertEqual(self.engine.process(intent)['state'], 'OPEN')
        self.assertEqual(self.broker.submit_calls, 1)
        self.assertNotIn('fixture-secret', json.dumps(self.engine.summary()))

    def test_process_crash_before_acceptance_is_not_assumed_safe_to_retry(self):
        self.broker.fault = 'crash_before_accept'
        intent = self.intent()
        with self.assertRaises(SystemExit):
            self.engine.process(intent)
        self.assertEqual(self.engine.row(intent.client_id)['state'], 'DISPATCHING')
        self.engine.close()
        self.engine = Engine(self.path, self.broker, now=self.now)
        self.assertEqual(self.engine.process(intent)['state'], 'UNKNOWN')
        self.assertEqual(self.engine.process(self.intent('next'))['reason'], 'UNRESOLVED_ORDER')
        self.assertEqual(self.broker.submit_calls, 1)

    def test_repeated_partial_fill_snapshots_are_not_double_counted(self):
        intent = self.intent(qty=3)
        self.engine.process(intent)
        self.broker.fill(intent.client_id, '0.5')
        self.assertEqual(self.engine.reconcile(intent.client_id)['state'], 'PARTIAL')
        count = len(self.engine.summary()['events'])
        self.engine.reconcile(intent.client_id)
        self.assertEqual(len(self.engine.summary()['events']), count)
        self.broker.fill(intent.client_id, '3')
        row = self.engine.reconcile(intent.client_id)
        self.assertEqual(row['state'], 'FILLED')
        events = [json.loads(row['detail']) for row in self.engine.summary()['events'] if row['kind']=='ORDER_OBSERVED']
        self.assertEqual(sum(Decimal(e['new_fill_qty']) for e in events), Decimal(3))
        self.assertEqual(Decimal(row['filled_notional']), Decimal(300))

    def test_canceled_remainder_keeps_partial_execution_evidence(self):
        intent = self.intent(qty=3)
        self.engine.process(intent)
        self.broker.fill(intent.client_id, '1')
        self.broker.cancel(intent.client_id)
        row = self.engine.reconcile(intent.client_id)
        self.assertEqual(row['state'], 'CANCELED')
        self.assertEqual(Decimal(row['filled_qty']), Decimal(1))

    def test_bad_broker_identity_pauses_without_corrupting_prior_state(self):
        intent = self.intent()
        self.engine.process(intent)
        self.broker.orders[intent.client_id]['symbol'] = 'QQQ'
        self.assertEqual(self.engine.reconcile(intent.client_id)['state'], 'OPEN')
        self.assertTrue(self.engine.summary()['paused'])
        self.assertEqual(self.engine.process(self.intent('next'))['reason'], 'PAUSED')

    def test_fill_quantity_regression_pauses_and_keeps_previous_cumulative_fill(self):
        intent = self.intent(qty=3)
        self.engine.process(intent)
        self.broker.fill(intent.client_id, '1')
        self.engine.reconcile(intent.client_id)
        self.broker.orders[intent.client_id].update(filled_qty='0', status='accepted')
        row = self.engine.reconcile(intent.client_id)
        self.assertEqual(Decimal(row['filled_qty']), Decimal(1))
        self.assertTrue(self.engine.summary()['paused'])

    def test_broker_fill_outside_limit_is_flagged_for_review(self):
        intent = self.intent()
        self.engine.process(intent)
        self.broker.fill(intent.client_id, '2', '101')
        row = self.engine.reconcile(intent.client_id)
        self.assertEqual(Decimal(row['filled_qty']), 0)
        self.assertTrue(self.engine.summary()['paused'])

    def test_order_size_limit_blocks_before_any_submission(self):
        self.assertEqual(self.engine.process(self.intent(qty=11))['reason'], 'ORDER_LIMIT')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_short_sales_and_insufficient_cash_are_blocked(self):
        self.assertEqual(self.engine.process(self.intent(side='sell'))['reason'], 'SHORT_SALE_BLOCKED')
        self.broker.cash = Decimal(100)
        self.assertEqual(self.engine.process(self.intent('cash'))['reason'], 'INSUFFICIENT_UNLEVERED_CASH')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_single_position_and_gross_limits_are_checked_across_assets(self):
        self.broker.positions = {'SPY': Decimal(19)}
        self.assertEqual(self.engine.process(self.intent())['reason'], 'POSITION_LIMIT')
        self.broker.positions = {'SPY': Decimal(15), 'QQQ': Decimal(15)}
        self.assertEqual(self.engine.process(self.intent('gross', qty=1))['reason'], 'GROSS_LIMIT')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_stale_quote_and_future_decision_are_blocked(self):
        self.time += timedelta(seconds=61)
        self.assertEqual(self.engine.process(self.intent())['reason'], 'STALE_OR_INVALID_QUOTE')
        future = stamp(self.time+timedelta(minutes=1))
        self.assertEqual(self.engine.process(self.intent('future', decided_at=future))['reason'], 'STALE_OR_FUTURE_EVIDENCE')

    def test_missing_quote_is_fail_closed(self):
        del self.broker.quotes['SPY']
        self.assertEqual(self.engine.process(self.intent())['reason'], 'INVALID_ACCOUNT_EVIDENCE')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_pausing_blocks_new_orders_but_allows_reconciliation(self):
        intent = self.intent()
        self.engine.process(intent)
        self.engine.pause()
        self.broker.fill(intent.client_id, '2')
        self.assertEqual(self.engine.reconcile(intent.client_id)['state'], 'FILLED')
        self.assertEqual(self.engine.process(self.intent('blocked'))['reason'], 'PAUSED')

    def test_market_and_account_restrictions_block_new_orders(self):
        self.broker.is_open = False
        self.assertEqual(self.engine.process(self.intent())['reason'], 'MARKET_CLOSED')
        self.broker.is_open, self.broker.blocked = True, True
        self.assertEqual(self.engine.process(self.intent('account'))['reason'], 'ACCOUNT_RESTRICTED')

    def test_external_open_orders_are_not_ignored(self):
        self.broker.orders['external-fixture'] = {'status':'accepted'}
        self.assertEqual(self.engine.process(self.intent())['reason'], 'BROKER_HAS_OPEN_ORDERS')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_daily_attempt_limit_counts_completed_and_uncertain_attempts(self):
        for i in range(3):
            intent = self.intent('order-'+str(i), qty=1)
            if i == 0:
                self.broker.fault = 'timeout_after_accept'
            self.engine.process(intent)
            self.engine.reconcile(intent.client_id)
            self.broker.fill(intent.client_id, '1')
            self.engine.reconcile(intent.client_id)
        self.assertEqual(self.engine.process(self.intent('fourth',qty=1))['reason'], 'DAILY_ATTEMPT_LIMIT')
        self.assertEqual(self.broker.submit_calls, 3)

    def test_same_ledger_rejects_silent_policy_change(self):
        with self.assertRaisesRegex(CoreError, 'LEDGER_CONFIGURATION_MISMATCH'):
            Engine(self.path, self.broker, Limits(max_order='900'), now=self.now)

    def test_real_or_unspecified_broker_mode_cannot_be_used(self):
        for mode in ['PAPER','LIVE',None]:
            class OtherBroker:
                pass
            broker = OtherBroker()
            broker.mode = mode
            with self.assertRaisesRegex(CoreError, 'SIMULATED_BROKER_REQUIRED'):
                Engine(self.path, broker)

    def test_invalid_numbers_and_naive_times_cannot_create_orders(self):
        for changes in [dict(limit_price='NaN'),dict(limit_price='Infinity'),
                        dict(qty=0),dict(qty=True),dict(decided_at='2026-11-29T15:00:00')]:
            with self.assertRaises((CoreError,ValueError)):
                self.engine.process(self.intent(**changes))
        self.assertEqual(self.broker.submit_calls, 0)

    def test_two_workers_sharing_a_ledger_cannot_submit_same_decision_twice(self):
        barrier = threading.Barrier(2)
        intent = self.intent()
        def process():
            engine = Engine(self.path, self.broker, now=self.now)
            try:
                barrier.wait(timeout=5)
                return engine.process(intent)
            finally:
                engine.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(process), pool.submit(process)]
            for future in futures:
                future.result(timeout=10)
        self.assertEqual(self.broker.submit_calls, 1)
        self.assertEqual(self.engine.row(intent.client_id)['state'], 'OPEN')

    def test_pause_survives_process_restart(self):
        self.engine.pause()
        self.engine.close()
        self.engine = Engine(self.path, self.broker, now=self.now)
        self.assertTrue(self.engine.summary()['paused'])
        self.assertEqual(self.engine.process(self.intent())['reason'], 'PAUSED')

    def test_explicit_rejection_is_terminal_and_never_resubmitted(self):
        intent = self.intent()
        self.engine.process(intent)
        self.broker.orders[intent.client_id]['status'] = 'rejected'
        self.assertEqual(self.engine.reconcile(intent.client_id)['state'], 'REJECTED')
        self.engine.process(intent)
        self.assertEqual(self.broker.submit_calls, 1)

    def test_future_quote_cannot_drive_an_order(self):
        self.broker.quotes['SPY']['at'] = stamp(self.time + timedelta(seconds=3))
        self.assertEqual(self.engine.process(self.intent())['reason'], 'STALE_OR_INVALID_QUOTE')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_malformed_position_evidence_blocks_without_crashing(self):
        original = self.broker.snapshot()
        original['positions'] = None
        self.broker.snapshot = lambda: original
        self.assertEqual(self.engine.process(self.intent())['reason'], 'INVALID_ACCOUNT_EVIDENCE')
        self.assertEqual(self.broker.submit_calls, 0)

    def test_two_distinct_workers_cannot_both_claim_new_orders(self):
        barrier = threading.Barrier(2)
        def process(key):
            engine = Engine(self.path, self.broker, now=self.now)
            try:
                barrier.wait(timeout=5)
                return engine.process(self.intent(key))
            finally:
                engine.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(process, key) for key in ['one','two']]
            results = [future.result(timeout=10) for future in futures]
        self.assertEqual(sorted(row['state'] for row in results), ['BLOCKED','OPEN'])
        self.assertEqual(self.broker.submit_calls, 1)


if __name__ == '__main__':
    unittest.main()
