import itertools
from pathlib import Path
import tempfile
import unittest

from phase7_private_evidence import build, connect, lookup, observations, search, ROOT
import sys
sys.path.insert(0,str(ROOT/'backend'))
from importlib.util import find_spec


class EvidenceTests(unittest.TestCase):
    def test_scope(self):
        rows=observations()
        self.assertEqual(len(rows),171)
        metric='average MPCE consumption expenditure'
        self.assertEqual(lookup(rows,'hces','2023-24','India','urban all',metric)['value'],6996)
        self.assertEqual(lookup(rows,'hces','2023-24','Madhya Pradesh','urban all',metric)['value'],5538)
        for geo,period,segment in [('Indore','2023-24','urban all'),('India','2026','urban all'),
                                   ('India','2023-24','students')]:
            self.assertEqual(lookup(rows,'hces',period,geo,segment,metric)['status'],'abstain')
        self.assertEqual(lookup(rows,'startup','2024-12-31','India','all','direct jobs created')['relation'],'>')
        self.assertEqual(lookup(rows,'upi','2026-04','India','all','transaction volume')['value'],22346.80)

    def test_private_index(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'example.db'
            pages=['', 'Pilot records track buyer retention and repeat purchase frequency.']
            build(db,[('a.pdf','a',pages),('b.pdf','b',pages)])
            with self.assertRaises(FileExistsError):
                build(db,[])
            connection=connect(db)
            try:
                hits=search(connection,'repeat purchase')
                self.assertEqual([(h['source'],h['location']) for h in hits],[('a.pdf',2)])
                self.assertEqual(search(connection,'unseenxyz'),[])
                self.assertEqual(connection.execute('SELECT count(*) FROM facts').fetchone()[0],171)
                self.assertEqual(search(connection,'MPCE','book'),[])
                self.assertTrue(search(connection,'MPCE','stat'))
            finally:
                connection.close()

    @unittest.skipUnless(find_spec('pydantic'), 'Phase 7 intelligence CI installs backend dependencies')
    def test_projection_requires_every_confirmed_input(self):
        from app.intelligence_guard import guarded_financial_action
        values=dict(monthly_units=0,unit_price='5',unit_cost='2',initial_cash='0',
                    startup_cost='0',monthly_growth='0',monthly_fixed_cost='0')
        proposal={'tool':'financials/project','arguments':values}
        for mask in itertools.product([True,False],repeat=7):
            confirmed={k:values[k] for k,present in zip(values,mask) if present}
            result=guarded_financial_action('financials/project',confirmed,proposal)
            self.assertEqual(result.status,'ready' if all(mask) else 'clarify')
            self.assertEqual(set(result.missing),set(values)-set(confirmed))
            if not all(mask):
                self.assertIsNone(result.result)

