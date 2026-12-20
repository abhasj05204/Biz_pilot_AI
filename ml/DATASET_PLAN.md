# Phase 10 dataset selection

First candidate task: supervised industry classification from business
descriptions. Seek a public dataset with explicit reuse rights, stable
industry labels and enough examples per class. Candidate sources to investigate:
public company filings and official industry classification resources.
No dataset has been downloaded or approved yet.

Audit provenance, license, class counts, duplicates, missing descriptions,
label definitions and overlap between organizations. Split by organization
before fitting text transforms; use temporal splits if predicting future
records. Compare majority baseline and TF-IDF logistic regression or linear SVM.
Report macro F1, per-class precision/recall and confusion matrix on held-out data.
Do not treat industry labels as business-model or success labels.

Business model recommendation remains heuristic until suitable labels exist.
Risk prediction requires clearly defined observed outcomes and time horizons;
do not substitute synthetic labels for real-world validation.
