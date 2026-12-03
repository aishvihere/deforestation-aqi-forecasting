"""HTML building blocks and chart styling for the Streamlit app."""
from html import escape

import plotly.graph_objects as go
import streamlit as st

from src import air_quality, art, config, facts

ASSETS = config.ROOT / "assets"
REPO_URL = "https://github.com/aishvihere/deforestation-aqi-forecasting"
# Categorical slots, used in a fixed order across every chart.
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
MUTED_BAR = "#cbd1bd"
MOSS, BARK = "#4f7a43", "#8a5a38"
# Simple line icons on a 24 x 24 grid.
ICONS = {
    "forest": "M8 3 3 12h3l-3 6h10l-3-6h3zM8 18v3M17 7l-3 5h2l-2 4h7l-2-4h2zM17.500 16v5",
    "air": "M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h8",
    "lungs": "M12 3v9M12 9 9 12M12 9l3 3M9 7c-4 1-6 7-5 12 2 2 5 0 5-3zM15 7c4 1 6 7 5 12-2 2-5 0-5-3z",
    "water": "M12 3C9 8 6 11 6 15a6 6 0 0 0 12 0c0-4-3-7-6-12z",
    "sun": "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2",
    "wallet": "M3 7h15a2 2 0 0 1 2 2v9H5a2 2 0 0 1-2-2V7l12-3v3M16 13h1",
    "leaf": "M5 19C4 9 11 4 20 4c0 10-6 16-15 15zM4 21C8 15 11 12 15 9",
    "chart": "M4 4v16h16M7 15l4-5 3 3 5-7",
    "pin": "M12 21s7-6 7-11a7 7 0 0 0-14 0c0 5 7 11 7 11zM12 8a2 2 0 1 0 0 4 2 2 0 0 0 0-4",
    "fire": "M12 3c1 4 6 6 6 11a6 6 0 0 1-12 0c0-3 2-4 3-6 0 2 1 3 2 3 2-2 1-5 1-8z",
    "car": "M4 16v-4l2-5h12l2 5v4zM4 12h16M7 16v3M17 16v3M7 14h1M16 14h1",
    "spark": "M12 3v6M12 15v6M3 12h6M15 12h6M6 6l4 4M14 14l4 4M18 6l-4 4M10 14l-4 4",
    "dust": "M4 18h1M9 20h1M15 19h1M19 16h1M6 13h1M12 14h1M18 11h1M5 8a4 4 0 0 1 7-2 4 4 0 0 1 6 3",
}
BAND_COLOURS = {"Good": "#0ca30c", "Satisfactory": "#8fbf3f", "Moderate": "#fab219",
                "Poor": "#ec835a", "Very Poor": "#d03b3b", "Severe": "#9d2b4e"}


@st.cache_data
def _artwork():
    return art.plant(), art.canopy(), art.landscape()


def load_assets():
    css = (ASSETS / "style.css").read_text(encoding="utf-8")
    js = (ASSETS / "effects.js").read_text(encoding="utf-8")
    canopy = _artwork()[1]
    st.html(f'<style>{css}\n:root {{ --canopy: url("{canopy}"); }}</style>')
    st.html(f"<script>{js}</script>", unsafe_allow_javascript=True)


def brand():
    st.html('<div class="brand"><span class="mark"></span>Forest &amp; Air</div>')


def _icon(name: str, colour: str = "#3d6334") -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{colour}" '
           f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>')
    return f'<img class="icon" src="{art._data_uri(svg)}" alt="">'


def landscape_hero(title: str, text: str, figures):
    """figures: (value, label) pairs on wooden-sign cards under the headline."""
    signs = "".join(f"<li><strong>{escape(v)}</strong><span>{escape(l)}</span></li>" for v, l in figures)
    st.html(f'<div class="land"><img src="{_artwork()[2]}" alt="Evening forest hills beside a clearing of tree stumps">'
            f'<div class="words"><h1>{escape(title)}</h1><p>{escape(text)}</p></div>'
            f'</div><ul class="signs">{signs}</ul>')


def features(items):
    """Two large teasers: (icon, title, text)."""
    st.html('<div class="features">' + "".join(
        f"<div>{_icon(i)}<h3>{escape(t)}</h3><p>{escape(x)}</p></div>" for i, t, x in items) + "</div>")


def reasons(items):
    """(icon, title, text) tiles."""
    st.html('<div class="reasons">' + "".join(
        f"<div>{_icon(i)}<h4>{escape(t)}</h4><p>{escape(x)}</p></div>" for i, t, x in items) + "</div>")


def forest_grid(lost: int):
    """100 trees, with the lost share shown as stumps."""
    standing, stump = art.tree_icon(True), art.tree_icon(False)
    # Spread the stumps evenly through the grid.
    gaps = {int((i + 0.5) * 100 / lost) for i in range(lost)} if lost else set()
    trees = "".join(f'<img src="{stump if i in gaps else standing}" alt="">' for i in range(100))
    st.html(f'<figure class="grove" role="img" aria-label="{lost} stumps among 100 trees">{trees}'
            f"<figcaption>{100 - lost} standing, {lost} lost</figcaption></figure>")


def timeline(items):
    """(date, figure, text) in time order."""
    st.html('<ul class="timeline">' + "".join(
        f"<li><span>{escape(d)}</span><strong>{escape(f)}</strong><p>{escape(t)}</p></li>"
        for d, f, t in items) + "</ul>")


def sources(keys):
    rows = []
    for key in keys:
        name, url = facts.SOURCES[key]
        rows.append(f'<li><a href="{url}" target="_blank" rel="noopener">{escape(name)}</a></li>'
                    if url else f"<li>{escape(name)}</li>")
    st.html(f'<div class="sources"><h4>Where these figures come from</h4><ul>{"".join(rows)}</ul></div>')


def banner(title: str, text: str):
    st.html(f'<div class="banner"><div><h1>{escape(title)}</h1><p>{escape(text)}</p></div>'
            f'<img src="{_artwork()[0]}" alt=""></div>')


def heading(title: str, text: str = ""):
    body = f"<p>{escape(text)}</p>" if text else ""
    st.html(f'<div class="heading"><h2>{escape(title)}</h2>{body}</div>')


def report_card(name: str, subtitle: str, headline: str, position: float, blocks):
    """Frosted report over the canopy. position (0 to 1) marks the forecast inside its range."""
    body = "".join(f"<h4>{escape(title)}</h4><p>{escape(text)}</p>" for title, text in blocks)
    st.html(f'<div class="scene"><div class="glass"><h3>{escape(name)}</h3>'
            f'<div class="sub">{escape(subtitle)}</div><div class="headline">{escape(headline)}</div>'
            f'<div class="track"><span style="left:{100 * min(max(position, 0), 1):.0f}%"></span></div>'
            f'<div class="ends"><span>low end of range</span><span>high end</span></div>{body}</div></div>')


def triptych(items):
    """Three short boxes: (title, text)."""
    st.html('<div class="triptych">' + "".join(
        f"<div><h4>{escape(t)}</h4><p>{escape(x)}</p></div>" for t, x in items) + "</div>")


def steps(items):
    """An ordered process: (title, text)."""
    st.html('<ol class="steps">' + "".join(
        f'<li><span class="tab">{index:02d}</span><h4>{escape(t)}</h4><p>{escape(x)}</p></li>'
        for index, (t, x) in enumerate(items, 1)) + "</ol>")


def band_cards(items):
    """items: (band, range, effect, share of days)"""
    st.html('<div class="bands">' + "".join(
        f'<div class="band-card"><div class="top"><span class="dot" style="background:{BAND_COLOURS[b]}"></span>'
        f'{escape(b)}<span class="span">AQI {escape(r)}</span></div><p>{escape(e)}</p>'
        f'<div class="share">{share:.0%} of recorded Delhi days</div></div>'
        for b, r, e, share in items) + "</div>")


def footer_words():
    st.html('<div class="wordmark">Forest &amp; Air</div>'
            '<p class="foot-text">Data: Global Forest Watch (2001 to 2025) and daily Delhi air quality '
            "readings (2015 to April 2020), with newer figures cited on each page.</p>"
            f'<a class="foot-link" href="{REPO_URL}" target="_blank" rel="noopener">View the code on GitHub</a>')


def cards(items):
    """items: (label, number, decimals, prefix, suffix, note)"""
    html = []
    for label, number, decimals, prefix, suffix, note in items:
        shown = f"{prefix}{number:,.{decimals}f}{suffix}"
        html.append(
            f'<div class="card"><div class="value" data-count="{number}" data-decimals="{decimals}" '
            f'data-prefix="{escape(prefix)}" data-suffix="{escape(suffix)}">{escape(shown)}</div>'
            f'<div class="label">{escape(label)}</div><div class="note">{escape(note)}</div></div>')
    st.html(f'<div class="cards">{"".join(html)}</div>')


def verdict(text: str, caution: bool = False):
    st.html(f'<div class="verdict{" caution" if caution else ""}">{escape(text)}</div>')


def day_strip(rows):
    """rows: dicts with date, value, low, high"""
    html = []
    for row in rows:
        band = air_quality.category(row["value"])
        html.append(
            f'<div class="day"><div class="date">{escape(row["date"])}</div>'
            f'<div class="aqi">{row["value"]:.0f}</div>'
            f'<div class="band"><span class="dot" style="background:{BAND_COLOURS[band]}"></span>{band}</div>'
            f'<div class="range">likely {row["low"]:.0f} to {row["high"]:.0f}</div></div>')
    st.html(f'<div class="days">{"".join(html)}</div>')


def style(figure: go.Figure, height: int = 380, y_title: str = "", x_title: str = "") -> go.Figure:
    figure.update_layout(
        height=height, margin=dict(l=10, r=16, t=36, b=10),
        paper_bgcolor="#fdfdf9", plot_bgcolor="#fdfdf9",
        font=dict(color="#4a523f"), hovermode="x unified",
        hoverlabel=dict(bgcolor="#ffffff", font_color="#111613", bordercolor="#d5ddd7"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
    grid = "rgba(17,22,19,0.08)"
    figure.update_xaxes(title=x_title, gridcolor=grid, zeroline=False, automargin=True)
    figure.update_yaxes(title=y_title, gridcolor=grid, zeroline=False, automargin=True)
    return figure


def show(figure: go.Figure):
    st.plotly_chart(figure, width="stretch", theme=None, config={"displayModeBar": False})


def error_bars(scores, column: str, chosen: str, label: str) -> go.Figure:
    """Horizontal bars of test error; the selected method is highlighted."""
    ordered = scores.sort_values(column, ascending=False)
    figure = go.Figure(go.Bar(
        x=ordered[column], y=ordered["model"], orientation="h",
        marker=dict(color=[BLUE if m == chosen else MUTED_BAR for m in ordered["model"]],
                    cornerradius=4),
        text=[f"{v:,.0f}" if v > 1000 else f"{v:,.1f}" for v in ordered[column]],
        textposition="auto", hovertemplate="%{y}: %{x:,.1f}<extra></extra>"))
    style(figure, height=44 * len(ordered) + 70, x_title=label)
    figure.update_layout(hovermode="closest", showlegend=False)
    return figure
