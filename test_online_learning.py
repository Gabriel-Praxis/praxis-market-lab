import copy
import json
import unittest
from online_learning import Learner,EXPERTS
from adaptive_backtest import replay
from test_research_engine import make_rows,SMALL


def observation():
    return dict(period='2026-01',complete=True,closed_at='2026-01-30T21:00:00Z',
                expert_net_returns={k:.1 if k=='sma_200' else 0 for k in EXPERTS},cash_return=0)


class LearningTests(unittest.TestCase):
    def test_completed_reward_increases_weight(self):
        learner=Learner()
        weights=learner.update(observation(),'2026-02-02T14:30:00Z')
        self.assertGreater(weights['sma_200'],.25)
        self.assertAlmostEqual(sum(weights.values()),1)

    def test_unfinished_and_future_outcomes_rejected(self):
        for moment in ['2026-01-30T20:00:00Z','2026-01-31T23:00:00Z']:
            with self.assertRaises(ValueError):
                Learner().update(observation(),moment)
        obs=observation();obs['complete']=False
        with self.assertRaises(ValueError):
            Learner().update(obs,'2026-02-02T14:30:00Z')

    def test_checkpoint_roundtrip_and_duplicate_feedback(self):
        learner=Learner()
        learner.update(observation(),'2026-02-02T14:30:00Z')
        restored=Learner.restore(json.loads(json.dumps(learner.state())))
        self.assertEqual(learner.weights(),restored.weights())
        with self.assertRaises(ValueError):
            restored.update(observation(),'2026-02-03T14:30:00Z')

    def test_weight_bounds_under_extreme_scores(self):
        learner=Learner(scores={k:1000 if k=='sma_200' else -1000 for k in EXPERTS})
        weights=learner.weights()
        self.assertTrue(all(.1<=w<=.7000000001 for w in weights.values()))
        self.assertAlmostEqual(sum(weights.values()),1)

    def test_missing_outcomes_do_not_mutate_state(self):
        learner=Learner();before=json.dumps(learner.state(),sort_keys=True)
        obs=observation();del obs['expert_net_returns']['vol_only']
        with self.assertRaises(ValueError):
            learner.update(obs,'2026-02-02T14:30:00Z')
        self.assertEqual(before,json.dumps(learner.state(),sort_keys=True))

    def test_future_outcomes_do_not_change_past_learning_or_positions(self):
        rows=make_rows(260)
        _,curve1,_,decisions1,learner1=replay(rows[:160],SMALL)
        altered=copy.deepcopy(rows)
        for r in altered[160:]:
            r['open']*=.1;r['close']*=.1
        _,curve2,_,decisions2,learner2=replay(altered,SMALL)
        self.assertEqual(curve1,curve2[:len(curve1)])
        self.assertEqual(decisions1,decisions2[:len(decisions1)])
        self.assertEqual(learner1.history,learner2.history[:len(learner1.history)])
        self.assertGreater(len(learner1.history),0)


if __name__=='__main__':
    unittest.main()
