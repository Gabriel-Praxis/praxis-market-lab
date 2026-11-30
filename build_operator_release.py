"""Build a stdlib-only Windows package and retain offline verification evidence."""
from datetime import datetime, timezone
import hashlib
import html
import io
import json
from pathlib import Path
import platform
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile

from run_operator_replay import replay

ROOT = Path(__file__).resolve().parent
MODULES = ('test_operator', 'test_operator_hardening', 'test_execution_core', 'test_windows_autostart',
           'test_paper_dashboard', 'test_paper_diagnose', 'test_alpaca_paper_check')
FILES = (
    '.gitignore',
    'operator_broker.py', 'operator_worker.py', 'operator_server.py', 'operator.html',
    'operator.css', 'operator.js', 'Operator_Preview.html', 'Operator_Preview_v2.html',
    'operator-preview-v2.js', 'operator-preview-v2.css', 'build_operator_preview.py', 'execution_core.py',
    'execution_simulator.py', 'test_operator.py', 'test_execution_core.py',
    'run_operator_replay.py', 'test_operator_hardening.py', 'build_operator_release.py', 'windows_autostart.py',
    'test_windows_autostart.py', 'alpaca_paper_check.py', 'test_alpaca_paper_check.py',
    'paper_dashboard.py', 'paper_dashboard.html', 'paper_dashboard.css', 'paper_dashboard.js',
    'test_paper_dashboard.py', 'paper_diagnose.py', 'test_paper_diagnose.py',
    'OPERATOR_SETUP.md', 'OPERATOR_METHODS.md', 'OPERATOR_V2_CHANGES.md', 'WINDOWS_AUTOSTART.md',
    'WINDOWS_PHONE_SETUP.md', 'start_operator.cmd', 'configure_operator.cmd', 'pair_phone.cmd')


def build():
    suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in MODULES)
    stream = io.StringIO()
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise RuntimeError(stream.getvalue())
    tests = dict(generated_at=datetime.now(timezone.utc).isoformat(),
                 platform=platform.system(), python=platform.python_version(),
                 tests_run=result.testsRun, passed=result.testsRun-len(result.skipped),
                 skipped=[dict(test=str(test),reason=reason) for test,reason in result.skipped],
                 failures=len(result.failures), errors=len(result.errors), modules=MODULES,
                 method='offline mocks plus real loopback HTTP; no broker or market network requests')
    (ROOT/'operator_test_results.json').write_text(json.dumps(tests,indent=2)+'\n')
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)/'replay'
        fixture = replay(folder)
        (ROOT/'operator_replay_summary.json').write_text(json.dumps(fixture,indent=2)+'\n')
        archive = ROOT/'Praxis_Paper_Operator_Windows_v2.zip'
        entries = {name:(ROOT/name).read_bytes() for name in FILES}
        entries['README.txt'] = (
            'PRAXIS PAPER OPERATOR v2\n\nStart with OPERATOR_SETUP.md.\n'
            'No package installation or admin elevation is needed for a manual run.\n'
            'Configure as your normal Windows user, not another administrator.\n'
            'The worker starts disarmed. The public preview is a fixture.\n'
            'The new software has not been verified on your PC or with your credentials.\n'
            'Keep operator_private private; preserve journals and any broker positions.\n'
            'Run configure_operator.cmd, then start_operator.cmd, then pair_phone.cmd.\n'
            'Full setup and verification boundaries are in OPERATOR_SETUP.md.\n').encode()
        entries['operator_test_results.json'] = (ROOT/'operator_test_results.json').read_bytes()
        entries['operator_test_log.txt'] = stream.getvalue().encode()
        for path in folder.rglob('*'):
            if path.is_file():
                entries['offline_replay/'+path.relative_to(folder).as_posix()] = path.read_bytes()
        manifest=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n' for name,data in sorted(entries.items()))
        entries['SHA256SUMS.txt']=manifest.encode()
        with ZipFile(archive,'w',compression=ZIP_DEFLATED) as zipped:
            for name,data in sorted(entries.items()):
                zipped.writestr('Praxis_Paper_Operator/'+name,data)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (ROOT/(archive.name+'.sha256')).write_text(digest+'  '+archive.name+'\n')
    stages=json.loads((ROOT/'operator_replay_summary.json').read_text())
    report=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Praxis · Operator build evidence</title><link rel="stylesheet" href="operator.css"></head><body><div class="shell"><header><a href="index.html">PRAXIS <span>MARKET LAB</span></a><b>BUILD EVIDENCE · 30 NOV 2026</b></header><main><p class="eyebrow">CODE BUILT / LOCAL ACTIVATION OUTSTANDING</p><h1>Stronger recovery.<br><em>Cleaner evidence.</em></h1><p class="intro">Operator v2 adds expiring controls, pause precedence, account recovery during quote outages, and a stricter learning time basis. It is packaged and tested offline. It has not been installed on your Windows PC, connected to your new market feed, or verified with an actual paper order.</p>
<div class="notice">Your earlier read-only account monitor connected. This new operator is a separate installation. No profit or continuing uptime claim is made.</div>
<section class="metrics"><article><h2>SOFTWARE CHECKS</h2><strong>{tests['passed']} passed</strong><small>{tests['tests_run']} run · {len(tests['skipped'])} native Windows skip</small></article><article><h2>REPLAY STAGES</h2><strong>{stages['stages']} passed</strong><small>Mock data and broker responses</small></article><article><h2>ACTUAL ORDERS</h2><strong>0</strong><small>One mock POST, no real requests</small></article><article><h2>DEFAULT MODE</h2><strong>Disarmed</strong><small>Local flag plus phone arming required</small></article></section>
<section class="panel"><h2>Review and install</h2><p><a href="Operator_Preview_v2.html">Open the interactive phone preview</a> · <a href="OPERATOR_SETUP.md">Read Windows and phone setup</a> · <a href="OPERATOR_METHODS.md">Inspect methods and limits</a></p><p><a href="{archive.name}" download>Download the complete Windows operator package</a> ({archive.stat().st_size:,} bytes)</p><p class="fine">Archive SHA-256:<br><code>{digest}</code></p><p><a href="operator_test_results.json">Structured test evidence</a> · <a href="operator_replay_summary.json">Replay source hashes</a> · <a href="https://github.com/Gabriel-Praxis/praxis-market-lab">Source and history</a></p></section>
<section class="panel"><h2>Implemented boundaries</h2><div class="table-wrap"><table><thead><tr><th>Area</th><th>Behavior</th></tr></thead><tbody><tr><td>Paper execution</td><td>Fixed paper host; limit DAY orders; whole shares; no automatic resend.</td></tr><tr><td>Data</td><td>Explicit IEX; completed-session calendar checks; no silent feed switch.</td></tr><tr><td>Schedules</td><td>Daily, weekly, monthly, quarterly, yearly and two-year checks; one execution profile.</td></tr><tr><td>Day trading</td><td>Opening-range observations only; no intraday execution or exit engine.</td></tr><tr><td>Feedback</td><td>Strictly future-session labels; frozen observation dates; audited weight updates; no execution-policy promotion.</td></tr><tr><td>Phone</td><td>Private token pairing; expiring controls; pause precedence; redacted status download.</td></tr><tr><td>Restart</td><td>Current-user encrypted setup and boot XML prepared; parent-approved registration and reboot test still needed.</td></tr><tr><td>News / OSINT</td><td>Existing offline research; no continuous news-feed trader.</td></tr></tbody></table></div></section>
<section class="panel"><h2>What the replay established</h2><p>The fixture first collects shadow observations with zero submissions. One mock order is accepted while its response is lost. Lookup recovers the same order during a quote-feed outage without resending. A partial fill survives cancellation of the remainder; restart disarms the worker and preserves the review latch. An authentication failure revokes the connection without exposing credentials.</p><p class="fine">The test suite uses {html.escape(tests['platform'])} and Python {html.escape(tests['python'])}. Its one skip is native DPAPI. These checks do not establish real broker fills, Windows startup recovery, or a profitable edge.</p></section>
<section class="panel"><h2>The remaining local verification</h2><ol><li>Configure under your actual Windows user and pass real paper/data reads.</li><li>Pair the phone and verify fresh shadow observations.</li><li>Review the dedicated paper-account limits and explicitly enable a bounded paper experiment.</li><li>With parent/administrator approval, register the task under your user and verify access after reboot before login.</li></ol><p><a href="OPERATOR_V2_CHANGES.md">Read the v2 changes and upgrade boundaries</a> · <a href="Operator_Build_Report_v1.html">Archived v1 report</a><br>No account keys or Windows passwords belong in GitHub, this report, or chat. The preview cannot control Windows or the broker.</p></section>
<section class="panel"><h2>Profit expectations</h2><p>No defensible positive estimate. The earlier adaptive learner underperformed its fixed control, and the intraday pilot lost under every original asset/cost case. Software reliability is necessary for testing; it does not supply a market edge.</p><p><a href="Execution_Foundation_Report.html">Earlier execution foundation</a> · <a href="Horizon_Research_Report.html">Horizon research</a> · <a href="Guidance_Research_Report.html">Guidance and OSINT pilot</a></p></section>
</main><footer>PRAXIS MARKET LAB <span>Generated {html.escape(tests['generated_at'])} · Offline verification only</span></footer></div></body></html>'''
    (ROOT/'Operator_Build_Report.html').write_text(report)
    print(json.dumps(dict(package=archive.name,bytes=archive.stat().st_size,sha256=digest,tests=tests['tests_run'],passed=tests['passed'],skipped=len(tests['skipped']),replay_stages=stages['stages']),indent=2))


if __name__=='__main__':build()
