"""Frozen, cash-only 5-minute research replay. No broker interface."""
from collections import defaultdict
from datetime import datetime, time, timedelta
import math
from zoneinfo import ZoneInfo
from research_engine import rebalance

NY = ZoneInfo('America/New_York')
STRATEGIES = ('cash', 'session_hold', 'opening_range_breakout')


def sessions(rows):
    """Reject malformed data; exclude incomplete regular sessions explicitly."""
    grouped = defaultdict(list)
    previous = None
    for row in rows:
        stamp = row['timestamp']
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError('Timezone-aware timestamps required')
        if previous is not None and stamp <= previous:
            raise ValueError('Timestamps must be unique and increasing')
        previous = stamp
        local = stamp.astimezone(NY)
        # Provider rows outside regular hours are not traded.
        if not time(9, 30) <= local.time() < time(16):
            continue
        grouped[local.date()].append(row)
    valid, excluded = [], []
    for day, bars in sorted(grouped.items()):
        expected = [datetime.combine(day, time(9, 30), NY) + timedelta(minutes=5*k)
                    for k in range(78)]
        if [r['timestamp'].astimezone(NY) for r in bars] != expected:
            excluded.append(dict(date=day.isoformat(), bars=len(bars), reason='irregular_or_incomplete_grid'))
            continue
        okay = True
        for r in bars:
            vals = [r.get(k) for k in ('open','high','low','close','volume')]
            if any(v is None or not isinstance(v, (int,float)) or not math.isfinite(v) for v in vals):
                okay = False; break
            if min(vals[:4]) <= 0 or r['volume'] < 0 or not r['low'] <= min(r['open'],r['close']) <= max(r['open'],r['close']) <= r['high']:
                okay = False; break
        if not okay:
            excluded.append(dict(date=day.isoformat(), bars=len(bars), reason='invalid_ohlcv'))
            continue
        valid.append(bars)
    return valid, excluded


def replay(rows, cost_bps=5, capital=10000, cap=.95, entry_delay_bars=1):
    if type(entry_delay_bars) is not int or entry_delay_bars not in (1, 2, 3):
        raise ValueError('Entry delay must be 1, 2 or 3 five-minute bars')
    if not all(math.isfinite(x) for x in (cost_bps,capital,cap)) or not 0 <= cost_bps < 10000 or capital <= 0 or not 0 < cap <= 1:
        raise ValueError('Invalid replay settings')
    groups, excluded = sessions(rows)
    if not groups:
        raise ValueError('No complete regular sessions')
    accounts = {name:[capital,0.] for name in STRATEGIES}
    peaks = {name:capital for name in STRATEGIES}
    worst = {name:0. for name in STRATEGIES}
    orders, points, signals = [], [], []
    rate = cost_bps / 10000
    for bars in groups:
        range_high = None
        triggered = False
        pending = None
        for k, bar in enumerate(bars):
            stamp = bar['timestamp'].isoformat()
            if k == 6:
                range_high = max(r['high'] for r in bars[:6])
            for name in STRATEGIES:
                cash, units = accounts[name]
                weight = None
                signal_at = None
                if k == 77 and units > 0:
                    weight = 0; signal_at = 'scheduled_15:55_open'
                elif name == 'session_hold' and k == 0:
                    weight = cap; signal_at = 'scheduled_09:30_open'
                elif name == 'opening_range_breakout' and pending and k == pending[0] and k < 77:
                    weight = cap; signal_at = pending[1]
                if weight is not None:
                    cash, units, delta, fee = rebalance(cash, units, bar['open'], weight, rate)
                    if delta:
                        orders.append(dict(timestamp=stamp, strategy=name, signal_at=signal_at,
                            notional=delta, fee=fee, fill_price=bar['open']))
                value = cash + units * bar['close']
                peaks[name] = max(peaks[name], value)
                worst[name] = min(worst[name], value/peaks[name]-1)
                points.append(dict(timestamp=stamp, strategy=name, value=value,
                                   equity_weight=units*bar['close']/value))
                accounts[name] = [cash,units]
            # Only completed close triggers next-bar execution. Latest trigger 15:45.
            if 6 <= k <= 75 and not triggered and bar['close'] > range_high:
                triggered = True
                available = bar['timestamp'] + timedelta(minutes=5)
                pending = (k+entry_delay_bars, available.isoformat())
                signals.append(dict(strategy='opening_range_breakout',
                    signal_bar_start=stamp, available_at=available.isoformat(), range_high=range_high))
        if any(abs(account[1]) > 1e-8 for account in accounts.values()):
            raise AssertionError('Intraday positions must end flat')
    result = {}
    for name in STRATEGIES:
        own = [o for o in orders if o['strategy'] == name]
        result[name] = dict(final_value=accounts[name][0], total_return=accounts[name][0]/capital-1,
            max_bar_close_drawdown=worst[name], trade_count=len(own),
            modeled_costs=sum(o['fee'] for o in own),
            turnover=sum(abs(o['notional']) for o in own)/capital)
    return dict(start=groups[0][0]['timestamp'].isoformat(), end=groups[-1][-1]['timestamp'].isoformat(),
                sessions=len(groups), excluded=excluded, comparisons=result), points, orders, signals
