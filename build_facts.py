"""Derive the latest national forest figures used by the story pages.

Reads the Global Forest Watch 2025 release (fetched by download_external.py) and
writes small files into data/context/, which are committed so the app runs without
the download.

Usage:  python build_facts.py
"""
import json

import pandas as pd

from src import config, data_loader, forest
from src.external import EXTERNAL

RELEASE = EXTERNAL / "gfw" / "IND_2025.xlsx"
CONTEXT = config.ROOT / "data" / "context"
# Arunachal Pradesh differs sharply between releases; Jammu and Kashmir is absent from the new one.
NOT_COMPARABLE = ["Arunachal Pradesh", "Jammu and Kashmir"]


def country(sheet, key, value, pattern, name):
    frame = pd.read_excel(RELEASE, sheet_name=sheet)
    row = frame[frame[key] == config.CANOPY_THRESHOLD].iloc[0]
    years = [c for c in frame.columns if str(c).startswith(pattern) and str(c)[len(pattern):][:4].isdigit()]
    series = {int(str(c)[len(pattern):][:4]): float(row[c]) for c in years}
    return pd.Series(series, name=name), row


def main():
    CONTEXT.mkdir(parents=True, exist_ok=True)
    loss, loss_row = country("Country tree cover loss", "threshold", None, "tc_loss_ha_", "tree_loss_ha")
    primary, _ = country("Country primary loss", "threshold", None, "tc_loss_ha_", "primary_loss_ha")
    carbon, carbon_row = country("Country carbon data", "umd_tree_cover_density_2000__threshold", None,
                                 "gfw_forest_carbon_gross_emissions_", "carbon_mg")
    national = pd.concat([loss, carbon, primary], axis=1).rename_axis("year").reset_index()
    national.to_csv(CONTEXT / "national.csv", index=False)

    facts = {
        "extent_2000_ha": float(loss_row["extent_2000_ha"]),
        "removals_mg_per_year": float(carbon_row["gfw_forest_carbon_gross_removals__Mg_CO2_yr-1"]),
        "emissions_mg_per_year": float(carbon_row["gfw_forest_carbon_gross_emissions__Mg_CO2e_yr-1"]),
    }
    drivers = pd.read_excel(RELEASE, sheet_name="Country drivers")
    drivers = drivers[drivers["threshold"] == config.CANOPY_THRESHOLD]
    drivers.groupby("driver")["tc_loss_ha"].sum().sort_values(ascending=False).to_csv(CONTEXT / "drivers.csv")

    original = config.FOREST_WORKBOOK
    for key, loader in (("tree", data_loader.load_tree_loss), ("carbon", data_loader.load_carbon)):
        latest = loader(RELEASE)
        summary, _, _, outlook = forest.evaluate(latest)
        last = latest[latest["year"] == latest["year"].max()][["state", "value"]]
        outlook = outlook.merge(last.rename(columns={"value": "last_actual"}), on="state")
        outlook.to_csv(CONTEXT / f"outlook_{key}.csv", index=False)
        totals = latest.groupby("state")["value"].sum().sort_values(ascending=False)
        totals.rename("total").to_csv(CONTEXT / f"states_{key}.csv")
        facts[f"outlook_{key}"] = {**summary, "states": int(len(outlook))}

        # Did the forecast made from data up to 2023 hold up against 2024, published later?
        made = pd.read_csv(config.OUTPUTS / f"{'tree_loss' if key == 'tree' else 'carbon'}_forecast.csv")
        before = loader(original)
        before = before[before["year"] == 2023][["state", "value"]].rename(columns={"value": "previous"})
        actual = latest[latest["year"] == 2024][["state", "value"]].rename(columns={"value": "actual"})
        check = made.merge(actual, on="state").merge(before, on="state")
        check = check[~check["state"].isin(NOT_COMPARABLE)]
        facts[f"check_2024_{key}"] = {
            "states": int(len(check)),
            "model_mae": float((check["forecast"] - check["actual"]).abs().mean()),
            "previous_year_mae": float((check["previous"] - check["actual"]).abs().mean()),
            "inside_range": float(check["actual"].between(check["low"], check["high"]).mean()),
            "forecast_total": float(check["forecast"].sum()),
            "actual_total": float(check["actual"].sum()),
        }
    (CONTEXT / "facts.json").write_text(json.dumps(facts, indent=2), encoding="utf-8")
    print(json.dumps(facts, indent=2))
    print(national.tail(6).to_string(index=False))
    print(pd.read_csv(CONTEXT / "drivers.csv").to_string(index=False))
    print(pd.read_csv(CONTEXT / "states_tree.csv").head(8).to_string(index=False))


if __name__ == "__main__":
    main()
