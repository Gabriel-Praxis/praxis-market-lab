"""Offline calendar-aware quality audit. Never fills missing bars or places orders."""
import csv
import argparse
import json
from datetime import datetime, timedelta, date
import math
from pathlib import Path
from intraday_research import NY


def load_schedule(path):
    schedule={}
    with Path(path).open(newline='') as stream:
        for row in csv.DictReader(stream):
            day=date.fromisoformat(row['date'])
            opening=datetime.fromisoformat(row['open'])
            closing=datetime.fromisoformat(row['close'])
            if any(x.tzinfo is None or x.utcoffset() is None for x in (opening,closing)) or closing<=opening:
                raise ValueError('Invalid calendar interval')
            if opening.astimezone(NY).date()!=day or closing.astimezone(NY).date()!=day or day in schedule:
                raise ValueError('Ambiguous calendar date')
            schedule[day]=(opening,closing)
    return schedule


def load_bars(path):
    with Path(path).open(newline='') as stream:
        reader=csv.DictReader(stream)
        fields=('open','high','low','close','volume')
        if not {'timestamp',*fields}<=set(reader.fieldnames or []):
            raise ValueError('Required CSV columns: timestamp,open,high,low,close,volume')
        return [dict(timestamp=datetime.fromisoformat(row['timestamp']),
                     **{k:float(row[k]) if row[k] else None for k in fields})
                for row in reader]


def audit(rows, schedule, start, end):
    if start>end:raise ValueError('Invalid audit interval')
    observed={};previous=None;outside_interval=0;non_session=[]
    for row in rows:
        stamp=row['timestamp']
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError('Timezone-aware timestamps required')
        if previous is not None and stamp<=previous:
            raise ValueError('Duplicate or out-of-order timestamps')
        previous=stamp
        day=stamp.astimezone(NY).date()
        if not start<=day<=end:
            outside_interval+=1;continue
        if day not in schedule:
            non_session.append(stamp.isoformat());continue
        observed.setdefault(day,[]).append(row)
    records=[]
    for day,(opening,closing) in sorted(schedule.items()):
        if not start<=day<=end:continue
        duration=(closing-opening).total_seconds()/60
        if duration<=0 or duration%5:raise ValueError('Calendar is not a five-minute grid')
        grid={opening+timedelta(minutes=5*k) for k in range(int(duration/5))}
        bars=observed.get(day,[])
        actual={r['timestamp'] for r in bars if opening<=r['timestamp']<closing}
        invalid=[]
        for row in bars:
            if row['timestamp'] not in grid:continue
            values=[row.get(k) for k in ('open','high','low','close','volume')]
            okay=all(isinstance(v,(int,float)) and math.isfinite(v) for v in values)
            if okay:
                okay=min(values[:4])>0 and values[4]>=0 and row['low']<=min(row['open'],row['close'])<=max(row['open'],row['close'])<=row['high']
            if not okay:invalid.append(row['timestamp'].isoformat())
        missing=sorted(grid-actual)
        off_grid=sorted(actual-grid)
        records.append(dict(date=day.isoformat(),open=opening.isoformat(),close=closing.isoformat(),
            scheduled_early_close=duration<390,expected_bars=len(grid),observed_regular_bars=len(actual),
            whole_session_missing=not actual,missing_bars=[t.isoformat() for t in missing],
            off_grid_bars=[t.isoformat() for t in off_grid],invalid_bars=invalid,
            close_boundary_rows=sum(r['timestamp']==closing for r in bars),
            other_outside_session_rows=sum(r['timestamp']<opening or r['timestamp']>closing for r in bars),
            complete=not missing and not off_grid and not invalid))
    return dict(start=start.isoformat(),end=end.isoformat(),expected_sessions=len(records),
        complete_sessions=sum(r['complete'] for r in records),
        scheduled_early_sessions=sum(r['scheduled_early_close'] for r in records),
        wholly_missing_sessions=sum(r['whole_session_missing'] for r in records),
        missing_bar_count=sum(len(r['missing_bars']) for r in records),
        off_grid_bar_count=sum(len(r['off_grid_bars']) for r in records),
        invalid_bar_count=sum(len(r['invalid_bars']) for r in records),
        non_session_rows=non_session,outside_audit_interval_rows=outside_interval,sessions=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv',type=Path)
    parser.add_argument('--schedule',type=Path,required=True)
    parser.add_argument('--start',type=date.fromisoformat,required=True)
    parser.add_argument('--end',type=date.fromisoformat,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    result=audit(load_bars(args.csv),load_schedule(args.schedule),args.start,args.end)
    args.out.write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!='sessions'},indent=2))
