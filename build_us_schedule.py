"""Optional schedule regeneration; offline audit uses the saved CSV snapshot."""
import argparse
import csv
import importlib.metadata
import json
from pathlib import Path


def main():
    import exchange_calendars as xc
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--start',default='2018-01-01')
    parser.add_argument('--end',default='2027-12-31')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if xc.__version__!='4.13.4':raise ValueError('Use the pinned exchange_calendars version 4.13.4')
    cal=xc.get_calendar('XNYS',start=args.start,end=args.end)
    with args.out.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['date','open','close']);writer.writeheader()
        for day,row in cal.schedule.loc[args.start:args.end].iterrows():
            writer.writerow(dict(date=str(day.date()),open=row['open'].isoformat(),close=row['close'].isoformat()))
    args.out.with_suffix('.json').write_text(json.dumps(dict(calendar='XNYS',
        library='exchange_calendars',version=xc.__version__,start=args.start,end=args.end,
        source='https://github.com/gerrymanoim/exchange_calendars',
        cross_check='https://www.nyse.com/trade/hours-calendars',
        note='Modeled schedule; snapshot does not guarantee future unscheduled closures or capture security-specific halts.'),indent=2))


if __name__=='__main__':main()
