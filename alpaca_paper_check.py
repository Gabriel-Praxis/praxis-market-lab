"""Read-only paper connectivity probe. No order-submission code or live endpoint."""
import argparse
from datetime import datetime, timezone
from getpass import getpass
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler

PAPER_URL = 'https://paper-api.alpaca.markets/v2'
READ_PATHS = ('/account', '/clock', '/positions', '/orders?status=open&limit=500')


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PaperClient:
    def __init__(self, key, secret, base_url=PAPER_URL):
        if base_url != PAPER_URL:
            raise ValueError('Only the exact Alpaca paper endpoint is allowed')
        if not key or not secret or any(c in key + secret for c in '\r\n'):
            raise ValueError('Paper key and secret are required')
        self._key, self._secret = key, secret
        self._opener = build_opener(NoRedirects())

    def get(self, path):
        if path not in READ_PATHS:
            raise ValueError('This probe permits only fixed read-only resources')
        req = Request(PAPER_URL + path, method='GET', headers={
            'APCA-API-KEY-ID': self._key,
            'APCA-API-SECRET-KEY': self._secret,
            'Accept': 'application/json'})
        try:
            with self._opener.open(req, timeout=20) as response:
                return json.load(response)
        except HTTPError as error:
            # Never emit response bodies, request headers or credential values.
            raise RuntimeError(f'Paper API returned HTTP {error.code}') from None
        except (URLError, TimeoutError, OSError):
            raise RuntimeError('Paper API network request failed') from None


def check(client):
    account = client.get('/account')
    clock = client.get('/clock')
    positions = client.get('/positions')
    orders = client.get('/orders?status=open&limit=500')
    if not isinstance(account, dict) or not isinstance(clock, dict):
        raise ValueError('Invalid account/clock response')
    if not isinstance(positions, list) or not isinstance(orders, list):
        raise ValueError('Invalid positions/orders response')
    if not isinstance(clock.get('is_open'), bool) or not clock.get('timestamp'):
        raise ValueError('Missing market-clock evidence')
    if account.get('status') != 'ACTIVE':
        raise ValueError('Paper account is not ACTIVE')
    # Account balances and identifiers stay out of the output.
    return dict(checked_at=datetime.now(timezone.utc).isoformat(),
                endpoint=PAPER_URL, account_status=account['status'],
                trading_blocked=account.get('trading_blocked'),
                account_blocked=account.get('account_blocked'),
                market_open=clock['is_open'], market_timestamp=clock['timestamp'],
                next_open=clock.get('next_open'), next_close=clock.get('next_close'),
                position_count=len(positions), open_order_count=len(orders),
                orders_may_be_truncated=len(orders) == 500,
                mode='read-only paper probe; no trading worker started')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prompt', action='store_true',
                        help='Enter paper credentials locally without echo or storage')
    args = parser.parse_args()
    key = getpass('Paper API key (hidden): ') if args.prompt else os.getenv('APCA_API_KEY_ID')
    secret = getpass('Paper API secret (hidden): ') if args.prompt else os.getenv('APCA_API_SECRET_KEY')
    try:
        print(json.dumps(check(PaperClient(key, secret)), indent=2))
    except (ValueError, RuntimeError, json.JSONDecodeError):
        print('Paper check failed. Verify paper credentials, account status and network locally. '
              'No orders were submitted.', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
