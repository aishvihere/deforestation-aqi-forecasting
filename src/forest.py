"""One-year-ahead forecasting for state-wise tree cover loss and carbon emissions.

Every model for year t sees only information available at the end of year t-1.
Models are fitted walk-forward: to predict year t, train on all years before t.
"""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from src import config, metrics

LAGS = (1, 2, 3)
BLEND = "Blend (70% last year, 30% 3-year mean)"
BASELINES = ["Previous year", "3-year average", "5-year average",
             "Historical average", "Exponential smoothing"]


def make_features(long: pd.DataFrame) -> pd.DataFrame:
    """Add lag features plus one empty row per state for the next, unseen year."""
    nxt = long.groupby("state").tail(1).copy()
    nxt["year"] += 1
    nxt["value"] = np.nan
    data = pd.concat([long, nxt]).sort_values(["state", "year"]).reset_index(drop=True)
    grouped = data.groupby("state")["value"]
    past = lambda fn: grouped.transform(lambda s: fn(s.shift(1)))

    for lag in LAGS:
        data[f"lag_{lag}"] = grouped.shift(lag)
    data["mean_3"] = past(lambda s: s.rolling(3).mean())
    data["mean_5"] = past(lambda s: s.rolling(5).mean())
    data["std_5"] = past(lambda s: s.rolling(5).std())
    data["mean_all"] = past(lambda s: s.expanding().mean())
    data["smoothed"] = past(lambda s: s.ewm(alpha=0.4, adjust=False).mean())
    return data.dropna(subset=["mean_5"]).reset_index(drop=True)


def _design(data: pd.DataFrame) -> pd.DataFrame:
    """Scale-free inputs, so large and small states can share one model."""
    log = lambda col: np.log1p(data[col])
    anchor = log("mean_3")
    design = pd.DataFrame(index=data.index)
    design["level"] = anchor
    for col in ["lag_1", "lag_2", "lag_3", "mean_5", "mean_all"]:
        design[f"{col}_vs_level"] = log(col) - anchor
    design["volatility"] = data["std_5"] / (data["mean_5"] + 1)
    design["year"] = data["year"] - 2000
    for col in ["area_ha", "extent_2000_ha", "carbon_stock_2000"]:
        if col in data:
            design[col] = log(col)
    return design


def _learners():
    return {
        "Ridge (lags)": lambda: make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
        "Random forest (lags)": lambda: RandomForestRegressor(
            n_estimators=300, min_samples_leaf=5, max_features=0.7,
            random_state=config.SEED, n_jobs=1),
        "XGBoost (lags)": lambda: XGBRegressor(
            n_estimators=200, learning_rate=0.03, max_depth=2, subsample=0.8,
            colsample_bytree=0.8, reg_lambda=5.0, random_state=config.SEED, n_jobs=1),
    }


def predict_year(data: pd.DataFrame, year: int) -> pd.DataFrame:
    """Predictions from every baseline and model for a single target year."""
    train = data[(data["year"] < year) & data["value"].notna()]
    target = data[data["year"] == year]
    out = target[["state", "year", "value"]].copy()
    out["Previous year"] = target["lag_1"]
    out["3-year average"] = target["mean_3"]
    out["5-year average"] = target["mean_5"]
    out["Historical average"] = target["mean_all"]
    out["Exponential smoothing"] = target["smoothed"]
    out[BLEND] = 0.7 * target["lag_1"] + 0.3 * target["mean_3"]

    x_train, x_target = _design(train), _design(target)
    # Learn the log change from the recent 3-year level.
    y_train = np.log1p(train["value"]) - np.log1p(train["mean_3"])
    for name, build in _learners().items():
        change = build().fit(x_train, y_train).predict(x_target)
        out[name] = np.expm1(np.log1p(target["mean_3"]) + change).clip(lower=0)
    return out


def _score(frame: pd.DataFrame, names: list) -> pd.DataFrame:
    return pd.DataFrame([{"model": n,
                          "mae": metrics.mae(frame["value"], frame[n]),
                          "rmse": metrics.rmse(frame["value"], frame[n]),
                          "r2": metrics.r2(frame["value"], frame[n])} for n in names])


def evaluate(long: pd.DataFrame):
    """Choose a method on validation years, then report on untouched test years."""
    data = make_features(long)
    validation = pd.concat(predict_year(data, y) for y in config.VALIDATION_YEARS)
    test = pd.concat(predict_year(data, y) for y in config.TEST_YEARS)
    names = [c for c in test.columns if c not in ("state", "year", "value")]

    scores = _score(validation, names).rename(columns=lambda c: c if c == "model" else f"val_{c}")
    scores = scores.merge(_score(test, names), on="model")
    scores["is_baseline"] = scores["model"].isin(BASELINES)
    chosen = scores.loc[scores["val_mae"].idxmin(), "model"]
    best_baseline = scores[scores["is_baseline"]].sort_values("val_mae")["model"].iloc[0]
    error = scores.set_index("model")["mae"]

    next_year = int(long["year"].max()) + 1
    forecast = predict_year(data, next_year)[["state", "year", chosen]]
    forecast = forecast.rename(columns={chosen: "forecast"})
    # Typical relative error per state, taken from the test years.
    spread = (test.assign(err=(test["value"] - test[chosen]).abs())
              .groupby("state")["err"].quantile(0.8))
    forecast["low"] = (forecast["forecast"] - forecast["state"].map(spread)).clip(lower=0)
    forecast["high"] = forecast["forecast"] + forecast["state"].map(spread)

    summary = {
        "chosen": chosen,
        "best_baseline": best_baseline,
        "mae": float(error[chosen]),
        "previous_year_mae": float(error["Previous year"]),
        "best_baseline_mae": float(error[best_baseline]),
        "vs_previous_year_pct": metrics.improvement(error[chosen], error["Previous year"]),
        "vs_best_baseline_pct": metrics.improvement(error[chosen], error[best_baseline]),
        "forecast_year": next_year,
        "first_year": int(long["year"].min()),
        "last_year": int(long["year"].max()),
    }
    return summary, scores, test[["state", "year", "value", *names]], forecast
