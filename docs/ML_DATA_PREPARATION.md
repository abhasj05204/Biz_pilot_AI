# Industry classifier data preparation

Use a reviewed CSV with description, industry and group_id. Group IDs must
identify the same organization across records. Never use the target label
or an industry code as an input feature. Keep raw data outside the public repo.

Run from repository root:
```
python ml/audit_dataset.py PATH_TO_CSV
```
The audit reports aggregate class counts, missing values, exact normalized
duplicates and conflicting labels. It does not certify license, semantic
duplicates, representativeness or generalization. Complete a dataset card
and review the original source before training.

Candidate sources: SEC company filings with SIC labels, or other official
company-description datasets with documented reuse permissions. No source
is approved yet. US public companies may not represent Indian startups.
Use held-out organization groups and report macro F1 against a majority
baseline; never report synthetic smoke-test scores as real accuracy.
