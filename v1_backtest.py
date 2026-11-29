"""Research-only daily-bar simulator. Standard library; no broker connection."""
import argparse
import csv
from datetime import date
import json
import math
from pathlib import Path


def load(path):
    with open(path, newline='') as f:
        reader = csv.DictReader(f)
        if not {'date', 'open', 'close'} <= set(reader.fieldnames or []):
            raise ValueError('Required columns: date,open,close; optional: dividend')
        rows = []
        for r in reader:
            row = dict(date=date.fromisoformat(r['date']), open=float(r['open']),
                       close=float(r['close']), dividend=float(r.get('dividend') or 0))
            if not all(math.isfinite(row[k]) for k in ('open', 'close', 'dividend')):
                raise ValueError('Non-finite data')
            if min(row['open'], row['close']) <= 0 or row['dividend'] < 0:
                raise ValueError('Prices must be positive; dividends nonnegative')
            if rows and row['date'] <= rows[-1]['date']:
                raise ValueError('Dates must be unique and ascending')
            rows.append(row)
    return rows


def metrics(values, initial, first, last, trades, costs):
    peak, worst = initial, 0.0
    for value in values:
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
    years = (last - first).days / 365.25
    return dict(final_value=values[-1], total_return=values[-1] / initial - 1,
                cagr=(values[-1] / initial) ** (1 / years) - 1 if years > 0 else None,
                max_drawdown=worst, trade_count=trades, modeled_costs=costs)


def simulate(rows, lookback=200, capital=10000, allocation=0.95, cost_bps=10,
             start=None, end=None):
    if lookback < 2 or capital <= 0 or not 0 < allocation <= 1 or not 0 <= cost_bps < 10000:
        raise ValueError('Invalid settings')
    eligible = [i for i in range(lookback, len(rows))
                if (start is None or rows[i]['date'] >= start)
                and (end is None or rows[i]['date'] <= end)]
    if len(eligible) < 2:
        raise ValueError('Need two evaluation bars plus preceding warm-up bars')
    cash = [capital, capital]
    units = [0.0, 0.0]
    trades, costs = [0, 0], [0.0, 0.0]
    curves, orders = [], []
    rate = cost_bps / 10000
    for i in eligible:
        r = rows[i]
        # Entitlement belongs to units held before the ex-dividend opening.
        for j in range(2):
            cash[j] += units[j] * r['dividend']
        monthly = i == eligible[0] or r['date'].month != rows[i-1]['date'].month or r['date'].year != rows[i-1]['date'].year
        # Only completed closes BEFORE today's open enter the signal.
        mean = sum(x['close'] for x in rows[i-lookback:i]) / lookback
        active = rows[i-1]['close'] > mean
        for j, name in enumerate(('trend', 'buy_hold')):
            if not (monthly if j == 0 else i == eligible[0]):
                continue
            target = allocation if j == 1 or active else 0.0
            equity = cash[j] + units[j] * r['open']
            delta = target * equity - units[j] * r['open']
            if abs(delta) < 1e-8:
                continue
            # Costs apply to traded notional; buys cannot spend more than cash.
            if delta > 0:
                delta = min(delta, cash[j] / (1 + rate))
            fee = abs(delta) * rate
            units[j] += delta / r['open']
            cash[j] -= delta + fee
            trades[j] += 1
            costs[j] += fee
            orders.append(dict(date=r['date'].isoformat(), strategy=name,
                               signal_date=rows[i-1]['date'].isoformat(),
                               notional=delta, modeled_cost=fee, open=r['open']))
            if cash[j] < -1e-6 or units[j] < -1e-6:
                raise ArithmeticError('Long-only/cash invariant violated')
        curves.append(dict(date=r['date'].isoformat(),
                           trend=cash[0] + units[0] * r['close'],
                           buy_hold=cash[1] + units[1] * r['close']))
    report = dict(status='RESEARCH ONLY: no profitability claim',
                  start=rows[eligible[0]]['date'].isoformat(),
                  end=rows[eligible[-1]]['date'].isoformat(),
                  lookback=lookback, allocation=allocation, one_way_cost_bps=cost_bps,
                  ending_positions_marked_to_close=True)
    for j, name in enumerate(('trend', 'buy_hold')):
        report[name] = metrics([x[name] for x in curves], capital,
                               rows[eligible[0]]['date'], rows[eligible[-1]]['date'],
                               trades[j], costs[j])
    return report, curves, orders


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    p.add_argument('--lookback', type=int, default=200)
    p.add_argument('--capital', type=float, default=10000)
    p.add_argument('--allocation', type=float, default=0.95)
    p.add_argument('--cost-bps', type=float, default=10)
    p.add_argument('--start', type=date.fromisoformat)
    p.add_argument('--end', type=date.fromisoformat)
    p.add_argument('--out', default='results')
    a = p.parse_args()
    report, curves, orders = simulate(load(a.csv), a.lookback, a.capital,
                                      a.allocation, a.cost_bps, a.start, a.end)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'summary.json').write_text(json.dumps(report, indent=2) + '\n')
    for name, data, fields in [('equity', curves, ['date', 'trend', 'buy_hold']),
                              ('orders', orders, ['date', 'strategy', 'signal_date', 'notional', 'modeled_cost', 'open'])]:
        with (out / (name + '.csv')).open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(data)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
