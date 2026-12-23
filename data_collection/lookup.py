"""Read-only scoped evidence lookup; do not substitute missing data."""
import argparse
import json
from pathlib import Path
import sqlite3


def exact(path,series,period,geography,segment,metric):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True) as connection:
        row=connection.execute('SELECT payload FROM observations WHERE series=? AND period=? AND geography=? AND segment=? AND metric=?',
                               (series,period,geography,segment,metric)).fetchone()
    return {'status':'matched',**json.loads(row[0])} if row else {'status':'abstain','reason':'No observed value for this exact scope'}


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('database',type=Path)
    for key in ('series','period','geography','segment','metric'):
        p.add_argument(key)
    a=p.parse_args()
    print(json.dumps(exact(a.database,a.series,a.period,a.geography,a.segment,a.metric),indent=2))
