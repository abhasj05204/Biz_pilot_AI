"""Reconstruct pilot labels from the visible prompts, independently of the generator."""
import json
import math
import re
from collections import Counter
from generate_finance_dataset import generate


def audit():
    report = {}
    for split, seed, count in [('train',42,2000), ('validation',43,250), ('test',44,250)]:
        counts = Counter()
        for row in generate(seed, count, split):
            family = row['family']
            counts[family] += 1
            _, prompt, answer = row['messages']
            *start, n, p, c, f = map(int, re.findall(r'\d+', prompt['content']))
            revenue, cost = n*p, n*c
            flow = revenue-cost-f
            if family == 'cash_flow':
                expected = dict(operating_cash_flow=flow, closing_cash=start[0]+flow)
            elif family == 'break_even':
                counts['nonpositive_margin'] += p <= c
                expected = dict(contribution_per_unit=p-c,
                                break_even_units=math.ceil(f/(p-c)) if p>c else None)
            else:
                expected = dict(revenue=revenue, variable_cost=cost,
                                contribution=revenue-cost, operating_profit=flow)
            if expected != json.loads(answer['content']):
                raise ValueError((split, family, prompt))
        report[split] = dict(counts)
    return report


if __name__ == '__main__':
    print(json.dumps(audit(), indent=2))
