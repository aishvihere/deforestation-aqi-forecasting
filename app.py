"""Streamlit interface.  Run with:  streamlit run app.py"""
import json

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import train
from src import air_quality, config, data_loader, story, ui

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


TOOLS = ["Tree cover loss", "Carbon", "Air quality", "What-if"]


def forecasts(results):
    st.session_state.setdefault("tool", TOOLS[0])
    tool = st.segmented_control("Forecast", TOOLS, key="tool", label_visibility="collapsed") or TOOLS[0]
    if tool == "Tree cover loss":
        forest_page(results, "tree_loss", "Tree cover loss by state", "hectares",
                    "One-year-ahead forecasts built from each state's recent history.")
    elif tool == "Carbon":
        forest_page(results, "carbon", "Forest carbon emissions by state", "Mg CO2e",
                    "One-year-ahead forecasts of gross emissions from forests.")
    elif tool == "Air quality":
        aqi_page(results)
    else:
        what_if_page(results)


def footer():
    with st.container(key="footer"):
        left, right = st.columns([1.2, 1], gap="large", vertical_alignment="center")
        with left:
            with st.container(key="footer_card"):
                st.html('<h2>Check tomorrow<br>before it arrives.</h2>'
                        '<p class="lead">Change today\'s readings and watch the forecast respond.</p>')
                st.button("Try the what-if tool", key="footer_cta", on_click=story.go_to,
                          args=("Forecasts", "What-if"))
        with right:
            ui.footer_words()


def forest_page(results, key, title, unit, intro):
    summary = results["summary"][key]
    scores, test, forecast = (results[f"{key}_{p}"] for p in ("scores", "test", "forecast"))
    long = load_forest(key)
    chosen, year = summary["chosen"], summary["forecast_year"]
    ui.banner(title, intro)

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

    latest = story.forests()
    key2 = "tree" if key == "tree_loss" else "carbon"
    check = latest["facts"][f"check_2024_{key2}"]
    ahead = latest[f"outlook_{key2}"].set_index("state")
    st.subheader("What is coming: the newest outlook")
    if state in ahead.index:
        row = ahead.loc[state]
        later = latest["facts"][f"outlook_{key2}"]["forecast_year"]
        ui.cards([(f"{later} outlook", float(row["forecast"]), 0, "", "", f"{unit} · {state}"),
                  (f"{later - 1} actual", float(row["last_actual"]), 0, "", "", "from the 2025 data release"),
                  ("Likely range, low", float(row["low"]), 0, "", "", "from past errors"),
                  ("Likely range, high", float(row["high"]), 0, "", "", "from past errors")])
    else:
        ui.verdict("This area is not in the 2025 data release, so there is no newer outlook.", caution=True)
    ui.verdict(f"Checked against 2024 figures published later, the forecast shown above missed by "
               f"{check['model_mae']:,.0f} {unit} on average, against {check['previous_year_mae']:,.0f} for "
               f"repeating 2023, across {check['states']} areas. That is one year of evidence.")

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
    ui.banner("Tomorrow's air, estimated today",
            "Delhi forecasts that use only pollutant readings and AQI history available at the "
              "end of the current day.")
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
    ui.banner("What if today's readings were different?",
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
    ui.banner("How these numbers were produced",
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
        "Home": lambda r: story.home(r, load_daily()),
        "Forests": lambda r: story.forest_story(r, load_daily()),
        "Delhi air": lambda r: story.air_story(r, load_daily()),
        "Forecasts": forecasts,
        "Method": method_page,
    }
    st.session_state.setdefault("page", "Home")
    with st.container(key="nav"):
        name, links, action = st.columns([1.1, 3.4, 1.15], vertical_alignment="center")
        with name:
            ui.brand()
        with links:
            st.radio("Section", list(pages), key="page", horizontal=True, label_visibility="collapsed")
        with action:
            st.button("See what's coming", key="nav_cta", on_click=story.go_to, args=("Forecasts",),
                      width="stretch")
    pages[st.session_state.page](results)
    footer()


main()
