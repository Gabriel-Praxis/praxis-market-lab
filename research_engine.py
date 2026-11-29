"""Controlled ETF research experiments. No optimization or broker connection."""
import argparse
import csv
from dataclasses import dataclass, asdict
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import statistics


@dataclass(frozen=True)
class Settings:
    capital: float = 10000
    cap: float = .95
    horizons: tuple = (63, 126, 252)
    sma_window: int = 200
    vol_window: int = 63
    target_vol: float = .12
    rebalance_band: float = .05
    cost_bps: float = 10
    signal_lag: int = 1
    rebalance_frequency: str = 'monthly'

    def validate(self):
        if self.rebalance_frequency not in ('monthly', 'weekly'):
            raise ValueError('Rebalance frequency must be monthly or weekly')
        numbers = (self.capital, self.cap, self.target_vol, self.rebalance_band, self.cost_bps)
        if not all(math.isfinite(x) for x in numbers):
            raise ValueError('Settings must be finite')
        if self.capital <= 0 or not 0 < self.cap <= 1 or self.target_vol <= 0:
            raise ValueError('Invalid capital, cap, or volatility target')
        if not 0 <= self.rebalance_band <= 1 or not 0 <= self.cost_bps < 10000:
            raise ValueError('Invalid band or cost')
        if not self.horizons or any(type(h) is not int or h < 2 for h in self.horizons):
            raise ValueError('Horizons must be integer session counts >=2')
        if any(type(n) is not int for n in (self.sma_window, self.vol_window, self.signal_lag)):
            raise ValueError('Window and lag settings must be integers')
        if self.sma_window < 2 or self.vol_window < 2 or self.signal_lag < 1:
            raise ValueError('Invalid windows or signal lag')


STRATEGIES = ('cash', 'buy_hold_95', 'buy_hold_reinvest', 'constant_50', 'sma_200',
              'trend_ensemble', 'vol_only', 'ensemble_vol', 'ensemble_vol_band')


def load_csv(path):
    rows = []
    with open(path, newline='') as f:
        reader = csv.DictReader(f)
        required = {'date', 'open', 'close', 'dividend', 'cash_return'}
        if not required <= set(reader.fieldnames or []):
            raise ValueError('Required columns: date,open,close,dividend,cash_return')
        for r in reader:
            item = {'date': date.fromisoformat(r['date'])}
            item.update({k: float(r[k]) for k in required - {'date'}})
            if not all(math.isfinite(item[k]) for k in required - {'date'}):
                raise ValueError('Non-finite input')
            if min(item['open'], item['close']) <= 0 or item['dividend'] < 0 or item['cash_return'] <= -1:
                raise ValueError('Invalid prices, dividend, or cash return')
            if rows and item['date'] <= rows[-1]['date']:
                raise ValueError('Dates must be unique and strictly increasing')
            rows.append(item)
    return rows


def indices(rows):
    """Total-return feature index; distributions reinvested only in this index."""
    equity, cash = [1.0], [1.0]
    for i in range(1, len(rows)):
        equity.append(equity[-1] * (rows[i]['close'] + rows[i]['dividend']) / rows[i-1]['close'])
        cash.append(cash[-1] * (1 + rows[i]['cash_return']))
    return equity, cash


def features(rows, equity, cash, i, config):
    j = i - config.signal_lag
    if j < max(max(config.horizons), config.vol_window, config.sma_window - 1):
        raise ValueError('Insufficient prior data')
    fraction = sum(equity[j] / equity[j-h] > cash[j] / cash[j-h]
                   for h in config.horizons) / len(config.horizons)
    returns = [equity[k] / equity[k-1] - 1
               for k in range(j-config.vol_window+1, j+1)]
    vol = statistics.stdev(returns) * math.sqrt(252)
    # Unlevered target volatility: this differs from inverse-variance academic portfolios.
    risk_weight = min(config.cap, config.target_vol / vol) if vol > 1e-12 else config.cap
    sma = sum(r['close'] for r in rows[j-config.sma_window+1:j+1]) / config.sma_window
    return dict(signal_date=rows[j]['date'].isoformat(), trend_fraction=fraction,
                annualized_vol=vol, risk_weight=risk_weight,
                sma_active=rows[j]['close'] > sma)


def target(name, f, c):
    return {'cash': 0, 'buy_hold_95': c.cap, 'buy_hold_reinvest': c.cap, 'constant_50': .5,
            'sma_200': c.cap if f['sma_active'] else 0,
            'trend_ensemble': c.cap * f['trend_fraction'],
            'vol_only': f['risk_weight'],
            'ensemble_vol': f['risk_weight'] * f['trend_fraction'],
            'ensemble_vol_band': f['risk_weight'] * f['trend_fraction']}[name]


def rebalance(cash, units, price, weight, fee_rate, band=0):
    total = cash + units * price
    current = units * price / total
    # Full exits bypass the band. Otherwise ignore changes smaller than the band.
    if weight > 0 and abs(weight - current) < band:
        return cash, units, 0.0, 0.0
    delta = weight * total - units * price
    if abs(delta) < 1e-8:
        return cash, units, 0.0, 0.0
    if delta > 0:
        delta = min(delta, cash / (1 + fee_rate))
    fee = abs(delta) * fee_rate
    cash -= delta + fee
    units += delta / price
    if min(cash, units) < -1e-7:
        raise ArithmeticError('Cash-only/long-only invariant failed')
    return cash, units, delta, fee


def summarize(points, name, config, orders):
    values = [p[name] for p in points]
    prev, peak, worst = config.capital, config.capital, 0.0
    returns, excess = [], []
    for p, value in zip(points, values):
        ret = value / prev - 1
        returns.append(ret)
        excess.append(ret - p['cash_return'])
        peak = max(peak, value)
        worst = min(worst, value / peak - 1)
        prev = value
    # First modeled session is included; calendar CAGR approximates it as one day.
    years = ((date.fromisoformat(points[-1]['date']) - date.fromisoformat(points[0]['date'])).days + 1) / 365.25
    deviation = statistics.stdev(excess)
    own = [o for o in orders if o['strategy'] == name]
    return dict(final_value=values[-1], total_return=values[-1]/config.capital-1,
                cagr=(values[-1]/config.capital)**(1/years)-1,
                max_close_drawdown=worst,
                realized_vol=statistics.stdev(returns)*math.sqrt(252),
                approximate_sharpe=(statistics.mean(excess)/deviation*math.sqrt(252)
                                    if deviation > 1e-12 else None),
                trade_count=len(own), modeled_costs=sum(o['fee'] for o in own),
                traded_notional_over_initial_capital=sum(abs(o['notional']) for o in own)/config.capital,
                average_close_equity_weight=statistics.mean(p[name+'_weight'] for p in points))


def run(rows, config=Settings(), start=None, end=None):
    config.validate()
    warmup = max(max(config.horizons), config.vol_window, config.sma_window-1) + config.signal_lag
    selected = [i for i in range(warmup, len(rows))
                if (start is None or rows[i]['date'] >= start)
                and (end is None or rows[i]['date'] <= end)]
    if len(selected) < 2:
        raise ValueError('Insufficient evaluation data after common warm-up')
    if start is not None and rows[selected[0]]['date'].year != start.year:
        raise ValueError('Requested start year unavailable after warm-up')
    eq_index, cash_index = indices(rows)
    accounts = {name: [config.capital, 0.0] for name in STRATEGIES}
    points, orders, signals = [], [], []
    for i in selected:
        row = rows[i]
        first = i == selected[0]
        def period(day):
            return day.isocalendar()[:2] if config.rebalance_frequency == 'weekly' else (day.year, day.month)
        monthly = first or period(row['date']) != period(rows[i-1]['date'])
        f = features(rows, eq_index, cash_index, i, config) if monthly else None
        if monthly:
            signals.append(dict(execution_date=row['date'].isoformat(), **f))
        point = dict(date=row['date'].isoformat(), cash_return=row['cash_return'])
        for name, (cash, units) in accounts.items():
            dividend_cash = units * row['dividend']
            cash += dividend_cash
            if monthly and (name not in ('buy_hold_95','buy_hold_reinvest') or first):
                band = config.rebalance_band if name == 'ensemble_vol_band' else 0
                cash, units, delta, fee = rebalance(cash, units, row['open'], target(name, f, config),
                                                   config.cost_bps/10000, band)
                if delta:
                    orders.append(dict(date=point['date'], strategy=name, signal_date=f['signal_date'],
                                       notional=delta, fee=fee, fill_price=row['open'],
                                       execution_type='scheduled_open'))
            if name == 'buy_hold_reinvest' and dividend_cash > 0:
                # Standard research convention: reinvest the distribution at ex-date close.
                # This is an explicit benchmark convention, not a payment-date cash model.
                notional = dividend_cash / (1 + config.cost_bps/10000)
                fee = dividend_cash - notional
                units += notional / row['close']
                cash -= dividend_cash
                orders.append(dict(date=point['date'],strategy=name,signal_date=point['date'],
                                   notional=notional,fee=fee,fill_price=row['close'],
                                   execution_type='benchmark_ex_date_close_reinvestment'))
            # Simplified end-of-session cash credit, not an exact cash-settlement model.
            cash *= 1 + row['cash_return']
            value = cash + units * row['close']
            point[name] = value
            point[name+'_weight'] = units * row['close'] / value
            accounts[name] = [cash, units]
        points.append(point)
    report = dict(status='RESEARCH ONLY; no live trading or profitability established',
                  start=points[0]['date'], end=points[-1]['date'], settings=asdict(config),
                  sessions=len(points), comparisons={name:summarize(points,name,config,orders)
                                                     for name in STRATEGIES})
    return report, points, orders, signals


def write_csv(path, items, empty_fields):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(items[0]) if items else empty_fields)
        writer.writeheader()
        writer.writerows(items)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('csv')
    p.add_argument('--start', type=date.fromisoformat)
    p.add_argument('--end', type=date.fromisoformat)
    p.add_argument('--cost-bps', type=float, default=10)
    p.add_argument('--signal-lag', type=int, default=1)
    p.add_argument('--out', default='research_results')
    a = p.parse_args()
    c = Settings(cost_bps=a.cost_bps, signal_lag=a.signal_lag)
    report, points, orders, signals = run(load_csv(a.csv), c, a.start, a.end)
    report['input_sha256'] = hashlib.sha256(Path(a.csv).read_bytes()).hexdigest()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out/'summary.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    write_csv(out/'equity.csv', points, ['date'])
    write_csv(out/'orders.csv', orders, ['date','strategy','signal_date','notional','fee','fill_price','execution_type'])
    write_csv(out/'signals.csv', signals, ['execution_date','signal_date'])
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
