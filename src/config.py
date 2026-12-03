"""Paths and shared settings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"

FOREST_WORKBOOK = RAW / "IND.xlsx"
AQI_CSV = RAW / "city_day.csv"

# Tree-canopy density threshold (%) used throughout the original project.
CANOPY_THRESHOLD = 30

# Annual data: models are chosen on VALIDATION_YEARS and reported on TEST_YEARS.
VALIDATION_YEARS = range(2015, 2019)
TEST_YEARS = range(2019, 2024)

# Daily data: chronological shares of the rows.
AQI_TRAIN_SHARE = 0.65
AQI_VALIDATION_SHARE = 0.15
AQI_HORIZONS = range(1, 8)

SEED = 42
