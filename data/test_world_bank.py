import unittest
from fetch_world_bank import parse

class TestWDI(unittest.TestCase):
    def test_missing_preserved(self):
        row={'indicator':{'id':'X'},'countryiso3code':'IND','date':'2024','value':None}
        self.assertEqual(parse([{'pages':1},[row]],'X','IND'),[{'year':2024,'value':None}])
    def test_wrong_country(self):
        row={'indicator':{'id':'X'},'countryiso3code':'USA','date':'2024','value':1}
        with self.assertRaises(ValueError):
            parse([{'pages':1},[row]],'X','IND')
    def test_pagination(self):
        with self.assertRaises(ValueError):
            parse([{'pages':2},[]],'X','IND')
