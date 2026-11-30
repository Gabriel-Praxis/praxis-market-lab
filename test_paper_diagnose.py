import io
import json
import unittest
from unittest.mock import Mock, patch

import paper_diagnose as diag


class PaperDiagnosticTests(unittest.TestCase):
    def test_http_failures_have_safe_distinct_categories(self):
        for status, code in [(401, 'AUTHENTICATION_REJECTED'), (403, 'ACCESS_DENIED'),
                             (429, 'RATE_LIMITED'), (503, 'PROVIDER_ERROR'),
                             (302, 'REDIRECT_REFUSED'), (404, 'HTTP_REJECTED')]:
            result = diag.safe_diagnostic(RuntimeError(f'Paper API returned HTTP {status}'))
            self.assertEqual(result['http_status'], status)
            self.assertEqual(result['code'], code)

    def test_arbitrary_exception_text_cannot_escape_via_diagnostic(self):
        for error in [RuntimeError('private-key private-secret'),
                      RuntimeError('Paper API returned HTTP 401 private-secret'),
                      ValueError('Invalid header value private-secret'),
                      json.JSONDecodeError('private-secret', 'private-key', 0)]:
            result = json.dumps(diag.safe_diagnostic(error))
            self.assertNotIn('private-key', result)
            self.assertNotIn('private-secret', result)

    def test_network_account_and_schema_errors_are_distinct(self):
        for error, expected in [(RuntimeError('Paper API network request failed'), 'NETWORK_ERROR'),
                                (ValueError('Paper account is not ACTIVE'), 'ACCOUNT_NOT_ACTIVE'),
                                (ValueError('Missing market-clock evidence'), 'INVALID_RESPONSE')]:
            self.assertEqual(diag.safe_diagnostic(error)['code'], expected)

    def test_failure_preserves_only_whitelisted_resource_and_category(self):
        client = diag.DiagnosticClient('key', 'secret')
        with patch.object(diag.PaperClient, 'get', side_effect=RuntimeError('Paper API returned HTTP 401')):
            result = diag.diagnose(client)
        self.assertFalse(result['ok'])
        self.assertEqual(result['failed_resource'], 'account')
        self.assertEqual(result['code'], 'AUTHENTICATION_REJECTED')

    def test_success_uses_existing_safe_summary_and_fixed_read_resources(self):
        client = diag.DiagnosticClient('key', 'secret')
        with patch.object(diag.PaperClient, 'get', side_effect=[
                dict(status='ACTIVE', id='private-account', cash='private-balance'),
                dict(is_open=False, timestamp='2026-11-29T20:00:00Z'), [], []]) as getter:
            result = diag.diagnose(client)
        self.assertTrue(result['ok'])
        self.assertEqual([call.args[0] for call in getter.call_args_list], list(diag.RESOURCES))
        self.assertNotIn('private-account', json.dumps(result))
        self.assertNotIn('private-balance', json.dumps(result))

    def test_invalid_hidden_input_makes_no_api_request(self):
        for key, secret in [('key ', 'secret'), ('key', 'secret\x16'), ('', 'secret'), ('key', '\u2603')]:
            output = io.StringIO()
            with patch.object(diag, 'getpass', side_effect=[key, secret]), \
                    patch.object(diag, 'DiagnosticClient') as client, patch('sys.stdout', output):
                self.assertEqual(diag.main(), 1)
            client.assert_not_called()
            self.assertIn('CREDENTIAL_FORMAT', output.getvalue())

    def test_hidden_terminal_failure_does_not_fall_back_to_visible_input(self):
        with patch.object(diag, 'getpass', side_effect=diag.GetPassWarning('cannot hide private-secret')), \
                patch.object(diag, 'DiagnosticClient') as client, patch('sys.stdout', io.StringIO()) as output:
            self.assertEqual(diag.main(), 1)
        client.assert_not_called()
        self.assertNotIn('private-secret', output.getvalue())


if __name__ == '__main__':
    unittest.main()
