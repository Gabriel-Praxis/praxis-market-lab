import copy
import json
import math
import unittest
from online_learning import Learner,EXPERTS
from adaptive_backtest import replay
from test_research_engine import make_rows,SMALL


def observation():
    return dict(period='2026-01',complete=True,closed_at='2026-01-30T21:00:00Z',
        expert_net_returns={k:-.02 if k=='sma_200' else 0 for k in EXPERTS},cash_return=0)


class RewardAblationTests(unittest.TestCase):
    def test_default_retains_original_penalty(self):
        learner=Learner()
        learner.update(observation(),'2026-02-02T14:30:00Z')
        self.assertAlmostEqual(learner.scores['sma_200'],2*2*math.log(.98))

    def test_neutral_reward_changes_only_downside_scoring(self):
        learner=Learner(downside_penalty=0)
        learner.update(observation(),'2026-02-02T14:30:00Z')
        self.assertAlmostEqual(learner.scores['sma_200'],2*math.log(.98))
        self.assertEqual(learner.scores['cash'],0)

    def test_old_checkpoint_defaults_to_original_rule(self):
        state=Learner().state();del state['downside_penalty']
        self.assertEqual(Learner.restore(state).downside_penalty,1)

    def test_reward_setting_survives_restore(self):
        state=Learner(downside_penalty=0).state()
        self.assertEqual(Learner.restore(json.loads(json.dumps(state))).downside_penalty,0)

    def test_neutral_feedback_remains_causal(self):
        rows=make_rows(260)
        _,curve1,_,decisions1,learner1=replay(rows[:160],SMALL,learner=Learner(downside_penalty=0))
        changed=copy.deepcopy(rows)
        for row in changed[160:]:row['open']*=.1;row['close']*=.1
        _,curve2,_,decisions2,learner2=replay(changed,SMALL,learner=Learner(downside_penalty=0))
        self.assertEqual(curve1,curve2[:len(curve1)])
        self.assertEqual(decisions1,decisions2[:len(decisions1)])
        self.assertEqual(learner1.history,learner2.history[:len(learner1.history)])


if __name__=='__main__':unittest.main()
