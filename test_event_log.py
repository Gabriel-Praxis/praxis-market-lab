import unittest
from event_log import view_as_of


def event(**changes):
    e=dict(event_id='synthetic-1',version_id='1',entity_id='TEST',ticker='FAKE',
           event_type='guidance',source_url='https://example.invalid/synthetic',
           evidence_summary='Invented demonstration, no real issuer.',claim_status='unconfirmed',
           content_sha256='a'*64,source_published_at='2026-01-05T13:00:00Z',
           first_seen_at='2026-01-05T13:02:00Z',processed_at='2026-01-05T13:03:00Z',is_synthetic=True)
    e.update(changes)
    return e


class EventTests(unittest.TestCase):
    def test_cannot_trade_at_original_publication_before_ingestion(self):
        self.assertEqual(view_as_of([event()],'2026-01-05T13:01:00Z'),[])
        self.assertEqual(len(view_as_of([event()],'2026-01-05T13:03:00Z')),1)

    def test_later_correction_does_not_rewrite_past(self):
        revised=event(version_id='2',claim_status='contradicted',
                      source_published_at='2026-01-06T13:00:00Z',
                      first_seen_at='2026-01-06T13:01:00Z',processed_at='2026-01-06T13:02:00Z')
        result=view_as_of([revised,event()],'2026-01-05T14:00:00Z')
        self.assertEqual(result[0]['version_id'],'1')
        self.assertEqual(view_as_of([event(),revised],'2026-01-07T14:00:00Z')[0]['version_id'],'2')

    def test_timezone_required(self):
        with self.assertRaises(ValueError):
            view_as_of([event()],'2026-01-05T14:00:00')

    def test_duplicate_versions_rejected(self):
        with self.assertRaises(ValueError):
            view_as_of([event(),event()],'2026-01-07T14:00:00Z')


if __name__=='__main__':
    unittest.main()
