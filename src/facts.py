"""Facts for the story pages.

Forest figures come from files built by build_facts.py. Statements about Delhi's recent
air are quoted from published reports; each carries its source. Checked December 2026.
"""
import json

import pandas as pd

from src import config

CONTEXT = config.ROOT / "data" / "context"

SOURCES = {
    "gfw": ("Global Forest Watch, India dashboard", "https://globalnaturewatch.org/dashboards/country/IND/"),
    "isfr": ("PIB: India State of Forest Report 2023", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2086742"),
    "pib": ("PIB, January 2026: Delhi annual PM levels", "https://www.pib.gov.in/PressReleasePage.aspx?PRID=2210935"),
    "october": ("Jagran Josh, November 2026: October AQI",
                "https://www.jagranjosh.com/general-knowledge/delhi-records-cleanest-october-air-in-8-years-average-aqi-drops-to-166-check-yearwise-data-1820013542-1"),
    "forbes": ("Forbes India, November 2026: what drives Delhi's pollution",
               "https://www.forbesindia.com/life/climate-sustainability/whats-really-driving-delhis-pollution-crisis-article/3000758"),
    "guardian": ("The Guardian, 30 November 2026",
                 "https://www.theguardian.com/world/2026/nov/30/india-annual-pollution-season-public-health-crisis-delhi"),
    "who": ("WHO air quality guidelines (2021)", "https://www.who.int/publications/i/item/9789240034228"),
    "soga": ("State of Global Air 2025", "https://www.stateofglobalair.org/resources/report/state-global-air-report-2025"),
    "data": ("Daily Delhi readings 2015 to April 2020 used in this project (CPCB data via Kaggle)", ""),
}

# Annual average PM2.5 and PM10 in Delhi (micrograms per cubic metre), PIB.
DELHI_ANNUAL = pd.DataFrame({"year": range(2018, 2026),
                             "PM2.5": [114, 109, 95, 105, 98, 100, 105, 97],
                             "PM10": [242, 218, 181, 211, 211, 206, 212, 198]})
# Average AQI in October, Union Environment Ministry figures.
OCTOBER_AQI = pd.DataFrame({"year": range(2018, 2027),
                            "aqi": [269, 234, 265, 173, 210, 219, 234, 223, 166]})


def forests():
    facts = json.loads((CONTEXT / "facts.json").read_text(encoding="utf-8"))
    return {
        "facts": facts,
        "national": pd.read_csv(CONTEXT / "national.csv"),
        "drivers": pd.read_csv(CONTEXT / "drivers.csv"),
        "states": pd.read_csv(CONTEXT / "states_tree.csv"),
        "outlook_tree": pd.read_csv(CONTEXT / "outlook_tree.csv"),
        "outlook_carbon": pd.read_csv(CONTEXT / "outlook_carbon.csv"),
    }
