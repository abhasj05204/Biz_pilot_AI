"""Acquire dated WDI observations for review, not automatic RAG ingestion."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

INDICATORS = {
    'NY.GDP.MKTP.CD': 'GDP (current US$)',
    'NY.GDP.PCAP.CD': 'GDP per capita (current US$)',
    'SP.POP.TOTL': 'Population, total',
    'IT.NET.USER.ZS': 'Individuals using the Internet (% of population)',
    'FP.CPI.TOTL.ZG': 'Inflation, consumer prices (annual %)',
    'SP.URB.TOTL.IN.ZS': 'Urban population (% of total population)',
}

def parse(payload, indicator, country):
    if not isinstance(payload, list) or len(payload) != 2 or not isinstance(payload[1], list):
        raise ValueError('Unexpected WDI response')
    if int(payload[0]['pages']) != 1:
        raise ValueError('Unexpected pagination')
    rows = []
    years = set()
    for row in payload[1]:
        if row['indicator']['id'] != indicator or row['countryiso3code'] != country:
            raise ValueError('Unexpected observation identity')
        year = int(row['date'])
        if year in years:
            raise ValueError('Duplicate observation')
        years.add(year)
        value = row['value']
        if value is not None and (type(value) not in (int, float) or not __import__('math').isfinite(value)):
            raise ValueError('Invalid observation')
        rows.append({'year': year, 'value': value})
    return sorted(rows, key=lambda row: row['year'])

def fetch(output):
    output.mkdir(parents=True, exist_ok=False)
    for indicator, label in INDICATORS.items():
        url = f'https://api.worldbank.org/v2/country/IND/indicator/{indicator}?format=json&date=2000:2025&per_page=100'
        with urlopen(Request(url, headers={'User-Agent':'BizPilotResearch/1.0'}), timeout=30) as response:
            raw = response.read(2_000_001)
        if len(raw)>2_000_000:
            raise ValueError('Response too large')
        rows = parse(json.loads(raw), indicator, 'IND')
        (output / (indicator+'.raw.json')).write_bytes(raw)
        record = {'indicator':indicator,'label':label,'country':'IND','source_url':url,
                  'retrieved_at':datetime.now(timezone.utc).isoformat(),
                  'sha256':hashlib.sha256(raw).hexdigest(),'observations':rows,
                  'approved_for_rag':False,'approved_for_training':False}
        (output / (indicator+'.json')).write_text(json.dumps(record,indent=2,allow_nan=False),encoding='utf-8')

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    fetch(parser.parse_args().output)
