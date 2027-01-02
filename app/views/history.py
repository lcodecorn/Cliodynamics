"""History explorer: civil conflict and structural indicators on a world map, 1990 to the latest year."""
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import common as c

pal = c.colors()
panel = c.panel()
years = sorted(panel["year"].unique())
first, last = int(years[0]), int(years[-1])

# Map layers: what each indicator is, its color range, and its format. Listed by how well each one alone
# ranks next year's onsets (computed from the panel), so the order itself tells the story.
LAYERS = {
    "Years since last civil conflict": dict(
        col="years_since_conflict", fmt=".0f", range=(0, 40), suffix="", note=(
            "Years of peace since the last civil conflict, counted from 1946 or independence. The colour scale "
            "stops at 40 years.")),
    "Neighbours in conflict": dict(
        col="n_neighbors_in_conflict", fmt=".0f", range=(0, 4), suffix="", note=(
            "Number of countries sharing a land border that were in civil conflict that year.")),
    "Physical integrity rights (V-Dem)": dict(
        col="vdem_physical_integrity", fmt=".2f", range=(0, 1), suffix="", note=(
            "Freedom from political killings, torture and disappearances, from 0 (none) to 1 (full). The single "
            "factor the gradient-boosted model relies on most.")),
    "Youth bulge": dict(
        col="wpp_youth_bulge_15_24", fmt=".0%", range=None, suffix="", note=(
            "People aged 15–24 as a share of all adults (15+). A core pressure in Turchin's theory.")),
    "Political corruption (V-Dem)": dict(
        col="vdem_political_corruption", fmt=".2f", range=(0, 1), suffix="", note=(
            "From 0 (clean) to 1 (pervasive corruption in the executive, legislature, judiciary and public sector).")),
    "Electoral democracy (V-Dem)": dict(
        col="vdem_electoral_democracy", fmt=".2f", range=(0, 1), suffix="", note=(
            "How far rulers are chosen in free and fair elections, from 0 to 1.")),
    "Excluded ethnic population (EPR)": dict(
        col="epr_excluded_pop_share", fmt=".0%", range=(0, 0.5), suffix="", note=(
            "Share of the population in ethnic groups excluded from national power. Values after 2021 repeat the "
            "2021 data, the latest published.")),
    "Political Stress Index": dict(
        col="clio_psi", fmt=".2f", range=(0, 0.4), suffix="", note=(
            "This project's composite of Turchin's three pressures (mass mobilization, elite competition, fiscal "
            "distress), from 0 to 1. Each part is a rank among countries in the same year.")),
}
strength = {label: c.solo_auc(spec["col"]) for label, spec in LAYERS.items()}
ordered = sorted(LAYERS, key=lambda label: -strength[label][0])

st.html(f'<p class="kicker">History · {first}–{last}</p>')
st.title("Three decades of civil conflict")
st.html(f'<p class="lede">Where civil conflicts were fought each year since {first}, and the structural pressures '
        f"that conflict research links to them. Pick a year, then switch the map to an indicator.</p>")

c1, c2 = st.columns([3, 2], gap="large")
year = c1.slider("Year", min_value=first, max_value=last, value=last)
layer = c2.selectbox("Map", ["Conflict status", *ordered],
                     help="Indicators are listed by how well each one, on its own, ranks the next year's "
                          "new conflicts.")

this_year = panel[panel["year"] == year]
last_year = panel[panel["year"] == year - 1]
has_prev = not last_year.empty


def delta(col: str):
    return int(this_year[col].sum()) - int(last_year[col].sum()) if has_prev else None


k1, k2, k3, k4 = st.columns(4)
k1.metric("Countries in civil conflict", int(this_year["conflict_t"].sum()), delta=delta("conflict_t"),
          delta_color="inverse", border=True, delta_description="vs previous year")
k2.metric("Civil wars (1,000+ deaths)", int(this_year["civil_war_t"].sum()), delta=delta("civil_war_t"),
          delta_color="inverse", border=True, delta_description="vs previous year")
k3.metric("New civil conflicts", int(this_year["onset_this_year"].sum()) if has_prev else "–", border=True,
          help="Countries at peace the year before. This is what the forecast tries to anticipate.")
k4.metric("In a war between states", int(this_year["interstate_conflict_t"].sum()),
          delta=delta("interstate_conflict_t"), delta_color="inverse", border=True,
          delta_description="vs previous year",
          help="UCDP interstate conflicts, whether or not the country also has a civil conflict. Not part of the "
               "forecast target.")

# Map -------------------------------------------------------------------------------------------------------
if layer == "Conflict status":
    colors = c.status_colors()
    shown = this_year.assign(war=this_year["interstate_conflicts"].fillna("").map(
        lambda w: f"<br>War between states: {w}" if w else ""))
    fig = px.choropleth(shown, locations="iso3", color="status", color_discrete_map=colors,
                        category_orders={"status": list(colors)}, custom_data=["country_name", "status", "war"])
    fig.update_traces(hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}%{customdata[2]}<extra></extra>")
    c.chart(c.world_map(fig, 500))
    st.caption("Civil armed conflict as coded by UCDP/PRIO: at least 25 battle-related deaths in a year in fighting "
               "over the government or a territory. A war between states is shown only when the country has no "
               "civil conflict that year.")
else:
    spec = LAYERS[layer]
    col = spec["col"]
    lo, hi = spec["range"] or (panel[col].quantile(0.02), panel[col].quantile(0.98))
    fig = px.choropleth(this_year, locations="iso3", color=col, range_color=(lo, hi),
                        color_continuous_scale=pal["seq"], custom_data=["country_name", col])
    fig.update_traces(hovertemplate=f"<b>%{{customdata[0]}}</b><br>{layer}: %{{customdata[1]:{spec['fmt']}}}"
                                    f"<extra></extra>")
    c.world_map(fig, 500)
    fig.update_layout(coloraxis_colorbar=dict(orientation="h", y=0.02, yanchor="top", x=0, xanchor="left",
                                              len=0.35, thickness=10, title=None, tickformat=spec["fmt"],
                                              tickfont=dict(color=pal["muted"])))
    c.chart(fig)
    auc, low_is_risk = strength[layer]
    direction = "lower values mean higher risk" if low_is_risk else "higher values mean higher risk"
    st.caption(f"{spec['note']} **On its own, it ranks the next year's new conflicts with a ROC-AUC of {auc:.2f}** "
               f"({direction}; 0.5 is chance, 1 is perfect). Countries outlined but not filled have no value "
               f"for {year}.")

# Over time -------------------------------------------------------------------------------------------------
trend = panel.groupby("year").agg(in_conflict=("conflict_t", "sum"), wars=("civil_war_t", "sum"),
                                  onsets=("onset_this_year", "sum")).reset_index()
trend.loc[trend["year"] == first, "onsets"] = None  # no previous year to compare with
left, right = st.columns([3, 2], gap="large")
with left:
    st.markdown("**Countries in civil conflict, per year**")
    fig = go.Figure()
    fig.add_bar(x=trend["year"], y=trend["wars"], name=c.WAR, marker_color=pal["war"],
                hovertemplate="%{x}: %{y} countries<extra>Civil war</extra>")
    fig.add_bar(x=trend["year"], y=trend["in_conflict"] - trend["wars"], name=c.MINOR, marker_color=pal["minor"],
                hovertemplate="%{x}: %{y} countries<extra>Civil conflict</extra>")
    fig.add_vline(x=year, line_width=1, line_dash="dot", line_color=pal["muted"])
    c.style(fig, 300, barmode="stack", bargap=0.2, yaxis=dict(title=None), xaxis=dict(title=None, showgrid=False))
    fig.update_traces(marker_line_color=pal["surface"], marker_line_width=1)
    c.chart(fig)
with right:
    st.markdown("**New civil conflicts, per year**")
    fig = go.Figure(go.Bar(
        x=trend["year"], y=trend["onsets"], marker_cornerradius=3,
        marker_color=[pal["accent"] if y == year else pal["not_forecast"] for y in trend["year"]],
        hovertemplate="%{x}: %{y} new conflicts<extra></extra>",
    ))
    c.style(fig, 300, bargap=0.25, showlegend=False, yaxis=dict(title=None), xaxis=dict(title=None, showgrid=False))
    c.chart(fig)

st.page_link("views/country.py", label="Open a country's full history and forecast", icon=":material/arrow_forward:")
