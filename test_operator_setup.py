"""Setup availability is independent of executable quotes; errors stay redacted."""
from contextlib import redirect_stderr
import errno
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from execution_core import CoreError
from operator_broker import AdapterError
from operator_server import CONFIG, load_config, main, protect_config, startup_error
from operator_worker import Worker
from test_operator import Fixture
from windows_autostart import SetupError


def mock_dpapi(data, decrypt=False):
    # Fixture encoding only. Production continues to use native current-user DPAPI.
    return data[len(b'MOCK:'):][::-1] if decrypt else b'MOCK:' + data[::-1]


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.fixture=Fixture()

    def tearDown(self):self.temp.cleanup()

    def protected(self, action=None):
        with patch('operator_server.PaperBroker',return_value=self.fixture.broker), \
             patch('operator_server.current_sid',return_value='S-1-5-21-123'), \
             patch('operator_server.dpapi',side_effect=mock_dpapi):
            return action() if action else protect_config(self.root,'fixture-key','fixture-secret','machine.example.ts.net')

    def test_configuration_succeeds_without_fetching_or_relaxing_bad_quotes(self):
        with patch.object(self.fixture.broker,'quotes',side_effect=AdapterError('MISSING_CROSSED_OR_WIDE_IEX_QUOTE')) as quotes:
            config=self.protected()
            quotes.assert_not_called()
        self.assertEqual(config['tailscale_host'],'machine.example.ts.net')
        raw=(self.root/CONFIG).read_bytes()
        self.assertNotIn(b'fixture-key',raw)
        self.assertNotIn(b'fixture-secret',raw)
        self.assertEqual(self.protected(lambda:load_config(self.root))['control_token'],config['control_token'])
        self.assertEqual(self.fixture.post_count(),0)

    def test_authentication_failure_preserves_existing_protected_configuration(self):
        path=self.root/CONFIG;path.write_bytes(b'original-protected-state')
        with patch.object(self.fixture.broker,'account_snapshot',side_effect=AdapterError('HTTP_401')):
            with self.assertRaisesRegex(CoreError,'HTTP_401'):self.protected()
        self.assertEqual(path.read_bytes(),b'original-protected-state')

    def test_configuration_does_not_skip_the_broker_clock_guard(self):
        with patch.object(self.fixture.broker,'read_clock',side_effect=AdapterError('WINDOWS_CLOCK_SKEW_OVER_30_SECONDS')):
            with self.assertRaisesRegex(CoreError,'WINDOWS_CLOCK_SKEW_OVER_30_SECONDS'):self.protected()
        self.assertFalse((self.root/CONFIG).exists())

    def test_invalid_hostname_is_refused_before_any_account_request(self):
        with self.assertRaisesRegex(CoreError,'INVALID_TAILSCALE_HOSTNAME'):
            self.protected(lambda:protect_config(self.root,'fixture-key','fixture-secret','https://unapproved.example/'))
        self.assertFalse(self.fixture.calls)
        self.assertFalse((self.root/CONFIG).exists())

    def test_fresh_worker_reports_quote_failure_and_keeps_orders_disarmed(self):
        self.protected()
        worker=Worker(self.root,self.fixture.broker,self.fixture.controls)
        worker.open()
        try:
            with patch.object(self.fixture.broker,'quotes',side_effect=AdapterError('MISSING_CROSSED_OR_WIDE_IEX_QUOTE')):
                worker.tick()
            status=worker.public_status()
            self.assertTrue(status['account_connected'])
            self.assertFalse(status['market_data_connected'])
            self.assertFalse(status['orders_enabled'])
            self.assertEqual(status['code'],'MISSING_CROSSED_OR_WIDE_IEX_QUOTE')
            self.assertEqual(self.fixture.post_count(),0)
        finally:worker.close()

    def test_encryption_failure_cannot_leave_plaintext_or_partial_configuration(self):
        with patch('operator_server.PaperBroker',return_value=self.fixture.broker), \
             patch('operator_server.current_sid',return_value='S-1-5-21-123'), \
             patch('operator_server.dpapi',side_effect=SetupError('Windows credential protection failed; use the same Windows user and computer.')):
            with self.assertRaises(SetupError):protect_config(self.root,'fixture-key','fixture-secret','')
        self.assertEqual(list(self.root.iterdir()),[])

    def test_startup_categories_keep_arbitrary_messages_and_paths_private(self):
        self.assertEqual(startup_error(OSError(errno.EADDRINUSE,'fixture-secret')),'PORT_8765_ALREADY_IN_USE')
        self.assertEqual(startup_error(PermissionError('private-path fixture-secret')),'LOCAL_FILE_ACCESS_REFUSED')
        self.assertEqual(startup_error(SetupError('private-path fixture-secret')),'WINDOWS_SETUP_ERROR_REDACTED')
        self.assertEqual(startup_error(RuntimeError('private-path fixture-secret')),'CHECK_FAILED_REDACTED')
        self.assertEqual(startup_error(AdapterError('HTTP_401')),'HTTP_401')

    def test_actual_cli_reports_fixed_error_codes_without_raw_exception_details(self):
        for error,expected in [(AdapterError('HTTP_403'),'HTTP_403'),
                               (RuntimeError('fixture-secret private-path'),'CHECK_FAILED_REDACTED')]:
            output=io.StringIO()
            with patch('operator_server.load_config',side_effect=error),redirect_stderr(output):
                self.assertEqual(main(['--run','--private-dir',str(self.root)]),1)
            self.assertIn('Code: '+expected,output.getvalue())
            self.assertNotIn('fixture-secret',output.getvalue())
            self.assertNotIn('private-path',output.getvalue())


if __name__=='__main__':unittest.main()
