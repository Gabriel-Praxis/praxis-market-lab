"""Single-writer paper worker, durable schedules and observation-only learning."""
from datetime import timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import queue
import sqlite3
import threading
import time
import re

from execution_core import ACTIVE, CoreError, canonical, number, stamp, timestamp
from operator_broker import PaperEngine, PaperIntent, SYMBOLS, cents

PROFILES = {'daily': 1, 'weekly': 5, 'monthly': 21, 'quarterly': 63,
            'yearly': 252, 'longterm': 504}

SAFE_ERRORS = {'NETWORK_ERROR', 'INVALID_JSON', 'RESPONSE_TOO_LARGE',
               'WINDOWS_CLOCK_SKEW_OVER_30_SECONDS', 'MARKET_CLOCK_OFFSET_REQUIRED',
               'BROKER_CLOCK_EXPIRED', 'INVALID_CLOCK', 'INVALID_CALENDAR',
               'ACCOUNT_EVIDENCE_INCOMPLETE', 'MISSING_CROSSED_OR_WIDE_IEX_QUOTE',
               'MISSING_COMPLETED_DAILY_SESSIONS', 'INVALID_BARS', 'INVALID_OHLCV',
               'HISTORY_PAGE_LIMIT', 'UNORDERED_OR_DUPLICATE_BARS',
               'ACCOUNT_CHANGED_REQUIRES_NEW_PRIVATE_DIRECTORY'}


def safe_error(error):
    code = str(error) if isinstance(error, CoreError) else ''
    return code if code in SAFE_ERRORS or re.fullmatch(r'HTTP_[345][0-9]{2}', code) else 'CHECK_FAILED_REDACTED'


def period_key(profile, day):
    if profile == 'daily':
        return day.isoformat()
    if profile == 'weekly':
        iso = day.isocalendar()
        return f'{iso.year}-W{iso.week:02}'
    if profile == 'monthly':
        return day.strftime('%Y-%m')
    if profile == 'quarterly':
        return f'{day.year}-Q{(day.month - 1)//3 + 1}'
    if profile == 'yearly':
        return str(day.year)
    if profile == 'longterm':
        return str(day.year // 2 * 2)
    raise CoreError('INVALID_PROFILE')


def trend_signal(rows):
    if len(rows) < 200:
        raise CoreError('NEED_200_COMPLETED_DAILY_BARS')
    values = [number(r['c']) for r in rows[-200:]]
    average = sum(values) / 200
    trend = int(values[-1] > average)
    momentum = int(values[-1] > values[-64])
    return dict(trend=trend, momentum=momentum, close=str(values[-1]),
                sma200=str(average), source_date=stamp(rows[-1]['t'])[:10],
                source_sha256=hashlib.sha256(canonical(rows[-200:]).encode()).hexdigest())


class Controls:
    """Small shared gate. Restart always disarms. No secrets in status."""
    def __init__(self, paper_capability=False):
        self.lock = threading.RLock()
        self.capability = bool(paper_capability)
        self.armed = False
        self.arm_until = 0

    def disarm(self):
        with self.lock:
            self.armed, self.arm_until = False, 0

    def arm(self):
        with self.lock:
            if not self.capability:
                raise CoreError('RESTART_LOCALLY_WITH_PAPER_ORDERS_FLAG')
            self.armed, self.arm_until = True, time.monotonic() + 8 * 3600

    def enabled(self):
        with self.lock:
            return self.capability and self.armed and time.monotonic() < self.arm_until


class Worker:
    def __init__(self, root, broker, controls, interval=60):
        self.root, self.broker, self.controls = Path(root), broker, controls
        self.interval = max(30, interval)
        self.commands, self.stop_event = queue.Queue(maxsize=32), threading.Event()
        self.status_lock = threading.Lock()
        self.cached = {'mode': 'PAPER', 'connected': False, 'code': 'STARTING',
                       'orders_enabled': False, 'profile': 'weekly', 'symbol': 'SPY'}
        self.engine = self.db = self.thread = None
        self.snapshot = None
        self.last_success = None
        self.last_publish = 0

    def open(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.engine = PaperEngine(self.root / 'orders.sqlite', self.broker, now=self.broker.now)
        self.db = sqlite3.connect(self.root / 'research.sqlite', isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY,value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS decisions (
            id INTEGER PRIMARY KEY, symbol TEXT, profile TEXT, period TEXT, observed_at TEXT,
            signal TEXT, execution TEXT NOT NULL DEFAULT 'SHADOW',
            execution_payload TEXT, execution_client_id TEXT, UNIQUE(symbol,profile,period));
          CREATE TABLE IF NOT EXISTS bars (symbol TEXT, day TEXT, close TEXT, PRIMARY KEY(symbol,day));
          CREATE TABLE IF NOT EXISTS feedback (
            decision_id INTEGER PRIMARY KEY, target_day TEXT, trend_reward REAL,
            momentum_reward REAL, observed_at TEXT);
          CREATE TABLE IF NOT EXISTS model (symbol TEXT PRIMARY KEY, trend_weight REAL,
            labels INTEGER NOT NULL DEFAULT 0);
          CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY, at TEXT, code TEXT);
        ''')
        columns = {r[1] for r in self.db.execute('PRAGMA table_info(decisions)')}
        for name in ('execution_payload', 'execution_client_id'):
            if name not in columns:
                self.db.execute('ALTER TABLE decisions ADD COLUMN ' + name + ' TEXT')
        self.db.execute("INSERT OR IGNORE INTO settings VALUES ('profile','weekly')")
        self.db.execute("INSERT OR IGNORE INTO settings VALUES ('symbol','SPY')")
        self.db.execute("INSERT OR IGNORE INTO settings VALUES ('data_revision','0')")
        self.controls.disarm()

    def close(self):
        if self.engine:
            self.engine.close()
        if self.db:
            self.db.close()

    def setting(self, key):
        row = self.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return row['value'] if row else None

    def audit(self, code):
        try:
            at = stamp(self.broker.now())
        except Exception:
            from datetime import datetime, timezone
            at = datetime.now(timezone.utc).isoformat()
        self.db.execute('INSERT INTO audit(at,code) VALUES (?,?)', (at, code))

    def enqueue(self, command):
        action = command.get('action')
        if action not in ('pause', 'arm', 'select', 'check', 'cancel'):
            raise CoreError('INVALID_ACTION')
        if action == 'arm' and command.get('confirm') != 'PAPER ONLY':
            raise CoreError('PAPER_CONFIRMATION_REQUIRED')
        if action == 'select' and (command.get('profile') not in PROFILES or command.get('symbol') not in SYMBOLS):
            raise CoreError('INVALID_PROFILE_OR_SYMBOL')
        # Pause has immediate priority, even during a slow data request. A POST
        # already in flight can still be accepted; pause is not liquidation.
        if action in ('pause', 'select', 'cancel'):
            self.controls.disarm()
        try:
            self.commands.put_nowait(dict(command))
        except queue.Full:
            raise CoreError('COMMAND_QUEUE_FULL') from None

    def public_status(self):
        with self.status_lock:
            result = json.loads(json.dumps(self.cached))
        result.update(orders_enabled=self.controls.enabled(),
                      local_paper_capability=self.controls.capability)
        if self.last_publish and time.monotonic() - self.last_publish > max(150, self.interval * 2.5):
            self.controls.disarm()
            result.update(connected=False, orders_enabled=False, code='WORKER_EVIDENCE_STALE')
        return result

    def owned_positions(self):
        held = {}
        for row in self.engine.summary()['intents']:
            intent = json.loads(row['payload'])
            qty = number(row['filled_qty']) * (1 if intent['side'] == 'buy' else -1)
            held[intent['symbol']] = held.get(intent['symbol'], Decimal(0)) + qty
        return {s: q for s, q in held.items() if q}

    def account_owned(self, snap):
        actual = {s: number(q) for s, q in snap['positions'].items() if number(q)}
        return actual == self.owned_positions()

    def active_rows(self):
        return [r for r in self.engine.summary()['intents'] if r['state'] in ACTIVE]

    def handle_commands(self):
        while True:
            try:
                command = self.commands.get_nowait()
            except queue.Empty:
                break
            action = command['action']
            try:
                if action == 'pause':
                    self.controls.disarm()
                elif action == 'select':
                    if self.snapshot is None or self.snapshot['positions'] or self.snapshot['open_order_ids'] or self.active_rows():
                        raise CoreError('PROFILE_CHANGE_REQUIRES_FLAT_ACCOUNT')
                    self.db.execute('BEGIN IMMEDIATE')
                    try:
                        for key in ('profile', 'symbol'):
                            self.db.execute('UPDATE settings SET value=? WHERE key=?', (command[key], key))
                        self.db.execute('COMMIT')
                    except BaseException:
                        self.db.execute('ROLLBACK')
                        raise
                elif action == 'arm':
                    if (self.snapshot is None or not self.snapshot['active'] or self.snapshot['blocked']
                            or not self.engine.fresh(self.snapshot['observed_at'])
                            or not self.account_owned(self.snapshot) or self.active_rows()
                            or self.snapshot['open_order_ids'] or self.engine.summary()['paused']
                            or self.setting('data_revision') != '0'):
                        raise CoreError('ARM_REQUIRES_FRESH_CLEAN_EVIDENCE')
                    self.controls.arm()
                elif action == 'cancel':
                    for row in self.active_rows():
                        self.engine.event(row['client_id'], 'CANCEL_REQUESTED', {})
                        # Own ledger only. Missing/uncertain order stays unresolved.
                        self.broker.cancel(row['client_id'])
                        self.engine.reconcile(row['client_id'])
                self.audit('COMMAND_' + action.upper())
                with self.status_lock:
                    self.cached['last_command'] = action + ': accepted'
            except Exception:
                self.controls.disarm()
                self.audit('COMMAND_REFUSED_' + action.upper())
                with self.status_lock:
                    self.cached['last_command'] = action + ': refused; check freshness, account ownership and pause state'

    def collect_research(self, symbol, rows):
        signal = trend_signal(rows)
        self.db.execute('BEGIN IMMEDIATE')
        try:
            previous = self.db.execute('SELECT MAX(day) FROM bars WHERE symbol=?', (symbol,)).fetchone()[0]
            first = stamp(rows[0]['t'])[:10]
            if previous and previous < first:
                # No overlap with the fetched, calendar-complete window: do not
                # label across an unobserved gap or silently count fewer sessions.
                self.db.execute("UPDATE settings SET value='1' WHERE key='data_revision'")
            for bar in rows:
                day, close = stamp(bar['t'])[:10], str(number(bar['c']))
                old = self.db.execute('SELECT close FROM bars WHERE symbol=? AND day=?', (symbol, day)).fetchone()
                if old and number(old['close']) != number(close):
                    # Preserve the original basis and stop the feedback loop if a
                    # split/data correction changes frozen historical closes.
                    self.db.execute("UPDATE settings SET value='1' WHERE key='data_revision'")
                self.db.execute('INSERT OR IGNORE INTO bars VALUES (?,?,?)', (symbol, day, close))
            day = self.broker.local_now().date()
            for profile in PROFILES:
                self.db.execute('INSERT OR IGNORE INTO decisions(symbol,profile,period,observed_at,signal) VALUES (?,?,?,?,?)',
                                (symbol, profile, period_key(profile, day), stamp(self.broker.now()), canonical(signal)))
            self.db.execute('INSERT OR IGNORE INTO model VALUES (?,0.5,0)', (symbol,))
            if self.setting('data_revision') == '0':
                self.feedback(symbol)
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK')
            raise
        return signal

    def feedback(self, symbol):
        """Delayed shadow labels. No policy ever graduates into order execution.

        Reward is a close-to-close approximation less 10bps round-trip cost
        when exposed. It is not realized P&L; no intraday-fill claim is made.
        Only daily labels update the bounded challenger (avoid overlapping
        horizons being counted repeatedly in one weight).
        """
        closes = list(self.db.execute('SELECT day,close FROM bars WHERE symbol=? ORDER BY day', (symbol,)))
        index = {row['day']: i for i, row in enumerate(closes)}
        pending = self.db.execute('SELECT d.* FROM decisions d LEFT JOIN feedback f ON f.decision_id=d.id '
                                  "WHERE d.symbol=? AND d.profile!='intraday' AND f.decision_id IS NULL ORDER BY d.id", (symbol,)).fetchall()
        for row in pending:
            signal = json.loads(row['signal'])
            start = index.get(signal['source_date'])
            # First future close must also be later than the observation's local
            # date. An intraday observation is not credited with that day's move.
            observed_day = timestamp(row['observed_at']).astimezone(self.broker.local_now().tzinfo).date().isoformat()
            horizon = PROFILES[row['profile']]
            if start is None or start + horizon + 1 >= len(closes):
                continue
            base, target = closes[start + 1], closes[start + horizon + 1]
            if base['day'] < observed_day or target['day'] <= observed_day:
                continue
            ret = float(number(target['close']) / number(base['close']) - 1)
            rewards = [(ret - .001) * signal[key] for key in ('trend', 'momentum')]
            self.db.execute('INSERT INTO feedback VALUES (?,?,?,?,?)',
                            (row['id'], target['day'], *rewards, stamp(self.broker.now())))
            if row['profile'] == 'daily':
                weight = self.db.execute('SELECT trend_weight FROM model WHERE symbol=?', (symbol,)).fetchone()[0]
                # Bounded additive reward feedback; no fitted hyperparameter search.
                change = max(-.05, min(.05, rewards[0] - rewards[1]))
                weight = max(.1, min(.9, weight + change))
                self.db.execute('UPDATE model SET trend_weight=?,labels=labels+1 WHERE symbol=?', (weight, symbol))

    def intraday_shadow(self, symbol):
        local = self.broker.local_now()
        date = local.date().isoformat()
        sessions = self.broker.calendar(date, date)
        if not sessions or sessions[0]['open'] != '09:30' or sessions[0]['close'] != '16:00':
            return {'code': 'FULL_SESSION_REQUIRED', 'execution': 'SHADOW_ONLY'}
        if local.strftime('%H:%M') < '10:00' or local.strftime('%H:%M') >= '15:55':
            return {'code': 'OUTSIDE_INTRADAY_WINDOW', 'execution': 'SHADOW_ONLY'}
        start = local.replace(hour=9, minute=30, second=0, microsecond=0)
        rows = self.broker.bars(symbol, '5Min', stamp(start), stamp(local))
        completed = [r for r in rows if timestamp(r['t']) + timedelta(minutes=5) <= timestamp(local)]
        first = completed[:6]
        expected = [stamp(start + timedelta(minutes=5*i)) for i in range(6)]
        if len(first) != 6 or [stamp(r['t']) for r in first] != expected:
            return {'code': 'OPENING_RANGE_INCOMPLETE', 'execution': 'SHADOW_ONLY'}
        high = max(number(r['h']) for r in first)
        # A close crossing the opening high is an observation, not a fill.
        signal = int(len(completed) > 6 and number(completed[-1]['c']) > high)
        result = dict(code='OBSERVED', breakout=signal, opening_high=str(high),
                      source_at=stamp(completed[-1]['t']), execution='SHADOW_ONLY')
        key = date + '-' + local.strftime('%H') + f'{local.minute//5*5:02}'
        self.db.execute('INSERT OR IGNORE INTO decisions(symbol,profile,period,observed_at,signal) VALUES (?,?,?,?,?)',
                        (symbol, 'intraday', key, stamp(self.broker.now()), canonical(result)))
        return result

    def execute(self):
        if not self.controls.enabled() or self.snapshot is None:
            return
        local = self.broker.local_now()
        close = timestamp(self.snapshot['session_close'])
        if (not self.snapshot['is_open'] or local.strftime('%H:%M') < '09:35'
                or (close - timestamp(local)).total_seconds() < 600):
            return
        if not self.account_owned(self.snapshot) or self.setting('data_revision') != '0':
            self.controls.disarm()
            self.engine.pause(True)
            self.audit('OWNERSHIP_OR_DATA_REVISION_REVIEW_REQUIRED')
            return
        profile, symbol = self.setting('profile'), self.setting('symbol')
        row = self.db.execute('SELECT * FROM decisions WHERE symbol=? AND profile=? AND period=?',
                              (symbol, profile, period_key(profile, local.date()))).fetchone()
        if not row or row['execution'] != 'SHADOW':
            return
        # The research observation can precede the first armed market session
        # of a week/month. Execution uses today's completed-data observation,
        # freezes its own payload and never replays a missed earlier period.
        daily = self.db.execute("SELECT * FROM decisions WHERE symbol=? AND profile='daily' AND period=?",
                                (symbol, local.date().isoformat())).fetchone()
        if daily is None:
            return
        signal = json.loads(daily['signal'])
        quote = self.snapshot['quotes'][symbol]
        held = number(self.snapshot['positions'].get(symbol, '0'))
        if held != held.to_integral_value():
            self.controls.disarm()
            self.engine.pause(True)
            self.audit('FRACTIONAL_RESIDUAL_REQUIRES_MANUAL_REVIEW')
            return
        desired = int(Decimal('900') / number(quote['ask'])) if signal['trend'] else 0
        delta = desired - int(held)
        if delta == 0:
            self.db.execute("UPDATE decisions SET execution='NO_CHANGE' WHERE id=?", (row['id'],))
            return
        side = 'buy' if delta > 0 else 'sell'
        intent = PaperIntent('iex-sma200-' + profile, str(row['id']) + '-' + row['period'] + '-' + symbol,
                             symbol, side, abs(delta), cents(quote['ask'] if side == 'buy' else quote['bid'], side),
                             stamp(self.broker.now()))
        if row['execution_payload']:
            intent = PaperIntent(**json.loads(row['execution_payload']))
        else:
            self.db.execute('UPDATE decisions SET execution_payload=?,execution_client_id=? WHERE id=?',
                            (canonical(intent.payload()), intent.client_id, row['id']))
        # Journal exists before any POST. Recovery never replays a new payload.
        result = self.engine.process(intent)
        self.db.execute('UPDATE decisions SET execution=? WHERE id=?', (result['state'], row['id']))

    def tick(self):
        try:
            self.snapshot = self.broker.snapshot()
            account_ref = self.setting('account_ref')
            if account_ref is None:
                self.db.execute("INSERT INTO settings VALUES ('account_ref',?)", (self.snapshot['account_ref'],))
            elif account_ref != self.snapshot['account_ref']:
                self.snapshot = None
                raise CoreError('ACCOUNT_CHANGED_REQUIRES_NEW_PRIVATE_DIRECTORY')
            active = self.active_rows()
            for row in active:
                observed = self.engine.reconcile(row['client_id'])
                self.db.execute('UPDATE decisions SET execution=? WHERE execution_client_id=?',
                                (observed['state'], row['client_id']))
            # Reconciliation may have changed cumulative fills. Refresh before
            # checking ownership or sizing the next action.
            if active:
                self.snapshot = self.broker.snapshot()
            if any(number(q) != number(q).to_integral_value() for q in self.snapshot['positions'].values()):
                self.engine.pause(True)
                self.audit('FRACTIONAL_RESIDUAL_REQUIRES_MANUAL_REVIEW')
            if any(r['state'] in ('UNKNOWN', 'DISPATCHING') for r in self.active_rows()):
                self.controls.disarm()
            if self.engine.summary()['paused']:
                self.controls.disarm()
            self.handle_commands()
            signals, day = {}, {}
            for symbol in SYMBOLS:
                signals[symbol] = self.collect_research(symbol, self.broker.daily_history(symbol))
                if self.snapshot['is_open']:
                    day[symbol] = self.intraday_shadow(symbol)
            if self.setting('data_revision') != '0':
                self.controls.disarm()
            self.execute()
            self.last_success = stamp(self.broker.now())
            self.publish('CHECK_SUCCEEDED', signals, day)
        except Exception as error:
            self.controls.disarm()
            # Process pause/cancel independently of a failed quote/history read.
            # Arming in a failed cycle cannot submit and is disarmed below.
            self.handle_commands()
            self.controls.disarm()
            self.publish(safe_error(error), {}, {})

    def publish(self, code, signals, intraday):
        try:
            now = stamp(self.broker.now())
        except Exception:
            now = None
        data = dict(mode='PAPER', connected=code == 'CHECK_SUCCEEDED', code=code,
                    profile=self.setting('profile'), symbol=self.setting('symbol'), feed='iex',
                    last_success=self.last_success, checked_at=now,
                    market_open=self.snapshot['is_open'] if self.snapshot else None,
                    position_count=len(self.snapshot['positions']) if self.snapshot else None,
                    open_order_count=len(self.snapshot['open_order_ids']) if self.snapshot else None,
                    paused=self.engine.summary()['paused'], data_revision=self.setting('data_revision') != '0',
                    signals=signals, intraday=intraday,
                    models=[dict(r) for r in self.db.execute('SELECT * FROM model')],
                    decisions=[dict(r) for r in self.db.execute(
                        'SELECT symbol,profile,period,observed_at,execution FROM decisions ORDER BY id DESC LIMIT 30')],
                    orders=[{k: r[k] for k in ('state', 'reason', 'filled_qty')} for r in self.engine.summary()['intents'][-10:]],
                    learning='Shadow feedback only; no automatic policy promotion')
        with self.status_lock:
            data['last_command'] = self.cached.get('last_command')
            self.cached = data
            self.last_publish = time.monotonic()

    def run(self):
        try:
            self.open()
            while not self.stop_event.is_set():
                self.tick()
                # Commands wake reads promptly without spinning or sharing DBs.
                deadline = time.monotonic() + self.interval
                while not self.stop_event.wait(.25) and time.monotonic() < deadline:
                    if not self.commands.empty():
                        break
        except Exception:
            with self.status_lock:
                self.cached.update(connected=False, orders_enabled=False, code='WORKER_STOPPED_LOCAL_REVIEW_REQUIRED')
        finally:
            self.controls.disarm()
            self.close()

    def start(self):
        self.thread = threading.Thread(target=self.run, name='PraxisPaperWorker', daemon=True)
        self.thread.start()

    def stop(self):
        self.controls.disarm()
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=20)
