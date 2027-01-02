"""Country profile: conflict history, next year's forecast and what drives it, and indicators over time."""
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import common as c

pal = c.colors()
fc = c.forecast()
panel = c.panel()
names = c.country_names()
at_risk = fc[fc["status"] == "at_risk"]
n_ranked = len(at_risk)
feature_year, forecast_year = int(fc["feature_year"].iloc[0]), int(fc["forecast_year"].iloc[0])

current = c.selected_country(default=at_risk.sort_values("rank_e2")["iso3"].iloc[0])
pick, _ = st.columns([1, 2])
iso3 = pick.selectbox("Country", names.index.tolist(), index=names.index.get_loc(current), format_func=names.get,
                      placeholder="Search a country")
st.session_state["country"] = iso3
st.query_params["country"] = iso3

name = names[iso3]
history = panel[panel["iso3"] == iso3]
latest = history[history["year"] == feature_year]
row = fc[fc["iso3"] == iso3]
row = row.iloc[0] if len(row) else None
wars = c.interstate()
wars = wars[(wars["iso3"] == iso3) & (wars["year"] == feature_year)]["interstate_conflicts"]

region = history["region"].dropna().iloc[-1] if history["region"].notna().any() else ""
st.html(f'<p class="kicker">{region}</p>')
st.title(name)

# Headline: forecast, or why there is none ---------------------------------------------------------------------
if row is not None and row["status"] == "at_risk":
    rank, rank_b2 = int(row["rank_e2"]), int(row["rank_b2"])
    years_since = int(row["years_since_conflict"])
    never = bool(latest["no_conflict_since_1946"].iloc[0]) if len(latest) else False
    last_conflict = "None since 1946" if never else str(feature_year - years_since)

    k1, k2, k3, k4 = st.columns(4)
    k1.metric(f"Risk rank for {forecast_year}", f"{c.ordinal(rank)} of {n_ranked}", border=True)
    k2.metric("Chance of a new conflict", c.pct(row["p_e2"]), border=True,
              help="Read the rank more than the exact percentage: in quiet years, the model's highest probabilities "
                   "tend to run high.")
    k3.metric("Rank on history alone", c.ordinal(rank_b2), border=True,
              help="A simpler model that only knows the years since the last conflict, the number of conflict years "
                   "since 1946, and the neighbours in conflict.")
    k4.metric("Last civil conflict", last_conflict, border=True,
              help="Counted from 1946, or from independence for younger states." if never else None)

    story = [f"{name} ranks **{c.ordinal(rank)} of {n_ranked}** countries at peace in {feature_year} for the risk "
             f"of a new civil conflict in {forecast_year}, at about {c.pct(row['p_e2'])}."]
    neighbours = int(row["n_neighbors_in_conflict"])
    story.append(("It has had no civil conflict since 1946 or independence" if never
                  else f"Its last civil conflict was in {last_conflict}")
                 + (f", and {neighbours} of its neighbours were in conflict in {feature_year}." if neighbours
                    else ", and none of its neighbours were in conflict."))
    shift = rank_b2 - rank
    if shift >= 5:
        story.append(f"Its structural profile pushes it up the list: on conflict history alone it would rank "
                     f"{c.ordinal(rank_b2)}.")
    elif shift <= -5:
        story.append(f"Its structural profile pulls it down the list: on conflict history alone it would rank "
                     f"{c.ordinal(rank_b2)}.")
    else:
        story.append("Conflict history and the structural indicators broadly agree on its rank.")
    st.markdown(" ".join(story))

    if years_since == 1:
        onsets = panel[panel["conflict_onset_t1"] == 1]
        share = (onsets["years_since_conflict"] == 1).mean()
        st.info(f"**Possibly a restart rather than a new war.** Its last conflict paused for a single year in "
                f"{feature_year}. {share:.0%} of the onsets in the data follow a one-year pause like this one, and "
                f"the model ranks such restarts high.", icon=":material/replay:")
    if row["interstate_war"] == 1:
        st.info(f"**At war with another state in {feature_year}** ({', '.join(wars) or 'UCDP interstate conflict'}). "
                f"A war between states is not a civil conflict: the probability is the risk of a new civil conflict "
                f"on its territory, not of that war.", icon=":material/swords:")
    if row["n_features_filled"] >= 6:
        st.info(f"**Many {feature_year} figures are not published yet.** {int(row['n_features_filled'])} values were "
                f"filled with {name}'s latest published figure. Without this fill, its probability would be "
                f"{c.pct(row['p_e2_without_fill'])}.", icon=":material/hourglass_empty:")

elif row is not None:
    spells = (history["conflict_t"] != history["conflict_t"].shift()).cumsum()
    since = int(history.loc[spells == spells.iloc[-1], "year"].min())
    k1, k2, k3 = st.columns(3)
    k1.metric("In civil conflict since", since if since > history["year"].min() else f"{since} or earlier",
              border=True)
    k2.metric(f"Years in civil conflict, 1990–{feature_year}", int(history["conflict_t"].sum()), border=True)
    k3.metric("Of which civil war (1,000+ deaths)", int(history["civil_war_t"].sum()), border=True)
    war = f" It was also at war with another state ({', '.join(wars)})." if len(wars) else ""
    st.info(f"**In civil conflict in {feature_year}, so not ranked.** The model forecasts new conflicts in countries "
            f"at peace; a country already at war cannot have an onset.{war}", icon=":material/info:")
else:
    st.info(f"{name} is not an independent state in {feature_year}, so it has no forecast. Its history is below.",
            icon=":material/info:")

# Conflict timeline -------------------------------------------------------------------------------------------
st.subheader(f"Conflict history, {int(history['year'].min())}–{int(history['year'].max())}")
colors = c.status_colors()
# Each onset with its kind, from the onset review (new conflict, relapse, restart, abroad, spillover)
kinds = c.onset_review().set_index(["iso3", "onset_year"])["verdict_label"]
timeline = history.assign(onset=[f"<br>Onset: {kinds[(iso3, y)]}" if (iso3, y) in kinds.index else ""
                                 for y in history["year"]])
fig = px.bar(timeline, x="year", y=np.ones(len(timeline)), color="status", color_discrete_map=colors,
             category_orders={"status": list(colors)}, custom_data=["status", "onset"])
fig.update_traces(marker_line_width=0,
                  hovertemplate="<b>%{x}</b><br>%{customdata[0]}%{customdata[1]}<extra></extra>")
c.style(fig, 130, bargap=0.12, yaxis=dict(visible=False), xaxis=dict(title=None, showgrid=False, dtick=5))
c.chart(fig)
onsets_here = [(y, kinds[(iso3, y)]) for y in history["year"] if (iso3, y) in kinds.index]
if onsets_here:
    st.caption("Onsets: " + " · ".join(f"{y} {label.split(' (')[0].lower()}" for y, label in onsets_here)
               + ". Hover a year for details.")

# What drives the forecast ------------------------------------------------------------------------------------
ODDS_TICKS = {-2.079: "÷8", -1.386: "÷4", -0.693: "÷2", 0.0: "×1", 0.693: "×2", 1.386: "×4", 2.079: "×8"}


def contribution_chart(labels, values, hover, height: int) -> go.Figure:
    """Horizontal bars of contributions (log-odds), with the axis labelled as odds multipliers."""
    limit = max(max(abs(v) for v in values), 0.75) * 1.12
    ticks = [t for t in ODDS_TICKS if abs(t) <= limit]
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", marker_color=[pal["raises"] if v > 0 else pal["lowers"] for v in values],
        marker_cornerradius=4, customdata=hover, hovertemplate="%{y}<br>%{customdata}<extra></extra>",
    ))
    c.style(fig, height, showlegend=False, bargap=0.35,
            xaxis=dict(range=[-limit, limit], tickvals=ticks, ticktext=[ODDS_TICKS[t] for t in ticks], title=None,
                       zeroline=True, zerolinewidth=1.5),
            yaxis=dict(automargin=True, showgrid=False))
    fig.update_yaxes(tickfont_color=pal["ink"])
    return fig


if row is not None and row["status"] == "at_risk":
    st.subheader("What moves this forecast")
    st.caption("How each factor multiplies the odds of a new conflict, compared with an average country-year: red "
               "raises the risk, blue lowers it. ×2 doubles the odds. This describes the model's reasoning, not "
               "causes: related factors share their weight.")
    contrib = c.contributions()
    contrib = contrib[contrib["iso3"] == iso3]
    logit = contrib[contrib["component"] == "logit"].assign(
        value_text=lambda d: d["value_text"].str.replace("missing", "not published"))
    groups = logit.groupby("feature_group")["contribution"].sum().sort_values()
    top = logit.reindex(logit["contribution"].abs().sort_values().index).tail(8)

    left, right = st.columns(2, gap="large")
    with left:
        st.markdown("**By group of factors**")
        c.chart(contribution_chart(groups.index.tolist(), groups.tolist(),
                                   [f"Odds × {np.exp(v):.2f}" for v in groups], 330))
    with right:
        st.markdown("**The eight strongest factors**")
        c.chart(contribution_chart([f"{lbl}: {val}" for lbl, val in zip(top["label"], top["value_text"])],
                                   top["contribution"].tolist(),
                                   [f"Odds × {np.exp(v):.2f}" for v in top["contribution"]], 330))

    with st.expander("Under the hood: the two halves of the model"):
        lgbm = contrib[contrib["component"] == "lgbm_history"].sort_values("contribution")
        st.markdown(
            f"The forecast ({c.pct(row['p_e2'])}) is the average of two models. A **logistic regression** on conflict "
            f"history and about 50 structural indicators gives {c.pct(row['p_logit'])}; the charts above break it "
            f"down. **Gradient-boosted trees (LightGBM)** on conflict history alone give "
            f"{c.pct(row['p_lgbm_history'])}:"
        )
        c.chart(contribution_chart([f"{lbl}: {val}" for lbl, val in zip(lgbm["label"], lgbm["value_text"])],
                                   lgbm["contribution"].tolist(),
                                   [f"Odds × {np.exp(v):.2f}" for v in lgbm["contribution"]], 170))
        st.markdown("All factors of the logistic regression:")
        table = logit.assign(odds=np.exp(logit["contribution"]), size=logit["contribution"].abs()) \
            .sort_values("size", ascending=False)
        st.dataframe(
            table[["label", "feature_group", "value_text", "odds"]], hide_index=True, width="stretch", height=320,
            column_config={
                "label": "Factor", "feature_group": "Group", "value_text": f"Value in {feature_year}",
                "odds": st.column_config.NumberColumn("Effect on the odds", format="× %.2f",
                                                      help="Above 1 raises the risk, below 1 lowers it"),
            },
        )

# Indicators over time ----------------------------------------------------------------------------------------
INDICATORS = [
    ("wpp_youth_bulge_15_24", "Youth bulge (share aged 15–24)", ".0%"),
    ("vdem_physical_integrity", "Physical integrity rights (0–1)", ".2f"),
    ("vdem_political_corruption", "Political corruption (0–1)", ".2f"),
    ("vdem_electoral_democracy", "Electoral democracy (0–1)", ".2f"),
    ("epr_excluded_pop_share", "Excluded ethnic population (share)", ".0%"),
    ("clio_psi", "Political Stress Index (0–1)", ".2f"),
]
st.subheader(f"How {name} compares")
st.caption("Each indicator over time, against the median of all countries. Physical integrity rights fall when "
           "governments kill, torture or make opponents disappear; ethnic exclusion is carried forward after 2021.")
fig = make_subplots(rows=2, cols=3, subplot_titles=[label for _, label, _ in INDICATORS],
                    horizontal_spacing=0.06, vertical_spacing=0.16)
medians = panel.groupby("year")[[col for col, _, _ in INDICATORS]].median()
for i, (col, label, fmt) in enumerate(INDICATORS):
    r, k = divmod(i, 3)
    fig.add_scatter(x=medians.index, y=medians[col], mode="lines", name="Median of all countries",
                    line=dict(color=pal["muted"], width=1.5, dash="dot"), showlegend=i == 0, legendgroup="median",
                    hovertemplate=f"%{{x}}: %{{y:{fmt}}}<extra>Median</extra>", row=r + 1, col=k + 1)
    fig.add_scatter(x=history["year"], y=history[col], mode="lines", name=name,
                    line=dict(color=pal["series"][0], width=2.5), showlegend=i == 0, legendgroup="country",
                    hovertemplate=f"%{{x}}: %{{y:{fmt}}}<extra>{name}</extra>", row=r + 1, col=k + 1)
    fig.update_yaxes(tickformat=fmt, row=r + 1, col=k + 1)
c.style(fig, 470, hovermode="x unified", legend=dict(orientation="h", yanchor="bottom", y=1.08, x=0))
for i, annotation in enumerate(fig.layout.annotations):  # subplot titles, left-aligned on their plot
    axis = fig.layout["xaxis" if i == 0 else f"xaxis{i + 1}"]
    annotation.update(x=axis.domain[0], xanchor="left", font=dict(size=13, color=pal["ink"]))
c.chart(fig)
if history["clio_psi"].isna().all():
    st.caption("No Political Stress Index: too few of its components are published for this country.")
