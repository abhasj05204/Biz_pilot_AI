import json
import unittest
from tool_cases import examples, evaluate


class TestTools(unittest.TestCase):
    def test_splits_and_arguments(self):
        rows=list(examples())
        self.assertEqual(len(rows),64)
        self.assertEqual(len({r['family'] for r in rows}),8)
        groups={}
        for r in rows:
            self.assertFalse(r['approved_for_training'])
            self.assertEqual(groups.setdefault(r['business'],r['split']),r['split'])
        out=[r['messages'][-1]['content'] for r in rows]
        bad=json.loads(out[0])
        bad['arguments']['monthly_units']=True
        out[0]=json.dumps(bad)
        out[1]='broken'
        result=evaluate(rows,out)
        self.assertEqual(result['routing_accuracy'],63/64)
        self.assertEqual(result['exact_call_accuracy'],62/64)
