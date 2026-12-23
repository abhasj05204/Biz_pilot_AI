# Phase 7 candidate evaluation: 23 December 2026

The owner returned the read-only Colab result for the pinned merge of PR #74. The
aggregate receipt is in `llm/results/phase7_candidate_evaluation_verified.json`.
The ZIP and raw predictions remain private. The score verifier recomputes
model metrics from recorded predictions and reproduces lexical/BM25 retrieval
locally. Dense and hybrid metrics are reported by the submitted run, not
independently rerun; the GPU metadata is self-reported.

| Cohort | Base semantic exact | Phase 7 adapter semantic exact |
| --- | ---: | ---: |
| Review candidates (not independent gold) | 0/24 | 7/24 |
| Contrast pretraining diagnostics | 0/30 | 4/30 |

Across these distinct cohorts the adapter produced valid JSON on 54/54,
valid tool contracts on 46/54 and correct routing on 31/54. None of the
15 contrast pairs had both members correct. The 30 contrast rows remain
prospective training candidates and must never become a final holdout.
The 24 review cases must never train. All labels still require independent review.

Priority failures: all eleven missing-input cases chose projection instead
of clarification; nine evidence errors had incorrect arguments and six
chose abstention; six projection and one scenario errors had incorrect
arguments. Improve completeness checks, evidence binding and financial
argument extraction before another GPU training run. Do not promote this
adapter to serving.

| Retrieval mode | Top-1 hits / 40 | Top-3 hits / 40 |
| --- | ---: | ---: |
| Lexical | 36 | 39 |
| BM25 | 39 | 39 |
| Dense | 34 | 39 |
| Existing hybrid | 37 | 40 |
| Source-aware hybrid candidate | 36 | 39 |

All five modes retrieved positive-scoring material for all 18 unsupported
queries. This is not factual answerability. Retain the scope guard and
existing serving ranker; investigate the BM25 top-1 vs hybrid top-3 tradeoff
on broader, independently reviewed cases. No production promotion or
new training was performed.

To reproduce aggregate verification with the owner's private ZIP:

```sh
python llm/phase7_candidate_result_audit.py /private/result.zip /tmp/verified.json
```
