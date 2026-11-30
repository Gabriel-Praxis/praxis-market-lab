import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

import windows_autostart as startup


class WindowsStartupTests(unittest.TestCase):
    def test_windows_sid_csv_tolerates_blank_console_lines(self):
        result = Mock(stdout='\r\n"example\\normal-user","S-1-5-21-123"\r\n\r\n')
        with patch.object(startup.subprocess, 'run', return_value=result):
            self.assertEqual(startup.current_sid(), 'S-1-5-21-123')

    def test_protection_failure_never_writes_plaintext_or_replaces_existing_store(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'paper_credentials.dpapi'
            path.write_bytes(b'original-encrypted-store')
            with self.assertRaises(RuntimeError):
                startup.save_credentials(path, 'private-key', 'private-secret',
                                         protector=Mock(side_effect=RuntimeError('cannot protect')))
            self.assertEqual(path.read_bytes(), b'original-encrypted-store')
            self.assertEqual(len(list(Path(temp).iterdir())), 1)

    def test_only_protector_output_is_written_to_disk(self):
        protector = Mock(return_value=b'encrypted-fixture')
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'paper_private' / 'paper_credentials.dpapi'
            startup.save_credentials(path, 'private-key', 'private-secret', protector)
            self.assertEqual(path.read_bytes(), b'encrypted-fixture')
            self.assertEqual(len(list(path.parent.iterdir())), 1)
        encoded = json.loads(protector.call_args.args[0])
        self.assertEqual(encoded['endpoint'], startup.PAPER_URL)

    def test_decryption_errors_never_reflect_secret_exception_text(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'credentials'
            path.write_bytes(b'encrypted')
            with self.assertRaises(startup.SetupError) as result:
                startup.load_credentials(path, Mock(side_effect=ValueError('private-secret')))
            self.assertNotIn('private-secret', str(result.exception))

    def test_loaded_store_cannot_redirect_credentials_to_live_or_arbitrary_hosts(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'credentials'
            path.write_bytes(b'encrypted')
            for endpoint in ['https://api.alpaca.markets/v2', 'https://example.org']:
                record = json.dumps(dict(version=1, endpoint=endpoint, key='key', secret='secret')).encode()
                with self.assertRaises(startup.SetupError):
                    startup.load_credentials(path, lambda _: record)

    def test_invalid_key_format_is_rejected_before_protection(self):
        protector = Mock()
        with tempfile.TemporaryDirectory() as temp:
            for key, secret in [('key\n', 'secret'), ('key', 'secret\x16'), ('', 'secret')]:
                with self.assertRaises(startup.SetupError):
                    startup.save_credentials(Path(temp) / 'credentials', key, secret, protector)
        protector.assert_not_called()

    def test_boot_task_runs_without_interactive_login_and_has_no_secret_arguments(self):
        xml = startup.task_xml(r'C:\Python\python.exe', r'C:\Praxis\windows_autostart.py', 'S-1-5-21-123')
        root = ET.fromstring(xml)
        ns = {'t': startup.NS}
        self.assertIsNotNone(root.find('t:Triggers/t:BootTrigger', ns))
        self.assertEqual(root.findtext('t:Principals/t:Principal/t:LogonType', namespaces=ns), 'Password')
        self.assertEqual(root.findtext('t:Principals/t:Principal/t:RunLevel', namespaces=ns), 'LeastPrivilege')
        args = root.findtext('t:Actions/t:Exec/t:Arguments', namespaces=ns)
        self.assertTrue(args.endswith('--run'))
        self.assertNotIn('key', args)
        self.assertNotIn('secret', args)

    def test_task_settings_avoid_duplicate_processes_and_three_day_shutdown(self):
        root = ET.fromstring(startup.task_xml('python.exe', '/app/windows_autostart.py', 'S-1-5-21-123'))
        ns = {'t': startup.NS}
        for setting, value in [('MultipleInstancesPolicy', 'IgnoreNew'), ('ExecutionTimeLimit', 'PT0S'),
                               ('DisallowStartIfOnBatteries', 'false'), ('StopIfGoingOnBatteries', 'false')]:
            self.assertEqual(root.findtext('t:Settings/t:' + setting, namespaces=ns), value)
        self.assertEqual(root.findtext('t:Settings/t:RestartOnFailure/t:Interval', namespaces=ns), 'PT1M')

    def test_failed_paper_authentication_does_not_save_credentials_or_generate_task(self):
        with patch.object(startup, 'current_sid', return_value='S-1-5-21-123'), \
                patch.object(startup, 'hidden_credentials', return_value=('key', 'secret')), \
                patch.object(startup, 'check', side_effect=RuntimeError('Paper API returned HTTP 401')), \
                patch.object(startup, 'save_credentials') as saver, patch('sys.stdout', io.StringIO()):
            self.assertEqual(startup.prepare(), 1)
        saver.assert_not_called()

    @unittest.skipUnless(startup.os.name == 'nt', 'Real DPAPI round trip requires Windows')
    def test_native_windows_dpapi_round_trip(self):
        clear = b'fixture-not-a-real-key'
        encrypted = startup.dpapi(clear)
        self.assertNotEqual(encrypted, clear)
        self.assertNotIn(clear, encrypted)
        self.assertEqual(startup.dpapi(encrypted, decrypt=True), clear)


if __name__ == '__main__':
    unittest.main()
