"""The story pages: why forests and air matter, what is happening, and what we built."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import air_quality, facts, ui

FOOTBALL_PITCH_HA = 0.714  # a 105 m by 68 m pitch
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
# Health effects as described by India's Central Pollution Control Board AQI categories.
BANDS = [
    ("Good", "0 to 50", "Minimal impact."),
    ("Satisfactory", "51 to 100", "Minor breathing discomfort to sensitive people."),
    ("Moderate", "101 to 200", "Breathing discomfort to people with lung disease, asthma or heart disease."),
    ("Poor", "201 to 300", "Breathing discomfort to most people on prolonged exposure."),
    ("Very Poor", "301 to 400", "Respiratory illness on prolonged exposure."),
    ("Severe", "401 and above", "Affects healthy people and seriously affects those with existing disease."),
]
GROUPS = {"All": None, "Breathable": ("Good", "Satisfactory"), "Take care": ("Moderate", "Poor"),
          "Hazardous": ("Very Poor", "Severe")}


@st.cache_data
def forests():
    return facts.forests()


def go_to(page, tool=None):
    st.session_state.page = page
    if tool:
        st.session_state.tool = tool


def lost_share(data):
    return data["national"]["tree_loss_ha"].sum() / data["facts"]["extent_2000_ha"]


def monthly(daily):
    aqi = daily["AQI"].dropna()
    grouped = aqi.groupby(aqi.index.month)
    return pd.DataFrame({"month": MONTHS, "aqi": grouped.mean().values,
                         "poor": grouped.apply(lambda s: (s > 200).mean()).values,
                         "severe": grouped.apply(lambda s: (s > 400).mean()).values})


def month_chart(table):
    colours = [ui.BAND_COLOURS[air_quality.category(v)] for v in table["aqi"]]
    figure = go.Figure(go.Bar(
        x=table["month"], y=table["aqi"], marker=dict(color=colours, cornerradius=4),
        text=[f"{v:.0f}" for v in table["aqi"]], textposition="outside",
        customdata=[[air_quality.category(v), p] for v, p in zip(table["aqi"], table["poor"])],
        hovertemplate="%{x}: AQI %{y:.0f}, %{customdata[0]}<br>%{customdata[1]:.0%} of days Poor or worse<extra></extra>"))
    ui.style(figure, height=360, y_title="average AQI")
    figure.update_layout(hovermode="closest", showlegend=False)
    figure.update_yaxes(range=[0, table["aqi"].max() * 1.15])
    return figure


def yearly_bars(years, values, unit, colour, height=320):
    figure = go.Figure(go.Bar(x=years, y=values, marker=dict(color=colour, cornerradius=4),
                              hovertemplate="%{x}: %{y:,.0f} " + unit + "<extra></extra>"))
    ui.style(figure, height=height, y_title=unit)
    figure.update_layout(hovermode="closest", showlegend=False)
    return figure


# ---------------------------------------------------------------- home

def home(results, daily):
    data = forests()
    last = data["national"].iloc[-1]
    ui.landscape_hero(
        "The air you breathe begins with what we keep.",
        "India's forests and Delhi's air, told through data: what has been lost, what is happening "
        "now, and what is likely next.",
        [(f"{last['tree_loss_ha']:,.0f} ha", f"tree cover India lost in {last['year']:.0f}"),
         ("391", "Delhi AQI the morning after Diwali, November 2026"),
         ("2 million+", "deaths in India linked to air pollution, 2023")])
    left, right, _ = st.columns([1.15, 1.15, 2])
    left.button("See what we've lost", key="hero_forest", on_click=go_to, args=("Forests",), width="stretch")
    right.button("Understand Delhi's air", key="hero_air", on_click=go_to, args=("Delhi air",), width="stretch")

    ui.heading("Two quiet losses, felt every day.")
    september, october = monthly(daily)["aqi"].iloc[8:10]
    ui.features([
        ("forest", "Trees are disappearing",
         f"About {lost_share(data):.0%} of the tree cover India had in 2000 was lost between 2001 and "
         f"{last['year']:.0f}. That is 7 trees' worth of canopy in every 100."),
        ("air", "Winter turns Delhi's air toxic",
         f"In our 2015 to 2020 readings the average AQI jumped from {september:.0f} in September to "
         f"{october:.0f} in October, and stayed high until February."),
    ])
    problem(results, data)
    why_care()
    coming(results, data)
    ui.sources(["gfw", "forbes", "guardian", "soga", "data"])


def problem(results, data):
    day = results["summary"]["aqi"]["horizons"][0]
    ui.heading("The problem we took on, and how we solved it.",
               "Forest and air figures usually arrive as raw spreadsheets, after the damage. A citizen "
               "cannot easily tell what is changing, what comes next, or whether a forecast deserves trust.")
    ui.steps([
        ("Gathered the record", "25 years of state-wise forest data and over five years of daily Delhi "
                                "pollutant readings, cleaned and lined up by date."),
        ("Taught models the recent past", "Recent days or years, averages, trends and season go in. "
                                          "Nothing from the future is allowed to leak in, and tests check it."),
        ("Made them earn trust", "Every model competes with a simple guess such as 'same as today' on a "
                                 "later period it never saw."),
        ("Turned it into plain answers", "A forecast, a likely range, a health band and an honest note "
                                         "when the model adds nothing."),
    ])
    check = data["facts"]["check_2024_tree"]
    ui.cards([
        ("lower next-day AQI error", day["vs_persistence_pct"], 1, "", "%",
         "than assuming tomorrow equals today"),
        ("2024 tree-loss error", check["model_mae"], 0, "", " ha",
         f"vs {check['previous_year_mae']:,.0f} ha for repeating 2023"),
        ("of 2024 results inside our range", 100 * check["inside_range"], 0, "", "%",
         f"{check['states']} states and territories"),
    ])
    ui.verdict("The 2024 check uses figures published after our forecast was built, and it is a single "
               "year. Across 2019 to 2023 the forest forecasts did not beat repeating the previous year.",
               caution=True)


def why_care():
    ui.heading("Why should an ordinary citizen care?",
               "These numbers describe things you meet at home, on the road and in your bills.")
    ui.reasons([
        ("lungs", "Your family's health", "Bad air worsens asthma, heart and lung disease. Knowing a bad day "
                                          "is coming lets you move the run, the school walk or the window opening."),
        ("water", "Water and soil", "Tree cover helps hillsides hold soil and lets rain soak in. Where it goes, "
                                    "streams run muddier and less steadily."),
        ("sun", "Heat and climate", "Cut or burnt forest releases stored carbon, and a bare patch loses the shade "
                                    "that kept it cool."),
        ("wallet", "Money and time", "Pollution seasons bring construction bans, vehicle curbs, hybrid school "
                                     "days and medical bills."),
        ("leaf", "Livelihoods", "Many households depend on forests for fuel, fodder and food. Wildlife depends "
                                "on them for everything."),
        ("chart", "Holding leaders to account", "Only a long record shows whether a policy worked, or whether "
                                                "one lucky rainy month made things look better."),
    ])


def coming(results, data):
    ui.heading("How the forecast tells you what is coming.",
               "Pick a state for next year's forest outlook, or slide forward through Delhi's air.")
    left, right = st.columns([1, 1.35], gap="large")
    with left:
        outlook = data["outlook_tree"].set_index("state")
        states = sorted(outlook.index)
        state = st.selectbox("State or union territory", states, index=states.index("Assam"), key="home_state")
        tree = outlook.loc[state]
        carbon = data["outlook_carbon"].set_index("state").loc[state]
        year = data["facts"]["outlook_tree"]["forecast_year"]
        width = tree["high"] - tree["low"]
        ui.report_card(
            state, f"Outlook for {year}", f"Tree cover loss {tree['forecast']:,.0f} ha",
            (tree["forecast"] - tree["low"]) / width if width else 0.5,
            [("Likely range", f"{tree['low']:,.0f} to {tree['high']:,.0f} ha."),
             (f"Recorded in {year - 1}", f"{tree['last_actual']:,.0f} ha lost."),
             ("Carbon released", f"{carbon['forecast']:,.0f} Mg CO2e forecast."),
             ("Read it as", "An estimate close to recent history, not a promise.")])
    with right:
        horizons = results["summary"]["aqi"]["horizons"]
        with st.container(key="outlook_panel"):
            ui.triptych([("You give", "Pollutant readings and AQI up to the end of a day."),
                         ("The model adds", "Recent trend, day-to-day change and season."),
                         ("You get", "AQI up to a week ahead, with health band and range.")])
            ahead = st.slider("Days ahead", 1, len(horizons), 1, key="home_days")
            item = horizons[ahead - 1]
            ui.day_strip([{"date": f"{pd.Timestamp(item['forecast_date']):%d %b %Y}", "value": item["forecast"],
                           "low": item["low"], "high": item["high"]}])
            st.caption("This demonstration runs on data ending 10 April 2020. It shows how the forecast works; "
                       "it is not a live reading for today.")
            st.button("Open all forecasts", key="open_forecasts", on_click=go_to, args=("Forecasts",))


# ---------------------------------------------------------------- forests

def forest_story(results, daily):
    data = forests()
    national, info = data["national"], data["facts"]
    last, first = national.iloc[-1], national.iloc[0]
    total = national["tree_loss_ha"].sum()
    ui.banner("What India's forests have lost",
              f"Satellite-measured tree cover loss, {first['year']:.0f} to {last['year']:.0f}, and what it "
              "means for you.")
    ui.heading("Picture 100 trees standing in the year 2000.",
               f"By {last['year']:.0f}, the equivalent of {100 * lost_share(data):.0f} had been lost. "
               "This counts losses only, not new growth.")
    ui.forest_grid(round(100 * lost_share(data)))
    ui.cards([
        ("tree cover lost since 2001", total / 1e6, 1, "", " M ha", "at 30% canopy density"),
        (f"lost in {last['year']:.0f}", last["tree_loss_ha"], 0, "", " ha",
         f"about {last['tree_loss_ha'] / FOOTBALL_PITCH_HA / 1000:,.0f} thousand football pitches"),
        ("CO2e released since 2001", national["carbon_mg"].sum() / 1e9, 1, "", " bn t", "gross forest emissions"),
        (f"compared with {first['year']:.0f}", last["tree_loss_ha"] / first["tree_loss_ha"], 1, "", "x",
         "annual loss; satellite methods changed"),
    ])
    three = national.tail(3)
    ui.heading("The latest trend: 2025 and what comes in 2026",
               f"Annual loss fell from {three['tree_loss_ha'].iloc[0]:,.0f} ha in {three['year'].iloc[0]:.0f} to "
               f"{three['tree_loss_ha'].iloc[1]:,.0f} ha in {three['year'].iloc[1]:.0f} and "
               f"{last['tree_loss_ha']:,.0f} ha in {last['year']:.0f}. Two easier years are welcome, but they "
               "remain far above the levels of the early 2000s.")
    ui.show(yearly_bars(national["year"], national["tree_loss_ha"], "ha", ui.ORANGE))
    outlook = data["outlook_tree"]
    year = info["outlook_tree"]["forecast_year"]
    ui.cards([
        (f"{year} outlook, tree loss", outlook["forecast"].sum(), 0, "", " ha",
         f"sum of {len(outlook)} state forecasts"),
        (f"same areas in {year - 1}", outlook["last_actual"].sum(), 0, "", " ha", "recorded"),
        (f"{year} outlook, carbon", data["outlook_carbon"]["forecast"].sum() / 1e6, 1, "", " M t", "CO2e"),
        (f"primary forest lost in {last['year']:.0f}", last["primary_loss_ha"], 0, "", " ha",
         "old, humid forest that is hardest to replace"),
    ])

    left, right = st.columns(2, gap="large")
    with left:
        ui.heading("Where it hurts most", "Total loss since 2001. Jammu and Kashmir is missing from this release.")
        top = data["states"].head(7).sort_values("total")
        figure = go.Figure(go.Bar(x=top["total"], y=top["state"], orientation="h",
                                  marker=dict(color=ui.BARK, cornerradius=4),
                                  hovertemplate="%{y}: %{x:,.0f} ha<extra></extra>"))
        ui.style(figure, height=330, x_title="hectares")
        figure.update_layout(hovermode="closest", showlegend=False)
        ui.show(figure)
    with right:
        ui.heading("What is driving it", "Dominant cause where loss happened, 2001 to 2025.")
        causes = data["drivers"].head(5).sort_values("tc_loss_ha")
        figure = go.Figure(go.Bar(x=causes["tc_loss_ha"], y=causes["driver"], orientation="h",
                                  marker=dict(color=ui.MOSS, cornerradius=4),
                                  hovertemplate="%{y}: %{x:,.0f} ha<extra></extra>"))
        ui.style(figure, height=330, x_title="hectares")
        figure.update_layout(hovermode="closest", showlegend=False)
        ui.show(figure)

    ui.heading("Carbon: what the cleared forest gives back to the sky",
               f"Gross emissions were {last['carbon_mg'] / 1e6:.0f} million tonnes CO2e in {last['year']:.0f}.")
    ui.show(yearly_bars(national["year"], national["carbon_mg"] / 1e6, "million t CO2e", ui.BLUE, 280))
    ui.verdict("The other side of the picture: India's State of Forest Report 2023 records forest and tree cover "
               "up by 1,446 sq km since 2021, and Global Forest Watch estimates India's forests still absorb more "
               f"carbon on average ({info['removals_mg_per_year'] / 1e6:.0f} M t a year) than they release "
               f"({info['emissions_mg_per_year'] / 1e6:.0f} M t). 'Tree cover loss' includes plantations, harvest "
               "and shifting cultivation, so it is not all permanent deforestation.", caution=True)
    ui.heading("Why follow this over many years?")
    ui.reasons([
        ("chart", "One year misleads", "Loss jumps from year to year. Only the long line shows direction."),
        ("leaf", "Regrowth is slow", "A felled old forest takes decades to rebuild the carbon and life it held."),
        ("pin", "Action is local", "State figures show where protection, restoration or farmer support is needed."),
        ("sun", "Climate promises", "India's carbon commitments can only be checked against a measured record."),
    ])
    st.button("Forecast your state", key="forest_cta", on_click=go_to, args=("Forecasts", "Tree cover loss"))
    ui.sources(["gfw", "isfr"])


# ---------------------------------------------------------------- air

def air_story(results, daily):
    table = monthly(daily)
    ui.banner("Delhi's air is a public health concern",
              "What makes air 'bad', when it turns, why, and what recent years show.")
    ui.heading("What counts as bad air?",
               "India's Air Quality Index runs from 0 to 500. It reflects the worst of several pollutants, "
               "often PM2.5: particles fine enough to travel deep into the lungs. Above 200 is Poor or worse.")
    ui.cards([
        ("Delhi's average PM2.5, 2025", 97, 0, "", "", "micrograms per cubic metre"),
        ("India's yearly limit", 40, 0, "", "", "Delhi was about 2.4 times over"),
        ("WHO yearly guideline", 5, 0, "", "", "Delhi was about 19 times over"),
        ("India's 24-hour limit", 60, 0, "", "", "the WHO daily guideline is 15"),
    ])
    group = st.segmented_control("Show bands", list(GROUPS), default="All", key="air_group",
                                 label_visibility="collapsed") or "All"
    observed = daily["AQI"].dropna().map(air_quality.category).value_counts(normalize=True)
    ui.band_cards([(n, r, e, float(observed.get(n, 0))) for n, r, e in BANDS
                   if GROUPS[group] is None or n in GROUPS[group]])

    september, october, november = table["aqi"].iloc[8:11]
    ui.heading("The months when it turns",
               f"Average AQI by month, 2015 to April 2020. It nearly doubles from September ({september:.0f}) to "
               f"October ({october:.0f}) and peaks in November ({november:.0f}), when {table['severe'].iloc[10]:.0%} "
               "of days were Severe. The monsoon months of July and August were cleanest.")
    ui.show(month_chart(table))
    pm = daily.groupby(daily.index.month)["PM2.5"].mean()
    ui.verdict(f"Fine particles climb even faster: PM2.5 averaged {pm[9]:.0f} in September, {pm[10]:.0f} in "
               f"October and {pm[11]:.0f} in November.")

    ui.heading("Why autumn and winter are so much worse",
               "No single source explains it. Several arrive together, and the weather stops them leaving.")
    ui.reasons([
        ("sun", "Still, cold air", "Winter inversion traps cold air near the ground and weak winds fail to "
                                   "carry smoke away."),
        ("fire", "Crop stubble fires", "About 5 to 7% of pollution across a year, but around 20% from mid-October "
                                       "to mid-November, and 40 to 50% on some days."),
        ("car", "Vehicles", "About 51 to 53% of the PM2.5 from sources inside Delhi, for 10 to 20 November in "
                            "2023 to 2025."),
        ("pin", "Drift from neighbours", "From 1 to 8 November 2026, nearby NCR districts supplied 54% of Delhi's "
                                         "PM2.5, local sources 33% and stubble 14%."),
        ("spark", "Firecrackers", "Diwali 2026 averaged AQI 376, the highest Diwali reading since 2021."),
        ("dust", "Dust and construction", "Building and demolition work adds an estimated 8 to 10% of PM2.5."),
    ])

    ui.heading("2025 and 2026: better on average, still dangerous in season",
               "2025 had the lowest annual particle levels since 2018, apart from the 2020 lockdown year. "
               "October 2026 was the cleanest October in eight years, helped by heavy rain. Then November turned.")
    left, right = st.columns(2, gap="large")
    with left:
        st.caption("Annual average PM2.5 in Delhi, micrograms per cubic metre")
        ui.show(yearly_bars(facts.DELHI_ANNUAL["year"], facts.DELHI_ANNUAL["PM2.5"], "µg/m³", ui.BARK, 280))
    with right:
        st.caption("Average AQI in October")
        ui.show(yearly_bars(facts.OCTOBER_AQI["year"], facts.OCTOBER_AQI["aqi"], "AQI", ui.MOSS, 280))
    ui.timeline([
        ("3 November 2026", "AQI 350", "The worst reading in 287 days."),
        ("6 November 2026", "AQI 382", "Emergency Stage III curbs: heavy construction banned, some schools hybrid."),
        ("Before Diwali", "PM2.5 236", "A three-year high, 97% above the year before."),
        ("9 November 2026", "AQI 391", "The morning after Diwali, the season's highest so far."),
    ])

    ui.heading("Why the long record matters to you")
    ui.reasons([
        ("lungs", "Health builds up", "The State of Global Air 2025 report links more than 2 million deaths in "
                                      "India in 2023 to air pollution."),
        ("chart", "Separate luck from progress", "A rainy October can flatter the figures. Many years show "
                                                 "whether the air is truly improving."),
        ("sun", "Plan ahead", "Knowing the season that is coming helps you protect children, elders and anyone "
                              "with breathing trouble."),
        ("leaf", "What you can do", "Check the AQI before outdoor exercise, wear a well-fitting N95 on severe "
                                    "days, never burn waste, and share rides or take transit."),
    ])
    st.button("See tomorrow's forecast", key="air_cta", on_click=go_to, args=("Forecasts", "Air quality"))
    ui.sources(["data", "pib", "october", "forbes", "guardian", "soga", "who"])
