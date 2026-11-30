"""Private, read-only paper-account monitor. It cannot submit orders."""
import argparse
import copy
from datetime import datetime, timezone
from getpass import getpass, GetPassWarning
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading
import time
import warnings

from alpaca_paper_check import PaperClient, check
from paper_diagnose import safe_diagnostic

ROOT = Path(__file__).resolve().parent
SAFE_ERROR = 'Paper check failed. Verify paper credentials, account status and network locally.'
ASSETS = {'/': ('paper_dashboard.html', 'text/html; charset=utf-8'),
          '/dashboard.js': ('paper_dashboard.js', 'text/javascript; charset=utf-8'),
          '/dashboard.css': ('paper_dashboard.css', 'text/css; charset=utf-8')}


def utc_now():
    return datetime.now(timezone.utc).isoformat()


class Monitor:
    def __init__(self, client=None, interval=60, demo=False, monotonic=time.monotonic):
        self.client, self.interval, self.demo = client, interval, demo
        self._monotonic = monotonic
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._state = dict(started_at=utc_now(), last_attempt_at=None,
                           last_success_at=None, snapshot=None, error=None,
                           refresh_in_progress=False, diagnostic=None)
        self._success_time = None

    def poll_once(self):
        with self._lock:
            self._state.update(last_attempt_at=utc_now(), refresh_in_progress=True)
        try:
            if self.demo:
                snapshot = dict(account_status='DEMO', market_open=None,
                                market_timestamp=None, next_open=None, next_close=None,
                                position_count=0, open_order_count=0,
                                orders_may_be_truncated=False,
                                mode='DEMO fixture; no broker request made')
            else:
                snapshot = check(self.client)
        except Exception as error:
            # Never reflect API bodies, exceptions, keys or request headers into HTTP/logs.
            with self._lock:
                diagnostic = safe_diagnostic(error)
                self._state.update(error=diagnostic['message'], diagnostic=diagnostic,
                                   refresh_in_progress=False)
            return False
        with self._lock:
            self._success_time = self._monotonic()
            self._state.update(last_success_at=utc_now(), snapshot=snapshot,
                               error=None, diagnostic=None, refresh_in_progress=False)
        return True

    def status(self):
        with self._lock:
            state = copy.deepcopy(self._state)
            age = (None if self._success_time is None else
                   max(0, self._monotonic() - self._success_time))
        stale = age is None or age > max(120, self.interval * 2.5)
        state.update(mode='demo' if self.demo else 'paper',
                     broker_connected=not self.demo and not stale and not state['error'],
                     stale=stale, snapshot_age_seconds=None if age is None else round(age, 1),
                     server_time=utc_now(), poll_interval_seconds=self.interval,
                     orders_enabled=False, trading_worker='not implemented',
                     learning_service='offline research only')
        return state

    def start(self):
        def run():
            while not self._stop.is_set():
                self.poll_once()
                if self._stop.wait(self.interval):
                    break
        self._thread = threading.Thread(target=run, name='paper-monitor', daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()


def make_server(monitor, port=8765):
    # Assets are fixed in memory: no directory listing, credentials or source-file routes.
    assets = {route: ((ROOT / name).read_bytes(), mime)
              for route, (name, mime) in ASSETS.items()}

    class Handler(BaseHTTPRequestHandler):
        server_version = 'PraxisMonitor'
        sys_version = ''

        def log_message(self, *_args):
            pass

        def reply(self, code, body, mime='text/plain; charset=utf-8'):
            self.send_response(code)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.send_header('Content-Security-Policy',
                             "default-src 'self'; script-src 'self'; style-src 'self'; "
                             "connect-src 'self'; img-src 'self' data:; "
                             "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(body)

        def do_GET(self):
            # A link from another app/site is a legitimate navigation to the
            # static landing page. Keep cross-site API, asset and frame loads
            # blocked. The landing HTML contains no account snapshot.
            landing_navigation = (self.path == '/' and
                                  self.headers.get('Sec-Fetch-Mode') == 'navigate' and
                                  self.headers.get('Sec-Fetch-Dest') == 'document')
            if self.headers.get('Sec-Fetch-Site') == 'cross-site' and not landing_navigation:
                self.reply(403, b'Cross-site requests are not allowed.')
            elif self.path == '/api/status':
                self.reply(200, json.dumps(monitor.status()).encode('utf-8'),
                           'application/json; charset=utf-8')
            elif self.path in assets:
                self.reply(200, *assets[self.path])
            else:
                self.reply(404, b'Not found.')

        do_HEAD = do_GET

        def reject_mutation(self):
            self.reply(405, b'Read-only service. No order or control API exists.')

        do_POST = do_PUT = do_PATCH = do_DELETE = do_OPTIONS = reject_mutation

    # Access control and remote TLS belong to private Tailscale Serve, not this listener.
    # There is intentionally no --host option that could bind to the public network.
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def hidden_credentials():
    # Fail closed if a terminal cannot hide input instead of echoing secrets as a fallback.
    with warnings.catch_warnings():
        warnings.simplefilter('error', GetPassWarning)
        return getpass('Paper API key (hidden): '), getpass('Paper API secret (hidden): ')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--prompt', action='store_true', help='Enter paper keys in hidden prompts')
    mode.add_argument('--demo', action='store_true', help='Labeled demo, without keys or network requests')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--interval', type=int, default=60, help='Seconds between checks (minimum 30)')
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535 or args.interval < 30:
        parser.error('Use a port from 1 to 65535 and an interval of at least 30 seconds.')
    try:
        if args.demo:
            client = None
        else:
            key, secret = (hidden_credentials() if args.prompt else
                           (os.getenv('APCA_API_KEY_ID'), os.getenv('APCA_API_SECRET_KEY')))
            client = PaperClient(key, secret)
        monitor = Monitor(client, args.interval, args.demo)
        server = make_server(monitor, args.port)
    except (ValueError, OSError, GetPassWarning, EOFError):
        print('Unable to start. Check the local hidden terminal, paper keys, dashboard files '
              'and port availability. No orders were submitted.', file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 0
    monitor.start()
    print(f'Open http://127.0.0.1:{args.port}/ on this computer.')
    print('DEMO ONLY: no broker connection.' if args.demo else
          'PAPER ACCOUNT MONITOR: read-only; no trading worker or orders.')
    print('Leave this window open. Press Ctrl+C to stop. See WINDOWS_PHONE_SETUP.md for phone access.')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        monitor.stop()
        server.server_close()
    return 0


if __name__ == '__main__':
    sys.exit(main())
