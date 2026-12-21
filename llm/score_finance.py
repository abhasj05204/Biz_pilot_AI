"""Separate JSON syntax, nullable schema, field matches and numerical accuracy."""
import json
from collections import defaultdict
from decimal import Decimal


def reject_constant(value):
    raise ValueError(value)


def score(rows, predictions):
    if not rows or len(rows) != len(predictions):
        raise ValueError("Expected one prediction per nonempty evaluation row")
    counts = defaultdict(lambda: dict(total=0, valid_json=0, valid_schema=0,
                                      exact=0, fields=0, correct_fields=0, numeric_matches=0))
    for row, raw in zip(rows, predictions):
        expected = json.loads(row['messages'][-1]['content'])
        duplicate = False

        def unique(pairs):
            nonlocal duplicate
            duplicate |= len(dict(pairs)) != len(pairs)
            return dict(pairs)

        try:
            result = json.loads(raw, object_pairs_hook=unique, parse_float=Decimal,
                                parse_constant=reject_constant)
            parsed = True
        except (ValueError, TypeError, RecursionError):
            parsed, result = False, None
        obj = result if isinstance(result, dict) and not duplicate else {}
        valid = obj.keys() == expected.keys() and all(
            type(v) is int or (k == 'break_even_units' and v is None) for k,v in obj.items())
        fields = sum(k in obj and type(obj[k]) is type(v) and obj[k] == v for k,v in expected.items())
        numeric = all(k in obj and type(obj[k]) is not bool and obj[k] == v for k,v in expected.items())
        for family in ('overall', row['family']):
            c = counts[family]
            c['total'] += 1
            c['valid_json'] += parsed
            c['valid_schema'] += valid
            c['fields'] += len(expected)
            c['correct_fields'] += fields
            c['numeric_matches'] += numeric
            c['exact'] += valid and fields == len(expected)
    return {k: {**v, 'schema_rate': v['valid_schema']/v['total'],
                'parse_rate': v['valid_json']/v['total'],
                'field_accuracy': v['correct_fields']/v['fields'],
                'numeric_rate': v['numeric_matches']/v['total'],
                'exact_rate': v['exact']/v['total']} for k,v in counts.items()}
