"""Deterministic fault simulator, not a realistic trading market or performance test."""
import copy
from datetime import timedelta
from decimal import Decimal
import threading

from execution_core import CoreError, number, stamp, timestamp


class SimBroker:
    mode = 'SIMULATED'

    def __init__(self, now, cash='10000', positions=None, fault=None):
        self.now, self.cash = now, number(cash)
        self.positions = {key: number(value) for key, value in (positions or {}).items()}
        self.quotes = {symbol: dict(price='100', at=stamp(now())) for symbol in ('SPY','QQQ','IWM')}
        self.orders, self.submit_calls, self.lookup_calls = {}, 0, 0
        self.fault, self.is_open, self.active, self.blocked = fault, True, True, False
        self._lock = threading.RLock()

    def snapshot(self):
        with self._lock:
            return dict(observed_at=stamp(self.now()), cash=str(self.cash),
                        positions={key: str(value) for key, value in self.positions.items()},
                        quotes=copy.deepcopy(self.quotes), is_open=self.is_open,
                        session_close=stamp(timestamp(self.now()) + timedelta(hours=1)),
                        active=self.active, blocked=self.blocked,
                        open_order_ids=[key for key, order in self.orders.items()
                                        if order['status'] in ('accepted','partially_filled')])

    def submit(self, client_id, payload):
        with self._lock:
            self.submit_calls += 1
            if client_id in self.orders:
                raise CoreError('SIMULATOR_DUPLICATE_SUBMISSION')
            fault, self.fault = self.fault, None
            if fault == 'crash_before_accept':
                raise SystemExit('Simulated process interruption before broker acceptance')
            self.orders[client_id] = dict(client_id=client_id, symbol=payload['symbol'],
                side=payload['side'], qty=payload['qty'], limit_price=payload['limit_price'],
                status='accepted', filled_qty='0', filled_avg_price=None)
            if fault == 'timeout_after_accept':
                raise TimeoutError('fixture-secret-must-not-be-logged')
            return copy.deepcopy(self.orders[client_id])

    def get_order(self, client_id):
        with self._lock:
            self.lookup_calls += 1
            return copy.deepcopy(self.orders.get(client_id))

    def fill(self, client_id, cumulative_qty, average_price='100', status=None):
        with self._lock:
            order = self.orders[client_id]
            qty, price = number(cumulative_qty), number(average_price)
            old = number(order['filled_qty'])
            if not old <= qty <= order['qty'] or price <= 0:
                raise CoreError('INVALID_SIMULATED_FILL')
            old_total = old * number(order['filled_avg_price'] or '0')
            delta_qty, delta_cost = qty-old, qty*price-old_total
            side = 1 if order['side'] == 'buy' else -1
            new_cash = self.cash - side*delta_cost
            new_position = self.positions.get(order['symbol'], Decimal(0)) + side*delta_qty
            if min(new_cash, new_position) < 0:
                raise CoreError('SIMULATOR_CASH_OR_POSITION_INVARIANT')
            self.cash = new_cash
            self.positions[order['symbol']] = new_position
            order.update(filled_qty=str(qty), filled_avg_price=str(price),
                         status=status or ('filled' if qty == order['qty'] else 'partially_filled'))

    def cancel(self, client_id):
        with self._lock:
            self.orders[client_id]['status'] = 'canceled'
