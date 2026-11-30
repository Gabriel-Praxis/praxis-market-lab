"""Fixed-host Alpaca PAPER adapter and explicitly IEX market-data reader.

No live endpoint, configurable URL, automatic POST retry or bulk cancellation.
Credentials, raw account responses and HTTP error bodies are never journaled.
"""
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import hashlib
import json
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

from execution_core import CoreError, Engine, Intent, canonical, number, stamp, timestamp

PAPER = 'https://paper-api.alpaca.markets/v2'
DATA = 'https://data.alpaca.markets/v2'
SYMBOLS = ('SPY', 'QQQ', 'IWM')
OWN_ID = re.compile(r'pxpaper-[0-9a-f]{32}\Z')
MAX_BODY = 2 * 1024 * 1024


class AdapterError(CoreError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def symbol_ok(symbol):
    if symbol not in SYMBOLS:
        raise AdapterError('UNSUPPORTED_SYMBOL')
    return symbol


def cents(value, side):
    value = number(value)
    if value < 1:
        raise AdapterError('PRICE_BELOW_ONE_DOLLAR')
    return str(value.quantize(Decimal('.01'), rounding=ROUND_CEILING if side == 'buy' else ROUND_FLOOR))


class PaperIntent(Intent):
    @property
    def client_id(self):
        return 'pxpaper-' + hashlib.sha256(canonical([self.strategy, self.decision_key]).encode()).hexdigest()[:32]


class PaperEngine(Engine):
    broker_mode = 'ALPACA_PAPER'

    def validate_broker(self, broker):
        if type(broker) is not PaperBroker or broker.mode != self.broker_mode:
            raise CoreError('FIXED_PAPER_ADAPTER_REQUIRED')

    def summary(self):
        result = super().summary()
        result['mode'] = 'ALPACA PAPER ONLY; virtual money'
        return result


class PaperBroker:
    mode = 'ALPACA_PAPER'

    def __init__(self, key, secret, can_submit=lambda: False, can_cancel=lambda: False):
        if any(not isinstance(v, str) or not v or len(v) > 512
               or any(not 33 <= ord(c) <= 126 for c in v) for v in (key, secret)):
            raise AdapterError('INVALID_LOCAL_CREDENTIALS')
        self._headers = {'APCA-API-KEY-ID': key, 'APCA-API-SECRET-KEY': secret,
                         'Accept': 'application/json', 'User-Agent': 'PraxisPaperOperator/1'}
        self._opener = build_opener(NoRedirect())
        self.can_submit, self.can_cancel = can_submit, can_cancel
        self._anchor = None
        self.clock = None

    def request(self, service, method, path, params=None, body=None):
        allowed = (service == 'paper' and (
            (method == 'GET' and (path in ('/account', '/clock', '/positions', '/orders',
                                          '/calendar', '/orders:by_client_order_id')
                                  or path in tuple('/assets/' + s for s in SYMBOLS)))
            or (method == 'POST' and path == '/orders')
            or (method == 'DELETE' and re.fullmatch(r'/orders/[0-9a-fA-F-]{36}', path))))
        allowed = allowed or (service == 'data' and method == 'GET' and
                              (path == '/stocks/quotes/latest' or
                               path in tuple('/stocks/' + s + '/bars' for s in SYMBOLS)))
        if not allowed:
            raise AdapterError('ENDPOINT_NOT_ALLOWED')
        if method == 'POST' and not self.can_submit():
            raise AdapterError('PAPER_SUBMISSION_DISABLED')
        if method == 'DELETE' and not self.can_cancel():
            raise AdapterError('PAPER_CANCELLATION_DISABLED')
        url = (PAPER if service == 'paper' else DATA) + path
        if params:
            url += '?' + urlencode(params)
        data = canonical(body).encode() if body is not None else None
        headers = dict(self._headers)
        if data is not None:
            headers['Content-Type'] = 'application/json'
        request = Request(url, data=data, headers=headers, method=method)
        try:
            # Intentionally one attempt, including POSTs and DELETEs.
            with self._opener.open(request, timeout=15) as response:
                raw = response.read(MAX_BODY + 1)
                if len(raw) > MAX_BODY:
                    raise AdapterError('RESPONSE_TOO_LARGE')
                if method == 'DELETE' and not raw:
                    return None
                return json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        except HTTPError as error:
            code = error.code
            error.close()
            raise AdapterError('HTTP_' + str(code)) from None
        except (URLError, TimeoutError, OSError):
            raise AdapterError('NETWORK_ERROR') from None
        except (ValueError, UnicodeError):
            raise AdapterError('INVALID_JSON') from None

    def now(self):
        if not self._anchor or time.monotonic() - self._anchor[1] > 120:
            raise AdapterError('BROKER_CLOCK_EXPIRED')
        return self._anchor[0] + timedelta(seconds=time.monotonic() - self._anchor[1])

    def read_clock(self):
        value = self.request('paper', 'GET', '/clock')
        try:
            raw_time = datetime.fromisoformat(value['timestamp'].replace('Z', '+00:00'))
            at = timestamp(raw_time)
            if abs((at - datetime.now(timezone.utc)).total_seconds()) > 30:
                raise AdapterError('WINDOWS_CLOCK_SKEW_OVER_30_SECONDS')
            if type(value['is_open']) is not bool:
                raise ValueError()
            timestamp(value['next_open'])
            timestamp(value['next_close'])
            # Alpaca supplies the market's local offset. Refuse an ambiguous UTC
            # timestamp rather than guessing US DST or requiring Windows tzdata.
            if raw_time.utcoffset() not in (timedelta(hours=-4), timedelta(hours=-5)):
                raise AdapterError('MARKET_CLOCK_OFFSET_REQUIRED')
        except (KeyError, TypeError, ValueError):
            raise AdapterError('INVALID_CLOCK') from None
        self.clock = value
        self._anchor = (at, time.monotonic())
        return value

    def local_now(self):
        offset = datetime.fromisoformat(self.clock['timestamp'].replace('Z', '+00:00')).tzinfo
        return self.now().astimezone(offset)

    def calendar(self, start, end):
        rows = self.request('paper', 'GET', '/calendar', {'start': start, 'end': end, 'date_type': 'TRADING'})
        if not isinstance(rows, list) or len(rows) > 500:
            raise AdapterError('INVALID_CALENDAR')
        dates = [r['date'] for r in rows]
        if dates != sorted(set(dates)) or any(not start <= d <= end for d in dates):
            raise AdapterError('INVALID_CALENDAR')
        return rows

    def quotes(self):
        value = self.request('data', 'GET', '/stocks/quotes/latest', {'symbols': ','.join(SYMBOLS), 'feed': 'iex'})
        result = {}
        for symbol in SYMBOLS:
            quote = value['quotes'][symbol]
            bid, ask = number(quote['bp']), number(quote['ap'])
            if not 0 < bid <= ask or (ask / bid - 1) > Decimal('.005'):
                raise AdapterError('MISSING_CROSSED_OR_WIDE_IEX_QUOTE')
            result[symbol] = {'price': str(ask), 'bid': str(bid), 'ask': str(ask), 'at': stamp(quote['t'])}
        return result

    def account_snapshot(self):
        """Trading-account evidence does not depend on market-data access."""
        self.read_clock()
        observed_at = stamp(self.now())
        account = self.request('paper', 'GET', '/account')
        positions = self.request('paper', 'GET', '/positions')
        orders = self.request('paper', 'GET', '/orders', {'status': 'open', 'limit': 500})
        if not isinstance(positions, list) or not isinstance(orders, list) or len(orders) >= 500:
            raise AdapterError('ACCOUNT_EVIDENCE_INCOMPLETE')
        held = {row['symbol']: str(number(row['qty'])) for row in positions}
        if len(held) != len(positions):
            raise AdapterError('DUPLICATE_POSITION')
        return dict(observed_at=observed_at, is_open=self.clock['is_open'],
                    session_close=self.clock['next_close'], active=account['status'] == 'ACTIVE',
                    blocked=not (account['trading_blocked'] is False and account['account_blocked'] is False),
                    cash=str(number(account['cash'])), positions=held, quotes={},
                    broker_equity=str(number(account['equity'])) if account.get('equity') is not None else None,
                    open_order_ids=[str(row['id']) for row in orders],
                    account_ref=hashlib.sha256(str(account['id']).encode()).hexdigest())

    def snapshot(self):
        result = self.account_snapshot()
        result['quotes'] = self.quotes()
        return result

    def asset(self, symbol):
        value = self.request('paper', 'GET', '/assets/' + symbol_ok(symbol))
        if (value.get('symbol') != symbol or value.get('status') != 'active'
                or value.get('tradable') is not True or value.get('class') != 'us_equity'):
            raise AdapterError('ASSET_NOT_TRADABLE')

    def bars(self, symbol, timeframe, start, end):
        path = '/stocks/' + symbol_ok(symbol) + '/bars'
        if timeframe not in ('1Day', '5Min'):
            raise AdapterError('UNSUPPORTED_TIMEFRAME')
        result, tokens = [], set()
        params = dict(timeframe=timeframe, start=start, end=end, limit=10000,
                      adjustment='split', feed='iex', sort='asc')
        for _ in range(5):
            value = self.request('data', 'GET', path, params)
            if value.get('symbol') != symbol or not isinstance(value.get('bars'), list):
                raise AdapterError('INVALID_BARS')
            result.extend(value['bars'])
            token = value.get('next_page_token')
            if not token:
                break
            if not isinstance(token, str) or len(token) > 4096 or token in tokens:
                raise AdapterError('INVALID_PAGE_TOKEN')
            tokens.add(token)
            params['page_token'] = token
        else:
            raise AdapterError('HISTORY_PAGE_LIMIT')
        times = [stamp(row['t']) for row in result]
        if times != sorted(set(times)) or len(result) > 20000:
            raise AdapterError('UNORDERED_OR_DUPLICATE_BARS')
        for row in result:
            lo, hi, op, close = (number(row[k]) for k in ('l', 'h', 'o', 'c'))
            if not 0 < lo <= min(op, close) <= max(op, close) <= hi or number(row['v']) < 0:
                raise AdapterError('INVALID_OHLCV')
        return result

    def daily_history(self, symbol):
        today = self.local_now().date()
        start = (today - timedelta(days=450)).isoformat()
        sessions = self.calendar(start, today.isoformat())
        expected = [row['date'] for row in sessions if row['date'] < today.isoformat()]
        rows = self.bars(symbol, '1Day', start + 'T00:00:00Z', stamp(self.now()))
        rows = [row for row in rows if stamp(row['t'])[:10] < today.isoformat()]
        actual = [stamp(row['t'])[:10] for row in rows]
        if len(expected) < 200 or actual != expected:
            raise AdapterError('MISSING_COMPLETED_DAILY_SESSIONS')
        return rows

    def order(self, value, client_id):
        if not OWN_ID.fullmatch(client_id) or value.get('client_order_id') != client_id:
            raise AdapterError('ORDER_IDENTITY_MISMATCH')
        qty = number(value['qty'])
        if qty != qty.to_integral_value():
            raise AdapterError('NONWHOLE_ORDER_QUANTITY')
        filled = number(value['filled_qty'])
        status = value['status']
        if status in ('new', 'accepted', 'pending_new', 'accepted_for_bidding', 'pending_cancel'):
            status = 'partially_filled' if filled > 0 else 'accepted'
        return dict(client_id=client_id, symbol=value['symbol'], side=value['side'], qty=int(qty),
                    status=status, filled_qty=str(filled), filled_avg_price=value.get('filled_avg_price'))

    def raw_order(self, client_id):
        if not OWN_ID.fullmatch(client_id):
            raise AdapterError('FOREIGN_ORDER_REFUSED')
        try:
            return self.request('paper', 'GET', '/orders:by_client_order_id', {'client_order_id': client_id})
        except AdapterError as error:
            if str(error) == 'HTTP_404':
                return None
            raise

    def get_order(self, client_id):
        value = self.raw_order(client_id)
        return self.order(value, client_id) if value is not None else None

    def submit(self, client_id, payload):
        if not OWN_ID.fullmatch(client_id):
            raise AdapterError('FOREIGN_ORDER_REFUSED')
        # Revalidate the full canonical intent and tradability immediately before POST.
        intent = PaperIntent(**payload)
        intent.payload()
        if intent.client_id != client_id:
            raise AdapterError('ORDER_IDENTITY_MISMATCH')
        self.asset(intent.symbol)
        if not self.can_submit():
            raise AdapterError('PAPER_SUBMISSION_DISABLED')
        value = self.request('paper', 'POST', '/orders', body=dict(
            symbol=intent.symbol, side=intent.side, qty=str(intent.qty), type='limit',
            limit_price=cents(intent.limit_price, intent.side), time_in_force='day',
            extended_hours=False, client_order_id=client_id))
        return self.order(value, client_id)

    def cancel(self, client_id):
        value = self.raw_order(client_id)
        if value is None:
            raise AdapterError('CANCEL_LOOKUP_UNRESOLVED')
        self.order(value, client_id)
        order_id = value['id']
        if not re.fullmatch(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', order_id):
            raise AdapterError('INVALID_BROKER_ORDER_ID')
        self.request('paper', 'DELETE', '/orders/' + order_id)
