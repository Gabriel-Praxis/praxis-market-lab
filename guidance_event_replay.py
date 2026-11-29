"""Offline event sleeves. Historical proxies are explicit; no fitted model/orders."""
from bisect import bisect_left, bisect_right
from datetime import date, datetime, timezone
import json
import math
from pathlib import Path
from research_engine import rebalance

POLICIES=('cash','always_long','price_only_positive_momentum','price_plus_guidance_cut_veto')


def load_prices(path, symbol):
    raw=json.loads(Path(path).read_text())['chart']['result'][0]
    if raw['meta'].get('symbol')!=symbol or raw['meta'].get('dataGranularity')!='1d':
        raise ValueError('Requested symbol and daily resolution required')
    quote=raw['indicators']['quote'][0];adjusted=raw['indicators']['adjclose'][0]['adjclose']
    result=[]
    for i,stamp in enumerate(raw['timestamp']):
        values=[quote['open'][i],quote['close'][i],adjusted[i]]
        if any(v is None or not math.isfinite(v) or v<=0 for v in values):
            raise ValueError('Missing/invalid daily price; do not silently skip sessions')
        day=datetime.fromtimestamp(stamp,timezone.utc).date()
        if result and day<=result[-1]['date']:raise ValueError('Unique ascending daily dates required')
        factor=adjusted[i]/quote['close'][i]
        result.append(dict(date=day,open=quote['open'][i]*factor,close=adjusted[i]))
    return result


def event_window(prices, market, release_date, entry_offset=1, horizon=5):
    if type(entry_offset) is not int or type(horizon) is not int or entry_offset not in (1,2) or horizon not in (5,20):
        raise ValueError('Unsupported predeclared event window')
    release=date.fromisoformat(release_date);dates=[r['date'] for r in prices]
    # A strictly pre-release-day price feature avoids using announcement-day closes.
    signal=bisect_left(dates,release)-1
    entry=bisect_right(dates,release)+entry_offset-1;end=entry+horizon-1
    if signal<20 or end>=len(prices):raise ValueError('Insufficient resolved price data')
    indexed={r['date']:r for r in market}
    expected=[r['date'] for r in market if prices[signal-20]['date']<=r['date']<=prices[end]['date']]
    if dates[signal-20:end+1]!=expected:
        raise ValueError('Stock and market calendar coverage differ in the event window')
    needed=[prices[signal-20],prices[signal],*prices[entry:end+1]]
    if any(r['date'] not in indexed for r in needed):
        raise ValueError('Matched market sessions missing')
    stock_momentum=prices[signal]['close']/prices[signal-20]['close']-1
    market_momentum=indexed[prices[signal]['date']]['close']/indexed[prices[signal-20]['date']]['close']-1
    stock_return=prices[end]['close']/prices[entry]['open']-1
    market_return=indexed[prices[end]['date']]['close']/indexed[prices[entry]['date']]['open']-1
    return dict(signal_date=prices[signal]['date'].isoformat(),entry_date=prices[entry]['date'].isoformat(),
        exit_date=prices[end]['date'].isoformat(),stock_momentum=stock_momentum,
        market_momentum=market_momentum,excess_momentum=stock_momentum-market_momentum,
        stock_return_gross=stock_return,market_return_gross=market_return,
        market_adjusted_gross=stock_return-market_return),prices[entry:end+1]


def weights(feature, excess_momentum, cap=.95):
    if feature.get('eligible') is not True or feature.get('direction') not in ('midpoint_up','midpoint_down','unchanged'):
        raise ValueError('A resolved comparable guidance feature is required')
    if not math.isfinite(excess_momentum) or not math.isfinite(cap) or not 0<cap<=1:
        raise ValueError('Invalid policy inputs')
    price=cap if excess_momentum>0 else 0
    return dict(cash=0,always_long=cap,price_only_positive_momentum=price,
        price_plus_guidance_cut_veto=0 if feature['direction']=='midpoint_down' else price)


def sleeve(bars, weight, cost_bps, capital=10000):
    if not bars or not all(math.isfinite(v) for v in (weight,cost_bps,capital)) or not 0<=weight<=1 or not 0<=cost_bps<10000 or capital<=0:
        raise ValueError('Invalid sleeve settings')
    cash,units,notional,buy_fee=rebalance(capital,0,bars[0]['open'],weight,cost_bps/10000)
    invested=units*bars[0]['open'];values=[cash+units*r['close'] for r in bars]
    cash,units,sale,sell_fee=rebalance(cash,units,bars[-1]['close'],0,cost_bps/10000)
    values[-1]=cash;peak=capital;worst=0
    for value in values:peak=max(peak,value);worst=min(worst,value/peak-1)
    return dict(final_value=cash,total_return=cash/capital-1,
        max_close_drawdown=worst,entry_exposure=invested/capital,
        modeled_costs=buy_fee+sell_fee,trade_count=2 if invested>0 else 0)
