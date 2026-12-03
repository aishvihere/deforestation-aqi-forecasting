"""HTML building blocks and chart styling for the Streamlit app."""
from html import escape

import plotly.graph_objects as go
import streamlit as st

from src import air_quality, config

ASSETS = config.ROOT / "assets"
# Categorical slots, used in a fixed order across every chart.
BLUE, ORANGE, AQUA = "#3987e5", "#d95926", "#199e70"
MUTED_BAR = "#5c6f64"
BAND_COLOURS = {"Good": "#0ca30c", "Satisfactory": "#8fbf3f", "Moderate": "#fab219",
                "Poor": "#ec835a", "Very Poor": "#d03b3b", "Severe": "#9d2b4e"}


def load_assets():
    css = (ASSETS / "style.css").read_text(encoding="utf-8")
    js = (ASSETS / "effects.js").read_text(encoding="utf-8")
    st.html(f"<style>{css}</style>")
    st.html(f"<script>{js}</script>", unsafe_allow_javascript=True)


def hero(eyebrow: str, title: str, text: str):
    st.html(f'<div class="hero"><canvas></canvas><div class="eyebrow">{escape(eyebrow)}</div>'
            f"<h1>{escape(title)}</h1><p>{escape(text)}</p></div>")


def cards(items):
    """items: (label, number, decimals, prefix, suffix, note)"""
    html = []
    for label, number, decimals, prefix, suffix, note in items:
        shown = f"{prefix}{number:,.{decimals}f}{suffix}"
        html.append(
            f'<div class="card"><div class="label">{escape(label)}</div>'
            f'<div class="value" data-count="{number}" data-decimals="{decimals}" '
            f'data-prefix="{escape(prefix)}" data-suffix="{escape(suffix)}">{escape(shown)}</div>'
            f'<div class="note">{escape(note)}</div></div>')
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
        height=height, margin=dict(l=10, r=10, t=36, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#c9d8cf"), hovermode="x unified",
        hoverlabel=dict(bgcolor="#14201a", font_color="#eaf2ed"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0))
    grid = "rgba(234,242,237,0.08)"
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
