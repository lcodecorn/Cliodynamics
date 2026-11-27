"""Risk forecast page: probability of a civil conflict onset next year, by country.

Reads ML.ONSET_FORECAST, written by notebooks/05_forecast_2026.ipynb (ensemble E2, with the
conflict-history model B2 as the reference). Runs as the second page of the app:
    uv run streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "ingestion"))
from sf import query_df  # noqa: E402

st.set_page_config(page_title="Risk forecast", layout="wide")

# Sequential blue ramp for the probability (light = low, dark = high), same as the history page
SEQUENTIAL = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
IN_CONFLICT = "#c70000"  # neutral dark red: outside the probability scale
MAP_MAX = 20             # percent; higher probabilities share the darkest color

TEXT_COLUMNS = {"iso3", "country_name", "region", "status", "model", "created_at", "mlflow_run_id",
                "_source_version", "_loaded_at"}


@st.cache_data(ttl=3600, show_spinner="Loading the forecast from Snowflake…")
def load_forecast() -> pd.DataFrame:
    df = query_df("select * from ML.ONSET_FORECAST", schema="ML")
    for col in df.columns.difference(list(TEXT_COLUMNS)):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


forecast = load_forecast()
at_risk = forecast[forecast["status"] == "at_risk"].sort_values("rank_e2")
in_conflict = forecast[forecast["status"] == "in_conflict"].sort_values("country_name")
feature_year = int(forecast["feature_year"].iloc[0])
forecast_year = int(forecast["forecast_year"].iloc[0])
run_id = forecast["mlflow_run_id"].iloc[0]

st.title(f"Conflict onset risk, {forecast_year}")
st.caption(
    f"Probability that a civil armed conflict (UCDP/PRIO, at least 25 battle-related deaths in a year) "
    f"starts in {forecast_year} in a country at peace in {feature_year}. "
    f"Model: ensemble E2 (logistic regression on conflict history and structural features, averaged with "
    f"LightGBM on conflict history). Forecast made {forecast['created_at'].iloc[0]}, MLflow run `{run_id[:8]}`. "
    f"Source: `ML.ONSET_FORECAST`."
)

# KPI row
k1, k2, k3 = st.columns(3)
k1.metric(f"Countries at peace in {feature_year}", len(at_risk))
k2.metric(f"Expected onsets in {forecast_year}", f"{at_risk['p_e2'].sum():.1f}",
          help="Sum of the probabilities of all countries at peace. 1 to 5 onsets a year in 2021–2025. "
               "On past data, the model over-forecast in years with few onsets, so read this as an upper estimate.")
k3.metric(f"Countries in conflict in {feature_year}", len(in_conflict),
          help="Not at risk of an onset (already in conflict), so not forecast.")

# World map
fig = go.Figure()
fig.add_choropleth(
    locations=at_risk["iso3"], z=at_risk["p_e2"] * 100, zmin=0, zmax=MAP_MAX,
    colorscale=[[i / (len(SEQUENTIAL) - 1), c] for i, c in enumerate(SEQUENTIAL)],
    customdata=at_risk[["country_name", "rank_e2"]].to_numpy(),
    hovertemplate="<b>%{customdata[0]}</b><br>Onset probability: %{z:.1f}%<br>"
                  "Rank: %{customdata[1]:.0f} of " + str(len(at_risk)) + "<extra></extra>",
    marker_line_color="#ffffff", marker_line_width=0.3,
    colorbar=dict(title=dict(text="Probability"), ticksuffix="%", len=0.75, thickness=12,
                  tickvals=[0, 5, 10, 15, 20], ticktext=["0%", "5%", "10%", "15%", f"≥{MAP_MAX}%"]),
)
fig.add_choropleth(
    locations=in_conflict["iso3"], z=[1] * len(in_conflict), showscale=False,
    colorscale=[[0, IN_CONFLICT], [1, IN_CONFLICT]],
    customdata=in_conflict[["country_name"]].to_numpy(),
    hovertemplate="<b>%{customdata[0]}</b><br>In civil conflict in " + str(feature_year) + "<extra></extra>",
    marker_line_color="#ffffff", marker_line_width=0.3,
)
fig.update_geos(
    projection_type="natural earth", showframe=False, showcoastlines=False,
    showland=False, showcountries=True, countrycolor="#c3c2b7", bgcolor="rgba(0,0,0,0)",
)
fig.update_layout(height=520, margin=dict(l=0, r=0, t=10, b=0))
st.plotly_chart(fig, width="stretch")
st.caption(f"Dark red: in civil conflict in {feature_year}, not forecast. Outlined but not filled: not in the panel.")

# Watch list
st.subheader("Watch list")
n = st.slider("Number of countries", min_value=10, max_value=50, value=20, step=5)
watch = at_risk.head(n).assign(p_e2_pct=lambda d: d["p_e2"] * 100, p_b2_pct=lambda d: d["p_b2"] * 100)
st.dataframe(
    watch[["rank_e2", "country_name", "p_e2_pct", "p_b2_pct", "rank_b2",
           "years_since_conflict", "n_neighbors_in_conflict", "n_features_filled"]],
    hide_index=True, width="stretch",
    column_config={
        "rank_e2": st.column_config.NumberColumn("Rank", format="%d"),
        "country_name": "Country",
        "p_e2_pct": st.column_config.ProgressColumn(
            "Probability (E2)", format="%.1f%%", min_value=0, max_value=float(at_risk["p_e2"].max() * 100)),
        "p_b2_pct": st.column_config.NumberColumn("Probability (B2)", format="%.1f%%",
                                                  help="Reference model: conflict history only"),
        "rank_b2": st.column_config.NumberColumn("Rank (B2)", format="%d"),
        "years_since_conflict": st.column_config.NumberColumn("Years since last conflict", format="%d"),
        "n_neighbors_in_conflict": st.column_config.NumberColumn("Neighbors in conflict", format="%d"),
        "n_features_filled": st.column_config.NumberColumn(
            "Values filled", format="%d",
            help=f"Variables not yet published for {feature_year}, replaced by the country's latest value"),
    },
)

# Country lookup
st.subheader("Country")
names = forecast.set_index("iso3")["country_name"].sort_values()
default = names.index.get_loc(at_risk["iso3"].iloc[0])
iso3 = st.selectbox("Country", names.index.tolist(), index=default, format_func=lambda c: names[c])
row = forecast[forecast["iso3"] == iso3].iloc[0]
if row["status"] == "in_conflict":
    st.info(f"{row['country_name']} was in civil conflict in {feature_year}, so it is not at risk of an onset "
            f"and has no forecast.")
else:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Onset probability (E2)", f"{row['p_e2']:.1%}")
    c2.metric("Rank", f"{row['rank_e2']:.0f} of {len(at_risk)}")
    c3.metric("Reference (B2)", f"{row['p_b2']:.1%}", help=f"Rank {row['rank_b2']:.0f} under B2")
    c4.metric("Years since last conflict", f"{row['years_since_conflict']:.0f}")
    st.caption(
        f"E2 is the average of two models: logistic regression with structural features "
        f"({row['p_logit']:.1%}) and LightGBM on conflict history ({row['p_lgbm_history']:.1%}). "
        f"Neighbors in conflict: {row['n_neighbors_in_conflict']:.0f}. "
        f"Values filled with the latest published figure: {row['n_features_filled']:.0f}."
    )

with st.expander("How to read this forecast"):
    st.markdown(f"""
- **What is forecast:** the start of a *civil* armed conflict (UCDP/PRIO types 3 and 4) in {forecast_year}, in a
  country at peace in {feature_year}. Interstate wars are not counted.
- **How good the model is:** on the locked test period (onsets in 2018–2025), E2 put 21 of the 25 onsets in its
  yearly top 20 (ROC-AUC 0.93). Most onsets are relapses in countries that recently had a conflict; onsets after a
  long peace remain hard to foresee.
- **Read the ranking more than the exact probability.** In years with few onsets, the models over-forecast the
  highest risks, so the probabilities are probably somewhat high.
- **Inputs for {feature_year}** are partly projections (UN population, IMF fiscal data) and carried-forward values;
  variables not yet published are replaced by each country's latest figure ("Values filled").
- Methods and evaluation: notebooks `04_modeling.ipynb` and `05_forecast_2026.ipynb`.
""")
