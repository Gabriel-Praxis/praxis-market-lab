"""Describe observed returns. Statistics do not establish a tradable edge."""
import argparse
import json
import math
import statistics
from research_engine import load_csv, indices


def correlation(x,y):
    if len(x)<3 or statistics.pstdev(x)<1e-12 or statistics.pstdev(y)<1e-12:
        return None
    return statistics.correlation(x,y)


def describe(rows):
    eq,_=indices(rows)
    r=[eq[i]/eq[i-1]-1 for i in range(1,len(eq))]
    if len(r)<30:
        raise ValueError('Need at least 31 sessions')
    mean=statistics.mean(r)
    sigma=statistics.pstdev(r)
    z=[(x-mean)/sigma for x in r] if sigma>1e-12 else []
    absolute=[abs(x) for x in r]
    gaps=[rows[i]['open']/rows[i-1]['close']-1 for i in range(1,len(rows))]
    return dict(status='Descriptive only; no causal or profitability inference',
                sessions=len(rows),first=rows[0]['date'].isoformat(),last=rows[-1]['date'].isoformat(),
                daily_mean=mean,annualized_realized_vol=statistics.stdev(r)*math.sqrt(252),
                worst_total_return_day=min(r),best_total_return_day=max(r),
                population_skew=statistics.mean(x**3 for x in z) if z else None,
                population_excess_kurtosis=statistics.mean(x**4 for x in z)-3 if z else None,
                fraction_beyond_three_sample_sigmas=sum(abs(x)>3 for x in z)/len(z) if z else None,
                return_autocorrelation={str(k):correlation(r[k:],r[:-k]) for k in (1,5,21)},
                absolute_return_autocorrelation={str(k):correlation(absolute[k:],absolute[:-k]) for k in (1,5,21)},
                worst_unadjusted_for_dividend_overnight_gap=min(gaps),
                best_unadjusted_for_dividend_overnight_gap=max(gaps),
                caveat='Autocorrelation, tails, and gaps are sample descriptions, not trading signals. Dividend ex-dates affect price gaps.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    a=p.parse_args()
    print(json.dumps(describe(load_csv(a.csv)),indent=2,allow_nan=False))
