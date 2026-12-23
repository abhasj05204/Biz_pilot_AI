# Phase 7 error-directed remediation (experimental)

The verified #75 evaluation identified eleven missing-input routing failures
(all chose projection), fifteen evidence failures, and financial argument
errors. Do not change the serving model or treat these cases as training data
until independent review. The previous 24 review-only and 30 contrast
diagnostic cases are unchanged; no predictions were used as labels.

## Remediation dataset

100 synthetic rows across 34 fictional families: 21 complete projections,
21 matching incomplete briefs (each of the seven fields missing four times),
32 evidence ID/claim permutations, 8 unsupported-statistic and 8 conflicting
evidence cases, and 10 retrieval intent cases. The finance pairs include
zero vs unknown, percentage-to-fraction normalization, fractional currency,
negative growth, shuffled order and English/Hinglish surface variations.
The evidence groups cross both IDs and distinguish a pilot observation
from unsupported claims and conflicting records. This is not 100 independent
real-world cases. The generator and exact overlap checks are in
`llm/phase7_remediation_candidates.py`.

## Independent review exchange

An independent reviewer should read each question, expected structured
response and rationale. In a CSV editor, change only decision and
review_notes. Valid decisions are pending, accept, reject, request_revision.
A completed decision needs a specific note of at least 12 characters.
Entire related groups are excluded if any member is rejected or requires
revision. Any pending item prevents the entire cohort being eligible.
The import verifies candidate text, row fingerprints and complete row IDs.

```sh
python llm/phase7_review_csv.py export remediation_training /private/remediation_review.csv
python llm/phase7_review_csv.py export contrast_training /private/contrast_review.csv
python llm/phase7_review_csv.py import remediation_training /private/remediation_review.csv /private/remediation_review.json --reviewer 'Actual reviewer name' --independence-attested
```

Only use the attestation flag when the actual reviewer is independent.
The importer does not train, confer production approval, or independently
verify identity. The existing runner still consumes neither cohort.
The review-only dataset can also be reviewed with the CSV workflow, but
cannot become training data.

## Retrieval policy regression

Ten near-neighbor guidance/fact pairs were tested on actual corpus chunks
with lexical and BM25 retrieval. All ten specific-fact queries had positive
raw retrieval in both indices. With explicit fact intent, all ten were
blocked before searching; no quote could be issued from a blocked result.
Guidance had a relevant top-three source for 9/10 lexical versus 10/10
BM25 cases. Literal quote checks succeeded on all guidance results.
These are explicit-intent policy diagnostics, not free-text classification,
claim entailment or answer-generation metrics. No ranker was promoted.

## Next gate

Independent review of the candidate groups and separately authored evaluation
labels, then an experimental training recipe that accepts only reviewed
groups, retains earlier task coverage, and evaluates on untouched cases.
No GPU training was performed in this change.
