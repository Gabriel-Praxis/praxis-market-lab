"""Retrospective post-filing descriptions; no fitted or signed news trading signal."""
from datetime import datetime,date,time,timezone
from zoneinfo import ZoneInfo
from pathlib import Path
import bisect
import csv
import hashlib
import json
import statistics
from event_log import view_as_of

ROOT=Path(__file__).resolve().parents[1]
NY=ZoneInfo('America/New_York')


def read_prices(symbol):
    raw=json.loads((ROOT/'data/raw'/f'{symbol}_daily.json').read_text())['chart']['result'][0]
    if raw['meta'].get('dataGranularity')!='1d':raise ValueError('Daily price data required')
    quote=raw['indicators']['quote'][0]
    adjusted=raw['indicators']['adjclose'][0]['adjclose']
    data=[]
    for i,stamp in enumerate(raw['timestamp']):
        if any(x is None for x in (quote['open'][i],quote['close'][i],adjusted[i])):continue
        day=datetime.fromtimestamp(stamp,timezone.utc).date()
        factor=adjusted[i]/quote['close'][i]
        data.append(dict(date=day,adjusted_open=quote['open'][i]*factor,adjusted_close=adjusted[i]))
    return data


def write(path,items):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]) if items else ['status'])
        w.writeheader();w.writerows(items)


def main():
    plan=json.loads((ROOT/'NEWS_TEST_PLAN.json').read_text())
    archives=json.loads((ROOT/'data/raw/sec_archives_manifest.json').read_text())
    if any(x['status']!='ok' for x in archives):raise ValueError('Incomplete archive coverage')
    events=[]
    now=datetime.now(timezone.utc).isoformat()
    for symbol,cik in plan['universe'].items():
        primary=ROOT/'data/raw'/f'{symbol}_submissions.json'
        arrays=[(json.loads(primary.read_text())['filings']['recent'],primary)]
        for archive in archives:
            if archive['symbol']==symbol:
                path=ROOT/'data/raw'/archive['file'];arrays.append((json.loads(path.read_text()),path))
        seen=set()
        for columns,path in arrays:
            for i,form in enumerate(columns['form']):
                items=columns.get('items',['']*len(columns['form']))[i]
                if form!='8-K' or '2.02' not in [x.strip() for x in items.split(',')]:continue
                filing=columns['filingDate'][i]
                if not plan['start']<=filing<=plan['end']:continue
                accession=columns['accessionNumber'][i]
                if accession in seen:continue
                seen.add(accession)
                accepted=columns['acceptanceDateTime'][i]
                accepted_dt=datetime.fromisoformat(accepted.replace('Z','+00:00'))
                barrier=max(date.fromisoformat(filing),accepted_dt.astimezone(NY).date())
                metadata={k:columns[k][i] for k in ('form','items','filingDate','acceptanceDateTime','accessionNumber','primaryDocument')}
                metadata_bytes=json.dumps(metadata,sort_keys=True).encode()
                event=dict(event_id=f'{cik}-{accession}',version_id='metadata_snapshot_1',entity_id=cik,ticker=symbol,
                           event_type='form_8k_item_2_02',source_url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-","")}/{columns["primaryDocument"][i]}',
                           evidence_summary='SEC metadata lists an original Form 8-K including Item 2.02; no earnings-surprise direction inferred.',
                           claim_status='confirmed',content_sha256=hashlib.sha256(metadata_bytes).hexdigest(),
                           source_published_at=accepted,first_seen_at=datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat(),
                           processed_at=now,filing_date=filing,retrospective_barrier_date=barrier.isoformat(),
                           content_basis='SEC submission metadata record, not full filing text',is_synthetic=False)
                events.append(event)
    events.sort(key=lambda e:(e['filing_date'],e['ticker'],e['source_published_at']))
    newsdir=ROOT/'results/news';newsdir.mkdir(exist_ok=True)
    (newsdir/'real_events.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events))
    # The current as-of view uses actual observed retrieval times; history is not backdated.
    current_view=view_as_of(events,now)
    (newsdir/'as_of_current.json').write_text(json.dumps(current_view,indent=2)+'\n')
    market={r['date']:r for r in read_prices('SPY')}
    outcomes=[];excluded=[];clustered=set()
    for event in events:
        identity=(event['ticker'],event['retrospective_barrier_date'])
        if identity in clustered:
            excluded.append(dict(event_id=event['event_id'],reason='same issuer/date cluster; one event retained'))
            continue
        clustered.add(identity)
        prices=read_prices(event['ticker']);dates=[p['date'] for p in prices]
        entry=bisect.bisect_right(dates,date.fromisoformat(event['retrospective_barrier_date']))
        for horizon in plan['horizons_sessions']:
            exit_index=entry+horizon-1
            if exit_index>=len(prices):
                excluded.append(dict(event_id=event['event_id'],reason=f'{horizon}-session outcome not resolved by price cutoff'))
                continue
            begin,end=prices[entry],prices[exit_index]
            if begin['date'] not in market or end['date'] not in market:
                excluded.append(dict(event_id=event['event_id'],reason='market control missing'))
                continue
            stock_return=end['adjusted_close']/begin['adjusted_open']-1
            market_return=market[end['date']]['adjusted_close']/market[begin['date']]['adjusted_open']-1
            outcomes.append(dict(event_id=event['event_id'],ticker=event['ticker'],filing_date=event['filing_date'],
                acceptance_timestamp=event['source_published_at'],entry_date=begin['date'].isoformat(),exit_date=end['date'].isoformat(),
                horizon_sessions=horizon,stock_return=stock_return,market_return=market_return,
                market_adjusted_return=stock_return-market_return,
                market_adjusted_less_illustrative_20bps=stock_return-market_return-.002,
                availability_basis='Retrospective filing/acceptance-date proxy; actual historic ingestion was not observed'))
    summary=[]
    for symbol in [*plan['universe'],'ALL']:
        for horizon in plan['horizons_sessions']:
            sample=[o for o in outcomes if o['horizon_sessions']==horizon and (symbol=='ALL' or o['ticker']==symbol)]
            values=[o['market_adjusted_return'] for o in sample]
            if values:
                summary.append(dict(ticker=symbol,horizon_sessions=horizon,n=len(values),
                                    mean_market_adjusted=statistics.mean(values),median_market_adjusted=statistics.median(values),
                                    positive_fraction=sum(v>0 for v in values)/len(values),
                                    mean_less_illustrative_20bps=statistics.mean(values)-.002))
    write(newsdir/'event_outcomes.csv',outcomes)
    write(newsdir/'descriptive_summary.csv',summary)
    (newsdir/'audit.json').write_text(json.dumps(dict(status='Descriptive retrospective post-filing study; no predictive edge established',
        source_events=len(events),current_event_view=len(current_view),issuer_date_clusters=len(clustered),
        outcome_rows=len(outcomes),exclusions=excluded,archives=len(archives),
        critical_limits=['Five currently surviving firms selected for an illustrative pipeline check, not a representative stock universe.',
                         'Item 2.02 metadata does not establish earnings-surprise direction or quantify guidance.',
                         'Earliest public release may precede SEC filing; actual historic ingestion is unknown.',
                         'Market-adjusted means are not sector/beta-adjusted alpha, causal estimates or a tradable strategy.',
                         'Overlapping outcomes and repeated issuers are dependent; no independent-observation significance claimed.']),indent=2)+'\n')
    print(json.dumps(dict(events=len(events),clusters=len(clustered),outcomes=len(outcomes),summary=summary),indent=2))


if __name__=='__main__':main()
