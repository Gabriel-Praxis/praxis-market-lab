"""Auditable online weighting of frozen paper strategies; not a brokerage bot."""
from dataclasses import dataclass, field
from datetime import date, datetime
import math

EXPERTS=('cash','sma_200','trend_ensemble','vol_only')


@dataclass
class Learner:
    scores: dict=field(default_factory=lambda:{k:0.0 for k in EXPERTS})
    last_period: str | None=None
    history: list=field(default_factory=list)
    learning_rate: float=2.0
    score_decay: float=.95
    weight_floor: float=.10
    reward_clip: float=.20
    downside_penalty: float=1.0

    def weights(self):
        if set(self.scores)!=set(EXPERTS) or not all(math.isfinite(v) for v in self.scores.values()):
            raise ValueError('Invalid expert scores')
        if not (0<=self.weight_floor<1/len(EXPERTS) and 0<=self.score_decay<=1
                and math.isfinite(self.learning_rate) and self.learning_rate>0
                and math.isfinite(self.reward_clip) and self.reward_clip>0
                and math.isfinite(self.downside_penalty) and self.downside_penalty>=0):
            raise ValueError('Invalid learner settings')
        maximum=max(self.scores.values())
        raw={k:math.exp(v-maximum) for k,v in self.scores.items()}
        total=sum(raw.values())
        free=1-len(EXPERTS)*self.weight_floor
        return {k:self.weight_floor+free*v/total for k,v in raw.items()}

    def update(self, observation, as_of):
        """Consume one finished month's NET paper returns exactly once."""
        def aware(s):
            value=datetime.fromisoformat(s.replace('Z','+00:00'))
            if value.tzinfo is None:
                raise ValueError('Timezone required')
            return value
        now,closed=aware(as_of),aware(observation['closed_at'])
        period=observation['period']
        first=date.fromisoformat(period+'-01')
        if len(period)!=7 or first.strftime('%Y-%m')!=period:
            raise ValueError('Invalid month')
        next_month=date(first.year+first.month//12,first.month%12+1,1)
        if now<=closed or now.date()<next_month or observation.get('complete') is not True:
            raise ValueError('Outcome is not completed and available')
        if closed.date()<first or closed.date()>=next_month:
            raise ValueError('Outcome closing timestamp does not match month')
        if self.last_period is not None and period<=self.last_period:
            raise ValueError('Duplicate or out-of-order feedback')
        returns=observation['expert_net_returns']
        cash=observation['cash_return']
        if set(returns)!=set(EXPERTS) or not all(math.isfinite(x) and x>-1 for x in [cash,*returns.values()]):
            raise ValueError('Missing, invalid or unresolved expert outcomes')
        previous=self.weights()
        rewards={}
        for k in EXPERTS:
            excess=math.log1p(returns[k])-math.log1p(cash)
            # Default reproduces the original doubled downside penalty.
            reward=max(-self.reward_clip,min(self.reward_clip,
                excess+self.downside_penalty*min(0,excess)))
            rewards[k]=reward
            self.scores[k]=self.score_decay*self.scores[k]+self.learning_rate*reward
        self.last_period=period
        self.history.append(dict(period=period,closed_at=observation['closed_at'],
                                 applied_at=as_of,rewards=rewards,previous_weights=previous,
                                 next_weights=self.weights(),observation=observation))
        return self.weights()

    def state(self):
        return dict(schema_version=1,scores=self.scores,last_period=self.last_period,
                    history=self.history,learning_rate=self.learning_rate,
                    score_decay=self.score_decay,weight_floor=self.weight_floor,
                    reward_clip=self.reward_clip,downside_penalty=self.downside_penalty)

    @classmethod
    def restore(cls,state):
        if state.get('schema_version')!=1:
            raise ValueError('Unsupported state schema')
        model=cls(**{k:v for k,v in state.items() if k!='schema_version'})
        model.weights()
        return model
