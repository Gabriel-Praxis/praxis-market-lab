"""Prepare an encrypted Windows paper monitor and an importable boot task.

Task registration and its Windows account password are handled by Windows
Task Scheduler. This program never requests the Windows account password.
"""
import argparse
import csv
import ctypes
from ctypes import wintypes
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

from alpaca_paper_check import PAPER_URL, PaperClient, check
from paper_dashboard import Monitor, hidden_credentials, make_server
from paper_diagnose import safe_diagnostic

ROOT = Path(__file__).resolve().parent
PRIVATE = ROOT / 'paper_private'
SECRET_FILE = PRIVATE / 'paper_credentials.dpapi'
TASK_FILE = PRIVATE / 'Praxis_Paper_Monitor_Boot.xml'
NS = 'http://schemas.microsoft.com/windows/2004/02/mit/task'
TASK_NAME = 'Praxis Paper Monitor'


class SetupError(RuntimeError):
    pass


def credential_bytes(key, secret):
    if (not isinstance(key, str) or not isinstance(secret, str) or not key or not secret
            or any(not 33 <= ord(c) <= 126 for c in key + secret)):
        raise SetupError('Paper credentials must be nonempty printable ASCII without whitespace.')
    return json.dumps(dict(version=1, endpoint=PAPER_URL, key=key, secret=secret)).encode('utf-8')


def dpapi(data, decrypt=False):
    """Current-user scope, UI forbidden; no machine-wide decryption flag."""
    if os.name != 'nt':
        raise SetupError('Credential protection requires Windows.')
    if not isinstance(data, bytes) or not 0 < len(data) <= 65536:
        raise SetupError('Invalid credential buffer size.')

    class Blob(ctypes.Structure):
        _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_ubyte))]

    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    function = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    function.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p,
                         ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p,
                         wintypes.DWORD, ctypes.POINTER(Blob)]
    function.restype = wintypes.BOOL
    source_buffer = ctypes.create_string_buffer(data)
    source = Blob(len(data), ctypes.cast(source_buffer, ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    try:
        # CRYPTPROTECT_UI_FORBIDDEN = 1; LOCAL_MACHINE (4) is deliberately absent.
        if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
            raise SetupError('Windows credential protection failed; use the same Windows user and computer.')
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        ctypes.memset(source_buffer, 0, ctypes.sizeof(source_buffer))
        if target.pbData:
            ctypes.memset(target.pbData, 0, target.cbData)
            kernel.LocalFree(ctypes.cast(target.pbData, ctypes.c_void_p))


def save_credentials(path, key, secret, protector=dpapi):
    # Only encrypted bytes ever reach the filesystem, including the temporary file.
    encrypted = protector(credential_bytes(key, secret))
    if not isinstance(encrypted, bytes) or not encrypted:
        raise SetupError('Credential protection did not return an encrypted buffer.')
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name('.paper-credential-' + uuid.uuid4().hex + '.tmp')
    try:
        with temp.open('xb') as file:
            file.write(encrypted)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def load_credentials(path, unprotector=None):
    unprotector = unprotector or (lambda data: dpapi(data, decrypt=True))
    try:
        path = Path(path)
        if not 0 < path.stat().st_size <= 65536:
            raise SetupError('Invalid encrypted credential file size.')
        record = json.loads(unprotector(path.read_bytes()))
        if (not isinstance(record, dict) or record.get('version') != 1
                or record.get('endpoint') != PAPER_URL):
            raise ValueError('Invalid record')
        credential_bytes(record.get('key'), record.get('secret'))
        return record['key'], record['secret']
    except Exception:
        raise SetupError('Cannot load the protected paper credentials. Run preparation again as the original Windows user.') from None


def current_sid():
    result = subprocess.run(['whoami.exe', '/user', '/fo', 'csv', '/nh'],
                            capture_output=True, text=True, check=True)
    rows = [row for row in csv.reader(io.StringIO(result.stdout)) if row and any(field.strip() for field in row)]
    if len(rows) != 1 or len(rows[0]) != 2 or not rows[0][1].startswith('S-1-'):
        raise SetupError('Unable to identify the current Windows user.')
    return rows[0][1]


def task_xml(python_path, script_path, user_sid):
    if not user_sid.startswith('S-1-'):
        raise SetupError('A Windows user SID is required.')
    ET.register_namespace('', NS)
    def element(parent, name, text=None, **attrs):
        node = ET.SubElement(parent, '{' + NS + '}' + name, attrs)
        if text is not None:
            node.text = text
        return node
    task = ET.Element('{' + NS + '}Task', {'version': '1.2'})
    info = element(task, 'RegistrationInfo')
    element(info, 'Description', 'Read-only Praxis paper monitor. Uses current-user DPAPI credentials. No trading orders.')
    triggers = element(task, 'Triggers')
    boot = element(triggers, 'BootTrigger')
    element(boot, 'Enabled', 'true')
    element(boot, 'Delay', 'PT45S')
    principals = element(task, 'Principals')
    principal = element(principals, 'Principal', id='MonitorUser')
    element(principal, 'UserId', user_sid)
    element(principal, 'LogonType', 'Password')
    element(principal, 'RunLevel', 'LeastPrivilege')
    settings = element(task, 'Settings')
    for name, value in [('MultipleInstancesPolicy', 'IgnoreNew'),
                        ('DisallowStartIfOnBatteries', 'false'),
                        ('StopIfGoingOnBatteries', 'false'),
                        ('AllowHardTerminate', 'true'), ('StartWhenAvailable', 'true'),
                        ('RunOnlyIfNetworkAvailable', 'false'), ('Enabled', 'true'),
                        ('Hidden', 'false'), ('RunOnlyIfIdle', 'false'),
                        ('WakeToRun', 'false'), ('ExecutionTimeLimit', 'PT0S'), ('Priority', '7')]:
        element(settings, name, value)
    restart = element(settings, 'RestartOnFailure')
    element(restart, 'Interval', 'PT1M')
    element(restart, 'Count', '999')
    actions = element(task, 'Actions', Context='MonitorUser')
    action = element(actions, 'Exec')
    element(action, 'Command', str(python_path))
    element(action, 'Arguments', subprocess.list2cmdline([str(script_path), '--run']))
    element(action, 'WorkingDirectory', str(Path(script_path).parent))
    return ET.tostring(task, encoding='utf-16', xml_declaration=True)


def prepare():
    # Check ownership early; credentials must be protected by the eventual task user.
    sid = current_sid()
    print('This saves paper API credentials using Windows current-user encryption.')
    print('Task Scheduler will separately request your Windows account password when you import the task.')
    key, secret = hidden_credentials()
    credential_bytes(key, secret)
    try:
        check(PaperClient(key, secret))
    except Exception as error:
        print(json.dumps(safe_diagnostic(error), indent=2))
        print('No credentials were saved because the paper connection check failed.')
        return 1
    save_credentials(SECRET_FILE, key, secret)
    # Verify the real local DPAPI round trip before preparing an automatic launcher.
    if load_credentials(SECRET_FILE) != (key, secret):
        raise SetupError('Credential round-trip check failed.')
    TASK_FILE.write_bytes(task_xml(Path(sys.executable).resolve(), Path(__file__).resolve(), sid))
    print('Paper connection and local encryption/decryption succeeded.')
    print('Task XML prepared, NOT registered or started:')
    print(str(TASK_FILE))
    print('Open Task Scheduler > Import Task, select that XML, review it, then save.')
    print('Use Run whether user is logged on or not; keep Do not store password unchecked.')
    print('Enter the Windows account password only into the native Windows dialog, not this program or chat.')
    print('See WINDOWS_AUTOSTART.md for Tailscale unattended mode and the required reboot test.')
    return 0


def run_monitor():
    key, secret = load_credentials(SECRET_FILE)
    monitor = Monitor(PaperClient(key, secret))
    try:
        server = make_server(monitor)
    except OSError:
        # Keep failure nonzero so Task Scheduler can retry when the port becomes free.
        print('Monitor did not start; local port 8765 may already be in use.', file=sys.stderr)
        return 2
    monitor.start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        monitor.stop()
        server.server_close()
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--prepare', action='store_true')
    action.add_argument('--run', action='store_true')
    args = parser.parse_args(argv)
    if os.name != 'nt':
        print('This setup requires Windows; no credentials were requested.', file=sys.stderr)
        return 1
    try:
        return prepare() if args.prepare else run_monitor()
    except KeyboardInterrupt:
        return 1
    except Exception:
        # A task can write sanitized diagnostics to its history; never reflect secret data.
        print('Startup setup failed. Check the Windows user, protected file, folder permissions '
              'and task configuration locally. No raw exception is displayed.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
