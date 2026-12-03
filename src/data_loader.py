"""Load the raw Global Forest Watch workbook and the daily air-quality file."""
import re

import pandas as pd

from src import config

POLLUTANTS = ["PM2.5", "PM10", "NO", "NO2", "NOx", "NH3", "CO", "SO2", "O3",
              "Benzene", "Toluene", "Xylene"]


def _to_long(frame: pd.DataFrame, pattern: str, static: dict) -> pd.DataFrame:
    """Turn one-column-per-year data into (state, year, value, static features)."""
    year_cols = {c: int(m.group(1)) for c in frame.columns if (m := re.fullmatch(pattern, str(c)))}
    if not year_cols:
        raise ValueError(f"No yearly columns match {pattern!r}")
    base = frame.rename(columns={"subnational1": "state", **static})
    keep = ["state", *static.values()]
    long = base[keep + list(year_cols)].melt(id_vars=keep, var_name="year", value_name="value")
    long["year"] = long["year"].map(year_cols)
    long["value"] = pd.to_numeric(long["value"], errors="coerce")
    for col in static.values():
        long[col] = pd.to_numeric(long[col], errors="coerce")
    if long["value"].isna().any():
        raise ValueError("Missing yearly values in the forest workbook")
    return long.sort_values(["state", "year"]).reset_index(drop=True)


def load_tree_loss(path=config.FOREST_WORKBOOK) -> pd.DataFrame:
    """State-wise tree cover loss in hectares, 2001 onwards."""
    frame = pd.read_excel(path, sheet_name="Subnational 1 tree cover loss")
    frame = frame[frame["threshold"] == config.CANOPY_THRESHOLD]
    # 'gain_2000-2020_ha' is deliberately excluded: it covers years we are predicting.
    return _to_long(frame, r"tc_loss_ha_(\d{4})",
                    {"area_ha": "area_ha", "extent_2000_ha": "extent_2000_ha"})


def load_carbon(path=config.FOREST_WORKBOOK) -> pd.DataFrame:
    """State-wise gross forest carbon emissions in Mg CO2e, 2001 onwards."""
    frame = pd.read_excel(path, sheet_name="Subnational 1 carbon data")
    frame = frame[frame["umd_tree_cover_density_2000__threshold"] == config.CANOPY_THRESHOLD]
    return _to_long(frame, r"gfw_forest_carbon_gross_emissions_(\d{4})__Mg_CO2e",
                    {"umd_tree_cover_extent_2000__ha": "extent_2000_ha",
                     "gfw_aboveground_carbon_stocks_2000__Mg_C": "carbon_stock_2000"})


def load_aqi(path=config.AQI_CSV, city: str = "Delhi") -> pd.DataFrame:
    """Daily readings for one city on a gap-free calendar index."""
    frame = pd.read_csv(path, parse_dates=["Date"])
    frame = frame[frame["City"] == city].sort_values("Date").set_index("Date")
    if frame.empty:
        raise ValueError(f"No rows for city {city!r}")
    return frame[POLLUTANTS + ["AQI"]].asfreq("D")
