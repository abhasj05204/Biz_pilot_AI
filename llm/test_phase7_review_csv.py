import csv
from pathlib import Path
import tempfile
import unittest

from phase7_review_csv import export_csv, import_csv, FIELDS


class ReviewCSVTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file=Path(self.tmp.name)/'review.csv'
        export_csv('remediation_training',self.file)

    def read(self):
        with self.file.open(encoding='utf-8-sig',newline='') as f:
            return list(csv.DictReader(f))

    def write(self,rows):
        with self.file.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)

    def test_pending_round_trip(self):
        _,result=import_csv('remediation_training',self.file,'')
        self.assertEqual(result['decision_counts']['pending'],100)
        self.assertEqual(result['experimental_training_candidate_ids'],[])

    def test_immutable_text_and_missing_rows(self):
        rows=self.read()
        rows[0]['question']+=' modified'
        self.write(rows)
        with self.assertRaisesRegex(ValueError,'Immutable'):
            import_csv('remediation_training',self.file,'')
        rows[0]['question']=rows[0]['question'].removesuffix(' modified')
        self.write(rows[:-1])
        with self.assertRaisesRegex(ValueError,'incomplete'):
            import_csv('remediation_training',self.file,'')

    def test_review_notes_and_attestation(self):
        rows=self.read()
        for r in rows:
            r['decision']='accept'
            r['review_notes']='Synthetic test only, not actual review.'
        self.write(list(reversed(rows)))
        _,result=import_csv('remediation_training',self.file,'Test fixture',False)
        self.assertEqual(result['experimental_training_candidate_ids'],[])
        _,result=import_csv('remediation_training',self.file,'Test fixture',True)
        self.assertEqual(len(result['experimental_training_candidate_ids']),100)
