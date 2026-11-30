"""One-shot paper connectivity diagnosis; hidden local prompts, GET requests only."""
from datetime import datetime, timezone
from getpass import GetPassWarning, getpass
import json
import re
import sys
import warnings

from alpaca_paper_check import PAPER_URL, PaperClient, check

RESOURCES = {'/account': 'account', '/clock': 'market_clock',
             '/positions': 'positions', '/orders?status=open&limit=500': 'open_orders'}


def safe_diagnostic(error):
    """Return fixed explanations; never forward exception text or response bodies."""
    status = None
    # Only the exact, sanitized message produced by PaperClient is accepted.
    match = re.fullmatch(r'Paper API returned HTTP ([1-5][0-9]{2})', str(error))
    if isinstance(error, RuntimeError) and match:
        status = int(match[1])
        if status == 401:
            code, message = 'AUTHENTICATION_REJECTED', (
                'The paper endpoint rejected authentication. Check that the key ID and secret '
                'are a matching, current pair from Paper Trading, pasted once without extra characters.')
        elif status == 403:
            code, message = 'ACCESS_DENIED', (
                'The paper endpoint denied access. Verify the paper account and API permissions '
                'in Alpaca; this status alone does not identify the reason.')
        elif status == 429:
            code, message = 'RATE_LIMITED', 'The paper endpoint rate-limited the request. Wait before retrying.'
        elif status >= 500:
            code, message = 'PROVIDER_ERROR', 'The paper endpoint returned a server error. Check Alpaca service status.'
        elif 300 <= status < 400:
            code, message = 'REDIRECT_REFUSED', 'A redirect was refused; credentials were not forwarded to another host.'
        else:
            code, message = 'HTTP_REJECTED', 'The paper endpoint rejected this read request.'
    elif isinstance(error, RuntimeError) and str(error) == 'Paper API network request failed':
        code, message = 'NETWORK_ERROR', (
            'The Windows process could not complete a verified HTTPS request to the paper API. '
            'This can involve DNS, TLS, a proxy, firewall or timeout; no specific cause is established.')
    elif isinstance(error, ValueError) and str(error) == 'Paper account is not ACTIVE':
        code, message = 'ACCOUNT_NOT_ACTIVE', 'The returned paper account status was not ACTIVE. Review it in Alpaca.'
    elif isinstance(error, json.JSONDecodeError):
        code, message = 'INVALID_JSON', 'The paper endpoint response could not be decoded as JSON.'
    elif isinstance(error, ValueError) and str(error) in (
            'Invalid account/clock response', 'Invalid positions/orders response', 'Missing market-clock evidence'):
        code, message = 'INVALID_RESPONSE', 'The paper response did not contain the required account or market-clock evidence.'
    elif isinstance(error, (UnicodeError, ValueError)):
        code, message = 'INPUT_OR_REQUEST_ERROR', (
            'The local input or request could not be processed. Restart the prompts and paste each paper credential once.')
    else:
        code, message = 'UNEXPECTED_ERROR', 'An unclassified local check failed. No raw exception text is exposed.'
    return dict(code=code, message=message, http_status=status)


class DiagnosticClient(PaperClient):
    resource = None

    def get(self, path):
        self.resource = RESOURCES.get(path)
        return super().get(path)


def diagnose(client):
    try:
        result = check(client)
    except Exception as error:
        return dict(ok=False, endpoint=PAPER_URL, checked_at=datetime.now(timezone.utc).isoformat(),
                    failed_resource=client.resource, **safe_diagnostic(error))
    return dict(ok=True, code='PAPER_READS_SUCCEEDED', snapshot=result)


def main():
    print('READ-ONLY PAPER DIAGNOSIS. Enter credentials only into these hidden local prompts.')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', GetPassWarning)
            key = getpass('Paper API key ID (hidden): ')
            secret = getpass('Paper API secret (hidden): ')
    except (GetPassWarning, EOFError):
        print(json.dumps(dict(ok=False, code='HIDDEN_TERMINAL_REQUIRED',
                             message='Use a local terminal that can hide input. No API request was made.')))
        return 1
    except KeyboardInterrupt:
        return 1
    if not key or not secret or any(not 33 <= ord(c) <= 126 for c in key + secret):
        print(json.dumps(dict(ok=False, code='CREDENTIAL_FORMAT',
                             message='A credential was empty or contained whitespace, a control character or non-ASCII text. '
                                     'Restart and paste each credential once. No API request was made.')))
        return 1
    result = diagnose(DiagnosticClient(key, secret))
    print(json.dumps(result, indent=2))
    print('No orders were submitted. Keys, account IDs and balances are omitted from this output.')
    return 0 if result['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
