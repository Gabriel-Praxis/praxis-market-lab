"""Point-in-time news evidence view. Offline input; never generates trade orders."""
import argparse
from datetime import datetime
import json


def timestamp(value):
    dt=datetime.fromisoformat(value.replace('Z','+00:00'))
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError('Timestamps require a timezone')
    return dt


def available_at(event):
    return max(timestamp(event[k]) for k in ('source_published_at','first_seen_at','processed_at'))


def view_as_of(events, as_of):
    cutoff=timestamp(as_of)
    latest={}
    seen=set()
    for event in events:
        for key in ('event_id','version_id','entity_id','ticker','event_type',
                    'source_url','evidence_summary','claim_status','content_sha256'):
            if not event.get(key):
                raise ValueError('Missing '+key)
        if event['claim_status'] not in ('confirmed','unconfirmed','contradicted'):
            raise ValueError('Invalid claim status')
        digest=event['content_sha256']
        if len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError('content_sha256 must be a lowercase SHA-256 hex digest')
        identity=(event['event_id'],event['version_id'])
        if identity in seen:
            raise ValueError('Duplicate event/version; preserve one record per version')
        seen.add(identity)
        available=available_at(event)
        if timestamp(event['first_seen_at'])>timestamp(event['processed_at']):
            raise ValueError('Processing cannot precede first observation')
        if available>cutoff:
            continue
        prior=latest.get(event['event_id'])
        if prior is not None and available==available_at(prior):
            raise ValueError('Ambiguous revision ordering at the same timestamp')
        if prior is None or available>available_at(prior):
            latest[event['event_id']]=event
    return [dict(e,available_at=available_at(e).isoformat())
            for e in sorted(latest.values(),key=lambda e:(available_at(e),e['event_id']))]


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('jsonl')
    p.add_argument('--as-of',required=True)
    a=p.parse_args()
    with open(a.jsonl) as f:
        events=[json.loads(line) for line in f if line.strip()]
    print(json.dumps(dict(status='Evidence view only; no signal or order generated',
                          as_of=a.as_of,events=view_as_of(events,a.as_of)),indent=2))
