from datetime import datetime,timedelta,timezone
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from execution_core import CoreError,stamp
from research_news import FEEDS,MAX_XML,NewsCollector,NewsJournal,fetch_feed,parse_feed
from collect_public_news import collect


def rss(source='fed',title='FOMC monetary policy statement',date='Mon, 05 Jan 2026 14:00:00 GMT',url=None):
    url=url or ('https://www.federalreserve.gov/newsevents/pressreleases/test.htm' if source=='fed' else 'https://www.bea.gov/news/2026/test')
    return f'<rss><channel><item><title>{title}</title><link>{url}</link><pubDate>{date}</pubDate></item></channel></rss>'.encode()


class NewsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'news.sqlite'
        self.journal=NewsJournal(self.path)
        self.now=datetime(2026,1,5,15,tzinfo=timezone.utc)

    def tearDown(self):self.journal.close();self.temp.cleanup()

    def test_official_rss_date_and_topic_are_parsed_without_predicting_direction(self):
        item=parse_feed('fed',rss())[0]
        self.assertEqual(item['published_at'],'2026-01-05T14:00:00+00:00')
        self.assertIn('monetary_policy',item['tags'])
        self.assertNotIn('trade',item)

    def test_atom_namespace_and_alternate_link_are_supported(self):
        raw=b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>GDP</title><link href="https://www.bea.gov/news/gdp"/><published>2026-01-05T14:00:00Z</published></entry></feed>'
        self.assertEqual(parse_feed('bea',raw)[0]['url'],'https://www.bea.gov/news/gdp')

    def test_external_links_and_active_content_are_not_accepted(self):
        for url in ('https://evil.test/x','javascript:alert(1)','https://user@www.bea.gov/news/x'):
            with self.assertRaises(CoreError):parse_feed('bea',rss('bea',url=url))

    def test_doctype_entities_oversized_and_empty_feeds_are_refused(self):
        for raw in (b'<!DOCTYPE x [<!ENTITY y "x">]><rss/>',b'x'*(MAX_XML+1),b'<rss/>'):
            with self.assertRaises(CoreError):parse_feed('fed',raw)

    def test_unknown_or_naive_publication_time_does_not_become_known_by_guessing(self):
        self.journal.ingest('fed',rss(date='2026-01-05T14:00:00'),self.now)
        item=self.journal.summary(self.now)[0]
        self.assertIsNone(item['published_at'])
        self.assertFalse(item['available_for_research'])

    def test_historical_publication_is_not_backdated_as_the_program_observation(self):
        self.journal.ingest('fed',rss(),self.now)
        item=self.journal.summary(self.now)[0]
        self.assertEqual(item['first_seen'],stamp(self.now))
        self.assertEqual(item['available_at'],stamp(self.now))
        self.assertTrue(item['available_for_research'])

    def test_future_publication_is_retained_but_not_available_early(self):
        future=stamp(self.now+timedelta(days=1))
        self.journal.ingest('fed',rss(date=future),self.now)
        self.assertFalse(self.journal.summary(self.now)[0]['available_for_research'])

    def test_duplicates_preserve_first_seen_and_do_not_create_revisions(self):
        self.journal.ingest('fed',rss(),self.now)
        self.journal.ingest('fed',rss(),self.now+timedelta(minutes=5))
        self.assertEqual(self.journal.summary(self.now)[0]['first_seen'],stamp(self.now))
        self.assertEqual(self.journal.db.execute('SELECT COUNT(*) FROM news_versions').fetchone()[0],1)

    def test_revision_and_reversion_keep_their_actual_observation_times(self):
        self.journal.ingest('fed',rss(),self.now)
        self.journal.ingest('fed',rss(title='Revised FOMC statement'),self.now+timedelta(minutes=5))
        revised=self.journal.summary(self.now+timedelta(minutes=5))[0]
        self.assertEqual(revised['available_at'],stamp(self.now+timedelta(minutes=5)))
        self.journal.ingest('fed',rss(),self.now+timedelta(minutes=10))
        reverted=self.journal.summary(self.now+timedelta(minutes=10))[0]
        self.assertEqual(reverted['observed_at'],stamp(self.now+timedelta(minutes=10)))
        self.assertEqual(self.journal.db.execute('SELECT COUNT(*) FROM news_versions').fetchone()[0],3)

    def test_clock_regression_cannot_rewrite_the_observation_boundary(self):
        self.journal.ingest('fed',rss(),self.now)
        with self.assertRaisesRegex(CoreError,'NEWS_CLOCK_REGRESSION'):
            self.journal.ingest('fed',rss(),self.now-timedelta(seconds=1))

    def test_journal_survives_restart(self):
        self.journal.ingest('fed',rss(),self.now);self.journal.close()
        self.journal=NewsJournal(self.path)
        self.assertEqual(self.journal.summary(self.now)[0]['first_seen'],stamp(self.now))

    def test_fetcher_has_fixed_sources_response_bounds_and_redacted_failures(self):
        with self.assertRaises(CoreError):fetch_feed('arbitrary-host')
        with patch('research_news.build_opener') as opener:
            opener.return_value.open.side_effect=HTTPError(FEEDS['fed']['url'],403,'private-secret',{},io.BytesIO(b'private-secret'))
            with self.assertRaisesRegex(CoreError,'^NEWS_HTTP_403$'):fetch_feed('fed')
        with patch('research_news.build_opener') as opener:
            opener.return_value.open.return_value=io.BytesIO(b'x'*(MAX_XML+1))
            with self.assertRaisesRegex(CoreError,'NEWS_RESPONSE_TOO_LARGE'):fetch_feed('fed')

    def test_observed_time_is_recorded_after_the_response_arrives(self):
        collector=NewsCollector(self.temp.name)
        clock={'now':self.now}
        def fetch(source):
            clock['now']+=timedelta(seconds=10)
            return rss(source)
        with patch('research_news.fetch_feed',side_effect=fetch),patch('research_news.datetime') as dt:
            dt.now.side_effect=lambda *args:clock['now']
            collector.poll(self.journal)
            status=collector.status()
        self.assertEqual(status['sources'][0]['observed_at'],stamp(self.now+timedelta(seconds=10)))
        self.assertTrue(all(row['ok'] for row in status['sources']))
        self.assertFalse(status['orders_enabled'])

    def test_public_export_preserves_unicode_escapes_markup_and_withholds_unknown_dates(self):
        out=Path(self.temp.name)/'public-run'
        def fetch(source):
            return rss(source,title='GDP &lt;script&gt;alert(1)&lt;/script&gt; 日本 &amp; prices',date='unknown')
        with patch('research_news.fetch_feed',side_effect=fetch),patch.dict('os.environ',{},clear=True):
            result=collect(out)
        page=(out/'news_brief.html').read_text(encoding='utf-8')
        self.assertIn('日本 &amp; prices',page)
        self.assertNotIn('<script>',page)
        self.assertIn('research unavailable: future or unknown publication time',page)
        self.assertEqual(result['account_scope'],'NO_BROKER_OR_PRIVATE_ACCOUNT_ACCESS')
        self.assertEqual(result['orders_submitted'],0)
        self.assertIn('THIS_RUN_ONLY',result['observation_scope'])


if __name__=='__main__':unittest.main()
