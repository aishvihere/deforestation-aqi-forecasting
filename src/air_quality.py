"""Forecast Delhi's AQI 1 to 7 days ahead using readings available today."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from src import config, metrics
from src.data_loader import POLLUTANTS

BASELINES = ["Same as today", "7-day average"]
ORIGINAL = "Random forest (original features)"


def make_features(daily: pd.DataFrame, horizon: int) -> pd.DataFrame:
    """Features known at the end of day t, with the target AQI at day t+horizon."""
    data = daily[POLLUTANTS].copy()
    data["aqi_today"] = daily["AQI"]
    for lag in (1, 2, 3, 6):
        data[f"aqi_lag_{lag}"] = daily["AQI"].shift(lag)
    for window in (3, 7, 14, 30):
        data[f"aqi_mean_{window}"] = daily["AQI"].rolling(window, min_periods=1).mean()
    data["aqi_std_7"] = daily["AQI"].rolling(7, min_periods=2).std()
    for col in ("PM2.5", "PM10"):
        data[f"{col}_mean_3"] = daily[col].rolling(3, min_periods=1).mean()
        data[f"{col}_change"] = daily[col].diff()
    target_date = daily.index + pd.Timedelta(days=horizon)
    angle = 2 * np.pi * target_date.day_of_year / 365.25
    data["season_sin"], data["season_cos"] = np.sin(angle), np.cos(angle)
    data["target_date"] = target_date
    data["target"] = daily["AQI"].shift(-horizon)
    return data


def _feature_columns(data):
    return [c for c in data.columns if c not in ("target", "target_date")]


def _original_columns():
    """The inputs of the original notebook: today's pollutants and the date."""
    return POLLUTANTS + ["season_sin", "season_cos"]


def _specs(columns):
    """name -> (builder, columns, learns_change_from_today)"""
    impute = lambda: SimpleImputer(strategy="median")  # fitted on training rows only
    forest = lambda: make_pipeline(impute(), RandomForestRegressor(
        n_estimators=300, min_samples_leaf=3, max_features=0.6,
        random_state=config.SEED, n_jobs=-1))
    return {
        ORIGINAL: (forest, _original_columns(), False),
        "Ridge (lags)": (lambda: make_pipeline(impute(), StandardScaler(), Ridge(alpha=10.0)),
                         columns, True),
        "Random forest (lags)": (forest, columns, True),
        "XGBoost (lags)": (lambda: XGBRegressor(
            n_estimators=300, learning_rate=0.02, max_depth=3, subsample=0.8,
            colsample_bytree=0.8, reg_lambda=5.0, random_state=config.SEED), columns, True),
    }


def _fit_predict(train, target, spec):
    build, columns, delta = spec
    y = train["target"] - train["aqi_today"] if delta else train["target"]
    model = build().fit(train[columns], y)
    pred = model.predict(target[columns])
    if delta:
        pred = pred + target["aqi_today"].to_numpy()
    return np.clip(pred, 0, None), model


def _all_predictions(train, target, columns):
    out = pd.DataFrame({"date": target["target_date"], "actual": target["target"],
                        "Same as today": target["aqi_today"],
                        "7-day average": target["aqi_mean_7"]})
    for name, spec in _specs(columns).items():
        out[name] = _fit_predict(train, target, spec)[0]
    return out


def split_dates(daily: pd.DataFrame):
    """Calendar dates where validation and test periods begin."""
    n = len(daily)
    val_start = daily.index[int(n * config.AQI_TRAIN_SHARE)]
    test_start = daily.index[int(n * (config.AQI_TRAIN_SHARE + config.AQI_VALIDATION_SHARE))]
    return val_start, test_start


def score_horizon(daily: pd.DataFrame, horizon: int) -> dict:
    """Validation and test predictions of every method for one horizon."""
    data = make_features(daily, horizon)
    columns = _feature_columns(data)
    usable = data.dropna(subset=["target", "aqi_today"])
    val_start, test_start = split_dates(daily)
    # Split on the TARGET date so no training label falls inside a later period.
    train = usable[usable["target_date"] < val_start]
    valid = usable[(usable.index >= val_start) & (usable["target_date"] < test_start)]
    dev = usable[usable["target_date"] < test_start]
    test = usable[usable.index >= test_start]

    validation = _all_predictions(train, valid, columns)
    testing = _all_predictions(dev, test, columns)
    names = [c for c in testing.columns if c not in ("date", "actual")]
    scores = pd.DataFrame([{
        "horizon": horizon, "model": n,
        "val_rmse": metrics.rmse(validation["actual"], validation[n]),
        "rmse": metrics.rmse(testing["actual"], testing[n]),
        "mae": metrics.mae(testing["actual"], testing[n]),
        "r2": metrics.r2(testing["actual"], testing[n]),
        "is_baseline": n in BASELINES} for n in names])
    return {"horizon": horizon, "data": data, "columns": columns, "usable": usable,
            "validation": validation, "testing": testing, "scores": scores}


def choose_model(scores: pd.DataFrame) -> str:
    """One method for all horizons, so the multi-day forecast stays consistent.

    Ranked by validation RMSE relative to 'Same as today', averaged over horizons.
    """
    table = scores.pivot(index="horizon", columns="model", values="val_rmse")
    return table.div(table["Same as today"], axis=0).mean().idxmin()


def summarise(run: dict, chosen: str):
    horizon, scores = run["horizon"], run["scores"]
    validation, testing = run["validation"], run["testing"]
    # 80% range from validation residuals; its coverage is checked on the test period.
    residual = validation["actual"] - validation[chosen]
    low_q, high_q = np.quantile(residual, [0.1, 0.9])
    coverage = float(((testing["actual"] >= testing[chosen] + low_q)
                      & (testing["actual"] <= testing[chosen] + high_q)).mean())

    # Forecast from the latest day, fitted on every labelled row.
    latest = run["data"].dropna(subset=["aqi_today"]).iloc[[-1]]
    if chosen in BASELINES:
        column = "aqi_today" if chosen == "Same as today" else "aqi_mean_7"
        value = float(latest[column].iloc[0])
    else:
        spec = _specs(run["columns"])[chosen]
        value = float(_fit_predict(run["usable"], latest, spec)[0][0])

    by_model = scores.set_index("model")
    error = by_model["rmse"]
    summary = {
        "horizon": horizon, "chosen": chosen, "rmse": float(error[chosen]),
        "mae": float(by_model["mae"][chosen]), "r2": float(by_model["r2"][chosen]),
        "persistence_rmse": float(error["Same as today"]),
        "original_features_rmse": float(error[ORIGINAL]),
        "vs_persistence_pct": metrics.improvement(error[chosen], error["Same as today"]),
        "interval_coverage": coverage,
        "forecast_date": latest["target_date"].iloc[0].strftime("%Y-%m-%d"),
        "forecast": value, "low": max(value + float(low_q), 0.0), "high": value + float(high_q),
    }
    predictions = testing[["date", "actual", chosen]].rename(columns={chosen: "predicted"})
    predictions["horizon"] = horizon
    predictions["persistence"] = testing["Same as today"]
    predictions["low"] = (predictions["predicted"] + low_q).clip(lower=0)
    predictions["high"] = predictions["predicted"] + high_q
    return summary, predictions


def evaluate(daily: pd.DataFrame, horizons=config.AQI_HORIZONS):
    runs = [score_horizon(daily, h) for h in horizons]
    scores = pd.concat([r["scores"] for r in runs], ignore_index=True)
    chosen = choose_model(scores)
    results = [summarise(r, chosen) for r in runs]
    predictions = pd.concat([r[1] for r in results], ignore_index=True)
    return [r[0] for r in results], scores, predictions


def train_next_day(daily: pd.DataFrame, model_name: str):
    """Fit the next-day model on all labelled history, for the what-if tool."""
    data = make_features(daily, 1)
    columns = _feature_columns(data)
    usable = data.dropna(subset=["target", "aqi_today"])
    latest = data.dropna(subset=["aqi_today"]).iloc[[-1]]
    if model_name in BASELINES:
        model_name = "Ridge (lags)"
    spec = _specs(columns)[model_name]
    _, model = _fit_predict(usable, latest, spec)
    return model, spec[1], spec[2], latest


def what_if(daily: pd.DataFrame, overrides: dict) -> pd.DataFrame:
    """Return the daily table with today's (latest) readings replaced."""
    edited = daily.loc[: daily["AQI"].last_valid_index()].copy()
    for column, value in overrides.items():
        edited.loc[edited.index[-1], column] = value
    return edited


def category(aqi: float) -> str:
    """Indian National AQI bands."""
    for limit, name in ((50, "Good"), (100, "Satisfactory"), (200, "Moderate"),
                        (300, "Poor"), (400, "Very Poor")):
        if aqi <= limit:
            return name
    return "Severe"
