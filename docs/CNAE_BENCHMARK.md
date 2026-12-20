# CNAE-9 research benchmark

Executed locally by a project member on 20 December 2026 using the merged benchmark script. Metrics are transcribed from the supplied terminal output, not an independent replication.

Dataset: [UCI CNAE-9](https://archive.ics.uci.edu/dataset/233/cnae+9). 1,080 rows, 856 numerical features, nine balanced classes. No dataset files are included in this repository.

Five stratified shuffled folds (seed 42), 864 training and 216 validation rows per fold. Metrics aggregate out-of-fold predictions.

| Model | Accuracy | Macro F1 | Correct |
|---|---:|---:|---:|
| Majority | 11.11% | 2.22% | 120 |
| Logistic regression | 94.07% | 94.12% | 1016 |
| Linear SVM | 93.80% | 93.82% | 1013 |

Logistic regression leads by only three correct predictions; no statistical superiority is established. Class 9 has the lowest logistic F1 (85.25%). Machine-readable results and dataset fingerprint are in ml/results/cnae9.json.

## Reproduction

Install ml/requirements.txt, obtain CNAE-9 from its original source, and run python ml/benchmark_cnae.py PATH_TO_DATA. Match the fingerprint and recorded package versions.

## Limitations

Organization grouping and duplicate leakage have not been ruled out. There is no independent external test. This benchmark uses preprocessed numeric features, not English startup descriptions. It does not measure BizPilot system accuracy, save a deployable model, or justify integrating this classifier into the user-facing API. Production text dataset selection and evaluation remain separate work.
