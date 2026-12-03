"""Error metrics shared by both forecasting tasks."""
import numpy as np


def mae(actual, predicted) -> float:
    return float(np.mean(np.abs(np.asarray(actual, float) - np.asarray(predicted, float))))


def rmse(actual, predicted) -> float:
    diff = np.asarray(actual, float) - np.asarray(predicted, float)
    return float(np.sqrt(np.mean(diff ** 2)))


def r2(actual, predicted) -> float:
    actual = np.asarray(actual, float)
    total = np.sum((actual - actual.mean()) ** 2)
    return float(1 - np.sum((actual - np.asarray(predicted, float)) ** 2) / total)


def improvement(model_error: float, baseline_error: float) -> float:
    """Percentage reduction in error relative to a baseline (negative = worse)."""
    return float(100 * (baseline_error - model_error) / baseline_error)
