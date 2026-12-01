"""Package the v3.1 setup fix without overwriting any previous release."""
from datetime import datetime,timezone
import hashlib
import io
import json
from pathlib import Path
import platform
import tempfile
import unittest
from zipfile import ZipFile,ZIP_DEFLATED

from build_operator_release import FILES,MODULES
from run_operator_replay import replay
from run_research_replay import replay as research_replay

ROOT=Path(__file__).resolve().parent


def build():
    archive=ROOT/'Praxis_Paper_Operator_Windows_v3_1.zip'
    if archive.exists():raise RuntimeError('Refusing to overwrite a release archive.')
    modules=('test_operator_setup',)+MODULES
    suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(name) for name in modules)
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    if not result.wasSuccessful():raise RuntimeError(stream.getvalue())
    evidence=dict(release='v3.1',generated_at=datetime.now(timezone.utc).isoformat(),
                  platform=platform.system(),python=platform.python_version(),tests_run=result.testsRun,
                  passed=result.testsRun-len(result.skipped),
                  skipped=[dict(test=str(test),reason=reason) for test,reason in result.skipped],
                  failures=len(result.failures),errors=len(result.errors),modules=modules,
                  actual_broker_requests=0,orders_submitted=0,
                  method='Offline mocks and real loopback HTTP. Native DPAPI skipped explicitly on Linux.')
    (ROOT/'operator_setup_test_results_v3_1.json').write_text(json.dumps(evidence,indent=2)+'\n',encoding='utf-8')
    entries={name:(ROOT/name).read_bytes() for name in FILES}
    for name in ('test_operator_setup.py','OPERATOR_SETUP_FIX_V3_1.md','build_operator_setup_fix.py'):
        entries[name]=(ROOT/name).read_bytes()
    entries['README.txt']=(
        'PRAXIS PAPER OPERATOR v3.1\n\nRead OPERATOR_SETUP.md and OPERATOR_SETUP_FIX_V3_1.md.\n'
        'Setup verifies paper account reads without requiring executable quotes.\n'
        'The worker still requires valid data before orders. It starts DISARMED.\n'
        'Use the original normal Windows user. Preserve all private state.\n'
        'No orders, user-PC deployment or reboot recovery are established by software tests.\n'
        'Reproduce this release with build_operator_setup_fix.py.\n').encode()
    entries['operator_test_results.json']=json.dumps(evidence,indent=2).encode()
    entries['operator_test_log.txt']=stream.getvalue().encode()
    with tempfile.TemporaryDirectory() as temp:
        folder=Path(temp)/'operator';operator=replay(folder)
        research_folder=Path(temp)/'research';research=research_replay(research_folder)
        for prefix,path in (('offline_replay',folder),('research_replay',research_folder)):
            for file in path.rglob('*'):
                if file.is_file():entries[prefix+'/'+file.relative_to(path).as_posix()]=file.read_bytes()
        (ROOT/'operator_setup_replay_v3_1.json').write_text(json.dumps(operator,indent=2)+'\n',encoding='utf-8')
        (ROOT/'research_setup_replay_v3_1.json').write_text(json.dumps(research,indent=2)+'\n',encoding='utf-8')
    entries['SHA256SUMS.txt']=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n' for name,data in sorted(entries.items())).encode()
    with ZipFile(archive,'w',compression=ZIP_DEFLATED) as zipped:
        for name,data in sorted(entries.items()):zipped.writestr('Praxis_Paper_Operator/'+name,data)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (ROOT/(archive.name+'.sha256')).write_text(digest+'  '+archive.name+'\n',encoding='utf-8')
    module=(ROOT/'operator_server.py').read_bytes()
    (ROOT/'operator_server_v3_1.py').write_bytes(module)
    module_hash=hashlib.sha256(module).hexdigest()
    (ROOT/'operator_server_v3_1.py.sha256').write_text(module_hash+'  operator_server_v3_1.py\n',encoding='utf-8')
    report=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Praxis · v3.1 setup repair</title><link rel="stylesheet" href="operator-preview-v3.css"></head><body><div class="shell"><header><a href="index.html">PRAXIS MARKET LAB</a><b>SETUP FIX · V3.1</b></header><main><h1>Open the monitor.<br><em>Keep the quote guard.</em></h1><p class="intro">V3 incorrectly required an acceptable live quote before saving valid paper credentials. V3.1 separates account setup from the worker's market-data checks. Invalid quotes still prevent orders.</p><section class="metrics"><article><h2>LOCAL CHECKS</h2><strong>{evidence['passed']} passed</strong><small>{evidence['tests_run']} run · {len(evidence['skipped'])} Windows-only skip</small></article><article><h2>ACTUAL ORDERS</h2><strong>0</strong><small>Offline fixtures only</small></article></section><section class="panel"><h2>Update your existing installation</h2><p><a href="operator_server_v3_1.py" download>Corrected server module</a> · <a href="OPERATOR_SETUP_FIX_V3_1.md">Fix and update instructions</a></p><p class="fine">Module SHA-256:<br><code>{module_hash}</code></p><p>Stop the program, retain the old module and all private configuration/journals, then replace operator_server.py with the verified module. Configure under the original normal Windows user and start with --run. No administrator elevation is needed for this manual setup.</p></section><section class="panel"><h2>Full package and verification</h2><p><a href="{archive.name}" download>Complete v3.1 Windows package</a> · <a href="OPERATOR_SETUP.md">Windows and phone setup</a></p><p class="fine">Archive SHA-256:<br><code>{digest}</code></p><p><a href="operator_setup_test_results_v3_1.json">Local software evidence</a> · <a href="operator_setup_replay_v3_1.json">Operator replay</a> · <a href="research_setup_replay_v3_1.json">Research replay</a> · <a href="https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/operator-checks.yml">Native Windows and Linux CI</a></p><p>The package includes all source, tests, two offline fixtures and per-file hashes. Native Windows DPAPI is separate from the Linux skip; inspect the linked CI run for its outcome.</p></section><section class="panel"><h2>What remains unchanged</h2><p>Fixed paper host, IEX feed, quote freshness/spread checks, order limits, strategy rules, restart disarming and deliberate phone arming. A failed quote check can appear on the dashboard while orders stay disabled. Quote failure is not resolved by opening the page.</p><p>Boot recovery and an actual broker order still need separate verification. No profitable edge is established. <a href="Operator_Build_Report_v3.html">Archived v3 build report</a> · <a href="Operator_Preview_v3.html">Explicit demo preview</a></p></section></main><footer>PRAXIS MARKET LAB <span>Generated {evidence['generated_at']} · User-PC activation remains separate</span></footer></div></body></html>'''
    (ROOT/'Operator_Setup_Fix_v3_1.html').write_text(report,encoding='utf-8')
    print(json.dumps(dict(package=archive.name,sha256=digest,module_sha256=module_hash,
                          tests=evidence['tests_run'],passed=evidence['passed'],skipped=len(result.skipped)),indent=2))


if __name__=='__main__':build()
