"""Shared pieces of the app: data loading, display names, colors and chart styling."""
import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_source import load

REPO = "https://github.com/lcodecorn/Cliodynamics"
WRITE_UP = f"{REPO}/blob/main/docs/write_up.md"
AUDIT = f"{REPO}/blob/main/reports/initial_audit.md"
VIEWS_AUDIT = f"{REPO}/blob/main/reports/views_comparability_audit.md"

# ---------------------------------------------------------------------------------------------------------
# Display names. The Gleditsch-Ward list keeps historical names ("Russia (Soviet Union)", "Italy/Sardinia"):
# the warehouse keeps them, the app shows today's common names. Applied to single names and to the
# "A vs B; C vs D" strings of interstate wars alike.
_NAME_FIXES = [
    (r"Congo, Democratic Republic of \(Zaire\)", "DR Congo"),
    (r"(?<!DR )\bCongo\b", "Republic of the Congo"),
    (r"Korea, People's Republic of", "North Korea"),
    (r"Korea, Republic of", "South Korea"),
    (r"Vietnam, Democratic Republic of", "Vietnam"),
    (r"Macedonia \(Former Yugoslav Republic of\)", "North Macedonia"),
    (r"United States of America", "United States"),
    (r"German Federal Republic", "Germany"),
    (r"Cote D.Ivoire", "Côte d'Ivoire"),
    (r"Bosnia-Herzegovina", "Bosnia and Herzegovina"),
    (r"East Timor", "Timor-Leste"),
    (r"Kyrgyz Republic", "Kyrgyzstan"),
    (r"\bRumania\b", "Romania"),
    (r"\bSurinam\b", "Suriname"),
    (r"\bSwaziland\b", "Eswatini"),
    (r"(Italy|Tanzania)/\w+", r"\1"),
    (r" \([^)]*\)", ""),  # Russia (Soviet Union), Yemen (North Yemen), Iran (Persia)...
]


def clean_name(text):
    if not isinstance(text, str):
        return text
    for pattern, repl in _NAME_FIXES:
        text = re.sub(pattern, repl, text)
    return text


# ---------------------------------------------------------------------------------------------------------
# Colors, by the job they do (validated with the dataviz palette checks, light and dark):
# - red = civil conflict and its risk; violet = war between states; neutral gray = none / not applicable;
# - blue = magnitude of a structural indicator, and "lowers the risk" in the contribution charts.
_LIGHT = dict(
    none="#e1e0d9", minor="#ec7d71", war="#b0261f", interstate="#6250d6", not_forecast="#b9b7ae",
    risk=["#fbe4e0", "#f7c3ba", "#f09a8d", "#e5675a", "#c4372d", "#8c1d17"],
    seq=["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"],
    raises="#e34948", lowers="#2a78d6", accent="#c4372d", reference="#52514e",
    series=["#2a78d6", "#eb6834"], ink="#0b0b0b", muted="#898781", grid="#e1e0d9", axis="#c3c2b7",
    band="rgba(196,55,45,0.07)", border="#c3c2b7", surface="#fcfcfb",
)
_DARK = dict(
    none="#383835", minor="#99403a", war="#e35a4c", interstate="#8a7de6", not_forecast="#5c5b56",
    # Same ramp as light mode: the safest countries are the palest, the riskiest the darkest red
    risk=_LIGHT["risk"],
    seq=["#0d366b", "#184f95", "#256abf", "#3987e5", "#6da7ec", "#9ec5f4", "#cde2fb"],
    raises="#e66767", lowers="#3987e5", accent="#e2665a", reference="#c3c2b7",
    series=["#3987e5", "#d95926"], ink="#f0efec", muted="#898781", grid="#2c2c2a", axis="#383835",
    band="rgba(226,102,90,0.10)", border="#4a4945", surface="#141413",
)

NONE, MINOR, WAR, INTERSTATE = ("No conflict", "Civil conflict (25–999 deaths)", "Civil war (1,000+ deaths)",
                                "War with another state only")
RISK_BINS = [0, 0.01, 0.02, 0.05, 0.10, 0.20, 1.01]
RISK_LABELS = ["Under 1%", "1–2%", "2–5%", "5–10%", "10–20%", "20% or more"]


def colors() -> dict:
    """The palette of the theme the viewer is using (light by default)."""
    try:
        dark = st.context.theme.type == "dark"
    except Exception:
        dark = False
    return _DARK if dark else _LIGHT


def status_colors() -> dict:
    c = colors()
    return {NONE: c["none"], MINOR: c["minor"], WAR: c["war"], INTERSTATE: c["interstate"]}


# ---------------------------------------------------------------------------------------------------------
# Data
@st.cache_data(ttl=3600, show_spinner="Loading the panel…")
def panel() -> pd.DataFrame:
    df, _ = load("panel")
    df.columns = df.columns.str.lower()
    for col in df.columns.difference(["iso3", "country_name", "region"]):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["country_name"] = df["country_name"].map(clean_name)
    df = df.sort_values(["iso3", "year"])
    df["status"] = np.select(
        [df["civil_war_t"] == 1, df["conflict_t"] == 1, df["interstate_conflict_t"] == 1],
        [WAR, MINOR, INTERSTATE], default=NONE,
    )
    previous = df.groupby("iso3")["conflict_t"].shift()
    df["onset_this_year"] = (df["conflict_t"] == 1) & (previous == 0)
    wars = interstate()
    df = df.merge(wars, on=["iso3", "year"], how="left")
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def interstate() -> pd.DataFrame:
    df, _ = load("interstate_conflicts")
    df.columns = df.columns.str.lower()
    df["year"] = pd.to_numeric(df["year"])
    df["interstate_conflicts"] = df["interstate_conflicts"].map(clean_name)
    return df


@st.cache_data(ttl=3600, show_spinner="Loading the forecast…")
def forecast() -> pd.DataFrame:
    df, _ = load("onset_forecast")
    df.columns = df.columns.str.lower()
    text = {"iso3", "country_name", "region", "status", "model", "created_at", "mlflow_run_id"}
    for col in df.columns.difference(list(text)):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["country_name"] = df["country_name"].map(clean_name)
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def contributions() -> pd.DataFrame:
    df, _ = load("onset_forecast_contributions")
    df.columns = df.columns.str.lower()
    df["contribution"] = pd.to_numeric(df["contribution"], errors="coerce")
    df["label"] = df["label"].str.replace("Neighbors", "Neighbours")
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def backtest() -> pd.DataFrame:
    df, _ = load("backtest_predictions")
    df["country_name"] = df["country_name"].map(clean_name)
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def metrics() -> pd.DataFrame:
    df, _ = load("evaluation_metrics")
    return df


@st.cache_data(ttl=3600, show_spinner=False)
def retests() -> pd.DataFrame:
    """Metrics of the two pre-registered re-tests (notebooks 09 and 11), every model of every analysis."""
    df, _ = load("retest_metrics")
    return df


# What each onset is, from the onset review (reports/onset_review.md)
VERDICTS = {
    "new": "New conflict",
    "relapse": "Relapse (same group, 2+ quiet years)",
    "restart": "Restart (same group, 1 quiet year)",
    "abroad": "Fought mostly abroad",
    "spillover": "Side effect of a war between states",
}


@st.cache_data(ttl=3600, show_spinner=False)
def onset_review() -> pd.DataFrame:
    """The verdict of every civil-conflict onset of 1947–2025."""
    df, _ = load("onset_review")
    return df.assign(verdict_label=df["verdict"].map(VERDICTS))


@st.cache_data(ttl=3600, show_spinner=False)
def source_label() -> str:
    _, source = load("onset_forecast")
    return source


@st.cache_data(ttl=3600, show_spinner=False)
def solo_auc(column: str) -> tuple[float, bool]:
    """How well one indicator alone ranks next year's onsets (ROC-AUC), and whether low values mean risk.

    Computed over every at-risk country-year with a known outcome (1990-2024), like notebook 03.
    """
    df = panel()
    df = df[df["conflict_onset_t1"].notna() & df[column].notna()]
    ranks, onset = df[column].rank(), df["conflict_onset_t1"] == 1
    n1, n0 = onset.sum(), (~onset).sum()
    auc = (ranks[onset].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    return (max(auc, 1 - auc), auc < 0.5)


def country_names() -> pd.Series:
    """Latest display name of every country in the panel, sorted by name."""
    return panel().sort_values("year").groupby("iso3")["country_name"].last().sort_values()


def selected_country(default: str) -> str:
    """The country shared across pages: from the URL (?country=TCD), the session, or a default."""
    names = country_names()
    for candidate in (st.query_params.get("country"), st.session_state.get("country"), default):
        if candidate in names.index:
            return candidate
    return names.index[0]


def open_country(iso3: str) -> None:
    st.session_state["country"] = iso3
    st.switch_page("views/country.py", query_params={"country": iso3})


# ---------------------------------------------------------------------------------------------------------
# Formatting and charts
def ordinal(n: int) -> str:
    n = int(n)
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def pct(p: float) -> str:
    return f"{p:.0%}" if p >= 0.095 else f"{p:.1%}"


def style(fig: go.Figure, height: int, **layout) -> go.Figure:
    """Transparent background, recessive grid and axes, compact margins."""
    c = colors()
    defaults = dict(
        height=height, margin=dict(l=0, r=0, t=10, b=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        hoverlabel=dict(bgcolor=c["surface"], bordercolor=c["border"], font=dict(color=c["ink"])),
        legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, xanchor="left", title_text=""),
    )
    fig.update_layout(**{**defaults, **layout})
    fig.update_xaxes(gridcolor=c["grid"], linecolor=c["axis"], zerolinecolor=c["axis"], tickfont_color=c["muted"])
    fig.update_yaxes(gridcolor=c["grid"], linecolor=c["axis"], zerolinecolor=c["axis"], tickfont_color=c["muted"])
    return fig


def world_map(fig: go.Figure, height: int = 470) -> go.Figure:
    c = colors()
    fig.update_geos(
        projection_type="natural earth", showframe=False, showcoastlines=False, showland=True,
        landcolor=c["surface"], showcountries=True, countrycolor=c["border"], countrywidth=0.4,
        bgcolor="rgba(0,0,0,0)", lataxis_range=[-58, 84],
    )
    fig.update_traces(marker_line_color=c["surface"], marker_line_width=0.4, selector=dict(type="choropleth"))
    return style(fig, height, legend=dict(orientation="h", yanchor="top", y=0.02, x=0, title_text=""))


PLOTLY_CONFIG = {"displayModeBar": False}


def chart(fig: go.Figure, **kwargs):
    return st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG, **kwargs)


def footer() -> None:
    st.divider()
    left, right = st.columns([3, 2])
    left.caption(
        "**Sources:** UCDP/PRIO Armed Conflict Dataset 26.1 · V-Dem v16 · World Bank WDI · UN World Population "
        "Prospects 2024 · Ethnic Power Relations 2021 · World Inequality Database · IMF World Economic Outlook · "
        "COW Direct Contiguity 3.2 · Gleditsch-Ward list of states. "
        "Each dataset remains subject to its provider's terms."
    )
    source = source_label()
    source = re.sub(r"snapshot exported (\S+).*", r"snapshot of \1", source)  # no technical detail for visitors
    right.caption(
        f"An exploratory research project, not an operational early-warning system. "
        f"[Code and method on GitHub]({REPO}) · [Write-up]({WRITE_UP}) · Data: {source}."
    )
