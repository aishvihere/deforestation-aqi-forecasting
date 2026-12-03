# Forest and Air Forecasting (India)

Forecasting tree cover loss and forest carbon emissions for 36 Indian states and union territories, and
Delhi's air quality one to seven days ahead, with an interactive Streamlit dashboard.

**[Live demo](https://forecastcoverair.streamlit.app/)**

## The problem

- **Air quality:** can tomorrow's AQI be estimated from what is known at the end of today?
- **Forests:** can next year's tree cover loss and carbon emissions be forecast for each state from its
  recent history?

## What makes the evaluation trustworthy

- Every model is compared with a **naive baseline** such as "same as today" or "same as last year".
- Data is split **by time**, so models are always tested on periods they have not seen.
- No feature uses information from after the day or year in which the forecast is made, and automated
  tests check for this kind of leakage.
- Results that do **not** beat the baseline are reported as such.

## Results (test periods)

| Task | Selected method | Error | Baseline | Verdict |
|---|---|---|---|---|
| Delhi AQI, next day | Ridge regression on lag features | RMSE 38.8, MAE 28.1, R² 0.88 | Same as today: RMSE 47.7 | **18.6% lower RMSE** |
| Tree cover loss, 2019-2023 | 70/30 blend of last year and 3-year mean | MAE 682 ha | Previous year: 665 ha | No improvement |
| Carbon emissions, 2019-2023 | Same blend | MAE 380k Mg CO2e | Previous year: 376k | No improvement |

A random forest using only today's pollutants and the date reaches a next-day RMSE of 39.7, so the
added lag features help only slightly at one day ahead.

### AQI error by forecast distance

| Days ahead | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|
| Model RMSE | 38.8 | 62.5 | 72.5 | 76.5 | 79.0 | 79.9 | 80.7 |
| "Same as today" RMSE | 47.7 | 71.3 | 84.8 | 92.0 | 97.3 | 99.9 | 100.7 |

The 80% forecast range covered 88% of test days at one day ahead, and 72-81% at two to seven days.

## Dashboard

| Section | What it shows |
|---|---|
| Home | The problem, how it was solved, why it matters to a citizen, and what is coming |
| Forests | Tree cover and carbon lost 2001-2025, drivers, worst-hit states and the 2026 outlook |
| Delhi air | What counts as bad air, the worst months and their causes, and 2025-2026 trends |
| Forecasts | Tree cover loss, carbon, air quality and a what-if tool |
| Method | How the numbers were produced and where they fall short |

Figures about recent events are quoted from published sources, listed at the bottom of each story page
(checked December 2026).

### A later check on the forecasts

The 2024 forest figures were published in a newer data release after the 2024 forecasts were built from
data up to 2023. Across 34 areas, the tree-loss forecast missed by 543 ha on average against 658 ha for
repeating 2023, and the carbon forecast by 288k Mg CO2e against 368k. This is a single year; across
2019-2023 neither beat the previous-year baseline.

`build_facts.py` rebuilds the files in `data/context/` after `download_external.py` has run.

## Run it

Requires Python 3.11 or newer. Commands are for Windows PowerShell.

```powershell
git clone https://github.com/aishvihere/deforestation-aqi-forecasting.git
cd deforestation-aqi-forecasting
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python train.py
.venv\Scripts\streamlit run app.py
```

Run the tests with `.venv\Scripts\python -m pytest`.

## Method

**Annual models (tree cover loss, carbon emissions)**

- Inputs: the previous three years, rolling and historical averages, volatility, state area and forest
  extent in 2000.
- Compared: naive baselines, exponential smoothing, Ridge, random forest, XGBoost and a fixed blend.
- Walk-forward training; the method is chosen on 2015-2018 and reported on 2019-2023.

**AQI models**

- Inputs: today's pollutants, recent AQI lags and rolling statistics, and the season of the target date.
- Chronological train, validation and test split (test period starts 22 March 2019).
- One method is chosen for all seven horizons using validation error. Missing values are filled using
  training data only.

## Experiment: outside data for tree cover loss

`check_external.py` tests whether NASA FIRMS fire detections, NASA POWER rainfall and temperature, and
higher canopy-density thresholds improve the annual forecasts. The links with next year's loss were
weak, and no model with the added data beat the previous-year baseline on the validation years
(see `outputs/external_experiment.csv`). It is therefore not part of the dashboard.

To reproduce it (downloads about 146 MB into `data/external/`):

```powershell
.venv\Scripts\python download_external.py
.venv\Scripts\python check_external.py
```

## Project layout

| Path | Purpose |
|---|---|
| `app.py` | Streamlit interface |
| `train.py` | Runs the main experiments and writes `outputs/` |
| `src/data_loader.py` | Reads the forest workbook and city AQI file |
| `src/forest.py` | Lag features, baselines and models for annual data |
| `src/air_quality.py` | Multi-day AQI forecasting |
| `src/external.py` | Turns outside datasets into state-year features |
| `src/metrics.py`, `src/config.py`, `src/ui.py`, `src/art.py` | Metrics, settings, interface helpers and SVG artwork |
| `src/story.py`, `src/facts.py` | Story pages and their sourced figures |
| `build_facts.py` | Rebuilds `data/context/` from the 2025 forest release |
| `assets/` | Custom CSS and JavaScript |
| `tests/` | Data and leakage checks |
| `data/raw/` | Input data |
| `outputs/` | Saved scores, test predictions and forecasts |

## Data sources

- `data/raw/IND.xlsx`: country statistics export for India from
  [Global Forest Watch](https://www.globalforestwatch.org/), tree cover loss and forest carbon data,
  2001-2023.
- `data/raw/city_day.csv`: daily city-level air quality data for India, 2015-2020, from the public
  "Air Quality Data in India" dataset on Kaggle, compiled from Central Pollution Control Board readings.
- Optional experiment: NASA FIRMS, NASA POWER, Global Forest Watch (2025 release) and GADM boundaries.

The data remains subject to the terms of its original providers.

## Limitations

- Short annual series: 23 years per state.
- Tree cover loss includes harvesting and fire, so it is not the same as permanent deforestation.
- AQI data ends in April 2020, during the COVID-19 lockdown, and has no weather inputs.
- Model variants and selection rules were refined after a first run, so small differences are not
  meaningful.

## Built with

Python, pandas, NumPy, scikit-learn, XGBoost, Streamlit, Plotly, pytest, and custom HTML, CSS and
JavaScript.
