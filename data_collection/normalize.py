"""Build a private data snapshot with factual lookup and separate ML tables."""
import argparse
import collections
import csv
from datetime import date
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import sqlite3
import zipfile
import pandas as pd
from fetch import CATALOG, jobs

ROOT=Path(__file__).resolve().parent
KEY=('series','period','geography','segment','metric')
TAGS={
 'us-gaap': {
 'RevenueFromContractWithCustomerExcludingAssessedTax':'revenue',
 'Revenues':'revenue',
 'SalesRevenueNet':'revenue',
 'CostOfRevenue':'cost of revenue',
 'CostOfGoodsAndServicesSold':'cost of revenue',
 'GrossProfit':'gross profit','OperatingIncomeLoss':'operating income',
 'NetIncomeLoss':'net income','NetCashProvidedByUsedInOperatingActivities':'operating cash flow',
 'PaymentsToAcquirePropertyPlantAndEquipment':'capital expenditure',
 'ResearchAndDevelopmentExpense':'research and development expense',
 'SellingGeneralAndAdministrativeExpense':'SG&A expense',
 'Assets':'assets','Liabilities':'liabilities','StockholdersEquity':'equity',
 'CashAndCashEquivalentsAtCarryingValue':'cash and equivalents',
 'InventoryNet':'inventory','AssetsCurrent':'current assets','LiabilitiesCurrent':'current liabilities'},
 'ifrs-full':{
 'Revenue':'revenue','CostOfSales':'cost of revenue','GrossProfit':'gross profit',
 'ProfitLoss':'net income','ProfitLossFromOperatingActivities':'operating income',
 'CashFlowsFromUsedInOperatingActivities':'operating cash flow','PurchaseOfPropertyPlantAndEquipment':'capital expenditure',
 'Assets':'assets','Liabilities':'liabilities','Equity':'equity','CashAndCashEquivalents':'cash and equivalents',
 'Inventories':'inventory','CurrentAssets':'current assets','CurrentLiabilities':'current liabilities'}
}
STOCK={'assets','liabilities','equity','cash and equivalents','inventory','current assets','current liabilities'}


def read(path):
    return json.loads(path.read_text())


def finite(x):
    return type(x) in (int,float) and math.isfinite(x)


def wdi(raw):
    rows=[]; coverage=[]; sources={}
    for group,codes in CATALOG['indicators'].items():
        for code in codes:
            path=raw/f'wdi_{code}.json'
            meta=raw/f'meta_{code}.json'
            if not path.is_file() or not meta.is_file():
                coverage.append({'indicator':code,'group':group,'status':'unavailable'})
                continue
            header,items=read(path)
            mh,ms=read(meta)
            assert header['pages']==1 and header['total']==len(items)
            assert str(header['sourceid'])=='2'
            m=next(x for x in ms if x['id']==code and str(x['source']['id'])=='2')
            sid='wdi:'+code
            sources[sid]={'title':m['name'],'definition':m['sourceNote'],'provider':m['sourceOrganization'],
                          'url':'https://data.worldbank.org/indicator/'+code,'terms':'https://www.worldbank.org/ext/en/legal/terms-conditions/datasets',
                          'release_approved':False,'license_note':'World Bank default open data terms; third-party exceptions require review before public release.',
                          'last_updated':header['lastupdated'],'unit_as_published':m.get('unit','')}
            count=missing=forecast=0
            for x in items:
                assert x['indicator']['id']==code and x['countryiso3code'] in CATALOG['countries']
                assert CATALOG['start_year']<=int(x['date'])<=CATALOG['end_year']
                if x['obs_status']=='F':
                    forecast+=1;continue
                if x['value'] is None:
                    missing+=1;continue
                assert finite(x['value'])
                # WDI indicator titles carry units when the API unit field is blank.
                rows.append(dict(series='wdi:'+code,period=x['date'],geography=x['country']['value'],segment='national',
                     metric=m['name'],relation='=',value=x['value'],unit=x.get('unit') or m.get('unit') or 'as specified in indicator title and definition',
                     source=m['sourceOrganization'],url=sources[sid]['url'],scope='Annual national indicator; includes estimates where reported. No substitution for a locality.',
                     source_id=sid,country_code=x['countryiso3code'],observation_status=x['obs_status'],footnote=x.get('footnote','')))
                count+=1
            coverage.append(dict(indicator=code,group=group,status='collected',observations=count,missing=missing,forecast_excluded=forecast,expected=len(items)))
    return rows,sources,coverage


def sec(raw):
    rows=[];coverage=[]
    for name,cik in CATALOG['companies'].items():
        p=raw/(name+'.json')
        if not p.is_file():
            coverage.append({'company':name,'status':'unavailable'});continue
        obj=read(p)
        assert int(obj['cik'])==int(cik)
        selected={}
        for ns,tags in TAGS.items():
            for priority,(tag,metric) in enumerate(tags.items()):
                fact=obj['facts'].get(ns,{}).get(tag)
                if not fact:continue
                for unit,entries in fact['units'].items():
                    if unit not in ('USD','INR'):continue
                    for x in entries:
                        if x.get('form') not in ('10-K','10-K/A','20-F','20-F/A') or not finite(x.get('val')):continue
                        end=date.fromisoformat(x['end'])
                        if not 2010<=end.year<=2025:continue
                        if x.get('filed','')>'2026-12-23':continue
                        if metric in STOCK:
                            if x.get('start'):continue
                        elif not x.get('start') or not 330 <= (end-date.fromisoformat(x['start'])).days <= 400:continue
                        key=(end.isoformat(),metric,unit)
                        prev=selected.get(key)
                        # Prefer canonical tags, latest restated available report within a tag.
                        rank=(-priority,x['filed'],x['accn'])
                        if prev is None or rank>prev[0]:
                            selected[key]=(rank,ns,tag,x)
        for (end,metric,unit),(_,ns,tag,x) in sorted(selected.items()):
            rows.append(dict(series='sec:'+str(int(cik)),period=end,geography=obj['entityName'],segment='consolidated '+unit,metric=metric,
                       relation='=',value=x['val'],unit=unit,source='SEC EDGAR '+ns+':'+tag,url=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{x["accn"].replace("-","")}/',
                       scope='Historical filing fact. Fiscal period end, not calendar year; consolidated annual flow or instant balance. Latest available filing for preferred tag; not point-in-time.',start=x.get('start',''),filed=x['filed'],accession=x['accn'],tag=tag,taxonomy=ns))
        coverage.append({'company':name,'entity':obj['entityName'],'status':'collected','facts':len(selected)})
    return rows,coverage


def write_csv(frame,path):
    frame.to_csv(path,index=False,compression={'method':'gzip','mtime':0})


def uci(raw,out):
    stats={};aggs=[]
    def note(label,frame,clean):
        stats[label]={'raw_rows':len(frame),'output_rows':len(clean),'columns':list(clean.columns),
                      'null_cells':int(frame.isna().sum().sum()),'exact_duplicate_rows':int(frame.duplicated().sum())}
        write_csv(clean,out/(label+'.csv.gz'))
    with zipfile.ZipFile(raw/'retail.zip') as z:
        raw_df=pd.read_excel(io.BytesIO(z.read('Online Retail.xlsx')),dtype={'InvoiceNo':str,'StockCode':str})
    f=raw_df.drop(columns=['CustomerID','Description']).copy()
    f['InvoiceDate']=pd.to_datetime(f['InvoiceDate'],errors='coerce')
    f['Quantity']=pd.to_numeric(f['Quantity'],errors='coerce')
    f['UnitPrice']=pd.to_numeric(f['UnitPrice'],errors='coerce')
    f=f.dropna(subset=['InvoiceDate','Country','Quantity','UnitPrice','InvoiceNo','StockCode'])
    f=f[f['UnitPrice']>=0].copy()
    f['cancelled']=f['InvoiceNo'].str.upper().str.startswith('C')
    f['gross_positive_sale']=(~f['cancelled']) & (f['Quantity']>0) & (f['UnitPrice']>0)
    f['line_value_gbp']=f['Quantity']*f['UnitPrice']
    # Keep original repeated invoice lines since multiplicity may be real.
    note('retail_lines',raw_df,f)
    f['month']=f['InvoiceDate'].dt.strftime('%Y-%m')
    c=f.groupby(['Country','month'],dropna=False).agg(line_count=('Quantity','size'),signed_line_value_gbp=('line_value_gbp','sum'),cancelled_lines=('cancelled','sum')).reset_index()
    sales=f[f['gross_positive_sale']].groupby(['Country','month']).agg(positive_sale_value_gbp=('line_value_gbp','sum'),positive_sale_lines=('Quantity','size'),positive_invoice_count=('InvoiceNo','nunique')).reset_index()
    c=c.merge(sales,on=['Country','month'],how='left').fillna(0)
    c.to_csv(out/'retail_monthly.csv',index=False)
    stats['retail_monthly']={'groups':len(c),'positive_sale_lines':int(f['gross_positive_sale'].sum())}
    with zipfile.ZipFile(raw/'bank.zip') as z:
        with zipfile.ZipFile(io.BytesIO(z.read('bank.zip'))) as a:
            b=pd.read_csv(io.BytesIO(a.read('bank-full.csv')),sep=';')
    # Exact repeated records may be distinct callers; preserve them. No raw records enter RAG.
    assert set(b['y'])=={'yes','no'}
    note('bank_marketing',b,b)
    # Duration is observed after the call; exclude for pre-call prediction.
    for dataset,member in [('shoppers','online_shoppers_intention.csv'),('wholesale','Wholesale customers data.csv')]:
        with zipfile.ZipFile(raw/(dataset+'.zip')) as z:
            x=pd.read_csv(io.BytesIO(z.read(member)))
        if dataset=='shoppers':
            assert set(x['Revenue'])=={True,False}
        else:
            assert (x.select_dtypes('number')>=0).all().all()
        note(dataset,x,x)
    return stats


def build(raw,out):
    out.mkdir(parents=True,exist_ok=True)
    old=read(ROOT.parent/'rag/india/observations.json')
    table=read(ROOT/'official_tables.json')
    govt=[dict(zip(table['columns'],r[:-1]))|dict(zip(table['provenance_fields'],table['provenance'][r[-1]])) for r in table['rows']]
    wb,sources,coverage=wdi(raw)
    corp,sc=sec(raw)
    rows=old+govt+wb+corp
    seen=set()
    for r in rows:
        k=tuple(r[x] for x in KEY)
        assert k not in seen,k
        assert all(k) and finite(r['value']) and r['url'].startswith('https://')
        seen.add(k)
    p=out/'observations.jsonl.gz'
    with gzip.open(p,'wt',encoding='utf-8') as f:
        for r in rows:f.write(json.dumps(r,ensure_ascii=False,allow_nan=False)+'\n')
    with sqlite3.connect(out/'evidence.sqlite') as db:
        db.execute('CREATE TABLE IF NOT EXISTS observations(series TEXT, period TEXT, geography TEXT, segment TEXT, metric TEXT, payload TEXT, PRIMARY KEY(series,period,geography,segment,metric)) WITHOUT ROWID')
        db.execute('DELETE FROM observations')
        db.executemany('INSERT INTO observations VALUES(?,?,?,?,?,?)',[(*[r[k] for k in KEY],json.dumps(r,ensure_ascii=False)) for r in rows])
        assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert db.execute('SELECT count(*) FROM observations').fetchone()[0]==len(rows)
    stats=uci(raw,out)
    cases=read(ROOT/'cases.json')
    assert len({x['id'] for x in cases})==len(cases) and all(x['url'].startswith('https://') for x in cases)
    (out/'cases.json').write_text(json.dumps(cases,indent=2))
    result={'base_india':len(old),'official_tables':len(govt),'wdi':len(wb),'sec':len(corp),'total_observations':len(rows),
            'india_wdi':sum(r['country_code']=='IND' for r in wb),'wdi_country_count':len({r['country_code'] for r in wb}),
            'wdi_coverage':coverage,'company_coverage':sc,'uci':stats,'case_studies':len(cases),'series_counts':dict(collections.Counter(r['series'].split(':')[0] for r in rows)),
            'observed_only':True,'training_approved':False,'production_approved':False}
    for fn,value in [('quality.json',result),('wdi_sources.json',sources)]:
        (out/fn).write_text(json.dumps(value,indent=2,allow_nan=False))
    receipts=[]
    for filename,url in jobs():
        p=raw/filename
        if p.is_file():
            receipts.append({'file':filename,'url':url,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'bytes':p.stat().st_size})
    (out/'source_receipt.json').write_text(json.dumps(receipts,indent=2))
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('raw',type=Path);p.add_argument('output',type=Path)
    a=p.parse_args()
    print(json.dumps(build(a.raw,a.output),indent=2))
