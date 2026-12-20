# Industry classifier acceptance

The CNAE-9 numeric research benchmark is separate from the English text classifier. Do not apply its accuracy to the application.

After acquiring a reviewed English dataset, run ml/train_industry.py and then python ml/evaluate_release.py PATH_TO_METRICS_JSON.

Provisional gates: held-out macro F1 >= 0.75, gain over majority baseline >= 0.10, every class F1 >= 0.50, at least 20 held-out examples per class, and reconciled support. These are engineering targets, not validated business requirements. Do not tune against the held-out test set.

Before deployment, separately review dataset license and provenance, group leakage, near duplicates, target leakage, label taxonomy, applicability to Indian startup descriptions, external test performance, and artifact integrity. Never load untrusted joblib files. A passing metrics report alone does not authorize deployment.

No production dataset or trained classifier is supplied by this change.
