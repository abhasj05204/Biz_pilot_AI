"""Evaluate CNAE-9 numeric features; not a production text classifier."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.svm import LinearSVC


def benchmark(path):
    data = np.loadtxt(path, delimiter=",")
    if data.shape != (1080, 857):
        raise ValueError("Expected CNAE-9: 1080 rows, label plus 856 features")
    if not np.isfinite(data).all():
        raise ValueError("Non-finite input")
    y, x = data[:, 0], data[:, 1:]
    if set(y) != set(range(1, 10)) or (x < 0).any():
        raise ValueError("Unexpected labels or negative features")
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    models = {
        "majority": DummyClassifier(strategy="most_frequent"),
        "logistic": LogisticRegression(max_iter=2000, random_state=42),
        "linear_svm": LinearSVC(random_state=42),
    }
    result = {"dataset_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "rows": len(y), "features": x.shape[1], "folds": 5,
              "limitation": "Row-level CV; organization groups unavailable. Numeric benchmark only.",
              "models": {}}
    for name, model in models.items():
        pred = cross_val_predict(model, x, y, cv=cv)
        result["models"][name] = {
            "macro_f1": f1_score(y, pred, average="macro"),
            "confusion_matrix": confusion_matrix(y, pred, labels=range(1, 10)).tolist(),
            "report": classification_report(y, pred, output_dict=True, zero_division=0),
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    args = parser.parse_args()
    print(json.dumps(benchmark(args.dataset), indent=2))
