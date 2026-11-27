"""Conflict history explorer: first Streamlit page (runs locally).

Run from the project root:
    uv run streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingestion"))
from sf import query_df  # noqa: E402

st.set_page_config(page_title="Conflict history", layout="wide")

# Conflict status: civil conflict on one hue (blue ramp), interstate war on its own hue, neutral gray for "none"
NONE, MINOR, WAR = "No conflict", "Minor civil conflict (25–999 deaths)", "Civil war (1,000+ deaths)"
INTERSTATE = "Interstate war only"
STATUS_COLORS = {NONE: "#e1e0d9", MINOR: "#6da7ec", WAR: "#184f95", INTERSTATE: "#eb6834"}
# Sequential blue ramp for continuous indicators (light = low, dark = high)
SEQUENTIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
MUTED = "#898781"

INDICATORS = {
    "Political Stress Index (cliodynamic, 0–1)": "clio_psi",
    "Youth bulge (15–24 as share of 15+)": "wpp_youth_bulge_15_24",
    "Excluded population share (EPR)": "epr_excluded_pop_share",
    "Electoral democracy (V-Dem, 0–1)": "vdem_electoral_democracy",
    "Infant mortality per 1,000 births (WDI)": "wdi_infant_mortality",
    "Years since last conflict": "years_since_conflict",
}


@st.cache_data(ttl=3600, show_spinner="Loading the panel from Snowflake…")
def load_panel() -> pd.DataFrame:
    cols = ["iso3", "country_name", "year", "conflict_t", "civil_war_t", "interstate_conflict_t",
            *INDICATORS.values()]
    df = query_df(f"select {', '.join(dict.fromkeys(cols))} from MARTS.FCT_COUNTRY_YEAR_PANEL")
    for col in df.columns.difference(["iso3", "country_name"]):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["iso3", "year"])
    # Civil conflict takes precedence; an interstate war is shown when the country has no civil conflict
    df["status"] = np.select(
        [df["civil_war_t"] == 1, df["conflict_t"] == 1, df["interstate_conflict_t"] == 1],
        [WAR, MINOR, INTERSTATE], default=NONE,
    )
    previous = df.groupby("iso3")["conflict_t"].shift()
    df["onset_this_year"] = (df["conflict_t"] == 1) & (previous == 0)
    # Names of the states at war, e.g. "Russia (Soviet Union) vs Ukraine" (one row per country-year with a war)
    wars = query_df("select iso3, year, interstate_conflicts from MARTS.FCT_INTERSTATE_CONFLICT_COUNTRY_YEAR")
    wars["year"] = pd.to_numeric(wars["year"])
    df = df.merge(wars, on=["iso3", "year"], how="left")
    df["war_with_another_state"] = df["interstate_conflicts"].fillna("No")
    return df


panel = load_panel()
years = sorted(panel["year"].unique())

st.title("Conflict history")
st.caption(
    "Civil armed conflict (UCDP/PRIO, at least 25 battle-related deaths in a year), "
    f"{years[0]}–{years[-1]}. Wars between states (UCDP interstate conflicts, for example Russia–Ukraine "
    "since 2022) are shown separately as \"Interstate war only\" when the country has no civil conflict "
    "that year. Source: `MARTS.FCT_COUNTRY_YEAR_PANEL`."
)

# Controls in one row above the charts
c1, c2 = st.columns([2, 1])
year = c1.slider("Year", min_value=int(years[0]), max_value=int(years[-1]), value=int(years[-1]))
layer = c2.selectbox("Map", ["Conflict status", *INDICATORS])

this_year = panel[panel["year"] == year]
last_year = panel[panel["year"] == year - 1]

# KPI row
k1, k2, k3, k4 = st.columns(4)
n_conflict = int(this_year["conflict_t"].sum())
n_war = int(this_year["civil_war_t"].sum())
n_onset = int(this_year["onset_this_year"].sum())
n_interstate = int(this_year["interstate_conflict_t"].sum())
has_prev = not last_year.empty
k1.metric("Countries in civil conflict", n_conflict,
          delta=n_conflict - int(last_year["conflict_t"].sum()) if has_prev else None, delta_color="inverse")
k2.metric("Of which wars (1,000+ deaths)", n_war,
          delta=n_war - int(last_year["civil_war_t"].sum()) if has_prev else None, delta_color="inverse")
k3.metric("New civil conflict onsets", n_onset if has_prev else "–")
k4.metric("Countries in an interstate war", n_interstate,
          delta=n_interstate - int(last_year["interstate_conflict_t"].sum()) if has_prev else None,
          delta_color="inverse",
          help="Countries where UCDP records an armed conflict between states that year, "
               "whether or not they also have a civil conflict.")

# World map
if layer == "Conflict status":
    fig = px.choropleth(
        this_year, locations="iso3", color="status", hover_name="country_name",
        color_discrete_map=STATUS_COLORS, category_orders={"status": list(STATUS_COLORS)},
        hover_data={"iso3": False, "status": True, "war_with_another_state": True},
        labels={"status": "Conflict status", "war_with_another_state": "War with another state"},
    )
else:
    col = INDICATORS[layer]
    fig = px.choropleth(
        this_year, locations="iso3", color=col, hover_name="country_name",
        color_continuous_scale=SEQUENTIAL, labels={col: layer},
        hover_data={"iso3": False, col: ":.2f"},
    )
fig.update_geos(
    projection_type="natural earth", showframe=False, showcoastlines=False,
    showland=False, showcountries=True, countrycolor="#c3c2b7", bgcolor="rgba(0,0,0,0)",
)
fig.update_layout(
    height=520, margin=dict(l=0, r=0, t=10, b=0),
    legend=dict(orientation="h", yanchor="top", y=0, x=0, title_text=""),
)
st.plotly_chart(fig, width="stretch")
st.caption("Countries outlined but not filled have no value for the selected year.")

# Trend over time, with the selected year marked
trend = panel.groupby("year").agg(in_conflict=("conflict_t", "sum"), wars=("civil_war_t", "sum")).reset_index()
fig = go.Figure()
fig.add_bar(x=trend["year"], y=trend["in_conflict"] - trend["wars"], name=MINOR,
            marker_color=STATUS_COLORS[MINOR], hovertemplate="%{x}: %{y} countries<extra>Minor conflict</extra>")
fig.add_bar(x=trend["year"], y=trend["wars"], name=WAR,
            marker_color=STATUS_COLORS[WAR], hovertemplate="%{x}: %{y} countries<extra>War</extra>")
fig.add_vline(x=year, line_width=1, line_dash="dot", line_color=MUTED)
fig.update_layout(
    title=dict(text="Countries in civil conflict, per year", x=0, xanchor="left"),
    barmode="stack", bargap=0.25, height=320, margin=dict(l=0, r=0, t=40, b=0),
    legend=dict(orientation="h", yanchor="bottom", y=1.0, x=1, xanchor="right"),
    yaxis_title="Countries", xaxis_title=None,
)
st.plotly_chart(fig, width="stretch")

# Country profile
st.subheader("Country profile")
names = panel.sort_values("year").groupby("iso3")["country_name"].last()  # latest name (SRB: Serbia)
options = names.sort_values().index.tolist()
default = options.index("SYR") if "SYR" in options else 0
iso3 = st.selectbox("Country", options, index=default, format_func=lambda c: names[c])
country = panel[panel["iso3"] == iso3]

fig = px.bar(
    country, x="year", y=np.ones(len(country)), color="status",
    color_discrete_map=STATUS_COLORS, category_orders={"status": list(STATUS_COLORS)},
    hover_data={"status": True},
)
fig.update_traces(hovertemplate="%{x}: %{customdata[0]}<extra></extra>")
fig.update_layout(
    title=dict(text=f"Conflict status, {names[iso3]}", x=0, xanchor="left"),
    height=200, bargap=0.1, margin=dict(l=0, r=0, t=40, b=0),
    yaxis=dict(visible=False), xaxis_title=None,
    legend=dict(orientation="h", yanchor="bottom", y=1.0, x=1, xanchor="right", title_text=""),
)
st.plotly_chart(fig, width="stretch")

row = country[country["year"] == year]
if row.empty:
    st.info(f"{names[iso3]} is not in the panel in {year}.")
else:
    values = row.iloc[0]
    table = pd.DataFrame({
        "Indicator": ["Conflict status", "War with another state", *INDICATORS],
        str(year): [values["status"], values["war_with_another_state"],
                    *["–" if pd.isna(values[c]) else f"{values[c]:,.2f}" for c in INDICATORS.values()]],
    })
    st.dataframe(table, hide_index=True, width="stretch")
