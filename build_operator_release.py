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
from run_research_replay import replay as research_replay

ROOT = Path(__file__).resolve().parent
MODULES = ('test_operator', 'test_operator_hardening', 'test_trial_scorecard', 'test_news_research',
           'test_execution_core', 'test_windows_autostart',
           'test_paper_dashboard', 'test_paper_diagnose', 'test_alpaca_paper_check')
FILES = (
    '.gitignore',
    'operator_broker.py', 'operator_worker.py', 'operator_server.py', 'operator.html',
    'operator.css', 'operator.js', 'Operator_Preview.html', 'Operator_Preview_v3.html',
    'operator-preview-v3.js', 'operator-preview-v3.css', 'build_operator_preview.py', 'execution_core.py',
    'trial_scorecard.py', 'research_news.py', 'collect_public_news.py', 'PAPER_COMPARISON_PLAN_V1.json',
    'test_trial_scorecard.py', 'test_news_research.py', 'run_research_replay.py',
    'execution_simulator.py', 'test_operator.py', 'test_execution_core.py',
    'run_operator_replay.py', 'test_operator_hardening.py', 'build_operator_release.py', 'windows_autostart.py',
    'test_windows_autostart.py', 'alpaca_paper_check.py', 'test_alpaca_paper_check.py',
    'paper_dashboard.py', 'paper_dashboard.html', 'paper_dashboard.css', 'paper_dashboard.js',
    'test_paper_dashboard.py', 'paper_diagnose.py', 'test_paper_diagnose.py',
    'OPERATOR_SETUP.md', 'OPERATOR_METHODS.md', 'OPERATOR_V2_CHANGES.md', 'OPERATOR_V3_CHANGES.md',
    'News_Brief_Snapshot_v3.html', 'news_source_snapshot_v3.json', 'WINDOWS_AUTOSTART.md',
    'WINDOWS_PHONE_SETUP.md', 'start_operator.cmd', 'configure_operator.cmd', 'pair_phone.cmd')


def build():
    archive = ROOT/'Praxis_Paper_Operator_Windows_v3.zip'
    if archive.exists():
        raise RuntimeError('Refusing to overwrite a release archive. Choose a new release version.')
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
        research_folder=Path(temp)/'research'
        research=research_replay(research_folder)
        (ROOT/'research_replay_summary_v3.json').write_text(json.dumps(research,indent=2)+'\n')
        entries = {name:(ROOT/name).read_bytes() for name in FILES}
        entries['README.txt'] = (
            'PRAXIS PAPER OPERATOR v3\n\nStart with OPERATOR_SETUP.md and OPERATOR_V3_CHANGES.md.\n'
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
        for path in research_folder.rglob('*'):
            if path.is_file():
                entries['research_replay/'+path.relative_to(research_folder).as_posix()] = path.read_bytes()
        manifest=''.join(hashlib.sha256(data).hexdigest()+'  '+name+'\n' for name,data in sorted(entries.items()))
        entries['SHA256SUMS.txt']=manifest.encode()
        with ZipFile(archive,'w',compression=ZIP_DEFLATED) as zipped:
            for name,data in sorted(entries.items()):
                zipped.writestr('Praxis_Paper_Operator/'+name,data)
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (ROOT/(archive.name+'.sha256')).write_text(digest+'  '+archive.name+'\n')
    stages=json.loads((ROOT/'operator_replay_summary.json').read_text())
    news=json.loads((ROOT/'news_source_snapshot_v3.json').read_text())
    report=f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Praxis · Operator v3 build evidence</title><link rel="stylesheet" href="operator-preview-v3.css"></head><body><div class="shell"><header><a href="index.html">PRAXIS <span>MARKET LAB</span></a><b>OPERATOR V3 · 30 NOV 2026</b></header><main><p class="eyebrow">ACCOUNTING / FROZEN COMPARISONS / PUBLIC NEWS</p><h1>Measure first.<br><em>Keep the controls.</em></h1><p class="intro">V3 adds a private paper-fill scorecard, prospective shadow comparisons and a timestamped official-source news journal. The public-news brief can run on GitHub while Windows is off. The private trading worker still needs installation on your computer.</p>
<div class="notice">Your previous read-only monitor connected. This new operator has not been installed on your PC or tested with an actual broker order. No profitable edge is established.</div>
<section class="metrics"><article><h2>LOCAL CHECKS</h2><strong>{tests['passed']} passed</strong><small>{tests['tests_run']} run · {len(tests['skipped'])} native Windows skip on Linux</small></article><article><h2>MODEL BOOKS</h2><strong>216</strong><small>Overlapping comparisons, not independent experiments</small></article><article><h2>PUBLIC NEWS SOURCES</h2><strong>2 read</strong><small>Federal Reserve and BEA · dated retrieval</small></article><article><h2>ACTUAL ORDERS</h2><strong>0</strong><small>Fixtures do not submit broker requests</small></article></section>
<section class="panel"><h2>Open it from your phone</h2><p><a href="Operator_Preview_v3.html">Interactive v3 preview</a> · <a href="https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/news-research.yml">Latest scheduled public-news brief</a> · <a href="News_Brief_Snapshot_v3.html">Dated source snapshot</a></p><p>Open a completed news run to read its summary and download its public observation artifact. Each run is a separate snapshot, with seven-day artifact retention. Schedules may be delayed or dropped; they have no broker access. The static preview remains an explicit invented fixture.</p><p class="fine">Saved source check: {html.escape(news['checked_at'])}. Both official feeds returned usable records. This retrieval does not establish subsequent source availability or a price prediction.</p></section>
<section class="panel"><h2>Three different kinds of evidence</h2><div class="table-wrap"><table><thead><tr><th>Record</th><th>Measures</th><th>Boundary</th></tr></thead><tbody><tr><td>Private paper journal</td><td>Own-fill gross P&amp;L, fresh bid marks, sampled drawdown, turnover and decision-price shortfall.</td><td>Actual fees, cash-flow-adjusted returns and arrival-price slippage are unverified. Raw broker equity is not a return.</td></tr><tr><td>Frozen shadow books</td><td>Fixed trend, adaptive challenger, buy-and-hold and cash, on matching symbols, schedules and cost cases.</td><td>Modeled actions wait for a subsequently observed quote. No enrollment by publishing, backfilled missed fills or automatic promotion.</td></tr><tr><td>News observation journal</td><td>Separate publication, first receipt and revision-observation times, source hashes and topic tags.</td><td>Two official macro feeds, no surprise model, issuer-complete coverage or news trade signal.</td></tr></tbody></table></div></section>
<section class="panel"><h2>The frozen experiment</h2><p>SPY, QQQ and IWM; daily, weekly, monthly, quarterly, yearly and two-calendar-year schedules; $1,000 initial model capital and a $900 allocation budget. The primary cost is 5 bps per side plus the observed spread, with 10 and 25 bps retained as sensitivity cases. The challenger uses only weights known when the decision was recorded.</p><p>Sixty observed market dates and five scheduled active-policy decisions are minimum descriptive gates. They do not establish full-session coverage or statistical significance. Gaps, skips and drawdown require review. Long schedules require actual future years. Every result is retained.</p><p><a href="PAPER_COMPARISON_PLAN_V1.json">Frozen plan</a> · <a href="OPERATOR_V3_CHANGES.md">Complete v3 methods and upgrade boundaries</a></p></section>
<section class="panel"><h2>Download and reproduce</h2><p><a href="{archive.name}" download>Complete Windows v3 package</a> ({archive.stat().st_size:,} bytes) · <a href="OPERATOR_SETUP.md">Windows and phone setup</a></p><p class="fine">SHA-256:<br><code>{digest}</code></p><p><a href="operator_test_results.json">Structured local checks</a> · <a href="operator_replay_summary.json">Six-stage operator replay</a> · <a href="research_replay_summary_v3.json">Five-stage research replay</a> · <a href="news_source_snapshot_v3.json">Actual public-source observation</a></p><p>The package includes all source, regression tests, offline SQLite fixtures and a per-file hash manifest. The operator replay recovers one lost mock submission without resending, handles a quote outage, preserves a partial fill and disarms on restart. The research replay verifies {research['books']} model books, next-quote actions, independent cost cases, accounting, restart persistence and observed news revisions.</p><p><a href="https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/operator-checks.yml">Native Windows and Linux CI results</a> · <a href="https://github.com/Gabriel-Praxis/praxis-market-lab">Source and commit history</a></p><p class="fine">Local evidence: {html.escape(tests['platform'])}, Python {html.escape(tests['python'])}. The Linux DPAPI skip is reported rather than counted as a pass. Native Windows CI does not prove this user's encrypted configuration, account access or reboot recovery.</p></section>
<section class="panel"><h2>What still needs the computer</h2><ol><li>Install under the normal Windows user and pass actual paper-account and IEX data reads.</li><li>Pair the phone and verify fresh shadow observations and the independent news journal.</li><li>Review the virtual-money limits before enabling the local capability and deliberate phone arming.</li><li>Have a parent/administrator register the boot task under the correct user, then verify access after reboot before login.</li></ol><p>Boot recovery is not verified. Parental restrictions are not bypassed. No API keys, tokens or Windows passwords belong in chat, GitHub or the public preview.</p></section>
<section class="panel"><h2>Profit expectations</h2><p>No defensible positive estimate. The historical adaptive learner underperformed its fixed control in 72 of 84 original matched cases, and the intraday pilot lost in all nine original asset/cost cases. A better measuring system does not supply a market edge.</p><p><a href="Operator_Build_Report_v2.html">Archived v2 report</a> · <a href="Operator_Build_Report_v1.html">Archived v1 report</a> · <a href="Execution_Foundation_Report.html">Execution foundation</a> · <a href="Horizon_Research_Report.html">Horizon research</a> · <a href="Guidance_Research_Report.html">Guidance and OSINT pilot</a></p></section>
</main><footer>PRAXIS MARKET LAB <span>Generated {html.escape(tests['generated_at'])} · Local activation outstanding</span></footer></div></body></html>'''
    (ROOT/'Operator_Build_Report.html').write_text(report)
    print(json.dumps(dict(package=archive.name,bytes=archive.stat().st_size,sha256=digest,tests=tests['tests_run'],passed=tests['passed'],skipped=len(tests['skipped']),replay_stages=stages['stages'],research_stages=research['observation_stages']),indent=2))


if __name__=='__main__':build()
