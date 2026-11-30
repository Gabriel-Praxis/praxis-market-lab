"""Run deterministic execution fault fixtures; no credentials or broker requests."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import html
import json
from pathlib import Path

from execution_core import Engine, Intent, stamp
from execution_simulator import SimBroker


def campaign(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    cases = []
    names = ['restart_and_partial_fills','accepted_response_lost','crash_before_acceptance',
             'oversized_order','stale_quote','short_sale','paused_worker','invalid_fill_price']
    for name in names:
        clock = [datetime(2026, 1, 2, 15, 0, tzinfo=timezone.utc)]
        now = lambda: clock[0]
        broker = SimBroker(now)
        engine = Engine(out/(name+'.sqlite'), broker, now=now)
        intent = Intent('fixture', name, 'SPY', 'buy', 2, '100', stamp(now()))
        try:
            expected_submits, expected_pause = 1, False
            if name == 'restart_and_partial_fills':
                engine.process(intent)
                engine.close()
                engine = Engine(out/(name+'.sqlite'), broker, now=now)
                engine.process(intent)
                broker.fill(intent.client_id, '0.5')
                engine.reconcile(intent.client_id)
                engine.reconcile(intent.client_id)
                broker.fill(intent.client_id, '2')
                result = engine.reconcile(intent.client_id)
                expected_state, expected_reason = 'FILLED', None
            elif name == 'accepted_response_lost':
                broker.fault = 'timeout_after_accept'
                engine.process(intent)
                engine.close()
                engine = Engine(out/(name+'.sqlite'), broker, now=now)
                result = engine.process(intent)
                expected_state, expected_reason = 'OPEN', None
            elif name == 'crash_before_acceptance':
                broker.fault = 'crash_before_accept'
                try:
                    engine.process(intent)
                except SystemExit:
                    pass
                engine.close()
                engine = Engine(out/(name+'.sqlite'), broker, now=now)
                result = engine.process(intent)
                engine.process(intent)
                expected_state, expected_reason = 'UNKNOWN', 'MANUAL_REVIEW_REQUIRED'
            elif name == 'invalid_fill_price':
                engine.process(intent)
                broker.fill(intent.client_id, '2', '101')
                result = engine.reconcile(intent.client_id)
                expected_state, expected_reason, expected_pause = 'OPEN', None, True
            else:
                expected_submits = 0
                if name == 'oversized_order':
                    intent = Intent('fixture', name, 'SPY', 'buy', 11, '100', stamp(now()))
                    expected_reason = 'ORDER_LIMIT'
                elif name == 'stale_quote':
                    clock[0] += timedelta(seconds=61)
                    intent = Intent('fixture', name, 'SPY', 'buy', 2, '100', stamp(now()))
                    expected_reason = 'STALE_OR_INVALID_QUOTE'
                elif name == 'short_sale':
                    intent = Intent('fixture', name, 'SPY', 'sell', 2, '100', stamp(now()))
                    expected_reason = 'SHORT_SALE_BLOCKED'
                else:
                    engine.pause()
                    expected_reason = 'PAUSED'
                    expected_pause = True
                result = engine.process(intent)
                expected_state = 'BLOCKED'
            journal = engine.summary()
            (out/(name+'.json')).write_text(json.dumps(journal, indent=2)+'\n')
            passed = ((result['state'], result['reason'], broker.submit_calls, journal['paused']) ==
                      (expected_state, expected_reason, expected_submits, expected_pause))
            cases.append(dict(case=name, passed=passed, state=result['state'], reason=result['reason'],
                              simulated_submission_attempts=broker.submit_calls, paused=journal['paused'],
                              intent_count=len(journal['intents']), event_count=len(journal['events']),
                              ledger=name+'.sqlite', audit=name+'.json'))
        finally:
            engine.close()
    source = Path(__file__).resolve().parent
    report = dict(status='OFFLINE ENGINEERING FIXTURES; no market data, credentials or broker orders',
                  generated_at=datetime.now(timezone.utc).isoformat(),
                  fixture_clock='Synthetic 2026-01-02 UTC clock; not actual observation times',
                  fixture_prices='All symbols use artificial $100 marks; no realistic fill or profitability claim',
                  case_count=len(cases), passed=sum(c['passed'] for c in cases), cases=cases,
                  source_sha256={name:hashlib.sha256((source/name).read_bytes()).hexdigest()
                                 for name in ['execution_core.py','execution_simulator.py','run_execution_demo.py','test_execution_core.py']})
    (out/'execution_demo_results.json').write_text(json.dumps(report, indent=2)+'\n')
    rows = ''.join('<tr><td>'+html.escape(c['case'].replace('_',' '))+'</td><td>'+c['state']+
                   '</td><td>'+html.escape(c['reason'] or ('MANUAL REVIEW: PAUSED' if c['paused'] else '—'))+
                   '</td><td>'+str(c['simulated_submission_attempts'])+'</td><td>'+('PASS' if c['passed'] else 'FAIL')+'</td></tr>'
                   for c in cases)
    details = ''.join('<details><summary>'+html.escape(c['case'].replace('_',' '))+' — '+str(c['event_count'])+
                      ' journal entries</summary><pre>'+html.escape((out/c['audit']).read_text())+'</pre></details>' for c in cases)
    document = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Praxis — Execution Safety Foundation</title><style>
body{margin:0;background:#111c22;color:#e9e8de;font:15px/1.7 system-ui,sans-serif}main{max-width:1060px;margin:auto;padding:40px 22px}a{color:#b4d2ca}h1{font:normal clamp(34px,6vw,58px)/1.12 Georgia,serif;margin:12px 0 25px}h2{font:normal 26px Georgia,serif}.eyebrow{font-size:11px;letter-spacing:2px;color:#bdc9c5}.notice{padding:20px;background:#26333a;border-left:3px solid #cabd91}.scroll{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:13px}td,th{border-bottom:1px solid #405057;text-align:left;padding:12px;vertical-align:top}th{color:#b8c7c5}details{margin:12px 0;padding:15px;border:1px solid #405057}summary{cursor:pointer}pre{overflow:auto;font-size:11px;line-height:1.6;max-height:500px;color:#bfd1cf}.muted{color:#b2bfc2}section{margin:32px 0}</style></head><body><main>
<p class="eyebrow">PRAXIS MARKET LAB / EXECUTION ENGINEERING</p><h1>Record the decision.<br>Survive the interruption.</h1>
<div class="notice"><strong>Offline simulation only.</strong> This foundation has no broker order transport, credentials, market-data feed, strategy signal service or continuous worker. It has not placed an Alpaca order. These fixtures test software failure behavior, not trading returns.</div>
<section><h2>What is implemented</h2><p>SQLite decision and order journal, stable decision identifiers, serialized order claims, long-only cash checks, fixed dollar limits, stale-data rejection, partial-fill accounting, pause state and recovery by lookup. An uncertain submission is never automatically resubmitted.</p><p class="muted">Default engineering limits: $1,000 per order, $2,000 per symbol, $3,000 gross exposure, three dispatch attempts per UTC day. These synthetic test settings are not a recommendation for a real portfolio.</p></section>
<section><h2>Eight retained fault fixtures</h2><p>27 software tests also cover concurrency, invalid broker evidence, quotas, blocked accounts and persistence. They are not independent market experiments. Windows-native restart testing of the earlier monitor remains separate.</p>
<div class="scroll"><table><thead><tr><th>Fixture</th><th>Final state</th><th>Reason / review flag</th><th>Simulated submit attempts</th><th>Expected behavior</th></tr></thead><tbody>'''+rows+'''</tbody></table></div></section>
<section><h2>Inspect the saved journal</h2><p>Every timestamp in these journals uses the labeled synthetic fixture clock. Source hashes and actual generation time are retained in the JSON report. These records are not prospective market decisions.</p>'''+details+'''</section>
<section><h2>What remains</h2><p>Verify market-data entitlements and feed identity, implement a paper-only broker adapter, reconcile external account activity, connect frozen strategies, and run a separately armed forward evaluation. No trading strategy has been promoted. The reserved intraday study has not started.</p>
<p><a href="https://gabriel-praxis.github.io/praxis-market-lab/Execution_Safety_Foundation_v1.zip">Download the complete offline package</a> · <a href="https://github.com/Gabriel-Praxis/praxis-market-lab/blob/main/EXECUTION_FOUNDATION.md">Methods and limits</a> · <a href="https://docs.alpaca.markets/us/docs/working-with-orders">Alpaca order and timeout documentation</a></p></section>
</main></body></html>'''
    (out/'Execution_Foundation_Report.html').write_text(document)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=Path('paper_private/execution_demo'))
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Output folder already exists. Choose a new --out path to retain the previous records.')
    result = campaign(args.out)
    print(json.dumps(dict(status=result['status'], cases=result['case_count'], passed=result['passed'], output=str(args.out)), indent=2))
    raise SystemExit(0 if result['passed']==result['case_count'] else 1)
