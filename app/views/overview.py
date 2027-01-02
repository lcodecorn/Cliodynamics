"""Landing page: the forecast for next year, in one map and one ranked list, and the project's findings."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import common as c

pal = c.colors()
fc = c.forecast()
at_risk = fc[fc["status"] == "at_risk"].sort_values("rank_e2")
in_conflict = fc[fc["status"] == "in_conflict"]
feature_year, forecast_year = int(fc["feature_year"].iloc[0]), int(fc["forecast_year"].iloc[0])
n_ranked = len(at_risk)

backtest = c.backtest()
test_onsets = backtest[backtest["onset_next_year"] == 1]
caught = int((test_onsets["rank_e2"] <= 20).sum())
first_test, last_test = int(backtest["year"].min()) + 1, int(backtest["year"].max()) + 1
panel = c.panel()
recent = panel[panel["year"].between(feature_year - 4, feature_year)].groupby("year")["onset_this_year"].sum()

# Hero ------------------------------------------------------------------------------------------------------
st.html(f'<p class="kicker">Civil conflict outlook · {forecast_year}</p>')
st.title(f"Where could a new civil conflict break out in {forecast_year}?")
st.html(
    f'<p class="lede">The {n_ranked} countries at peace in {feature_year}, ranked by their risk of a new civil armed '
    f"conflict in {forecast_year}: fighting between a government and an organised group that kills at least 25 "
    f"people in a year. The model learns from 35 years of conflict, political, economic and demographic data.</p>"
)

k1, k2, k3 = st.columns(3)
k1.metric("Countries ranked", n_ranked, border=True,
          help=f"Every independent state without a civil conflict in {feature_year}. The {len(in_conflict)} countries "
               f"already in one cannot have a new onset, so they are not ranked.")
k2.metric(f"New conflicts expected in {forecast_year}", f"{at_risk['p_e2'].sum():.1f}", border=True,
          help=f"The sum of all probabilities. There were {int(recent.min())} to {int(recent.max())} a year in "
               f"{feature_year - 4}–{feature_year}. Past forecasts ran high in quiet years, so read this as an upper "
               f"estimate.")
k3.metric("Recent onsets flagged a year ahead", f"{caught} of {len(test_onsets)}", border=True,
          help=f"Onsets of {first_test}–{last_test} that were in the model's top 20 the year before. These years "
               f"were held out: never used to train or tune the model.")

# Map -------------------------------------------------------------------------------------------------------
st.subheader(f"Risk of a new civil conflict in {forecast_year}")
NOT_FORECAST = f"In civil conflict in {feature_year} (not ranked)"
wars = c.interstate()
wars = wars[wars["year"] == feature_year].set_index("iso3")["interstate_conflicts"]


def hover(row) -> str:
    war = f"<br>At war with another state ({wars.get(row.iso3, '')}):<br>the risk shown is of a new civil conflict" \
        if row.interstate_war == 1 else ""
    if row.status == "in_conflict":
        return f"In civil conflict in {feature_year}: not ranked{war}"
    return f"{c.pct(row.p_e2)} chance of a new civil conflict<br>Ranked {c.ordinal(row.rank_e2)} of {n_ranked}{war}"


shown = fc.assign(
    band=lambda d: pd.cut(d["p_e2"], c.RISK_BINS, labels=c.RISK_LABELS, right=False).astype(str)
    .where(d["status"] == "at_risk", NOT_FORECAST),
    text=lambda d: [hover(r) for r in d.itertuples()],
)
order = [*c.RISK_LABELS, NOT_FORECAST]
fig = px.choropleth(
    shown, locations="iso3", color="band", category_orders={"band": order},
    color_discrete_map={**dict(zip(c.RISK_LABELS, pal["risk"])), NOT_FORECAST: pal["not_forecast"]},
    custom_data=["country_name", "text"],
)
fig.update_traces(hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>")
c.chart(c.world_map(fig, 480))
low = int((at_risk["p_e2"] < 0.02).sum())
st.caption(f"Most countries are at very low risk: {low} of {n_ranked} are under 2%. Countries outlined but not "
           f"filled are not independent states in the dataset.")

# Watch list ------------------------------------------------------------------------------------------------
left, right = st.columns([3, 2], gap="large")
with left:
    st.subheader("Watch list")
    n = st.segmented_control("Countries shown", [10, 20, 30], default=20, format_func=lambda v: f"Top {v}",
                             label_visibility="collapsed", required=True)
    top = at_risk.head(n)
    labels = [f"{int(r.rank_e2)}. {r.country_name}{' *' if r.interstate_war == 1 else ''}" for r in top.itertuples()]
    fig = go.Figure()
    xs, ys = [], []
    for label, a, b in zip(labels, top["p_b2"], top["p_e2"]):
        xs += [a * 100, b * 100, None]
        ys += [label, label, None]
    fig.add_scatter(x=xs, y=ys, mode="lines", line=dict(color=pal["grid"], width=3), hoverinfo="skip",
                    showlegend=False)
    custom = top[["iso3", "country_name"]].assign(e2=top["p_e2"] * 100, b2=top["p_b2"] * 100,
                                                  rb2=top["rank_b2"]).to_numpy()
    fig.add_scatter(
        x=top["p_b2"] * 100, y=labels, mode="markers", name="Conflict history alone",
        marker=dict(symbol="circle-open", size=9, color=pal["reference"], line=dict(width=2)), customdata=custom,
        hovertemplate="<b>%{customdata[1]}</b><br>Conflict history alone: %{x:.1f}% "
                      "(ranked %{customdata[4]:.0f})<extra></extra>",
    )
    fig.add_scatter(
        x=top["p_e2"] * 100, y=labels, mode="markers", name="Full model",
        marker=dict(size=12, color=pal["accent"], line=dict(color=pal["surface"], width=2)), customdata=custom,
        hovertemplate="<b>%{customdata[1]}</b><br>Full model: %{x:.1f}%<extra>Click to open the profile</extra>",
    )
    c.style(fig, 28 * n + 70, xaxis=dict(ticksuffix="%", rangemode="tozero", title=None),
            yaxis=dict(autorange="reversed", title=None, showgrid=False, tickfont=dict(size=13)),
            hovermode="closest")
    fig.update_yaxes(tickfont_color=pal["ink"])
    event = c.chart(fig, on_select="rerun", selection_mode="points", key="watch_list")
    if event and event.selection and event.selection.points:
        c.open_country(event.selection.points[0]["customdata"][0])
    st.caption("Probability of a new civil conflict. * At war with another state: the risk shown is of a new civil "
               "conflict, not of that war. Click a country to open its profile.")

with right:
    st.subheader("Where the structural data matters")
    st.write("The full model adds about 50 political, economic and demographic indicators to conflict history. "
             "For most countries it barely moves the ranking. These are where it moves it most:")
    candidates = at_risk[(at_risk["rank_e2"] <= 30) | (at_risk["rank_b2"] <= 30)].assign(
        shift=lambda d: d["rank_b2"] - d["rank_e2"])
    for title, rows in (("Ranked higher with structural data", candidates.nlargest(3, "shift")),
                        ("Ranked lower with structural data", candidates.nsmallest(3, "shift"))):
        with st.container(border=True):
            st.markdown(f"**{title}**")
            for r in rows.itertuples():
                st.markdown(f"{r.country_name}: **{c.ordinal(r.rank_e2)}** · {c.ordinal(r.rank_b2)} on history alone")
    with st.container(border=True):
        st.markdown("**How to read it**")
        st.markdown("Trust the order more than the exact percentages. Most onsets are conflicts coming back in "
                    "countries that fought recently; a new armed group, or a war after a long peace, remains very hard "
                    "to foresee.")

# Findings --------------------------------------------------------------------------------------------------
st.subheader("What the project found")
m = c.metrics().set_index(["horizon", "stage", "model"])
b2_recall = m.loc[(1, "test", "b2"), "recall_top20"]
psi_auc, _ = c.solo_auc("clio_psi")
youth_auc, _ = c.solo_auc("wpp_youth_bulge_15_24")
review = c.onset_review()
recent = review[review["onset_year"] >= 1991]
not_new = (recent["verdict"] != "new").mean()
not_new_test = (recent.loc[recent["onset_year"] >= first_test, "verdict"] != "new").mean()
pre = c.retests().query("study == 'pre1990'").set_index(["analysis", "model"])
comparisons = [("primary", "e2"), ("primary", "lgbm")] + [(a, "e2") for a in
               ("S2", "S3", "S4", "S5 1960–1974", "S5 1975–1989", "S6")]
positive = sum(pre.loc[k, "vs_b2"] > 0 for k in comparisons)
main = pre.loc[("primary", "e2")]

row1, row2 = st.columns(2), st.columns(2)
with row1[0].container(border=True, height="stretch"):
    st.html(f'<div class="finding-number">{b2_recall:.0%}</div>')
    st.markdown(f"**Past violence is the strongest signal.** Three conflict-history variables alone put "
                f"{b2_recall:.0%} of the {first_test}–{last_test} onsets in each year's top 20.")
with row1[1].container(border=True, height="stretch"):
    st.html(f'<div class="finding-number">{not_new:.0%}</div>')
    st.markdown(f"**Most onsets are not new conflicts.** Since 1991, {not_new:.0%} of onsets are the same armed group "
                f"coming back, fighting coded to a country but located abroad, or side effects of wars between "
                f"states ({not_new_test:.0%} in {first_test}–{last_test}). Conflict history anticipates almost all of "
                f"them.")
with row2[0].container(border=True, height="stretch"):
    st.html(f'<div class="finding-number">{positive} of {len(comparisons)}</div>')
    st.markdown(f"**On new conflicts, structural data points up, not yet proven.** In a pre-registered test on "
                f"{int(main['onsets'])} new armed conflicts of 1960–1989, every comparison favoured the models with "
                f"structural indicators, but the main one stayed inconclusive ({main['vs_b2']:+.3f}, interval "
                f"{main['vs_b2_lo']:+.3f} to {main['vs_b2_hi']:+.3f}).")
with row2[1].container(border=True, height="stretch"):
    st.html(f'<div class="finding-number">{psi_auc:.2f} vs {youth_auc:.2f}</div>')
    st.markdown("**The stress index is weaker than its parts.** Turchin's Political Stress Index ranks onsets less "
                "well than one of its own components, the youth bulge (ROC-AUC, 0.5 = chance).")
st.page_link("views/track_record.py", label="See the full track record", icon=":material/arrow_forward:")
