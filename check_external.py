"""Check whether the outside data fits the forest data and improves forecasts.

Usage:  python check_external.py      (writes outputs/external_*.csv)
"""
import re

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor

from src import config, data_loader, external, forest


def build_features():
    tree = data_loader.load_tree_loss()
    states = sorted(tree["state"].unique())
    shapes = external.load_boundaries(states)
    fires, share = external.fire_features(shapes)
    climate, fallback = external.climate_features(shapes)
    table = tree[["state", "year"]].merge(fires, on=["state", "year"], how="left")
    table = table.merge(climate, on=["state", "year"], how="left")

    sheet = pd.read_excel(config.FOREST_WORKBOOK, sheet_name="Subnational 1 tree cover loss")
    cols = [c for c in sheet.columns if str(c).startswith("tc_loss")]
    for threshold, name in ((10, "loss_t10"), (75, "loss_t75")):
        long = sheet[sheet["threshold"] == threshold].melt("subnational1", cols, "year", name)
        long["year"] = long["year"].str[-4:].astype(int)
        table = table.merge(long.rename(columns={"subnational1": "state"}), on=["state", "year"])

    drivers = external.gfw_2025("Subnational 1 drivers")
    drivers = drivers[drivers["threshold"] == 30]
    for driver, name in (("Wildfire", "wildfire_loss"), ("Shifting cultivation", "shifting_loss")):
        part = drivers[drivers["driver"] == driver].groupby(["subnational1", "year"])["tc_loss_ha"].sum()
        part = part.rename(name).reset_index().rename(columns={"subnational1": "state"})
        table = table.merge(part, on=["state", "year"], how="left")
    table[["wildfire_loss", "shifting_loss"]] = table[["wildfire_loss", "shifting_loss"]].fillna(0)
    return tree, table, share, fallback, drivers


def compare_releases(tree):
    """Do the 2025-release numbers agree with the file the project already uses?"""
    sheet = external.gfw_2025("Subnational 1 tree cover loss")
    sheet = sheet[sheet["threshold"] == 30]
    cols = [c for c in sheet.columns if str(c).startswith("tc_loss")]
    new = sheet.melt("subnational1", cols, "year", "new")
    new["year"] = new["year"].str[-4:].astype(int)
    new = new.rename(columns={"subnational1": "state"})
    both = tree.merge(new[["state", "year", "new"]], on=["state", "year"])
    print("\n--- GFW 2025 release vs current file ---")
    print("states in new release:", new.state.nunique(),
          "| missing:", sorted(set(tree.state) - set(new.state)),
          "| added:", sorted(set(new.state) - set(tree.state)))
    diff = (both["new"] - both["value"]).abs()
    print(f"matched rows {len(both)}, identical {np.mean(diff < 1):.1%}, "
          f"total change {100 * (both.new.sum() / both.value.sum() - 1):+.2f}%, "
          f"correlation {both.new.corr(both.value):.5f}, largest difference {diff.max():.0f} ha")
    print(new[new.year >= 2022].groupby("year")["new"].sum().to_string())


def relationships(tree, table):
    """Within-state correlation of each variable with loss, same year and a year later."""
    data = tree[["state", "year", "value"]].merge(table, on=["state", "year"])
    data = data[data.groupby("state")["value"].transform("sum") > 100].copy()
    data["y"] = np.log1p(data["value"])
    columns = [c for c in table.columns if c not in ("state", "year")]
    demean = lambda s: s - s.groupby(data["state"]).transform("mean")
    rows = []
    for column in columns:
        x = data[column] if column.startswith(("rain", "temp")) else np.log1p(data[column])
        lagged = x.groupby(data["state"]).shift(1)
        valid = lagged.notna()
        rows.append((column, demean(x).corr(demean(data["y"])),
                     demean(lagged)[valid].corr(demean(data["y"])[valid])))
    out = pd.DataFrame(rows, columns=["variable", "same_year_r", "previous_year_r"])
    print(f"\n--- within-state correlation with tree loss ({data.state.nunique()} states) ---")
    print(out.round(3).to_string(index=False))
    return out


def experiment(tree, table):
    """Walk-forward comparison with and without each group, using only past values."""
    base = forest.make_features(tree)
    past = table.copy()
    past["year"] += 1  # a value observed in year t-1 becomes an input for year t
    data = base.merge(past, on=["state", "year"], how="left")

    def extra(frame, group):
        design = {}
        if group in ("fires", "all"):
            design["fire_count"] = np.log1p(frame["fire_count"])
            design["fire_power"] = np.log1p(frame["fire_power"])
            design["wildfire"] = np.log1p(frame["wildfire_loss"])
        if group in ("climate", "all"):
            for column in ("rain_annual", "rain_premonsoon", "temp_annual", "temp_premonsoon"):
                # anomaly against the state's average over years before the target year
                means = table.groupby("state")[column].transform(lambda s: s.expanding().mean())
                lookup = table.assign(m=means).set_index(["state", "year"])["m"]
                keys = pd.MultiIndex.from_arrays([frame["state"], frame["year"] - 1])
                design[f"{column}_anomaly"] = frame[column].to_numpy() - lookup.reindex(keys).to_numpy()
        if group in ("thresholds", "all"):
            for column in ("loss_t10", "loss_t75"):
                design[f"{column}_ratio"] = np.log1p(frame[column]) - np.log1p(frame["lag_1"])
        return pd.DataFrame(design, index=frame.index)

    learners = {
        "Ridge": lambda: make_pipeline(StandardScaler(), Ridge(alpha=10.0)),
        "Random forest": lambda: RandomForestRegressor(
            n_estimators=300, min_samples_leaf=5, max_features=0.7, random_state=config.SEED, n_jobs=-1),
        "XGBoost": lambda: XGBRegressor(
            n_estimators=200, learning_rate=0.03, max_depth=2, subsample=0.8,
            colsample_bytree=0.8, reg_lambda=5.0, random_state=config.SEED),
    }
    rows = []
    for group in ("none", "fires", "climate", "thresholds", "all"):
        x = pd.concat([forest._design(data), extra(data, group)], axis=1)
        for name, build in learners.items():
            scores = {}
            for label, years in (("val_mae", config.VALIDATION_YEARS), ("test_mae", config.TEST_YEARS)):
                errors = []
                for year in years:
                    train = (data["year"] < year) & data["value"].notna()
                    target = data["year"] == year
                    y = np.log1p(data.loc[train, "value"]) - np.log1p(data.loc[train, "mean_3"])
                    change = build().fit(x[train], y).predict(x[target])
                    pred = np.expm1(np.log1p(data.loc[target, "mean_3"]) + change).clip(lower=0)
                    errors.extend(np.abs(data.loc[target, "value"] - pred))
                scores[label] = np.mean(errors)
            rows.append({"added": group, "model": name, **scores})
    out = pd.DataFrame(rows)
    print("\n--- tree loss MAE (ha): previous-year baseline val 1304, test 665; blend val 1258, test 682 ---")
    print(out.round(0).to_string(index=False))
    return out


if __name__ == "__main__":
    tree, table, share, fallback, drivers = build_features()
    print(f"fire detections assigned to a state: {share:.2%}")
    print("areas using the nearest climate grid point:", fallback)
    print("missing values:", int(table.isna().sum().sum()), "| rows:", len(table), "| columns:", list(table.columns))
    print(table.describe().T[["mean", "min", "50%", "max"]].round(1).to_string())
    print("states with zero fires in all years:",
          list(table.groupby("state").fire_count.sum().loc[lambda s: s == 0].index))
    print("\ndriver totals 2001-2025 (ha):")
    print(drivers.groupby("driver")["tc_loss_ha"].sum().sort_values(ascending=False).round(0).to_string())
    compare_releases(tree)
    config.OUTPUTS.mkdir(exist_ok=True)
    table.to_csv(config.OUTPUTS / "external_features.csv", index=False)
    relationships(tree, table).to_csv(config.OUTPUTS / "external_correlations.csv", index=False)
    experiment(tree, table).to_csv(config.OUTPUTS / "external_experiment.csv", index=False)
