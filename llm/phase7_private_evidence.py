"""Private offline BM25 evidence search. No generation, network or tool execution."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'rag/india/observations.json'


def observations(path=DATA):
    rows = json.loads(path.read_text())
    keys = set()
    for r in rows:
        key = tuple(r[k] for k in ('series','period','geography','segment','metric'))
        if key in keys or not all(key) or r['relation'] not in ('=', '>'):
            raise ValueError('Ambiguous observation')
        if not r['url'].startswith('https://') or not r['unit'] or not r['scope']:
            raise ValueError('Missing provenance')
        keys.add(key)
    return rows


def lookup(rows, series, period, geography, segment, metric):
    # Never substitute an adjacent region, period or population.
    key = (series, period, geography, segment, metric)
    matches = [r for r in rows if tuple(r[k] for k in
               ('series','period','geography','segment','metric')) == key]
    if len(matches) != 1:
        return {'status':'abstain','reason':'No unique observation for the requested scope'}
    return {'status':'matched', **matches[0]}


def pdfs(archive):
    import fitz
    with zipfile.ZipFile(archive) as z:
        members = [i for i in z.infolist() if i.filename.lower().endswith('.pdf')]
        if not members or sum(i.file_size for i in members) > 2_000_000_000:
            raise ValueError('Missing PDFs or excessive uncompressed size')
        for member in members:
            data = z.read(member)
            with fitz.open(stream=data, filetype='pdf') as doc:
                if doc.needs_pass:
                    raise ValueError('Encrypted PDF requires local review')
                yield member.filename, hashlib.sha256(data).hexdigest(), [
                    ' '.join(page.get_text(sort=True).split()) for page in doc]


def build(path, books):
    sys.path.insert(0,str(ROOT/'backend'))
    from app.corpus import load_corpus
    from app.retrieval import chunk_document
    with path.open('xb'):
        pass
    db = sqlite3.connect(path)
    db.execute('CREATE VIRTUAL TABLE evidence USING fts5(kind UNINDEXED, source UNINDEXED, page UNINDEXED, body, tokenize="porter unicode61")')
    db.execute('CREATE TABLE inventory(name TEXT, sha256 TEXT, pages INTEGER, indexed_pages INTEGER, duplicate_of TEXT)')
    db.execute('CREATE TABLE facts(payload TEXT)')
    seen = {}
    for name,sha,pages in books:
        signature = hashlib.sha256(re.sub(r'\W','',''.join(pages).casefold()).encode()).hexdigest()
        duplicate = seen.get(signature)
        count = 0
        if duplicate is None:
            seen[signature] = name
            for number, page in enumerate(pages,1):
                words = page.split()
                if len(words)<8:
                    continue
                count += 1
                for start in range(0,len(words),160):
                    chunk = ' '.join(words[start:start+200])
                    db.execute('INSERT INTO evidence VALUES(?,?,?,?)',('book',name,number,chunk))
                    if start+200 >= len(words):
                        break
        db.execute('INSERT INTO inventory VALUES(?,?,?,?,?)',(name,sha,len(pages),count,duplicate))
    for doc in load_corpus(ROOT/'rag/knowledge/manifest.json'):
        for c in chunk_document(doc):
            db.execute('INSERT INTO evidence VALUES(?,?,?,?)',('note',doc.source_id+' '+doc.url,c.offset,c.text))
    for r in observations():
        db.execute('INSERT INTO facts VALUES(?)',(json.dumps(r),))
        db.execute('INSERT INTO evidence VALUES(?,?,?,?)',('stat',r['url'],0,' '.join(str(x) for x in r.values())))
    db.commit()
    db.close()


def connect(path):
    return sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)


def search(db,query,kind='book',limit=5):
    terms = list(dict.fromkeys(re.findall(r'\w+',query.casefold())))[:24]
    if not terms or not 1 <= limit <= 20 or kind not in ('book','note','stat'):
        raise ValueError('Invalid search')
    expr = ' AND '.join('"'+term+'"' for term in terms)
    rows = db.execute('SELECT source,page,body FROM evidence WHERE evidence MATCH ? AND kind=? ORDER BY rank LIMIT 200',(expr,kind))
    results = []
    seen = set()
    for source,page,body in rows:
        if (source,page) in seen and kind!='stat':
            continue
        seen.add((source,page))
        results.append(dict(source=source,location=page,excerpt=body))
        if len(results)==limit:
            break
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('database',type=Path)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--books',type=Path)
    group.add_argument('--query')
    group.add_argument('--lookup',nargs=5,metavar=('SERIES','PERIOD','GEO','SEGMENT','METRIC'))
    group.add_argument('--inventory',action='store_true')
    p.add_argument('--kind',choices=('book','note','stat'),default='book')
    a=p.parse_args()
    if a.books:
        build(a.database,pdfs(a.books))
    else:
        with connect(a.database) as db:
            if a.lookup:
                result=lookup([json.loads(row[0]) for row in db.execute('SELECT payload FROM facts')],*a.lookup)
            elif a.inventory:
                result=db.execute('SELECT * FROM inventory').fetchall()
            else:
                result=search(db,a.query,a.kind)
            print(json.dumps(result,indent=2,ensure_ascii=False))
