import json
import re
import unittest
from generate_finance_dataset import generate

class TestFinance(unittest.TestCase):
    def test_reproducibility_and_unique_prompts(self):
        a=list(generate(42,2000,'train'))
        self.assertEqual(a,list(generate(42,2000,'train')))
        self.assertEqual(len({r['messages'][1]['content'] for r in a}),2000)
    def test_math_and_split(self):
        prompts=set()
        for split,seed in [('train',42),('validation',43),('test',44)]:
            for row in generate(seed,250,split):
                prompt=row['messages'][1]['content']
                self.assertNotIn(prompt,prompts)
                prompts.add(prompt)
                nums=list(map(int,re.findall(r'\d+',prompt)))
                answer=json.loads(row['messages'][2]['content'])
                if row['family']=='cash_flow':
                    opening,u,p,c,f=nums
                    self.assertEqual(answer,{'operating_cash_flow':u*p-u*c-f,'closing_cash':opening+u*p-u*c-f})
                else:
                    u,p,c,f=nums
                    if row['family']=='unit_economics':
                        self.assertEqual(answer,{'revenue':u*p,'variable_cost':u*c,'contribution':u*p-u*c,'operating_profit':u*p-u*c-f})
                    else:
                        import math
                        self.assertEqual(answer,{'contribution_per_unit':p-c,'break_even_units':math.ceil(f/(p-c)) if p>c else None})
