"""Private, loopback-only phone controls. Run this on the Windows host.

--configure saves current-user DPAPI credentials, never plaintext files.
--run starts disarmed. --paper-orders adds a local capability, not permission
to start sending orders. Phone arming expires after eight hours or any restart.
"""
import argparse
import errno
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from execution_core import CoreError, canonical
from operator_broker import AdapterError, PaperBroker, PAPER
from operator_worker import Controls, Worker, safe_error
from paper_dashboard import hidden_credentials
from windows_autostart import SetupError, current_sid, dpapi, task_xml, NS
from research_news import NewsCollector

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / 'operator_private'
CONFIG = 'operator_config.dpapi'
ASSETS = {'/': ('operator.html', 'text/html; charset=utf-8'),
          '/operator.js': ('operator.js', 'text/javascript; charset=utf-8'),
          '/operator.css': ('operator.css', 'text/css; charset=utf-8')}


def hostname(value):
    value = value.strip().lower().rstrip('.')
    if value and not re.fullmatch(r'[a-z0-9](?:[a-z0-9.-]{0,247})\.ts\.net', value):
        raise CoreError('INVALID_TAILSCALE_HOSTNAME')
    return value


def protect_config(root, key, secret, tailscale_host):
    # Normal-user setup must run in the same account as the future boot task.
    tailscale_host = hostname(tailscale_host)
    broker = PaperBroker(key, secret)
    # Credentials may be prepared while quotes are unavailable or unsuitable.
    # The running worker independently requires valid quotes before any order.
    broker.account_snapshot()
    value = dict(version=1, endpoint=PAPER, key=key, secret=secret,
                 control_token=secrets.token_urlsafe(32), tailscale_host=tailscale_host,
                 sid=current_sid())
    encrypted = dpapi(canonical(value).encode())
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='protected-', dir=root)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(encrypted)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, root / CONFIG)
    finally:
        if os.path.exists(name):
            os.unlink(name)
    if load_config(root)['control_token'] != value['control_token']:
        raise CoreError('LOCAL_ENCRYPTION_CHECK_FAILED')
    return value


def startup_error(error):
    """Fixed error categories only; never echo arbitrary exceptions or API bodies."""
    code = safe_error(error)
    if code != 'CHECK_FAILED_REDACTED':
        return code
    if isinstance(error, CoreError) and str(error) in {
        'CONFIGURE_FROM_A_FOLDER_INSIDE_YOUR_OWN_WINDOWS_PROFILE',
        'INVALID_TAILSCALE_HOSTNAME', 'LOCAL_ENCRYPTION_CHECK_FAILED',
        'LOCAL_CONFIGURATION_UNAVAILABLE_USE_ORIGINAL_WINDOWS_USER',
        'INVALID_CONTROL_TOKEN', 'INVALID_PAPER_CREDENTIALS'}:
        return str(error)
    if isinstance(error, SetupError):
        return {
            'Windows credential protection failed; use the same Windows user and computer.': 'WINDOWS_CREDENTIAL_PROTECTION_FAILED',
            'Unable to identify the current Windows user.': 'WINDOWS_USER_CHECK_FAILED',
            'Credential protection requires Windows.': 'WINDOWS_REQUIRED',
        }.get(str(error), 'WINDOWS_SETUP_ERROR_REDACTED')
    if isinstance(error, OSError) and (error.errno == errno.EADDRINUSE or getattr(error, 'winerror', None) == 10048):
        return 'PORT_8765_ALREADY_IN_USE'
    if isinstance(error, FileNotFoundError):
        return 'LOCAL_FILE_NOT_FOUND'
    if isinstance(error, PermissionError):
        return 'LOCAL_FILE_ACCESS_REFUSED'
    if isinstance(error, KeyboardInterrupt):
        return 'STOPPED_BY_USER'
    return 'CHECK_FAILED_REDACTED'


def load_config(root):
    try:
        path = Path(root) / CONFIG
        if path.stat().st_size > 65536:
            raise ValueError()
        value = json.loads(dpapi(path.read_bytes(), decrypt=True))
        if (value['version'] != 1 or value['endpoint'] != PAPER
                or value['sid'] != current_sid()
                or not re.fullmatch(r'[A-Za-z0-9_-]{43}', value['control_token'])):
            raise ValueError()
        hostname(value['tailscale_host'])
        PaperBroker(value['key'], value['secret'])
        return value
    except Exception:
        raise CoreError('LOCAL_CONFIGURATION_UNAVAILABLE_USE_ORIGINAL_WINDOWS_USER') from None


def prepare_boot(root, sid):
    raw = task_xml(Path(sys.executable).resolve(), ROOT / 'operator_server.py', sid)
    tree = ET.fromstring(raw)
    tree.find('{' + NS + '}RegistrationInfo/{' + NS + '}Description').text = (
        'Praxis PAPER operator; current-user encrypted credentials; starts DISARMED; no live trading.')
    tree.find('{' + NS + '}Actions/{' + NS + '}Exec/{' + NS + '}Arguments').text = subprocess.list2cmdline(
        [str(ROOT / 'operator_server.py'), '--run', '--private-dir', str(Path(root).resolve())])
    # Boot task deliberately omits --paper-orders. The default boot mode is
    # shadow research. A parent-approved action edit can enable the capability;
    # arming remains a separate authenticated, expiring phone command.
    target = Path(root) / 'Praxis_Paper_Operator_Boot.xml'
    target.write_bytes(ET.tostring(tree, encoding='utf-16', xml_declaration=True))
    return target


def diagnose(broker):
    """One-shot GET-only connection evidence; never starts a worker or ledger."""
    result = dict(mode='PAPER_READ_ONLY_DIAGNOSTIC', endpoint=PAPER, feed='iex',
                  checks=[], orders_submitted=0)
    try:
        account = broker.account_snapshot()
        result.update(checked_at=account['observed_at'],position_count=len(account['positions']),
                      open_order_count=len(account['open_order_ids']))
        result['checks'].append(dict(name='paper_account_reads',ok=True,code='READS_SUCCEEDED'))
    except Exception as error:
        result['checks'].append(dict(name='paper_account_reads',ok=False,code=safe_error(error)))
        result['ok'] = False
        return result
    try:
        broker.quotes()
        result['checks'].append(dict(name='iex_quote_reads',ok=True,code='READS_SUCCEEDED'))
    except Exception as error:
        result['checks'].append(dict(name='iex_quote_reads',ok=False,code=safe_error(error)))
    for symbol in ('SPY','QQQ','IWM'):
        try:
            rows = broker.daily_history(symbol)
            result['checks'].append(dict(name=symbol+'_completed_history',ok=True,
                                         completed_sessions=len(rows),last_session=rows[-1]['t'][:10]))
        except Exception as error:
            result['checks'].append(dict(name=symbol+'_completed_history',ok=False,code=safe_error(error)))
    result['ok'] = all(row['ok'] for row in result['checks'])
    return result


class OperatorHTTP(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False


def make_server(worker, token, tailscale_host='', port=8765):
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        raise CoreError('INVALID_CONTROL_TOKEN')
    host = hostname(tailscale_host)
    hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
    origins = {f'http://127.0.0.1:{port}', f'http://localhost:{port}'}
    if host:
        hosts.add(host)
        origins.add('https://' + host)

    class Handler(BaseHTTPRequestHandler):
        server_version = 'PraxisPaper/1'

        def log_message(self, *_):
            pass  # Never log tokens, URLs, headers, bodies or account evidence.

        def send(self, code, data, content_type='application/json; charset=utf-8'):
            if not isinstance(data, bytes):
                data = canonical(data).encode()
            self.send_response(code)
            for key, value in {
                'Content-Type': content_type, 'Content-Length': str(len(data)),
                'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                'X-Frame-Options': 'DENY', 'Referrer-Policy': 'no-referrer',
                'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
            }.items():
                self.send_header(key, value)
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def approved_host(self):
            return self.headers.get('Host', '').lower() in hosts

        def authenticated(self):
            supplied = self.headers.get('Authorization', '')
            return hmac.compare_digest(supplied, 'Bearer ' + token)

        def do_GET(self):
            if not self.approved_host():
                return self.send(403, {'code': 'HOST_REFUSED'})
            if self.path in ASSETS:
                if self.headers.get('Sec-Fetch-Site') == 'cross-site' and not (
                        self.path == '/' and self.headers.get('Sec-Fetch-Mode') == 'navigate'
                        and self.headers.get('Sec-Fetch-Dest') == 'document'):
                    return self.send(403, {'code': 'CROSS_SITE_REFUSED'})
                name, mime = ASSETS[self.path]
                return self.send(200, (ROOT / name).read_bytes(), mime)
            if self.path not in ('/api/status', '/api/evidence','/api/research'):
                return self.send(404, {'code': 'NOT_FOUND'})
            if not self.authenticated() or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                return self.send(401, {'code': 'PAIR_PHONE_LOCALLY'})
            value=(worker.evidence() if self.path=='/api/evidence' else
                   worker.research_report() if self.path=='/api/research' else worker.public_status())
            return self.send(200,value)

        def do_POST(self):
            if self.path != '/api/control':
                return self.send(404, {'code': 'NOT_FOUND'})
            if (not self.approved_host() or self.headers.get('Origin') not in origins
                    or self.headers.get('Sec-Fetch-Site') == 'cross-site'):
                return self.send(403, {'code': 'ORIGIN_REFUSED'})
            if not self.authenticated():
                return self.send(401, {'code': 'PAIR_PHONE_LOCALLY'})
            try:
                if self.headers.get('Transfer-Encoding') or self.headers.get('Content-Type') != 'application/json':
                    raise ValueError()
                length = int(self.headers.get('Content-Length', '0'))
                if not 0 < length <= 2048:
                    raise ValueError()
                self.connection.settimeout(3)
                value = json.loads(self.rfile.read(length))
                if not isinstance(value, dict) or set(value) - {'action', 'confirm', 'profile', 'symbol'}:
                    raise ValueError()
                worker.enqueue(value)
            except CoreError:
                return self.send(409, {'code': 'COMMAND_REFUSED'})
            except (ValueError, OSError, UnicodeError):
                return self.send(400, {'code': 'INVALID_COMMAND'})
            return self.send(202, {'code': 'QUEUED_NOT_YET_EXECUTED'})

        def do_OPTIONS(self):
            self.send(405, {'code': 'METHOD_REFUSED'})

        do_PUT = do_DELETE = do_PATCH = do_OPTIONS

    return OperatorHTTP(('127.0.0.1', port), Handler)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--configure', action='store_true')
    action.add_argument('--pair', action='store_true')
    action.add_argument('--run', action='store_true')
    action.add_argument('--diagnose', action='store_true')
    parser.add_argument('--paper-orders', action='store_true')
    parser.add_argument('--private-dir', type=Path, default=PRIVATE)
    parser.add_argument('--no-news',action='store_true',help='Disable the independent public RSS reader')
    args = parser.parse_args(argv)
    try:
        if args.configure:
            print('Run as your normal Windows account, not a different administrator.')
            if os.name != 'nt' or not ROOT.resolve().is_relative_to(Path.home().resolve()):
                raise CoreError('CONFIGURE_FROM_A_FOLDER_INSIDE_YOUR_OWN_WINDOWS_PROFILE')
            key, secret = hidden_credentials()
            host = input('Private Tailscale hostname (blank = local only): ')
            value = protect_config(args.private_dir, key, secret, host)
            path = prepare_boot(args.private_dir, value['sid'])
            print('Paper account reads and local encryption passed. No task was registered or orders enabled.')
            print('IEX quotes and history are checked by the running worker; valid data is still required for orders.')
            print('Parent/administrator can import this task under YOUR Windows account: ' + str(path))
            return 0
        config = load_config(args.private_dir)
        if args.diagnose:
            result = diagnose(PaperBroker(config['key'],config['secret']))
            print(json.dumps(result,indent=2))
            print('Read-only diagnostic. Keys, tokens, account IDs and balances are omitted.')
            return 0 if result['ok'] else 1
        if args.pair:
            print('PRIVATE phone control token. Enter only into your private dashboard Pair phone field:')
            print(config['control_token'])
            print('Do not paste this token or API keys into chat, GitHub, or a public URL.')
            return 0
        controls = Controls(args.paper_orders)
        broker = PaperBroker(config['key'], config['secret'], can_submit=controls.enabled,
                             can_cancel=lambda: controls.capability)
        news=None if args.no_news else NewsCollector(args.private_dir)
        worker = Worker(args.private_dir, broker, controls,news=news)
        server = make_server(worker, config['control_token'], config['tailscale_host'])
        worker.start()
        if news:news.start()
        print('Open http://127.0.0.1:8765/ . Starts DISARMED; IEX data; PAPER ONLY.')
        print('Use --pair in a second local terminal for the phone control token.')
        print('Ctrl+C stops the worker. Pause never closes positions or reverses in-flight orders.')
        try:
            server.timeout = 1
            while worker.thread.is_alive():
                server.handle_request()
            print('Worker stopped. Review the local configuration and database; no new orders are enabled.', file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            pass
        finally:
            worker.stop()
            if news:news.stop()
            server.server_close()
        return 0
    except (Exception, KeyboardInterrupt) as error:
        print('Setup/start failed. Code: ' + startup_error(error) + '. Check the original Windows account, encrypted configuration, '
              'paper/data access and port 8765. Details and secrets are suppressed.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
