"""Original synthetic instruction examples; not real business observations."""
import argparse
import hashlib
import json
import random
from pathlib import Path

SYSTEM = "You are a business finance assistant. Return only the requested JSON. Use the supplied assumptions; do not invent facts."

def generate(seed, count, split):
    rng = random.Random(seed)
    # Disjoint parameter ranges by split, not an independent real-world evaluation.
    ranges = {'train': (20, 199), 'validation': (200, 249), 'test': (250, 299)}
    low, high = ranges[split]
    seen = set()
    while len(seen) < count:
        units = rng.randint(low, high)
        price = rng.randint(50, 500)
        cost = rng.randint(10, price + 30)
        fixed = rng.randint(1, 200) * 100
        family = rng.choice(['unit_economics','break_even','cash_flow'])
        opening = rng.randint(0, 200) * 100
        key = (family, units, price, cost, fixed, opening if family == 'cash_flow' else 0)
        if key in seen:
            continue
        seen.add(key)
        margin = price-cost
        if family == 'unit_economics':
            prompt = f"Monthly sales: {units} units. Price INR {price}, variable cost INR {cost} per unit, fixed cost INR {fixed}. Return revenue, variable_cost, contribution and operating_profit in INR."
            answer = dict(revenue=units*price, variable_cost=units*cost, contribution=units*margin, operating_profit=units*margin-fixed)
        elif family == 'break_even':
            # Include units in prompt to preserve split identity.
            prompt = f"Planned monthly sales {units} units. Price INR {price}, variable cost INR {cost} per unit, fixed cost INR {fixed}. Return contribution_per_unit and break_even_units (null if contribution is nonpositive)."
            answer = dict(contribution_per_unit=margin, break_even_units=(fixed+margin-1)//margin if margin>0 else None)
        else:
            prompt = f"Opening cash INR {opening}. Sell {units} units at INR {price}, variable cost INR {cost} each, fixed cash expenses INR {fixed}. All cash settles this month. Return operating_cash_flow and closing_cash."
            answer = dict(operating_cash_flow=units*margin-fixed, closing_cash=opening+units*margin-fixed)
        yield {'family':family,'split':split,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':prompt},{'role':'assistant','content':json.dumps(answer,sort_keys=True)}]}

def build(output):
    output.mkdir(parents=True,exist_ok=False)
    manifest={'synthetic':True,'approved_for_training':False,'limitations':'Template-generated arithmetic only; no business strategy quality or independent generalization claim.','splits':{}}
    for split,seed,count in [('train',42,2000),('validation',43,250),('test',44,250)]:
        rows=list(generate(seed,count,split))
        raw=''.join(json.dumps(row,sort_keys=True)+'\n' for row in rows).encode()
        (output/(split+'.jsonl')).write_bytes(raw)
        manifest['splits'][split]={'rows':len(rows),'sha256':hashlib.sha256(raw).hexdigest()}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return manifest

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('output',type=Path)
    print(json.dumps(build(p.parse_args().output),indent=2))
