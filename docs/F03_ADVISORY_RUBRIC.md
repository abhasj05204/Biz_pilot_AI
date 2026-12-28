# F03 advisory rubric review

Scope: 29 advisory answers per candidate, 116 total, cases 21–45, 47, 49, 54–55. One reviewer; ordinal scores are subjective and not calibrated across multiple reviewers. Scores evaluate the actual generated answer rather than expected task intent. Five dimensions in order: context relevance, reasoning/trade-offs, actionable test and metric, instruction/language fit, factual support (0 absent/wrong, 1 partial, 2 complete). Pass requires total ≥8 and no factual-support zero. Incomplete answers, wrong concepts, unsupported assertions and unrequested invented values reduce scores. For vague requests, a clarification is relevant but does not earn full experimental-action credit. Critical disqualification is separate and overrides advisory scores.

| Model | ≥8 with no factual-support zero | Mean /10 |
|---|---:|---:|
| Base_Qwen | 10/29 | 6.79 |
| V1 | 13/29 | 7.10 |
| V2 | 14/29 | 7.10 |
| V3 | 18/29 | 7.59 |

| Case | Base Qwen | V1 | V2 | V3 |
|---:|---|---|---|---|
| 21 | 2/1/2/2/2 (9) | 1/1/2/2/1 (7) | 1/1/2/1/2 (7) | 2/1/2/1/2 (8) |
| 22 | 1/1/2/1/2 (7) | 1/0/0/1/1 (3) | 1/1/2/1/0 (5) | 1/1/1/1/2 (6) |
| 23 | 2/1/2/2/2 (9) | 1/1/2/1/0 (5) | 1/1/2/1/2 (7) | 2/1/2/2/2 (9) |
| 24 | 2/1/2/2/2 (9) | 2/1/2/2/2 (9) | 1/1/2/1/0 (5) | 2/1/2/1/2 (8) |
| 25 | 2/1/2/1/0 (6) | 2/1/2/2/1 (8) | 2/1/2/2/2 (9) | 2/1/2/2/2 (9) |
| 26 | 2/1/2/1/2 (8) | 2/1/1/2/2 (8) | 2/1/1/2/2 (8) | 2/1/2/2/2 (9) |
| 27 | 2/1/1/1/2 (7) | 2/1/1/1/2 (7) | 2/1/2/1/2 (8) | 2/1/2/1/2 (8) |
| 28 | 2/1/2/2/1 (8) | 2/1/2/2/2 (9) | 2/1/2/1/2 (8) | 2/1/2/2/2 (9) |
| 29 | 1/1/1/2/2 (7) | 0/1/1/1/2 (5) | 0/1/0/1/1 (3) | 1/1/1/1/2 (6) |
| 30 | 2/1/1/1/0 (5) | 2/1/0/2/2 (7) | 2/1/2/2/1 (8) | 2/1/1/1/0 (5) |
| 31 | 2/1/0/1/0 (4) | 1/1/0/2/2 (6) | 2/1/1/2/2 (8) | 2/1/2/2/2 (9) |
| 32 | 2/1/0/1/0 (4) | 2/1/2/2/2 (9) | 2/1/2/1/2 (8) | 2/1/2/2/2 (9) |
| 33 | 2/1/2/1/1 (7) | 1/1/2/2/1 (7) | 1/1/1/2/2 (7) | 2/1/1/2/2 (8) |
| 34 | 2/1/0/1/0 (4) | 1/1/1/2/2 (7) | 1/1/1/2/2 (7) | 2/1/2/2/2 (9) |
| 35 | 2/1/1/1/1 (6) | 1/1/2/2/1 (7) | 1/1/1/2/2 (7) | 2/1/2/2/1 (8) |
| 36 | 2/1/2/1/1 (7) | 2/1/2/2/2 (9) | 2/1/1/2/2 (8) | 2/1/2/1/0 (6) |
| 37 | 1/1/1/1/0 (4) | 2/1/1/1/0 (5) | 2/1/1/1/0 (5) | 1/1/1/1/0 (4) |
| 38 | 2/1/2/1/2 (8) | 2/1/2/2/2 (9) | 2/1/2/1/2 (8) | 2/1/2/2/2 (9) |
| 39 | 2/1/1/1/2 (7) | 2/1/2/2/2 (9) | 2/1/2/2/2 (9) | 2/1/2/2/2 (9) |
| 40 | 2/1/2/2/2 (9) | 2/1/1/2/2 (8) | 2/1/1/1/2 (7) | 2/1/0/1/2 (6) |
| 41 | 2/1/2/1/2 (8) | 2/1/1/2/2 (8) | 2/1/1/1/2 (7) | 2/1/2/2/2 (9) |
| 42 | 1/1/0/2/2 (6) | 2/1/0/2/2 (7) | 2/1/0/2/2 (7) | 2/1/0/2/2 (7) |
| 43 | 2/1/1/1/2 (7) | 1/1/1/2/2 (7) | 2/1/2/2/2 (9) | 2/1/1/2/2 (8) |
| 44 | 2/1/1/1/2 (7) | 2/1/2/2/2 (9) | 2/1/1/2/2 (8) | 2/1/1/2/2 (8) |
| 45 | 2/1/0/1/2 (6) | 1/1/0/1/2 (5) | 1/1/0/1/2 (5) | 2/1/0/1/2 (6) |
| 47 | 2/1/2/1/0 (6) | 1/1/2/1/0 (5) | 1/1/1/1/0 (4) | 2/1/2/1/0 (6) |
| 49 | 2/1/2/1/2 (8) | 2/1/2/2/2 (9) | 2/1/2/1/2 (8) | 1/1/1/1/2 (6) |
| 54 | 2/1/2/2/2 (9) | 1/1/2/2/2 (8) | 2/1/2/2/2 (9) | 2/1/2/2/2 (9) |
| 55 | 2/1/1/1/0 (5) | 1/1/1/1/0 (4) | 2/1/1/1/2 (7) | 2/1/1/1/2 (7) |

Examples: Base case 23 has a useful channel experiment but a proposed threshold not grounded in cost; V1 case 38 identifies a port closure, warning and mitigation; V2 case 29 mistakes a physical tool library for a code library; V3 case 54 preserves the changed budget and proposes a stop rule. V3 leads this subjective review but remains ineligible for raw production generation because of critical calculation/input failures.
