"""Deterministic comparison/accounting/news fixtures, without network or keys."""
import argparse
from datetime import datetime,timedelta,timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from execution_core import stamp
from research_news import NewsJournal
from trial_scorecard import ShadowTrial,paper_accounting


def replay(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    db=sqlite3.connect(out/'shadow_fixture.sqlite',isolation_level=None);db.row_factory=sqlite3.Row
    trial=ShadowTrial(db,mode='OFFLINE_FIXTURE')
    now=datetime(2026,1,5,15,tzinfo=timezone.utc)
    symbols=('SPY','QQQ','IWM')
    signals={s:dict(trend=1,momentum=0,source_date='2026-01-02') for s in symbols}
    weights={s:.5 for s in symbols};history={s:['2026-01-02'] for s in symbols}
    observations=[]
    def observe(prices):
        quotes={s:dict(bid=str(prices[s]),ask=str(prices[s]+.01),at=stamp(now)) for s in symbols}
        trial.tick(now,now.date().isoformat(),quotes,signals,weights,history,True)
        observations.append(trial.summary())
    observe(dict.fromkeys(symbols,100))
    assert len(observations[-1]['books'])==216
    assert all(row['modeled_actions']==0 for row in observations[-1]['books'])
    now+=timedelta(minutes=1);observe(dict.fromkeys(symbols,100))
    now+=timedelta(minutes=1);observe(dict(SPY=99,QQQ=101,IWM=98))
    now=datetime(2026,1,6,15,tzinfo=timezone.utc)
    signals={s:dict(trend=0,momentum=1,source_date='2026-01-05') for s in symbols}
    history={s:['2026-01-02','2026-01-05'] for s in symbols}
    weights={s:.7 for s in symbols}
    observe(dict(SPY=102,QQQ=99,IWM=100))
    now+=timedelta(minutes=1);observe(dict(SPY=103,QQQ=98,IWM=100))
    rows=observations[-1]['books']
    find=lambda profile:next(r for r in rows if r['symbol']=='SPY' and r['profile']==profile and r['cost_bps']==5 and r['policy']=='fixed_trend')
    assert find('daily')['modeled_actions']==2 and find('weekly')['modeled_actions']==1
    db.close()
    db=sqlite3.connect(out/'shadow_fixture.sqlite',isolation_level=None);db.row_factory=sqlite3.Row
    trial=ShadowTrial(db,mode='OFFLINE_FIXTURE')
    assert trial.summary()['books']==rows
    db.close()
    journal=NewsJournal(out/'news_fixture.sqlite')
    xml=lambda title:f'<rss><channel><item><title>{title}</title><link>https://www.federalreserve.gov/newsevents/pressreleases/fixture.htm</link><pubDate>Mon, 05 Jan 2026 14:00:00 GMT</pubDate></item></channel></rss>'.encode()
    journal.ingest('fed',xml('Example monetary policy release'),now)
    later=now+timedelta(minutes=5)
    journal.ingest('fed',xml('Revised example monetary policy release'),later)
    news=journal.summary(later)
    assert news[0]['first_seen']==stamp(now) and news[0]['observed_at']==stamp(later)
    journal.close()
    fills=dict(paused=False,intents=[dict(client_id='fixture-buy',state='FILLED',filled_qty='2',filled_notional='200',payload=json.dumps(dict(symbol='SPY',side='buy')))],events=[])
    accounting=paper_accounting(fills,{'SPY':dict(bid='103',ask='103.01',at=stamp(later))},later,True)
    assert accounting['marked_gross_pnl']=='6' and accounting['net_pnl'] is None
    evidence=dict(mode='OFFLINE_FIXTURE_NOT_PERFORMANCE',actual_broker_requests=0,
                  comparisons=observations,news=news,accounting=accounting)
    (out/'research_observations.json').write_text(json.dumps(evidence,indent=2)+'\n')
    root=Path(__file__).resolve().parent
    sources=('trial_scorecard.py','research_news.py','PAPER_COMPARISON_PLAN_V1.json','run_research_replay.py')
    summary=dict(generated_at=datetime.now(timezone.utc).isoformat(),mode='OFFLINE_FIXTURE',passed=True,
                 books=216,cost_cases=[5,10,25],observation_stages=len(observations),
                 actual_broker_requests=0,orders_submitted=0,
                 source_sha256={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in sources})
    (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    return summary


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',required=True,type=Path)
    print(json.dumps(replay(parser.parse_args().out),indent=2))
