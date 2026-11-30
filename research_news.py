"""Official-source RSS observation journal. No sentiment trades or order access."""
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import threading
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import xml.etree.ElementTree as ET

from execution_core import CoreError, canonical, stamp, timestamp

FEEDS={
    'fed':dict(url='https://www.federalreserve.gov/feeds/press_all.xml',hosts=('www.federalreserve.gov','federalreserve.gov'),publisher='Federal Reserve Board'),
    'bea':dict(url='https://apps.bea.gov/rss/rss.xml',hosts=('www.bea.gov','bea.gov','apps.bea.gov'),publisher='Bureau of Economic Analysis')}
MAX_XML=1024*1024
TAGS={
    'monetary_policy':('fomc','federal funds','monetary policy','interest rate'),
    'inflation':('inflation','personal consumption expenditures','price index','pce'),
    'growth':('gross domestic product','gdp','economic growth'),
    'banking':('bank','enforcement','supervision','capital requirement'),
    'trade':('international trade','exports','imports','current account')}
TAGS['consumer_activity']=('personal income','consumer spending','outlays')


def official_url(value,source):
    parts=urlsplit(value.strip())
    if (parts.scheme not in ('http','https') or parts.hostname not in FEEDS[source]['hosts']
            or parts.username or parts.password or parts.port not in (None,80,443)):
        raise CoreError('UNAPPROVED_NEWS_LINK')
    return urlunsplit(('https',parts.hostname,parts.path,parts.query,''))


def plain(value):
    value=re.sub(r'<[^>]*>',' ',value or '')
    return ' '.join(value.split())[:500]


def date_value(value):
    try:
        return stamp(value)
    except (ValueError,TypeError,CoreError):
        try:
            result=parsedate_to_datetime(value)
            return stamp(result) if result.tzinfo else None
        except (ValueError,TypeError,CoreError,IndexError):return None


def parse_feed(source,raw):
    if source not in FEEDS or not isinstance(raw,bytes) or len(raw)>MAX_XML:
        raise CoreError('INVALID_NEWS_INPUT')
    if b'<!doctype' in raw.lower() or b'<!entity' in raw.lower():
        raise CoreError('XML_DECLARATION_REFUSED')
    try:root=ET.fromstring(raw)
    except ET.ParseError:raise CoreError('INVALID_NEWS_XML') from None
    local=lambda node:node.tag.rsplit('}',1)[-1]
    records=[]
    entries=[node for node in root.iter() if local(node) in ('item','entry')]
    if not entries or len(entries)>500:raise CoreError('INVALID_NEWS_ITEM_COUNT')
    for node in entries:
        fields={local(child):child for child in node}
        title=plain(fields['title'].text) if 'title' in fields else ''
        link=fields.get('link')
        value=link.get('href') or link.text if link is not None else None
        if not title or not value:continue
        try:url=official_url(value,source)
        except (CoreError,ValueError):continue
        published=next((fields[key].text for key in ('pubDate','published','updated','date') if key in fields),None)
        categories=[key for key,terms in TAGS.items() if any(term in title.lower() for term in terms)]
        records.append(dict(url=url,title=title,published_at=date_value(published) if published else None,
                            tags=categories or ['unclassified']))
    if not records:raise CoreError('NO_APPROVED_NEWS_ITEMS')
    return records


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):return None


def fetch_feed(source):
    if source not in FEEDS:raise CoreError('UNAPPROVED_NEWS_SOURCE')
    req=Request(FEEDS[source]['url'],headers={'User-Agent':'PraxisMarketLabResearch/1',
                'Accept':'application/rss+xml, application/xml, text/xml'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=15) as response:raw=response.read(MAX_XML+1)
        if len(raw)>MAX_XML:raise CoreError('NEWS_RESPONSE_TOO_LARGE')
        return raw
    except HTTPError as error:
        code=error.code;error.close();raise CoreError('NEWS_HTTP_'+str(code)) from None
    except (URLError,TimeoutError,OSError):raise CoreError('NEWS_NETWORK_ERROR') from None


class NewsJournal:
    def __init__(self,path):
        self.db=sqlite3.connect(path,isolation_level=None)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS news_items(id TEXT PRIMARY KEY,source TEXT,url TEXT,first_seen TEXT,last_seen TEXT,current_version TEXT);
          CREATE TABLE IF NOT EXISTS news_versions(item_id TEXT,version TEXT,title TEXT,published_at TEXT,observed_at TEXT,available_at TEXT,tags TEXT,payload_sha256 TEXT,PRIMARY KEY(item_id,version));
          CREATE TABLE IF NOT EXISTS news_polls(id INTEGER PRIMARY KEY,source TEXT,observed_at TEXT,code TEXT,raw_sha256 TEXT,item_count INTEGER);
        ''')

    def ingest(self,source,raw,observed_at):
        at=stamp(observed_at)
        previous=self.db.execute('SELECT MAX(observed_at) FROM news_polls').fetchone()[0]
        if previous and timestamp(at)<timestamp(previous):raise CoreError('NEWS_CLOCK_REGRESSION')
        records=parse_feed(source,raw)
        digest=hashlib.sha256(raw).hexdigest()
        self.db.execute('BEGIN IMMEDIATE')
        try:
            for row in records:
                identifier=hashlib.sha256(canonical([source,row['url']]).encode()).hexdigest()
                payload_hash=hashlib.sha256(canonical(row).encode()).hexdigest()
                current=self.db.execute('SELECT v.payload_sha256 FROM news_items i JOIN news_versions v '
                                        'ON i.id=v.item_id AND i.current_version=v.version WHERE i.id=?',(identifier,)).fetchone()
                if current and current[0]==payload_hash:
                    self.db.execute('UPDATE news_items SET last_seen=? WHERE id=?',(at,identifier))
                    continue
                version=hashlib.sha256(canonical([payload_hash,at]).encode()).hexdigest()
                published=row['published_at']
                available=max(at,published) if published else None
                self.db.execute('INSERT OR IGNORE INTO news_items VALUES (?,?,?,?,?,?)',
                                (identifier,source,row['url'],at,at,version))
                self.db.execute('INSERT OR IGNORE INTO news_versions VALUES (?,?,?,?,?,?,?,?)',
                                (identifier,version,row['title'],published,at,available,canonical(row['tags']),payload_hash))
                self.db.execute('UPDATE news_items SET last_seen=?,current_version=? WHERE id=?',(at,version,identifier))
            self.db.execute('INSERT INTO news_polls(source,observed_at,code,raw_sha256,item_count) VALUES (?,?,?,?,?)',
                            (source,at,'FETCH_AND_PARSE_SUCCEEDED',digest,len(records)))
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK');raise
        return dict(source=source,ok=True,observed_at=at,raw_sha256=digest,item_count=len(records))

    def summary(self,at):
        rows=self.db.execute('SELECT i.source,i.url,i.first_seen,v.title,v.published_at,v.observed_at,v.available_at,v.tags '
                             'FROM news_items i JOIN news_versions v ON v.item_id=i.id AND v.version=i.current_version '
                             'ORDER BY COALESCE(v.published_at,v.observed_at) DESC,v.observed_at DESC,i.url LIMIT 40').fetchall()
        result=[]
        for row in rows:
            value=dict(row);value['tags']=json.loads(value['tags'])
            value['publisher']=FEEDS[row['source']]['publisher']
            value['available_for_research']=bool(row['available_at'] and timestamp(row['available_at'])<=timestamp(at))
            value['interpretation']='Topic tags only; no direction, surprise score or trade recommendation'
            result.append(value)
        return result

    def close(self):self.db.close()


class NewsCollector:
    """Independent network thread/DB; it cannot delay the market worker."""
    def __init__(self,root,interval=300):
        self.root,self.interval=Path(root),max(300,interval)
        self.stop_event=threading.Event();self.lock=threading.Lock();self.thread=None
        self.cached=dict(code='NOT_STARTED',items=[],sources=[],orders_enabled=False)

    def status(self):
        with self.lock:result=json.loads(json.dumps(self.cached))
        result['stale']=not result.get('checked_at') or (datetime.now(timezone.utc)-timestamp(result['checked_at'])).total_seconds()>self.interval*2
        return result

    def poll(self,journal):
        sources=[]
        for source in FEEDS:
            if self.stop_event.is_set():break
            try:
                raw=fetch_feed(source)
                observed=datetime.now(timezone.utc)
                sources.append(journal.ingest(source,raw,observed))
            except Exception as error:
                code=str(error) if isinstance(error,CoreError) else 'NEWS_ERROR_REDACTED'
                if not re.fullmatch(r'NEWS_HTTP_[345][0-9]{2}|NEWS_NETWORK_ERROR|NEWS_CLOCK_REGRESSION|INVALID_NEWS_XML|NO_APPROVED_NEWS_ITEMS|XML_DECLARATION_REFUSED|INVALID_NEWS_ITEM_COUNT|NEWS_RESPONSE_TOO_LARGE',code):
                    code='NEWS_ERROR_REDACTED'
                sources.append(dict(source=source,ok=False,code=code,observed_at=stamp(datetime.now(timezone.utc))))
        with self.lock:self.cached=dict(code='SOURCES_CHECKED',checked_at=stamp(datetime.now(timezone.utc)),
                                          sources=sources,items=journal.summary(datetime.now(timezone.utc)),orders_enabled=False)

    def run(self):
        journal=None
        try:
            self.root.mkdir(parents=True,exist_ok=True)
            journal=NewsJournal(self.root/'news.sqlite')
            while not self.stop_event.is_set():
                self.poll(journal)
                if self.stop_event.wait(self.interval):break
        except Exception:
            with self.lock:self.cached=dict(code='NEWS_COLLECTOR_STOPPED',items=[],sources=[],orders_enabled=False)
        finally:
            if journal:journal.close()

    def start(self):
        self.thread=threading.Thread(target=self.run,name='PraxisResearchNews',daemon=True);self.thread.start()

    def stop(self):
        self.stop_event.set()
        if self.thread:self.thread.join(timeout=20)
