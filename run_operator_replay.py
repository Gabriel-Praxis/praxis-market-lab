"""Reproduce the operator integration fixture, without credentials or network."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from operator_broker import AdapterError
from operator_worker import Worker
from test_operator import Fixture


def replay(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    fixture = Fixture()
    worker = Worker(out / 'private-fixture', fixture.broker, fixture.controls)
    observations = []
    worker.open()
    try:
        worker.tick()
        observations.append(dict(stage='default_shadow', posts=fixture.post_count(), status=worker.public_status()))
        assert fixture.post_count() == 0
        fixture.fail_after_accept = True
        worker.enqueue(dict(action='arm', confirm='PAPER ONLY'))
        worker.tick()
        observations.append(dict(stage='response_lost', posts=fixture.post_count(), status=worker.public_status()))
        assert worker.engine.summary()['intents'][0]['state'] == 'UNKNOWN'
        normal_request = fixture.broker.request
        def quote_outage(service,method,path,params=None,body=None):
            if service == 'data':
                raise AdapterError('HTTP_403')
            return normal_request(service,method,path,params,body)
        fixture.broker.request = quote_outage
        worker.tick()
        assert worker.engine.summary()['intents'][0]['state'] == 'OPEN'
        assert worker.public_status()['account_connected'] and not worker.public_status()['market_data_connected']
        observations.append(dict(stage='lookup_during_quote_outage', posts=fixture.post_count(), status=worker.public_status()))
        order = next(iter(fixture.orders.values()))
        order.update(status='partially_filled', filled_qty='0.5', filled_avg_price=order['limit_price'])
        worker.enqueue(dict(action='cancel'))
        worker.tick()
        assert worker.engine.summary()['intents'][0]['state'] == 'CANCELED'
        observations.append(dict(stage='partial_then_cancel', posts=fixture.post_count(), status=worker.public_status()))
        fixture.broker.request = normal_request
        worker.close()
        worker = Worker(out / 'private-fixture', fixture.broker, fixture.controls)
        worker.open()
        worker.tick()
        assert not fixture.controls.enabled() and fixture.post_count() == 1
        assert worker.engine.summary()['paused']
        observations.append(dict(stage='restart_disarmed', posts=fixture.post_count(), status=worker.public_status()))
        fixture.broker.request = lambda *args: (_ for _ in ()).throw(AdapterError('HTTP_401'))
        worker.tick()
        assert not worker.public_status()['connected'] and fixture.post_count() == 1
        observations.append(dict(stage='auth_failure', posts=fixture.post_count(), status=worker.public_status()))
        journal = worker.engine.summary()
        # These are named fixture IDs, not user broker identifiers or keys.
        text = json.dumps(dict(observations=observations, journal=journal), indent=2)
        assert 'fixture-secret' not in text and 'fixture-key' not in text
        (out / 'observations.json').write_text(text + '\n')
    finally:
        worker.close()
    sources = ('execution_core.py', 'operator_broker.py', 'operator_worker.py',
               'operator_server.py', 'operator.js', 'operator.html', 'operator.css',
               'test_operator.py', 'test_operator_hardening.py', 'run_operator_replay.py',
               'trial_scorecard.py','research_news.py','PAPER_COMPARISON_PLAN_V1.json')
    root = Path(__file__).resolve().parent
    summary = dict(generated_at=datetime.now(timezone.utc).isoformat(), mode='OFFLINE MOCK FIXTURE',
                   actual_broker_requests=0, fixture_posts=fixture.post_count(), stages=len(observations),
                   passed=True, source_sha256={name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sources})
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    print(json.dumps(replay(parser.parse_args().out), indent=2))
