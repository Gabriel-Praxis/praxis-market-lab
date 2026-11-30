"""Prospective shadow books and broker-journal accounting. No order transport."""
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from execution_core import CoreError, canonical, number, stamp, timestamp

PLAN_FILE = Path(__file__).resolve().parent/'PAPER_COMPARISON_PLAN_V1.json'


def schedule_key(profile, day):
    if profile == 'daily': return day.isoformat()
    if profile == 'weekly':
        iso = day.isocalendar()
        return f'{iso.year}-W{iso.week:02}'
    if profile == 'monthly': return day.strftime('%Y-%m')
    if profile == 'quarterly': return f'{day.year}-Q{(day.month-1)//3+1}'
    if profile == 'yearly': return str(day.year)
    if profile == 'longterm': return str(day.year//2*2)
    raise CoreError('INVALID_PROFILE')


def fresh_quote(quote, now, max_age=60):
    try:
        bid,ask = number(quote['bid']),number(quote['ask'])
        age=(timestamp(now)-timestamp(quote['at'])).total_seconds()
        return 0 < bid <= ask and -2 <= age <= max_age
    except (KeyError,TypeError,ValueError,CoreError):
        return False


def paper_accounting(journal,quotes,now,verified,capital='1000',references=None):
    """Own cumulative fills only. Fees/flows/arrival slippage are not inferred."""
    held,cost,realized,turnover = {},{},Decimal(0),Decimal(0)
    orders_with_fills=0
    shortfall_notional=Decimal(0)
    reference_notional=Decimal(0)
    references=references or {}
    review=journal.get('paused',False)
    for row in journal['intents']:
        payload=json.loads(row['payload'])
        if row['state'] in ('UNKNOWN','DISPATCHING'):
            review=True
        qty,notional=number(row['filled_qty']),number(row['filled_notional'])
        if qty<0 or notional<0 or (qty>0 and notional==0):
            review=True
            continue
        if not qty:continue
        orders_with_fills+=1
        symbol=payload['symbol']
        turnover+=notional
        old_qty,old_cost=held.get(symbol,Decimal(0)),cost.get(symbol,Decimal(0))
        if payload['side']=='buy':
            held[symbol],cost[symbol]=old_qty+qty,old_cost+notional
        else:
            if old_qty < qty:
                review=True
                continue
            basis=old_cost*qty/old_qty
            realized+=notional-basis
            held[symbol],cost[symbol]=old_qty-qty,old_cost-basis
        ref=references.get(row['client_id'])
        if ref:
            mid=(number(ref['bid'])+number(ref['ask']))/2
            reference_notional+=mid*qty
            shortfall_notional+=(notional-mid*qty)*(1 if payload['side']=='buy' else -1)
    marked=Decimal(0)
    for symbol,qty in held.items():
        if not qty:continue
        if symbol not in quotes or not fresh_quote(quotes[symbol],now):
            review=True
        else:
            marked+=qty*number(quotes[symbol]['bid'])-cost[symbol]
    usable=bool(verified and not review)
    events=journal.get('events',[])
    return dict(kind='OWN_PAPER_FILL_JOURNAL',valid_mark=usable,
                marked_gross_pnl=str(realized+marked) if usable else None,
                realized_gross_pnl=str(realized) if usable else None,
                unrealized_gross_pnl=str(marked) if usable else None,
                strategy_book_capital=capital,filled_notional=str(turnover),
                turnover_multiple=str(turnover/number(capital)),orders_with_fills=orders_with_fills,
                observed_fill_updates=sum(e['kind']=='ORDER_OBSERVED' and number(json.loads(e['detail']).get('new_fill_qty','0'))>0 for e in events),
                rejected_orders=sum(r['state']=='REJECTED' for r in journal['intents']),
                blocked_decisions=sum(r['state']=='BLOCKED' for r in journal['intents']),
                uncertain_orders=sum(r['state'] in ('UNKNOWN','DISPATCHING') for r in journal['intents']),
                decision_price_shortfall_bps=str(shortfall_notional/reference_notional*10000) if reference_notional else None,
                actual_fees=None,net_pnl=None,cashflow_adjusted_account_return=None,
                limits='Gross own-fill mark only. Fees, cash flows, dividends and arrival-price slippage are not established.')


class ShadowTrial:
    def __init__(self,db,plan_path=PLAN_FILE,mode='PROSPECTIVE'):
        if mode not in ('PROSPECTIVE','OFFLINE_FIXTURE'):
            raise CoreError('INVALID_TRIAL_MODE')
        self.db,self.mode=db,mode
        self.plan=json.loads(Path(plan_path).read_text())
        self.plan_hash=hashlib.sha256(canonical(self.plan).encode()).hexdigest()
        self._validate_plan()
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS trial_meta (key TEXT PRIMARY KEY,value TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS trial_books (
            id TEXT PRIMARY KEY,symbol TEXT,profile TEXT,cost_bps INTEGER,policy TEXT,
            cash TEXT,qty INTEGER,turnover TEXT,modeled_cost TEXT,peak TEXT,drawdown TEXT,
            first_at TEXT,last_at TEXT,last_day TEXT,last_quote TEXT,decisions INTEGER DEFAULT 0,
            fills INTEGER DEFAULT 0,skips INTEGER DEFAULT 0,gaps INTEGER DEFAULT 0);
          CREATE TABLE IF NOT EXISTS trial_decisions (
            book_id TEXT,period TEXT,observed_at TEXT,source_quote TEXT,exposure TEXT,signal TEXT,
            state TEXT,PRIMARY KEY(book_id,period));
          CREATE TABLE IF NOT EXISTS trial_daily (
            book_id TEXT,day TEXT,observed_at TEXT,equity TEXT,PRIMARY KEY(book_id,day));
          CREATE TABLE IF NOT EXISTS trial_events (
            id INTEGER PRIMARY KEY,at TEXT,book_id TEXT,code TEXT,detail TEXT);
        ''')
        frozen=canonical(dict(plan=self.plan,mode=mode))
        old=self.db.execute("SELECT value FROM trial_meta WHERE key='frozen'").fetchone()
        if old and old[0]!=frozen:raise CoreError('TRIAL_PLAN_OR_MODE_CHANGED')
        self.db.execute("INSERT OR IGNORE INTO trial_meta VALUES ('frozen',?)",(frozen,))
        self.code='AWAITING_FRESH_OBSERVATION' if self.db.execute('SELECT 1 FROM trial_books LIMIT 1').fetchone() else 'NOT_ENROLLED'

    def _validate_plan(self):
        p=self.plan
        if (p['version']!=1 or p['feed']!='iex' or p['symbols']!=['SPY','QQQ','IWM']
                or p['policies']!=['fixed_trend','adaptive_challenger','buy_and_hold','cash']
                or p['profiles']!=['daily','weekly','monthly','quarterly','yearly','longterm']
                or p['one_way_cost_bps']!=[5,10,25] or p['primary_cost_bps']!=5
                or number(p['capital'])!=1000 or number(p['allocation_budget'])!=900
                or p['quote_max_age_seconds']!=60 or p['maximum_signal_wait_seconds']!=300):
            raise CoreError('INVALID_FROZEN_TRIAL_PLAN')
        timestamp(p['frozen_at'])

    def event(self,at,book,code,detail):
        self.db.execute('INSERT INTO trial_events(at,book_id,code,detail) VALUES (?,?,?,?)',
                        (stamp(at),book,code,canonical(detail)))

    def tick(self,now,local_date,quotes,signals,weights,histories,is_open):
        if self.mode=='PROSPECTIVE' and timestamp(now)<timestamp(self.plan['frozen_at']):
            self.code='BEFORE_PLAN_FREEZE';return
        if not is_open:
            self.code='MARKET_CLOSED';return
        if any(not fresh_quote(quotes.get(s,{}),now) for s in self.plan['symbols']):
            self.code='STALE_OR_INVALID_QUOTE';return
        if any(timestamp(quotes[s]['at'])>timestamp(now) for s in self.plan['symbols']):
            self.code='FUTURE_QUOTE';return
        for symbol in self.plan['symbols']:
            old=self.db.execute('SELECT last_quote FROM trial_books WHERE symbol=? AND last_quote IS NOT NULL LIMIT 1',(symbol,)).fetchone()
            if old and timestamp(quotes[symbol]['at'])<timestamp(json.loads(old[0])['at']):
                self.code='QUOTE_TIME_REGRESSION';return
        if any(s not in signals or not Decimal('.1')<=number(weights[s])<=Decimal('.9') for s in self.plan['symbols']):
            raise CoreError('INVALID_TRIAL_SIGNAL_OR_WEIGHT')
        for s in self.plan['symbols']:
            signal=signals[s]
            if (signal['trend'] not in (0,1) or signal['momentum'] not in (0,1)
                    or signal['source_date']>=local_date):
                raise CoreError('INCOMPLETE_OR_INVALID_TRIAL_SIGNAL')
        self.db.execute('BEGIN IMMEDIATE')
        try:
            for s in self.plan['symbols']:
                for profile in self.plan['profiles']:
                    for bps in self.plan['one_way_cost_bps']:
                        for policy in self.plan['policies']:
                            self._observe(s,profile,bps,policy,now,local_date,quotes[s],signals[s],number(weights[s]),histories[s])
            self.db.execute('COMMIT')
        except BaseException:
            self.db.execute('ROLLBACK');raise
        self.code='OBSERVED'

    def _observe(self,symbol,profile,bps,policy,now,day,quote,signal,weight,history):
        identifier=hashlib.sha256(canonical([self.plan_hash,self.mode,symbol,profile,bps,policy]).encode()).hexdigest()[:28]
        self.db.execute('INSERT OR IGNORE INTO trial_books(id,symbol,profile,cost_bps,policy,cash,qty,turnover,modeled_cost,peak,drawdown,first_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                        (identifier,symbol,profile,bps,policy,'1000',0,'0','0','1000','0',stamp(now)))
        book=dict(self.db.execute('SELECT * FROM trial_books WHERE id=?',(identifier,)).fetchone())
        if book['last_at'] and timestamp(now)<=timestamp(book['last_at']):return
        bid,ask=number(quote['bid']),number(quote['ask'])
        if book['last_day']:
            missed=[d for d in history if book['last_day']<d<day]
            intraday=day==book['last_day'] and (timestamp(now)-timestamp(book['last_at'])).total_seconds()>300
            if missed or intraday:
                book['gaps']+=max(1,len(missed))
                self.event(now,identifier,'OBSERVATION_GAP',dict(missing_completed_sessions=len(missed),intraday_gap=intraday))
        pending=self.db.execute("SELECT * FROM trial_decisions WHERE book_id=? AND state='PENDING' ORDER BY observed_at LIMIT 1",(identifier,)).fetchone()
        if pending:
            age=(timestamp(now)-timestamp(pending['observed_at'])).total_seconds()
            if age>self.plan['maximum_signal_wait_seconds']:
                self.db.execute("UPDATE trial_decisions SET state='EXPIRED' WHERE book_id=? AND period=?",(identifier,pending['period']))
                book['skips']+=1
                self.event(now,identifier,'MODEL_DECISION_EXPIRED',dict(period=pending['period']))
            elif timestamp(quote['at'])>timestamp(pending['source_quote']) and timestamp(quote['at'])>timestamp(pending['observed_at']):
                target=int(number(self.plan['allocation_budget'])*number(pending['exposure'])/ask)
                delta=target-book['qty']
                price=ask if delta>0 else bid
                notional=abs(delta)*price
                fee=notional*Decimal(bps)/10000
                if delta>0 and notional+fee>number(book['cash']):
                    book['skips']+=1;state='CASH_BLOCKED'
                else:
                    book['cash']=str(number(book['cash'])-delta*price-fee)
                    book['qty']=target
                    book['turnover']=str(number(book['turnover'])+notional)
                    book['modeled_cost']=str(number(book['modeled_cost'])+fee)
                    book['fills']+=int(delta!=0);state='MODELED' if delta else 'NO_CHANGE'
                    self.event(now,identifier,'MODEL_ACTION',dict(qty_delta=delta,price=str(price),modeled_cost=str(fee),quote_at=quote['at']))
                self.db.execute('UPDATE trial_decisions SET state=? WHERE book_id=? AND period=?',(state,identifier,pending['period']))
        period=schedule_key(profile,datetime.fromisoformat(day).date())
        if policy in ('buy_and_hold','cash'):period='INITIAL'
        exists=self.db.execute('SELECT 1 FROM trial_decisions WHERE book_id=? AND period=?',(identifier,period)).fetchone()
        if not exists:
            exposure={'fixed_trend':number(signal['trend']),
                      'adaptive_challenger':weight*signal['trend']+(1-weight)*signal['momentum'],
                      'buy_and_hold':Decimal(1),'cash':Decimal(0)}[policy]
            evidence=dict(trend=signal['trend'],momentum=signal['momentum'],trend_weight=str(weight),source_date=signal['source_date'])
            self.db.execute('INSERT INTO trial_decisions VALUES (?,?,?,?,?,?,?)',
                            (identifier,period,stamp(now),stamp(quote['at']),str(exposure),canonical(evidence),'PENDING'))
            book['decisions']+=1
        equity=number(book['cash'])+book['qty']*bid
        peak=max(number(book['peak']),equity)
        drawdown=min(number(book['drawdown']),equity/peak-1)
        self.db.execute('UPDATE trial_books SET cash=?,qty=?,turnover=?,modeled_cost=?,peak=?,drawdown=?,last_at=?,last_day=?,last_quote=?,decisions=?,fills=?,skips=?,gaps=? WHERE id=?',
                        (book['cash'],book['qty'],book['turnover'],book['modeled_cost'],str(peak),str(drawdown),stamp(now),day,canonical(quote),book['decisions'],book['fills'],book['skips'],book['gaps'],identifier))
        self.db.execute('INSERT INTO trial_daily VALUES (?,?,?,?) ON CONFLICT(book_id,day) DO UPDATE SET observed_at=excluded.observed_at,equity=excluded.equity',
                        (identifier,day,stamp(now),str(equity)))

    def summary(self):
        rows=[]
        for book in self.db.execute('SELECT * FROM trial_books ORDER BY symbol,profile,cost_bps,policy'):
            quote=json.loads(book['last_quote']) if book['last_quote'] else None
            equity=number(book['cash'])+book['qty']*number(quote['bid']) if quote else number(book['cash'])
            sessions=self.db.execute('SELECT COUNT(*) FROM trial_daily WHERE book_id=?',(book['id'],)).fetchone()[0]
            rows.append(dict(symbol=book['symbol'],profile=book['profile'],cost_bps=book['cost_bps'],policy=book['policy'],
                             equity=str(equity),net_modeled_return=str(equity/number(self.plan['capital'])-1),
                             sampled_drawdown=book['drawdown'],modeled_cost=book['modeled_cost'],
                             turnover_multiple=str(number(book['turnover'])/number(self.plan['capital'])),
                             modeled_actions=book['fills'],skipped_decisions=book['skips'],observation_gaps=book['gaps'],
                             scheduled_decisions=book['decisions'],observed_sessions=sessions,first_at=book['first_at'],last_at=book['last_at']))
        cohorts=[]
        groups={}
        for row in rows:groups.setdefault((row['symbol'],row['profile'],row['cost_bps']),{})[row['policy']]=row
        for (symbol,profile,bps),group in groups.items():
            sufficient=(len(group)==4 and all(r['observed_sessions']>=self.plan['minimum_observed_sessions'] for r in group.values())
                        and all(group[p]['scheduled_decisions']>=self.plan['minimum_scheduled_decisions'] for p in ('fixed_trend','adaptive_challenger')))
            review=any(r['observation_gaps'] or r['skipped_decisions'] or number(r['sampled_drawdown'])<number(self.plan['review_drawdown_threshold']) for r in group.values())
            verdict='INSUFFICIENT_OBSERVATIONS'
            if sufficient:
                verdict=('REVIEW_GAPS_SKIPS_OR_DRAWDOWN' if review else
                         'CHALLENGER_AHEAD_AT_THIS_MARK' if number(group['adaptive_challenger']['net_modeled_return'])>
                         max(number(group[p]['net_modeled_return']) for p in ('fixed_trend','buy_and_hold','cash')) else
                         'CHALLENGER_NOT_AHEAD_OF_ALL_CONTROLS')
            cohorts.append(dict(symbol=symbol,profile=profile,cost_bps=bps,verdict=verdict,
                                sufficient_observations=sufficient,review_required=review))
        return dict(kind='SHADOW_MODEL_NOT_BROKER_PROFIT',mode=self.mode,code=self.code,plan_sha256=self.plan_hash,
                    frozen_at=self.plan['frozen_at'],capital=self.plan['capital'],allocation_budget=self.plan['allocation_budget'],
                    primary_cost_bps=self.plan['primary_cost_bps'],minimum_observed_sessions=self.plan['minimum_observed_sessions'],
                    minimum_scheduled_decisions=self.plan['minimum_scheduled_decisions'],books=rows,cohorts=cohorts,
                    automatic_promotion=False,news_policy_enabled=False)
