import json
import threading
import unittest
import warnings
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import paper_dashboard as dashboard


class MonitorTests(unittest.TestCase):
    def test_demo_never_contacts_broker_and_never_reports_connected(self):
        client = Mock()
        monitor = dashboard.Monitor(client, demo=True)
        with patch.object(dashboard, 'check') as checker:
            monitor.poll_once()
        checker.assert_not_called()
        client.get.assert_not_called()
        state = monitor.status()
        self.assertEqual(state['mode'], 'demo')
        self.assertFalse(state['broker_connected'])
        self.assertFalse(state['orders_enabled'])

    def test_no_success_is_not_a_connection(self):
        state = dashboard.Monitor(Mock()).status()
        self.assertFalse(state['broker_connected'])
        self.assertTrue(state['stale'])
        self.assertIsNone(state['snapshot'])

    def test_failed_poll_retains_last_evidence_but_revokes_connection_and_redacts_error(self):
        monitor = dashboard.Monitor(Mock())
        with patch.object(dashboard, 'check', return_value={'position_count': 2}):
            monitor.poll_once()
        self.assertTrue(monitor.status()['broker_connected'])
        with patch.object(dashboard, 'check', side_effect=RuntimeError('private-key private-secret')):
            self.assertFalse(monitor.poll_once())
        state = monitor.status()
        self.assertFalse(state['broker_connected'])
        self.assertEqual(state['snapshot']['position_count'], 2)
        self.assertIsNotNone(state['last_success_at'])
        self.assertNotIn('private-key', json.dumps(state))
        self.assertNotIn('private-secret', json.dumps(state))

    def test_stale_evidence_revokes_connection_even_without_a_new_failure(self):
        clock = [1000.0]
        monitor = dashboard.Monitor(Mock(), monotonic=lambda: clock[0])
        with patch.object(dashboard, 'check', return_value={}):
            monitor.poll_once()
        clock[0] += 151
        state = monitor.status()
        self.assertTrue(state['stale'])
        self.assertFalse(state['broker_connected'])
        self.assertEqual(state['snapshot_age_seconds'], 151)

    def test_returned_status_cannot_mutate_the_monitor(self):
        monitor = dashboard.Monitor(demo=True)
        monitor.poll_once()
        monitor.status()['snapshot']['account_status'] = 'ACTIVE'
        self.assertEqual(monitor.status()['snapshot']['account_status'], 'DEMO')

    def test_hidden_input_does_not_fall_back_to_echoing(self):
        def cannot_hide(_prompt):
            warnings.warn('Cannot hide input', dashboard.GetPassWarning)
            self.fail('Credential input must stop before an echoing fallback')
        with patch.object(dashboard, 'getpass', side_effect=cannot_hide):
            with self.assertRaises(dashboard.GetPassWarning):
                dashboard.hidden_credentials()

    def test_demo_cli_does_not_require_or_construct_a_credential_client(self):
        server = Mock()
        server.serve_forever.side_effect = KeyboardInterrupt
        with patch.object(dashboard, 'PaperClient') as client, \
                patch.object(dashboard, 'make_server', return_value=server), \
                patch.object(dashboard.Monitor, 'start'), patch('builtins.print'):
            self.assertEqual(dashboard.main(['--demo']), 0)
        client.assert_not_called()
        server.server_close.assert_called_once()


class HTTPBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.monitor = dashboard.Monitor(demo=True)
        cls.monitor.poll_once()
        cls.server = dashboard.make_server(cls.monitor, port=0)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = 'http://127.0.0.1:' + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_listener_is_loopback_only(self):
        self.assertEqual(self.server.server_address[0], '127.0.0.1')

    def test_status_served_without_cache_or_cross_origin_permission(self):
        with urlopen(self.base + '/api/status', timeout=2) as response:
            state = json.load(response)
            self.assertFalse(state['broker_connected'])
            self.assertFalse(state['orders_enabled'])
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertIsNone(response.headers.get('Access-Control-Allow-Origin'))
            self.assertIn("frame-ancestors 'none'", response.headers['Content-Security-Policy'])

    def test_only_dashboard_assets_are_exposed(self):
        for route in ['/paper_dashboard.py', '/.env', '/../../alpaca_paper_check.py',
                      '/api/orders', '/api/status?key=do-not-reflect']:
            with self.assertRaises(HTTPError) as error:
                urlopen(self.base + route, timeout=2)
            self.assertEqual(error.exception.code, 404)
            self.assertNotIn(b'do-not-reflect', error.exception.read())

    def test_no_order_or_control_mutations(self):
        for method in ['POST', 'PUT', 'PATCH', 'DELETE']:
            req = Request(self.base + '/api/orders', data=b'{}', method=method)
            with self.assertRaises(HTTPError) as error:
                urlopen(req, timeout=2)
            self.assertEqual(error.exception.code, 405)

    def test_cross_site_browser_requests_are_rejected(self):
        req = Request(self.base + '/api/status', headers={'Sec-Fetch-Site': 'cross-site'})
        with self.assertRaises(HTTPError) as error:
            urlopen(req, timeout=2)
        self.assertEqual(error.exception.code, 403)

    def test_link_from_another_site_can_open_static_landing_document(self):
        req = Request(self.base + '/', headers={'Sec-Fetch-Site': 'cross-site',
                      'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'})
        with urlopen(req, timeout=2) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'Private Paper Monitor', response.read())
            self.assertEqual(response.headers['X-Frame-Options'], 'DENY')

    def test_navigation_headers_cannot_open_account_api_or_assets_cross_site(self):
        for route in ['/api/status', '/dashboard.js', '/dashboard.css']:
            req = Request(self.base + route, headers={'Sec-Fetch-Site': 'cross-site',
                          'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document'})
            with self.assertRaises(HTTPError) as error:
                urlopen(req, timeout=2)
            self.assertEqual(error.exception.code, 403)

    def test_cross_site_fetch_and_frame_requests_cannot_use_landing_exception(self):
        for mode, dest in [('cors', 'empty'), ('no-cors', 'script'),
                           ('navigate', 'iframe'), ('navigate', 'frame')]:
            req = Request(self.base + '/', headers={'Sec-Fetch-Site': 'cross-site',
                          'Sec-Fetch-Mode': mode, 'Sec-Fetch-Dest': dest})
            with self.assertRaises(HTTPError) as error:
                urlopen(req, timeout=2)
            self.assertEqual(error.exception.code, 403)

    def test_mobile_document_and_local_assets_are_available(self):
        for path, mime in [('/', 'text/html'), ('/dashboard.css', 'text/css'),
                           ('/dashboard.js', 'text/javascript')]:
            with urlopen(self.base + path, timeout=2) as response:
                self.assertTrue(response.headers['Content-Type'].startswith(mime))
                self.assertGreater(len(response.read()), 100)


if __name__ == '__main__':
    unittest.main()
