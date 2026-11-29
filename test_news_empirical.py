from datetime import date
import csv,json
from pathlib import Path
import unittest
from event_log import view_as_of

ROOT=Path(__file__).resolve().parents[1]


class RealNewsTimingTests(unittest.TestCase):
    def test_actual_observation_times_are_not_backdated(self):
        events=[json.loads(x) for x in (ROOT/'results/news/real_events.jsonl').read_text().splitlines()]
        self.assertGreater(len(events),0)
        self.assertEqual(view_as_of(events,'2025-12-31T23:59:59Z'),[])

    def test_event_outcomes_start_strictly_after_disclosure_date_barrier(self):
        events={e['event_id']:e for e in [json.loads(x) for x in (ROOT/'results/news/real_events.jsonl').read_text().splitlines()]}
        with (ROOT/'results/news/event_outcomes.csv').open() as f:rows=list(csv.DictReader(f))
        self.assertGreater(len(rows),0)
        for row in rows:
            self.assertGreater(row['entry_date'],events[row['event_id']]['retrospective_barrier_date'])
            self.assertGreaterEqual(row['exit_date'],row['entry_date'])


if __name__=='__main__':unittest.main()
