"""One-shot official RSS brief. No broker, private account, or order access."""
import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import re

from research_news import FEEDS, NewsCollector, NewsJournal


def collect(out):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=False)
    journal=NewsJournal(out/'public_news.sqlite')
    try:
        collector=NewsCollector(out)
        collector.poll(journal)
        snapshot=collector.status()
    finally:journal.close()
    snapshot.update(observation_scope='THIS_RUN_ONLY; persistent first-seen history requires the local Windows journal',
                    account_scope='NO_BROKER_OR_PRIVATE_ACCOUNT_ACCESS',orders_submitted=0,
                    feed_registry={name:value['url'] for name,value in FEEDS.items()})
    (out/'news_snapshot.json').write_text(json.dumps(snapshot,indent=2)+'\n',encoding='utf-8')
    sources=''.join('<li>'+html.escape(row['source'])+': '+('read succeeded' if row['ok'] else html.escape(row['code']))+'</li>' for row in snapshot['sources'])
    entries=[]
    for row in snapshot['items']:
        entries.append('<article><h3><a href="'+html.escape(row['url'],quote=True)+'">'+html.escape(row['title'])+'</a></h3><p>'+html.escape(row['publisher'])+
                       ' · published '+html.escape(row['published_at'] or 'unknown')+' · observed '+html.escape(row['observed_at'])+'</p><small>'+html.escape(', '.join(row['tags']))+' · topic labels only; no trade signal'+('' if row['available_for_research'] else ' · research unavailable: future or unknown publication time')+'</small></article>')
    page='''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Praxis · Public news observation</title><style>body{max-width:900px;margin:40px auto;padding:0 20px;background:#101c21;color:#ecebe2;font:16px/1.6 system-ui}a{color:#c5bea2}article{padding:20px 0;border-top:1px solid #3b5059}small{color:#a5b4b8}h1{font:45px Georgia}code{overflow-wrap:anywhere}</style></head><body><h1>Public-source observation</h1><p>SAVED SNAPSHOT · '''+html.escape(snapshot.get('checked_at',''))+'''</p><p>This is a retrieval record, not live quotes, headline surprise, price direction or a trading recommendation. Publication time and local observation time are separate. Repeated GitHub runs are separate snapshots; they do not establish a persistent first-ever observation time.</p><ul>'''+sources+'''</ul><p><a href="https://github.com/Gabriel-Praxis/praxis-market-lab/actions/workflows/news-research.yml">Open the latest scheduled brief on GitHub</a>. Scheduled runs can be delayed; open a completed run, inspect its summary, and download its public-news-observation artifact. GitHub sign-in may be required for artifacts.</p>'''+''.join(entries)+'''</body></html>'''
    (out/'news_brief.html').write_text(page,encoding='utf-8')
    markdown=['# Praxis public-source research brief','',
              'No broker connection or order capability. This run is a separate observation snapshot.',
              'Publication time is not the time this program first observed an item.','',
              'Observed: '+snapshot.get('checked_at',''),'',
              'Scheduled jobs may be delayed. Download the artifact for JSON, HTML and the public-only SQLite journal.','']
    for row in snapshot['sources']:markdown.append('- '+row['source']+': '+('read succeeded' if row['ok'] else row['code']))
    markdown+=['','## Source links','']
    for row in snapshot['items'][:20]:
        title=re.sub(r'([\\`*{}\[\]()<>#+.!|_-])',r'\\\1',row['title'])
        markdown.append('- '+title+' — '+row['url']+'  \n  Published: '+str(row['published_at'])+'; observed: '+row['observed_at'])
    (out/'summary.md').write_text('\n'.join(markdown)+'\n',encoding='utf-8')
    target=os.getenv('GITHUB_STEP_SUMMARY')
    if target:
        with open(target,'a',encoding='utf-8') as stream:stream.write('\n'.join(markdown)+'\n')
    return snapshot


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',required=True,type=Path)
    result=collect(parser.parse_args().out)
    print(json.dumps({key:result[key] for key in ('code','checked_at','sources','account_scope','orders_submitted')},indent=2))
    raise SystemExit(0 if any(row['ok'] for row in result['sources']) else 1)
