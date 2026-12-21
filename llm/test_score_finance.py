import unittest
from score_finance import score

class TestScore(unittest.TestCase):
    def test_strict(self):
        row={'family':'break_even','messages':[{'content':'{"break_even_units": 1}'}]}
        result=score([row]*5,['{"break_even_units":1}','{"break_even_units":true}','{"break_even_units":1,"extra":0}','{"break_even_units":0,"break_even_units":1}','not json'])
        self.assertEqual(result['overall']['exact'],1)
        self.assertEqual(result['overall']['valid_json'],1)
    def test_wrong_answer(self):
        row={'family':'cash_flow','messages':[{'content':'{"closing_cash":-1}'}]}
        self.assertEqual(score([row],['{"closing_cash":0}'])['overall']['schema_rate'],1)
        self.assertEqual(score([row],['{"closing_cash":0}'])['overall']['exact_rate'],0)
