"""Durable execution core. Default engine accepts simulated brokers only."""
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sqlite3

ACTIVE = ('DISPATCHING', 'UNKNOWN', 'OPEN', 'PARTIAL')
TERMINAL = ('FILLED', 'CANCELED', 'REJECTED', 'EXPIRED', 'BLOCKED')
STATES = {'accepted': 'OPEN', 'partially_filled': 'PARTIAL', 'filled': 'FILLED',
          'canceled': 'CANCELED', 'rejected': 'REJECTED', 'expired': 'EXPIRED'}


class CoreError(RuntimeError):
    pass


def number(value):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise CoreError('INVALID_NUMBER') from None
    if not result.is_finite():
        raise CoreError('INVALID_NUMBER')
    return result


def timestamp(value):
    result = datetime.fromisoformat(value.replace('Z', '+00:00')) if isinstance(value, str) else value
    if not isinstance(result, datetime) or result.tzinfo is None or result.utcoffset() is None:
        raise CoreError('TIMEZONE_REQUIRED')
    return result.astimezone(timezone.utc)


def stamp(value):
    return timestamp(value).isoformat()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


@dataclass(frozen=True)
class Limits:
    symbols: tuple = ('SPY', 'QQQ', 'IWM')
    max_order: str = '1000'
    max_position: str = '2000'
    max_gross: str = '3000'
    max_daily_attempts: int = 3
    max_age_seconds: int = 60
    future_skew_seconds: int = 2
    fee_reserve_bps: str = '10'
    max_limit_deviation: str = '0.05'

    def validate(self):
        if self.symbols != ('SPY', 'QQQ', 'IWM'):
            raise CoreError('UNSUPPORTED_UNIVERSE')
        amounts = [number(self.max_order), number(self.max_position), number(self.max_gross)]
        if not 0 < amounts[0] <= amounts[1] <= amounts[2]:
            raise CoreError('INVALID_LIMITS')
        if type(self.max_daily_attempts) is not int or self.max_daily_attempts < 1:
            raise CoreError('INVALID_LIMITS')
        if (type(self.max_age_seconds) is not int or self.max_age_seconds < 1
                or type(self.future_skew_seconds) is not int or self.future_skew_seconds < 0):
            raise CoreError('INVALID_LIMITS')
        if not 0 <= number(self.fee_reserve_bps) < 10000 or not 0 <= number(self.max_limit_deviation) <= 1:
            raise CoreError('INVALID_LIMITS')


@dataclass(frozen=True)
class Intent:
    strategy: str
    decision_key: str
    symbol: str
    side: str
    qty: int
    limit_price: str
    decided_at: str

    def payload(self):
        for value in (self.strategy, self.decision_key):
            if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,80}', value):
                raise CoreError('INVALID_DECISION_ID')
        if self.side not in ('buy', 'sell') or type(self.qty) is not int or self.qty < 1:
            raise CoreError('INVALID_ORDER')
        if self.symbol not in ('SPY', 'QQQ', 'IWM') or number(self.limit_price) <= 0:
            raise CoreError('INVALID_ORDER')
        result = asdict(self)
        result.update(limit_price=str(number(self.limit_price).normalize()), decided_at=stamp(self.decided_at))
        return result

    @property
    def client_id(self):
        seed = canonical([self.strategy, self.decision_key])
        return 'pxsim-' + hashlib.sha256(seed.encode()).hexdigest()[:32]


class Engine:
    broker_mode = 'SIMULATED'

    def validate_broker(self, broker):
        if getattr(broker, 'mode', None) != self.broker_mode:
            raise CoreError('SIMULATED_BROKER_REQUIRED')

    def __init__(self, path, broker, limits=Limits(), now=None):
        self.validate_broker(broker)
        limits.validate()
        self.broker, self.limits = broker, limits
        self.now = now or (lambda: datetime.now(timezone.utc))
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=10, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS intents (
            client_id TEXT PRIMARY KEY, strategy TEXT NOT NULL, decision_key TEXT NOT NULL,
            payload TEXT NOT NULL, state TEXT NOT NULL, reason TEXT,
            dispatched_at TEXT, filled_qty TEXT NOT NULL DEFAULT '0',
            filled_notional TEXT NOT NULL DEFAULT '0', UNIQUE(strategy,decision_key));
          CREATE TABLE IF NOT EXISTS events (
            seq INTEGER PRIMARY KEY AUTOINCREMENT, observed_at TEXT NOT NULL,
            client_id TEXT, kind TEXT NOT NULL, detail TEXT NOT NULL);
        ''')
        frozen = canonical(dict(version=1, mode=self.broker_mode, limits=asdict(limits)))
        try:
            with self.transaction():
                row = self.db.execute("SELECT value FROM metadata WHERE key='configuration'").fetchone()
                if row and row['value'] != frozen:
                    raise CoreError('LEDGER_CONFIGURATION_MISMATCH')
                self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('configuration',?)", (frozen,))
                self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('paused','0')")
        except BaseException:
            self.db.close()
            raise

    @contextmanager
    def transaction(self):
        self.db.execute('BEGIN IMMEDIATE')
        try:
            yield
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise

    def close(self):
        self.db.close()

    def row(self, client_id):
        result = self.db.execute('SELECT * FROM intents WHERE client_id=?', (client_id,)).fetchone()
        return dict(result) if result else None

    def event(self, client_id, kind, detail):
        self.db.execute('INSERT INTO events(observed_at,client_id,kind,detail) VALUES (?,?,?,?)',
                        (stamp(self.now()), client_id, kind, canonical(detail)))

    def pause(self, enabled=True):
        with self.transaction():
            self.db.execute("UPDATE metadata SET value=? WHERE key='paused'", ('1' if enabled else '0',))
            self.event(None, 'PAUSE_CHANGED', dict(paused=bool(enabled)))

    def remember(self, intent):
        payload = canonical(intent.payload())
        with self.transaction():
            existing = self.row(intent.client_id)
            if existing:
                if existing['payload'] != payload:
                    raise CoreError('DECISION_PAYLOAD_CONFLICT')
            else:
                self.db.execute('INSERT INTO intents(client_id,strategy,decision_key,payload,state) VALUES (?,?,?,?,?)',
                                (intent.client_id, intent.strategy, intent.decision_key, payload, 'NEW'))
                self.event(intent.client_id, 'INTENT_RECORDED', intent.payload())
        return self.row(intent.client_id)

    def fresh(self, value):
        age = (timestamp(self.now()) - timestamp(value)).total_seconds()
        return -self.limits.future_skew_seconds <= age <= self.limits.max_age_seconds

    def risk_reason(self, intent, snapshot):
        try:
            if self.db.execute("SELECT value FROM metadata WHERE key='paused'").fetchone()['value'] != '0':
                return 'PAUSED'
            if self.db.execute("SELECT 1 FROM intents WHERE state IN ('DISPATCHING','UNKNOWN','OPEN','PARTIAL') LIMIT 1").fetchone():
                return 'UNRESOLVED_ORDER'
            if not self.fresh(intent.decided_at) or not self.fresh(snapshot['observed_at']):
                return 'STALE_OR_FUTURE_EVIDENCE'
            if snapshot['is_open'] is not True or timestamp(snapshot['session_close']) <= timestamp(self.now()):
                return 'MARKET_CLOSED'
            if snapshot['active'] is not True or snapshot['blocked'] is not False:
                return 'ACCOUNT_RESTRICTED'
            if snapshot['open_order_ids']:
                return 'BROKER_HAS_OPEN_ORDERS'
            quotes, positions = snapshot['quotes'], snapshot['positions']
            if (not isinstance(quotes, dict) or not isinstance(positions, dict)
                    or not isinstance(snapshot['open_order_ids'], (list, tuple))):
                return 'INVALID_ACCOUNT_EVIDENCE'
            if any(symbol not in self.limits.symbols or number(qty) < 0 for symbol, qty in positions.items()):
                return 'UNSUPPORTED_ACCOUNT_POSITION'
            for symbol in set(positions) | {intent.symbol}:
                if number(quotes[symbol]['price']) <= 0 or not self.fresh(quotes[symbol]['at']):
                    return 'STALE_OR_INVALID_QUOTE'
            quote, limit = number(quotes[intent.symbol]['price']), number(intent.limit_price)
            if abs(limit / quote - 1) > number(self.limits.max_limit_deviation):
                return 'LIMIT_TOO_FAR_FROM_QUOTE'
            price = max(quote, limit)
            if intent.qty * price > number(self.limits.max_order):
                return 'ORDER_LIMIT'
            cash = number(snapshot['cash'])
            if cash < 0:
                return 'NEGATIVE_CASH'
            if intent.side == 'buy' and intent.qty * price * (1 + number(self.limits.fee_reserve_bps)/10000) > cash:
                return 'INSUFFICIENT_UNLEVERED_CASH'
            resulting = {symbol: number(qty) for symbol, qty in positions.items()}
            resulting[intent.symbol] = resulting.get(intent.symbol, Decimal(0)) + (intent.qty if intent.side == 'buy' else -intent.qty)
            if resulting[intent.symbol] < 0:
                return 'SHORT_SALE_BLOCKED'
            values = {symbol: qty * (price if symbol == intent.symbol else number(quotes[symbol]['price']))
                      for symbol, qty in resulting.items()}
            if any(value > number(self.limits.max_position) for value in values.values()):
                return 'POSITION_LIMIT'
            if sum(values.values()) > number(self.limits.max_gross):
                return 'GROSS_LIMIT'
            date = stamp(self.now())[:10]
            count = self.db.execute('SELECT COUNT(*) FROM intents WHERE substr(dispatched_at,1,10)=?', (date,)).fetchone()[0]
            if count >= self.limits.max_daily_attempts:
                return 'DAILY_ATTEMPT_LIMIT'
        except (KeyError, TypeError, ValueError, CoreError):
            return 'INVALID_ACCOUNT_EVIDENCE'
        return None

    def process(self, intent):
        record = self.remember(intent)
        if record['state'] in ACTIVE:
            return self.reconcile(intent.client_id)
        if record['state'] != 'NEW':
            return record
        try:
            snapshot = self.broker.snapshot()
        except Exception:
            snapshot = {}
        with self.transaction():
            record = self.row(intent.client_id)
            if record['state'] == 'NEW':
                reason = self.risk_reason(intent, snapshot)
                if reason:
                    self.db.execute("UPDATE intents SET state='BLOCKED',reason=? WHERE client_id=?", (reason, intent.client_id))
                    self.event(intent.client_id, 'RISK_BLOCKED', dict(code=reason))
                    return self.row(intent.client_id)
                # Commit durable submission intent BEFORE calling the simulated broker.
                self.db.execute("UPDATE intents SET state='DISPATCHING',dispatched_at=? WHERE client_id=?",
                                (stamp(self.now()), intent.client_id))
                self.event(intent.client_id, 'DISPATCH_RECORDED', {})
            else:
                # Another connection won the claim. Never submit this intent again.
                return record
        try:
            order = self.broker.submit(intent.client_id, intent.payload())
        except Exception:
            with self.transaction():
                self.db.execute("UPDATE intents SET state='UNKNOWN',reason='SUBMISSION_UNCERTAIN' WHERE client_id=? AND state='DISPATCHING'", (intent.client_id,))
                self.event(intent.client_id, 'SUBMISSION_UNCERTAIN', {})
            return self.row(intent.client_id)
        return self.record_order(intent.client_id, order)

    def reconcile(self, client_id):
        record = self.row(client_id)
        if record is None:
            raise CoreError('UNKNOWN_INTENT')
        if record['state'] not in ACTIVE:
            return record
        try:
            order = self.broker.get_order(client_id)
        except Exception:
            order = None
        if order is None:
            with self.transaction():
                self.db.execute("UPDATE intents SET state='UNKNOWN',reason='MANUAL_REVIEW_REQUIRED' WHERE client_id=? AND state IN ('DISPATCHING','UNKNOWN','OPEN','PARTIAL')", (client_id,))
                self.event(client_id, 'LOOKUP_UNRESOLVED', {})
            return self.row(client_id)
        return self.record_order(client_id, order)

    def record_order(self, client_id, order):
        with self.transaction():
            row = self.row(client_id)
            payload = json.loads(row['payload'])
            try:
                if order['client_id'] != client_id or any(order[key] != payload[key] for key in ('symbol','side','qty')):
                    raise CoreError('MISMATCHED_ORDER')
                state = STATES[order['status']]
                filled = number(order['filled_qty'])
                old_qty, old_notional = number(row['filled_qty']), number(row['filled_notional'])
                if not old_qty <= filled <= payload['qty']:
                    raise CoreError('FILL_REGRESSION')
                if state == 'FILLED' and filled != payload['qty']:
                    raise CoreError('INCOMPLETE_FILLED_STATE')
                if state == 'PARTIAL' and not 0 < filled < payload['qty']:
                    raise CoreError('INVALID_PARTIAL_STATE')
                if state in ('OPEN','REJECTED') and filled != 0:
                    raise CoreError('INVALID_UNFILLED_STATE')
                if row['state'] in TERMINAL and (state != row['state'] or filled != old_qty):
                    raise CoreError('TERMINAL_REGRESSION')
                average = number(order['filled_avg_price']) if filled else Decimal(0)
                if filled and average <= 0:
                    raise CoreError('INVALID_FILL_PRICE')
                if filled and ((payload['side'] == 'buy' and average > number(payload['limit_price']))
                               or (payload['side'] == 'sell' and average < number(payload['limit_price']))):
                    raise CoreError('FILL_OUTSIDE_LIMIT')
                total = filled * average
                if total < old_notional or (filled == old_qty and total != old_notional):
                    raise CoreError('FILL_CORRECTION_REQUIRES_REVIEW')
            except (KeyError, TypeError, ValueError, CoreError):
                self.db.execute("UPDATE metadata SET value='1' WHERE key='paused'")
                self.event(client_id, 'BROKER_EVIDENCE_INVALID', dict(code='MANUAL_REVIEW_REQUIRED'))
                return self.row(client_id)
            if (row['state'], old_qty, old_notional) == (state, filled, total):
                return row
            self.db.execute('UPDATE intents SET state=?,reason=NULL,filled_qty=?,filled_notional=? WHERE client_id=?',
                            (state, str(filled), str(total), client_id))
            self.event(client_id, 'ORDER_OBSERVED', dict(state=state, filled_qty=str(filled),
                       filled_notional=str(total), new_fill_qty=str(filled-old_qty),
                       new_fill_notional=str(total-old_notional)))
            return self.row(client_id)

    def summary(self):
        return dict(mode='SIMULATED ONLY; no market or broker connection',
                    paused=self.db.execute("SELECT value FROM metadata WHERE key='paused'").fetchone()[0] == '1',
                    intents=[dict(row) for row in self.db.execute('SELECT * FROM intents ORDER BY rowid')],
                    events=[dict(row) for row in self.db.execute('SELECT * FROM events ORDER BY seq')])
