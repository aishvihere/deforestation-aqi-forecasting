"""Streamlit interface.  Run with:  streamlit run app.py"""
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import train
from src import air_quality, config, data_loader, ui

st.set_page_config(page_title="Forest & Air Forecasts", page_icon="🌳", layout="wide")

# Results saved in the original college notebooks, kept for comparison.
ORIGINAL_CARBON_XGB_MAE = 421_602
ORIGINAL_AQI_SAME_DAY_RMSE = 27.74


@st.cache_data(show_spinner="Training models for the first time (about a minute)...")
def load_results():
    if not (config.OUTPUTS / "summary.json").exists():
        train.run(verbose=False)
    read = lambda name, **kw: pd.read_csv(config.OUTPUTS / name, **kw)
    results = {"summary": json.loads((config.OUTPUTS / "summary.json").read_text(encoding="utf-8")),
               "aqi_scores": read("aqi_scores.csv"),
               "aqi_test": read("aqi_test.csv", parse_dates=["date"])}
    for key in ("tree_loss", "carbon"):
        for part in ("scores", "test", "forecast"):
            results[f"{key}_{part}"] = read(f"{key}_{part}.csv")
    return results


@st.cache_data
def load_forest(key):
    return data_loader.load_tree_loss() if key == "tree_loss" else data_loader.load_carbon()


@st.cache_data
def load_daily():
    return data_loader.load_aqi()


@st.cache_resource(show_spinner="Fitting the next-day model...")
def next_day_model(name):
    return air_quality.train_next_day(load_daily(), name)


def overview(results):
    summary = results["summary"]
    day = summary["aqi"]["horizons"][0]
    tree, carbon = summary["tree_loss"], summary["carbon"]
    ui.hero("India · environmental forecasting", "Forests lost, air breathed",
            "State-wise tree cover loss and forest carbon emissions (2001 to 2023), and Delhi's "
            "air quality up to seven days ahead. Every model is tested against simple baselines "
            "on data it never saw.")
    ui.cards([
        ("Next-day AQI error (RMSE)", day["rmse"], 1, "", "",
         f"{day['vs_persistence_pct']:.1f}% lower than assuming tomorrow equals today"),
        ("Tree cover loss error (MAE)", tree["mae"], 0, "", " ha",
         f"Previous-year baseline: {tree['previous_year_mae']:,.0f} ha"),
        ("Carbon emissions error (MAE)", carbon["mae"] / 1000, 0, "", "k Mg",
         f"Previous-year baseline: {carbon['previous_year_mae'] / 1000:,.0f}k Mg CO2e"),
        ("States and union territories", 36, 0, "", "", "23 years of annual satellite-derived data"),
    ])
    long = load_forest("tree_loss")
    national = long.groupby("year", as_index=False)["value"].sum()
    st.subheader("India's annual tree cover loss")
    figure = go.Figure(go.Scatter(x=national["year"], y=national["value"], mode="lines+markers",
                                  line=dict(color=ui.BLUE, width=2), marker=dict(size=8),
                                  name="Tree cover loss",
                                  hovertemplate="%{y:,.0f} ha<extra></extra>"))
    ui.show(ui.style(figure, y_title="hectares"))
    st.caption("Sum of states at a 30% canopy threshold. Source: Global Forest Watch export used "
               "in this project.")


def forest_page(results, key, title, unit, intro):
    summary = results["summary"][key]
    scores, test, forecast = (results[f"{key}_{p}"] for p in ("scores", "test", "forecast"))
    long = load_forest(key)
    chosen, year = summary["chosen"], summary["forecast_year"]
    ui.hero("Annual forecasting", title, intro)

    change = summary["vs_previous_year_pct"]
    if change > 1:
        ui.verdict(f"{chosen} cuts test error by {change:.1f}% compared with repeating last year's value.")
    else:
        ui.verdict(f"No method clearly beats repeating last year's value. {chosen} was selected on "
                   f"2015-2018 and its 2019-2023 error is {abs(change):.1f}% "
                   f"{'higher' if change < 0 else 'lower'} than that baseline.", caution=True)

    state = st.selectbox("State or union territory", sorted(long["state"].unique()),
                         index=sorted(long["state"].unique()).index("Assam"), key=f"{key}_state")
    history = long[long["state"] == state]
    tested = test[test["state"] == state]
    nxt = forecast[forecast["state"] == state].iloc[0]
    ui.cards([
        (f"{year} forecast", float(nxt["forecast"]), 0, "", "", f"{unit} · {state}"),
        (f"{summary['last_year']} actual", float(history["value"].iloc[-1]), 0, "", "", unit),
        ("Likely range, low", float(nxt["low"]), 0, "", "", "from past test errors"),
        ("Likely range, high", float(nxt["high"]), 0, "", "", "from past test errors"),
    ])
    figure = go.Figure()
    figure.add_scatter(x=history["year"], y=history["value"], name="Actual", mode="lines+markers",
                       line=dict(color=ui.BLUE, width=2), marker=dict(size=8))
    figure.add_scatter(x=tested["year"], y=tested[chosen], name="Model on test years",
                       mode="lines+markers", line=dict(color=ui.ORANGE, width=2, dash="dash"))
    figure.add_scatter(x=[year], y=[nxt["forecast"]], name=f"{year} forecast", mode="markers",
                       marker=dict(color=ui.AQUA, size=12, symbol="diamond"),
                       error_y=dict(type="data", symmetric=False, color=ui.AQUA,
                                    array=[nxt["high"] - nxt["forecast"]],
                                    arrayminus=[nxt["forecast"] - nxt["low"]]))
    figure.update_traces(hovertemplate="%{y:,.0f}")
    ui.show(ui.style(figure, y_title=unit))

    st.subheader("How the methods compare")
    st.caption("Mean absolute error on 2019-2023. Lower is better. The highlighted method was "
               "chosen using 2015-2018 only.")
    ui.show(ui.error_bars(scores, "mae", chosen, f"MAE ({unit})"))
    if key == "carbon":
        gain = 100 * (ORIGINAL_CARBON_XGB_MAE - summary["mae"]) / ORIGINAL_CARBON_XGB_MAE
        ui.verdict(f"Compared with the original notebook's XGBoost (MAE {ORIGINAL_CARBON_XGB_MAE:,}), "
                   f"the error is {gain:.1f}% lower. Most of that comes from using recent years as inputs.")
    with st.expander("Table: scores and forecasts for every state"):
        st.dataframe(scores[["model", "val_mae", "mae", "rmse", "r2"]], hide_index=True, width="stretch")
        st.dataframe(forecast.sort_values("forecast", ascending=False), hide_index=True, width="stretch")
        st.download_button(f"Download {year} forecasts (CSV)", forecast.to_csv(index=False),
                           f"{key}_forecast_{year}.csv", "text/csv")


def aqi_page(results):
    aqi = results["summary"]["aqi"]
    horizons = aqi["horizons"]
    day = horizons[0]
    ui.hero("Delhi · daily forecasting", "Tomorrow's air, estimated today",
            "Each forecast uses only pollutant readings and AQI history available at the end of "
            "the current day.")
    ui.cards([
        ("Next-day RMSE", day["rmse"], 1, "", "", day["chosen"]),
        ("Same-as-today RMSE", day["persistence_rmse"], 1, "", "", "the baseline to beat"),
        ("Original inputs, next day", day["original_features_rmse"], 1, "", "",
         "today's pollutants and date only"),
        ("80% range coverage", 100 * day["interval_coverage"], 0, "", "%", "share of test days inside"),
    ])
    st.subheader(f"Seven days after {aqi['last_observed']}")
    st.caption("The data ends there, during the 2020 COVID-19 lockdown. These are not forecasts "
               "for today.")
    ui.day_strip([{"date": pd.Timestamp(h["forecast_date"]).strftime("%d %b %Y"),
                   "value": h["forecast"], "low": h["low"], "high": h["high"]} for h in horizons])

    st.subheader("Forecast against what actually happened")
    ahead = st.select_slider("Days ahead", options=[h["horizon"] for h in horizons], value=1)
    test = results["aqi_test"]
    test = test[test["horizon"] == ahead]
    figure = go.Figure()
    figure.add_scatter(x=test["date"], y=test["high"], line=dict(width=0), showlegend=False,
                       hoverinfo="skip")
    figure.add_scatter(x=test["date"], y=test["low"], fill="tonexty", line=dict(width=0),
                       fillcolor="rgba(217,89,38,0.18)", name="80% range", hoverinfo="skip")
    figure.add_scatter(x=test["date"], y=test["actual"], name="Actual",
                       line=dict(color=ui.BLUE, width=2))
    figure.add_scatter(x=test["date"], y=test["predicted"], name="Forecast",
                       line=dict(color=ui.ORANGE, width=2))
    figure.update_traces(hovertemplate="%{y:.0f}", selector=dict(showlegend=True))
    figure.update_xaxes(rangeslider=dict(visible=True, thickness=0.07))
    ui.show(ui.style(figure, height=430, y_title="AQI"))

    st.subheader("Error grows with distance")
    table = pd.DataFrame(horizons)
    figure = go.Figure()
    for column, name, colour in (("rmse", "Selected model", ui.BLUE),
                                 ("original_features_rmse", "Original inputs", ui.ORANGE),
                                 ("persistence_rmse", "Same as today", ui.AQUA)):
        figure.add_scatter(x=table["horizon"], y=table[column], name=name, mode="lines+markers",
                           line=dict(color=colour, width=2), marker=dict(size=8),
                           hovertemplate="%{y:.1f}")
    ui.show(ui.style(figure, y_title="RMSE", x_title="days ahead"))

    scores = results["aqi_scores"]
    selected = scores[scores["horizon"] == ahead]
    st.subheader(f"All methods, {ahead} day(s) ahead")
    ui.show(ui.error_bars(selected, "rmse", day["chosen"], "RMSE on the test period"))
    ui.verdict(f"The original notebook's RMSE of {ORIGINAL_AQI_SAME_DAY_RMSE} estimated the same "
               "day's AQI from that day's pollutants. It is a different, easier task, so it is not "
               "comparable with these forecasts.", caution=True)
    with st.expander("Table: every method and horizon"):
        st.dataframe(scores, hide_index=True, width="stretch")


def what_if_page(results):
    day = results["summary"]["aqi"]["horizons"][0]
    daily = load_daily()
    model, columns, delta, latest = next_day_model(day["chosen"])
    today = latest.index[0]
    ui.hero("Try it", "What if today's readings were different?",
            f"Starts from the readings of {today:%d %b %Y}. Change them and see the next-day forecast.")
    controls = {"AQI": ("Today's AQI", 600.0), "PM2.5": ("PM2.5", 500.0), "PM10": ("PM10", 600.0),
                "NO2": ("NO2", 200.0), "CO": ("CO", 10.0), "O3": ("O3", 200.0)}
    overrides = {}
    grid = st.columns(3)
    for index, (column, (label, top)) in enumerate(controls.items()):
        current = daily.loc[today, column]
        current = 0.0 if pd.isna(current) else float(current)
        overrides[column] = grid[index % 3].slider(label, 0.0, max(top, current), current)

    edited = air_quality.what_if(daily, overrides)
    row = air_quality.make_features(edited, 1).iloc[[-1]]
    value = float(model.predict(row[columns])[0]) + (float(row["aqi_today"].iloc[0]) if delta else 0)
    value = max(value, 0.0)
    spread_low, spread_high = day["forecast"] - day["low"], day["high"] - day["forecast"]
    ui.day_strip([{"date": f"{today + pd.Timedelta(days=1):%d %b %Y}", "value": value,
                   "low": max(value - spread_low, 0), "high": value + spread_high}])
    st.caption("Changing one pollutant alone shows how the model reacts. It does not show what "
               "would physically happen if emissions changed.")


def method_page(results):
    aqi = results["summary"]["aqi"]
    ui.hero("Method", "How these numbers were produced",
            "Time order is respected everywhere, and every model is compared with a simple baseline.")
    st.markdown(f"""
**Annual models (tree cover loss, carbon emissions)**
- For year *t*, models train only on earlier years and use only values up to *t-1*.
- The method is chosen on 2015-2018 and reported on 2019-2023.
- Inputs: previous three years, rolling and historical averages, volatility, state area and 2000 forest extent.

**AQI models**
- Daily calendar with gaps kept, so a "1-day lag" is really one day.
- Validation starts {aqi['validation_start']}; the test period starts {aqi['test_start']}.
- One method is chosen for all seven horizons from validation error. Missing values are filled using training data only.

**Limits**
- Only 23 annual points per state, and satellite loss detection methods changed over the period.
- "Tree cover loss" includes harvesting and fire, so it is not the same as permanent deforestation.
- AQI data ends on {aqi['last_observed']} and includes no weather information.
- The selection rules and model variants were refined after an initial run, so treat small differences as noise.
""")


def main():
    ui.load_assets()
    results = load_results()
    pages = {
        "Overview": overview,
        "Tree cover loss": lambda r: forest_page(
            r, "tree_loss", "Tree cover loss by state", "hectares",
            "One-year-ahead forecasts built from each state's recent history."),
        "Carbon emissions": lambda r: forest_page(
            r, "carbon", "Forest carbon emissions by state", "Mg CO2e",
            "One-year-ahead forecasts of gross emissions from forests."),
        "Air quality forecast": aqi_page,
        "What-if": what_if_page,
        "Method and limits": method_page,
    }
    st.sidebar.title("🌳 Forest & Air")
    choice = st.sidebar.radio("Section", list(pages))
    pages[choice](results)


main()
