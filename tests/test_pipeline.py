"""Checks for data loading and, most importantly, for leakage of future values."""
import numpy as np
import pandas as pd
import pytest

from src import air_quality, config, data_loader, forest, metrics


@pytest.fixture(scope="module")
def tree():
    return data_loader.load_tree_loss()


@pytest.fixture(scope="module")
def daily():
    return data_loader.load_aqi()


@pytest.mark.parametrize("loader", [data_loader.load_tree_loss, data_loader.load_carbon])
def test_forest_data_is_complete(loader):
    long = loader()
    assert long["state"].nunique() == 36
    assert (long["year"].min(), long["year"].max()) == (2001, 2023)
    assert len(long) == 36 * 23
    assert not long.duplicated(["state", "year"]).any()


def test_forest_features_use_only_the_past(tree):
    """Changing 2020 onwards must not change any 2020 feature or prediction."""
    altered = tree.copy()
    altered.loc[altered["year"] >= 2020, "value"] *= 100
    before = forest.predict_year(forest.make_features(tree), 2020)
    after = forest.predict_year(forest.make_features(altered), 2020)
    columns = [c for c in before.columns if c not in ("state", "year", "value")]
    np.testing.assert_allclose(before[columns].to_numpy(), after[columns].to_numpy())


def test_forest_has_a_row_for_the_unseen_year(tree):
    data = forest.make_features(tree)
    nxt = data[data["year"] == 2024]
    assert len(nxt) == 36 and nxt["value"].isna().all()
    assert nxt["lag_1"].notna().all()


def test_aqi_calendar_has_no_gaps(daily):
    assert (daily.index.to_series().diff().dropna() == pd.Timedelta(days=1)).all()


@pytest.mark.parametrize("horizon", [1, 7])
def test_aqi_target_is_the_future_value(daily, horizon):
    data = air_quality.make_features(daily, horizon)
    day = data.dropna(subset=["target"]).index[100]
    assert data.loc[day, "target"] == daily.loc[day + pd.Timedelta(days=horizon), "AQI"]


def test_aqi_features_use_only_the_past(daily):
    cut = daily.index[1500]
    altered = daily.copy()
    altered.loc[altered.index > cut] = altered.loc[altered.index > cut] * 10
    drop = ["target", "target_date"]
    pd.testing.assert_frame_equal(
        air_quality.make_features(daily, 1).loc[:cut].drop(columns=drop),
        air_quality.make_features(altered, 1).loc[:cut].drop(columns=drop))


def test_aqi_periods_are_in_order(daily):
    val_start, test_start = air_quality.split_dates(daily)
    assert daily.index[0] < val_start < test_start < daily.index[-1]


def test_metrics():
    assert metrics.mae([1, 3], [2, 5]) == 1.5
    assert metrics.rmse([0, 0], [3, 4]) == pytest.approx(np.sqrt(12.5))
    assert metrics.improvement(80, 100) == 20


@pytest.mark.parametrize("value,name", [(40, "Good"), (101, "Moderate"), (450, "Severe")])
def test_aqi_category(value, name):
    assert air_quality.category(value) == name


def test_saved_aqi_model_beats_persistence():
    import json
    path = config.OUTPUTS / "summary.json"
    if not path.exists():
        pytest.skip("run train.py first")
    next_day = json.loads(path.read_text())["aqi"]["horizons"][0]
    assert next_day["rmse"] < next_day["persistence_rmse"]
