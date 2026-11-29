import io
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from alpaca_paper_check import PaperClient, NoRedirects, check


class PaperCheckTests(unittest.TestCase):
    def test_rejects_live_and_lookalike_hosts(self):
        for url in ['https://api.alpaca.markets/v2',
                    'https://paper-api.alpaca.markets.evil/v2',
                    'http://paper-api.alpaca.markets/v2']:
            with self.assertRaises(ValueError):
                PaperClient('test-key', 'test-secret', url)

    def test_rejects_missing_credentials(self):
        with self.assertRaises(ValueError):
            PaperClient(None, None)

    def test_rejects_arbitrary_paths(self):
        with self.assertRaises(ValueError):
            PaperClient('key', 'secret').get('//api.alpaca.markets/v2/account')

    def test_redirects_do_not_forward_credentials(self):
        self.assertIsNone(NoRedirects().redirect_request(None, None, 302, '', {}, 'https://other'))

    def test_transport_is_get_only(self):
        client = PaperClient('key', 'secret')
        response = Mock()
        response.__enter__ = Mock(return_value=io.StringIO('{}'))
        response.__exit__ = Mock(return_value=False)
        client._opener = Mock()
        client._opener.open.return_value = response
        client.get('/account')
        request = client._opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), 'GET')
        self.assertIsNone(request.data)

    def test_check_redacts_account_data(self):
        client = Mock()
        client.get.side_effect = [dict(status='ACTIVE', id='private-id', cash='100000'),
                                 dict(is_open=False, timestamp='2026-11-29T20:00:00Z'), [], []]
        result = check(client)
        self.assertEqual(result['position_count'], 0)
        self.assertNotIn('private-id', str(result))
        self.assertNotIn('100000', str(result))

    def test_http_errors_redact_body_and_secrets(self):
        client = PaperClient('private-key', 'private-secret')
        client._opener = Mock()
        client._opener.open.side_effect = HTTPError('private-url', 401, 'private-secret', {}, None)
        with self.assertRaisesRegex(RuntimeError, '^Paper API returned HTTP 401$'):
            client.get('/account')

    def test_rejects_inactive_account(self):
        client = Mock()
        client.get.side_effect = [dict(status='ACCOUNT_CLOSED'),
                                 dict(is_open=False, timestamp='2026-11-29T20:00:00Z'), [], []]
        with self.assertRaises(ValueError):
            check(client)


if __name__ == '__main__':
    unittest.main()
