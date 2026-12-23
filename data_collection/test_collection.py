import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from fetch import CATALOG, jobs, validate
from lookup import exact


class CollectionTests(unittest.TestCase):
    def test_catalog(self):
        self.assertEqual(len(CATALOG['countries']),20)
        self.assertIn('IND',CATALOG['countries'])
        entries=list(jobs())
        self.assertEqual(len(set(n for n,u in entries)),len(entries))
        self.assertTrue(all(u.startswith('https://') for n,u in entries))

    def test_tables(self):
        p=Path(__file__).with_name('official_tables.json')
        t=json.loads(p.read_text())
        rows=[dict(zip(t['columns'],r[:-1]))|dict(zip(t['provenance_fields'],t['provenance'][r[-1]])) for r in t['rows']]
        self.assertEqual(len(rows),691)
        key=('series','period','geography','segment','metric')
        self.assertEqual(len(set(tuple(r[k] for k in key) for r in rows)),691)
        ms=[r for r in rows if r['series']=='msme_udyam' and r['segment']=='all']
        self.assertEqual(sum(r['value'] for r in ms if r['geography']!='India'),57703550)
        self.assertEqual(sum(r['value'] for r in rows if r['series']=='dpiit_closure' and r['geography']!='India'),6385)
        self.assertTrue(any(r['series']=='rbi_policy' and r['period']=='2025-12-05' and r['metric']=='repo rate' and r['value']==5.25 for r in rows))

    def test_bad_download(self):
        for name,data in [('a.pdf',b'<html>'),('a.zip',b'<html>'),('wdi_test.json',b'{}'),('a.json',b'{}')]:
            with self.assertRaises(ValueError):validate(name,data)

    def test_exact(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'example.sqlite'
            with sqlite3.connect(p) as db:
                db.execute('CREATE TABLE observations(series,period,geography,segment,metric,payload)')
                db.execute('INSERT INTO observations VALUES(?,?,?,?,?,?)',('a','2024','India','all','count','{"value":42}'))
            self.assertEqual(exact(p,'a','2024','India','all','count')['value'],42)
            self.assertEqual(exact(p,'a','2024','Indore','all','count')['status'],'abstain')
            self.assertEqual(exact(p,'a','2025','India','all','count')['status'],'abstain')

if __name__=='__main__':
    unittest.main()
