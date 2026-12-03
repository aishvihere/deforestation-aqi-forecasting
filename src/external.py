"""Turn the downloaded outside data into one row per state and year."""
import glob
import io
import json
import re
import zipfile

import numpy as np
import pandas as pd

from src import config

EXTERNAL = config.ROOT / "data" / "external"


def _key(name: str) -> str:
    return re.sub(r"[^a-z]", "", name.lower())


def load_boundaries(states):
    """state -> list of rings (arrays of lon, lat) from GADM level 1."""
    archive = zipfile.ZipFile(EXTERNAL / "gadm" / "gadm41_IND_1.json.zip")
    geo = json.loads(archive.read(archive.namelist()[0]))
    lookup = {_key(s): s for s in states}
    shapes = {}
    for feature in geo["features"]:
        state = lookup[_key(feature["properties"]["NAME_1"])]
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        shapes.setdefault(state, []).extend(np.asarray(r, float) for p in polygons for r in p)
    missing = set(states) - set(shapes)
    if missing:
        raise ValueError(f"No boundary for {missing}")
    return shapes


def inside(lon, lat, rings):
    """Even-odd ray casting; holes are handled because every ring toggles."""
    result = np.zeros(len(lon), bool)
    for ring in rings:
        low, high = ring.min(0), ring.max(0)
        index = np.flatnonzero((lon >= low[0]) & (lon <= high[0]) & (lat >= low[1]) & (lat <= high[1]))
        if not len(index):
            continue
        x, y = lon[index], lat[index]
        crossed = np.zeros(len(index), bool)
        for (x1, y1), (x2, y2) in zip(ring[:-1], ring[1:]):
            if y1 != y2:
                crossed ^= ((y1 > y) != (y2 > y)) & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        result[index] ^= crossed
    return result


def fire_features(shapes):
    """Yearly MODIS vegetation-fire detections and radiative power per state."""
    rows, assigned, total = [], 0, 0
    for path in sorted(glob.glob(str(EXTERNAL / "firms" / "*.csv"))):
        fires = pd.read_csv(path, usecols=["latitude", "longitude", "acq_date", "frp", "type"])
        fires = fires[fires["type"] == 0]  # 0 = presumed vegetation fire
        year = int(re.search(r"modis_(\d{4})", path).group(1))
        lon, lat = fires["longitude"].to_numpy(), fires["latitude"].to_numpy()
        total += len(fires)
        for state, rings in shapes.items():
            mask = inside(lon, lat, rings)
            assigned += mask.sum()
            rows.append((state, year, int(mask.sum()), float(fires["frp"].to_numpy()[mask].sum())))
    frame = pd.DataFrame(rows, columns=["state", "year", "fire_count", "fire_power"])
    return frame, assigned / total


def _power_grid(parameter):
    frames = []
    for path in glob.glob(str(EXTERNAL / "power" / f"{parameter}_*.csv")):
        text = open(path, encoding="utf-8").read().split("-END HEADER-")[1].strip()
        frames.append(pd.read_csv(io.StringIO(text)))
    grid = pd.concat(frames).drop_duplicates(["YEAR", "LAT", "LON"])
    return grid.replace(-999, np.nan)


def climate_features(shapes):
    """Annual and pre-monsoon rainfall and temperature, averaged over grid points."""
    out, fallback = None, []
    for parameter, name in (("PRECTOTCORR", "rain"), ("T2M", "temp")):
        grid = _power_grid(parameter)
        grid[f"{name}_annual"] = grid["ANN"]
        grid[f"{name}_premonsoon"] = grid[["MAR", "APR", "MAY"]].mean(axis=1)
        points = grid[["LON", "LAT"]].drop_duplicates()
        lon, lat = points["LON"].to_numpy(), points["LAT"].to_numpy()
        parts = []
        for state, rings in shapes.items():
            chosen = points[inside(lon, lat, rings)]
            if chosen.empty:  # smaller than one grid cell: use the nearest point
                centre = np.vstack(rings).mean(0)
                nearest = np.argmin((lon - centre[0]) ** 2 + (lat - centre[1]) ** 2)
                chosen = points.iloc[[nearest]]
                fallback.append(state)
            values = grid.merge(chosen, on=["LON", "LAT"]).groupby("YEAR")[
                [f"{name}_annual", f"{name}_premonsoon"]].mean()
            parts.append(values.reset_index().rename(columns={"YEAR": "year"}).assign(state=state))
        table = pd.concat(parts)
        out = table if out is None else out.merge(table, on=["state", "year"])
    return out, sorted(set(fallback))


def gfw_2025(sheet):
    return pd.read_excel(EXTERNAL / "gfw" / "IND_2025.xlsx", sheet_name=sheet)
