import numpy as np
import pytest
from benchmark_cnae import benchmark


def test_invalid_shape(tmp_path):
    path = tmp_path / "bad.csv"
    np.savetxt(path, np.zeros((2, 3)), delimiter=",")
    with pytest.raises(ValueError, match="1080"):
        benchmark(path)


def test_benchmark_metrics(tmp_path):
    y = np.repeat(np.arange(1, 10), 120)
    x = np.zeros((1080, 856))
    x[np.arange(1080), y - 1] = 1
    path = tmp_path / "fixture.csv"
    np.savetxt(path, np.column_stack((y, x)), delimiter=",", fmt="%d")
    result = benchmark(path)
    assert result["rows"] == 1080
    assert result["models"]["linear_svm"]["macro_f1"] > result["models"]["majority"]["macro_f1"]
    assert len(result["models"]["logistic"]["confusion_matrix"]) == 9
