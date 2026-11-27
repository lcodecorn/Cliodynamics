"""Risk forecast page: probability of a civil conflict onset next year, by country.

Reads ML.ONSET_FORECAST, written by notebooks/05_forecast_2026.ipynb (ensemble E2, with the
conflict-history model B2 as the reference). Runs as the second page of the app:
    uv run streamlit run app/streamlit_app.py
"""
import sys
from pathlib import Path

import numpy as np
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
INTERSTATE_WAR = "#eb6834"  # at war with another state only: same color as on the history page
MAP_MAX = 20             # percent; higher probabilities share the darkest color

TEXT_COLUMNS = {"iso3", "country_name", "region", "status", "model", "created_at", "mlflow_run_id",
                "_source_version", "_loaded_at"}


RAISES, LOWERS = "#e34948", "#2a78d6"  # feature contributions: raises / lowers the risk
ODDS_TICKS = {-2.079: "÷8", -1.386: "÷4", -0.693: "÷2", 0.0: "×1", 0.693: "×2", 1.386: "×4", 2.079: "×8"}


@st.cache_data(ttl=3600, show_spinner="Loading the forecast from Snowflake…")
def load_forecast() -> pd.DataFrame:
    df = query_df("select * from ML.ONSET_FORECAST", schema="ML")
    for col in df.columns.difference(list(TEXT_COLUMNS)):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


@st.cache_data(ttl=3600, show_spinner="Loading the feature contributions…")
def load_contributions() -> pd.DataFrame:
    df = query_df("select iso3, component, label, feature_group, value_text, contribution "
                  "from ML.ONSET_FORECAST_CONTRIBUTIONS", schema="ML")
    df["contribution"] = pd.to_numeric(df["contribution"], errors="coerce")
    return df


def contribution_chart(labels, values, hover, title: str, height: int) -> go.Figure:
    """Horizontal bars of contributions (log-odds), with the axis labeled as odds multipliers."""
    limit = max(max(abs(v) for v in values), 0.75) * 1.12
    ticks = [t for t in ODDS_TICKS if abs(t) <= limit]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", marker_color=[RAISES if v > 0 else LOWERS for v in values],
        customdata=hover, hovertemplate="%{y}<br>%{customdata}<extra></extra>",
    ))
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", font=dict(size=14)), height=height,
        margin=dict(l=0, r=10, t=40, b=0), showlegend=False,
        xaxis=dict(range=[-limit, limit], tickvals=ticks, ticktext=[ODDS_TICKS[t] for t in ticks],
                   title="Effect on the odds of an onset", zeroline=True, zerolinecolor="#898781"),
        yaxis=dict(automargin=True),
    )
    return fig


def hover_text(df: pd.DataFrame) -> list[str]:
    return [f"Value: {v}<br>Odds × {np.exp(c):.2f}" for v, c in zip(df["value_text"], df["contribution"])]


forecast = load_forecast()
at_risk = forecast[forecast["status"] == "at_risk"].sort_values("rank_e2")
in_conflict = forecast[forecast["status"] == "in_conflict"].sort_values("country_name")
at_war = at_risk[at_risk["interstate_war"] == 1]          # no civil conflict, but at war with another state
no_war = at_risk[at_risk["interstate_war"] != 1]
feature_year = int(forecast["feature_year"].iloc[0])
forecast_year = int(forecast["forecast_year"].iloc[0])
run_id = forecast["mlflow_run_id"].iloc[0]

st.title(f"Conflict onset risk, {forecast_year}")
st.caption(
    f"Probability that a civil armed conflict (UCDP/PRIO, at least 25 battle-related deaths in a year) "
    f"starts in {forecast_year} in a country without civil conflict in {feature_year}. "
    f"Model: ensemble E2 (logistic regression on conflict history and structural features, averaged with "
    f"LightGBM on conflict history). Forecast made {forecast['created_at'].iloc[0]}, MLflow run `{run_id[:8]}`. "
    f"Source: `ML.ONSET_FORECAST`."
)
if not at_war.empty:
    st.warning(
        f"**Wars between states are not civil conflicts.** {', '.join(at_war['country_name'])} were fighting a war "
        f"with another state in {feature_year} (UCDP interstate conflict), for example Russia and Ukraine since 2022, "
        f"but had no civil conflict. They are shown in orange: their probability is the risk of a **new civil "
        f"conflict** on their territory, not of their ongoing war."
    )

# KPI row
k1, k2, k3 = st.columns(3)
k1.metric(f"Countries without civil conflict in {feature_year}", len(at_risk),
          help=f"Forecast countries. Including {len(at_war)} at war with another state.")
k2.metric(f"Expected civil conflict onsets in {forecast_year}", f"{at_risk['p_e2'].sum():.1f}",
          help="Sum of the probabilities of all forecast countries. 1 to 5 onsets a year in 2021–2025. "
               "On past data, the model over-forecast in years with few onsets, so read this as an upper estimate.")
k3.metric(f"Countries in civil conflict in {feature_year}", len(in_conflict),
          help="Not at risk of an onset (already in civil conflict), so not forecast.")

# World map
fig = go.Figure()
fig.add_choropleth(
    locations=no_war["iso3"], z=no_war["p_e2"] * 100, zmin=0, zmax=MAP_MAX,
    colorscale=[[i / (len(SEQUENTIAL) - 1), c] for i, c in enumerate(SEQUENTIAL)],
    customdata=no_war[["country_name", "rank_e2"]].to_numpy(),
    hovertemplate="<b>%{customdata[0]}</b><br>Civil conflict onset probability: %{z:.1f}%<br>"
                  "Rank: %{customdata[1]:.0f} of " + str(len(at_risk)) + "<extra></extra>",
    marker_line_color="#ffffff", marker_line_width=0.3,
    colorbar=dict(title=dict(text="Probability"), ticksuffix="%", len=0.75, thickness=12,
                  tickvals=[0, 5, 10, 15, 20], ticktext=["0%", "5%", "10%", "15%", f"≥{MAP_MAX}%"]),
)
fig.add_choropleth(
    locations=at_war["iso3"], z=[1] * len(at_war), showscale=False,
    colorscale=[[0, INTERSTATE_WAR], [1, INTERSTATE_WAR]],
    customdata=at_war[["country_name", "p_e2", "rank_e2"]].to_numpy(),
    hovertemplate="<b>%{customdata[0]}</b><br>At war with another state in " + str(feature_year) +
                  "<br>Risk of a new civil conflict: %{customdata[1]:.1%} (rank %{customdata[2]:.0f})<extra></extra>",
    marker_line_color="#ffffff", marker_line_width=0.3,
)
war_note = in_conflict["interstate_war"].map({1: "<br>Also at war with another state"}).fillna("")
fig.add_choropleth(
    locations=in_conflict["iso3"], z=[1] * len(in_conflict), showscale=False,
    colorscale=[[0, IN_CONFLICT], [1, IN_CONFLICT]],
    customdata=pd.DataFrame({"name": in_conflict["country_name"], "note": war_note}).to_numpy(),
    hovertemplate="<b>%{customdata[0]}</b><br>In civil conflict in " + str(feature_year) +
                  "%{customdata[1]}<extra></extra>",
    marker_line_color="#ffffff", marker_line_width=0.3,
)
fig.update_geos(
    projection_type="natural earth", showframe=False, showcoastlines=False,
    showland=False, showcountries=True, countrycolor="#c3c2b7", bgcolor="rgba(0,0,0,0)",
)
fig.update_layout(height=520, margin=dict(l=0, r=0, t=10, b=0))
st.plotly_chart(fig, width="stretch")
st.caption(f"Blue scale: probability of a civil conflict onset in {forecast_year}. "
           f"Orange: at war with another state in {feature_year} but no civil conflict; still forecast for a new "
           f"civil conflict (see the watch list and country lookup). Dark red: in civil conflict in {feature_year}, "
           f"not forecast. Outlined but not filled: not in the panel.")

# Watch list
st.subheader("Watch list")
n = st.slider("Number of countries", min_value=10, max_value=50, value=20, step=5)
watch = at_risk.head(n).assign(p_e2_pct=lambda d: d["p_e2"] * 100, p_b2_pct=lambda d: d["p_b2"] * 100,
                               at_war=lambda d: d["interstate_war"] == 1)
st.dataframe(
    watch[["rank_e2", "country_name", "at_war", "p_e2_pct", "p_b2_pct", "rank_b2",
           "years_since_conflict", "n_neighbors_in_conflict", "n_features_filled"]],
    hide_index=True, width="stretch",
    column_config={
        "rank_e2": st.column_config.NumberColumn("Rank", format="%d"),
        "country_name": "Country",
        "at_war": st.column_config.CheckboxColumn(
            "War with another state", help=f"At war with another state in {feature_year} (UCDP interstate "
                                           f"conflict). The probability is for a new civil conflict, not this war."),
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
    also_war = " It was also at war with another state." if row["interstate_war"] == 1 else ""
    st.info(f"{row['country_name']} was in civil conflict in {feature_year}, so it is not at risk of an onset "
            f"and has no forecast.{also_war}")
else:
    if row["interstate_war"] == 1:
        st.warning(f"{row['country_name']} was at war with another state in {feature_year}. That war is not a civil "
                   f"conflict, so it does not count here: the probability below is the risk that a **new civil "
                   f"conflict** starts on its territory in {forecast_year}, not the risk of its ongoing war.")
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

    # Feature contributions
    st.markdown("#### What drives this forecast")
    st.caption(
        "How much each feature raises (red) or lowers (blue) the odds of an onset, compared with the average "
        "country-year of the training data. ×2 means the feature doubles the odds. Each of E2's two models is "
        "broken down separately: the logistic regression uses all features, LightGBM only conflict history. "
        "Correlated features share their weight, so a contribution describes the model's reasoning, "
        "not the causal effect of a variable."
    )
    contrib = load_contributions()
    country = contrib[contrib["iso3"] == iso3]
    logit_part = country[country["component"] == "logit"]
    lgbm_part = country[country["component"] == "lgbm_history"].sort_values("contribution")

    groups = logit_part.groupby("feature_group")["contribution"].sum().sort_values()
    top = logit_part.reindex(logit_part["contribution"].abs().sort_values().index).tail(10)

    left, right = st.columns([1, 1.4])
    left.plotly_chart(contribution_chart(
        groups.index.tolist(), groups.tolist(), [f"Odds × {np.exp(c):.2f}" for c in groups],
        f"Logistic regression ({row['p_logit']:.1%}): by group", 330), width="stretch")
    left.plotly_chart(contribution_chart(
        lgbm_part["label"].tolist(), lgbm_part["contribution"].tolist(), hover_text(lgbm_part),
        f"LightGBM on conflict history ({row['p_lgbm_history']:.1%})", 220), width="stretch")
    right.plotly_chart(contribution_chart(
        [f"{l}: {v}" for l, v in zip(top["label"], top["value_text"])], top["contribution"].tolist(),
        hover_text(top), "Logistic regression: 10 largest contributions", 570), width="stretch")

    with st.expander("All features of the logistic regression"):
        table = logit_part.assign(odds=np.exp(logit_part["contribution"]),
                                  size=logit_part["contribution"].abs()).sort_values("size", ascending=False)
        st.dataframe(
            table[["label", "feature_group", "value_text", "odds"]], hide_index=True, width="stretch",
            column_config={
                "label": "Feature", "feature_group": "Group", "value_text": "Value",
                "odds": st.column_config.NumberColumn("Effect on the odds", format="× %.2f",
                                                      help="Above 1 raises the risk, below 1 lowers it"),
            },
        )

with st.expander("How to read this forecast"):
    st.markdown(f"""
- **What is forecast:** the start of a *civil* armed conflict (UCDP/PRIO types 3 and 4) in {forecast_year}, in a
  country without civil conflict in {feature_year}. Wars between states (UCDP type 2, such as Russia–Ukraine since
  2022) are not civil conflicts: they neither count as an onset nor remove a country from the forecast. Countries
  fighting only such a war are shown in orange and flagged in the watch list.
- **How good the model is:** on the locked test period (onsets in 2018–2025), E2 put 21 of the 25 onsets in its
  yearly top 20 (ROC-AUC 0.93). Most onsets are relapses in countries that recently had a conflict; onsets after a
  long peace remain hard to foresee.
- **Read the ranking more than the exact probability.** In years with few onsets, the models over-forecast the
  highest risks, so the probabilities are probably somewhat high.
- **Inputs for {feature_year}** are partly projections (UN population, IMF fiscal data) and carried-forward values;
  variables not yet published are replaced by each country's latest figure ("Values filled").
- Methods and evaluation: notebooks `04_modeling.ipynb` and `05_forecast_2026.ipynb`.
""")
