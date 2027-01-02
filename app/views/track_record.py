"""Track record and method: how the models did on years they had never seen, and how the project was built.

Numbers come from the evaluation record (MLflow, exported to the snapshot) where the app has the data, and
from the write-up (docs/write_up.md, section 9) for the VIEWS comparison and the real-time backtest.
"""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import common as c

pal = c.colors()
m = c.metrics().set_index(["horizon", "stage", "model"])
backtest = c.backtest()
review = c.onset_review()
# Test-period onsets with their verdict; conflicts coming back first, then new conflicts
onsets = backtest[backtest["onset_next_year"] == 1].assign(outcome_year=lambda d: d["year"] + 1) \
    .merge(review, left_on=["iso3", "outcome_year"], right_on=["iso3", "onset_year"], how="left", validate="one_to_one")
assert onsets["verdict"].notna().all(), "a test-period onset has no verdict in the onset review"
onsets["is_new"] = onsets["verdict"] == "new"
onsets = onsets.sort_values(["is_new", "outcome_year", "rank_e2"]).reset_index(drop=True)
at_peace = backtest.groupby("year").size()
first_test, last_test = int(onsets["outcome_year"].min()), int(onsets["outcome_year"].max())
n_onsets = len(onsets)
caught_e2, caught_b2 = int((onsets["rank_e2"] <= 20).sum()), int((onsets["rank_b2"] <= 20).sum())
chance = n_onsets / len(backtest)

st.html('<p class="kicker">Track record & method</p>')
st.title("How well does it work?")
st.html(f'<p class="lede">Every model was scored on years it had never seen. Each year was forecast by a model '
        f"retrained only on the years before it, and the final test period ({first_test}–{last_test}) stayed "
        f"locked until the models were chosen. It was then evaluated once.</p>")

k1, k2, k3 = st.columns(3)
k1.metric(f"Civil-conflict onsets, {first_test}–{last_test}", n_onsets, border=True,
          help="Onsets in countries at peace the year before: the test period's events.")
k2.metric("Flagged in the top 20 a year ahead", f"{caught_e2} of {n_onsets}", border=True,
          help=f"With the full model used for the forecast. Conflict history alone: {caught_b2} of {n_onsets}.")
k3.metric("Best precision-recall score", f"{m.loc[(1, 'test', 'b2'), 'pr_auc']:.2f}", border=True,
          help=f"Conflict history alone (PR-AUC). Random guessing scores {chance:.2f}, the share of country-years "
               f"with an onset; 1 would be perfect.")

# Each onset, and where it ranked ------------------------------------------------------------------------------
st.subheader("Where each onset ranked the year before")
labels = [f"{r.country_name} {r.outcome_year}" for r in onsets.itertuples()]
fig = go.Figure()
fig.add_vrect(x0=0.8, x1=20.5, fillcolor=pal["band"], line_width=0, layer="below")
fig.add_annotation(x=np.log10(20.5), y=1, yref="paper", text="Top 20", showarrow=False, xanchor="right",
                   yanchor="bottom", font=dict(color=pal["muted"], size=12))
xs, ys = [], []
for label, a, b in zip(labels, onsets["rank_b2"], onsets["rank_e2"]):
    xs += [a, b, None]
    ys += [label, label, None]
fig.add_scatter(x=xs, y=ys, mode="lines", line=dict(color=pal["grid"], width=3), hoverinfo="skip", showlegend=False)
custom = onsets[["country_name", "outcome_year", "rank_e2", "rank_b2"]].assign(n=onsets["year"].map(at_peace),
                                                                             kind=onsets["verdict_label"])
fig.add_scatter(x=onsets["rank_b2"], y=labels, mode="markers", name="Conflict history alone",
                marker=dict(symbol="circle-open", size=9, color=pal["reference"], line=dict(width=2)),
                customdata=custom.to_numpy(),
                hovertemplate="<b>%{customdata[0]}, %{customdata[1]}</b> · %{customdata[5]}<br>Conflict history alone: "
                              "ranked %{customdata[3]:.0f} of %{customdata[4]}<extra></extra>")
fig.add_scatter(x=onsets["rank_e2"], y=labels, mode="markers", name="Full model",
                marker=dict(size=11, color=pal["accent"], line=dict(color=pal["surface"], width=2)),
                customdata=custom.to_numpy(),
                hovertemplate="<b>%{customdata[0]}, %{customdata[1]}</b> · %{customdata[5]}<br>Full model: ranked "
                              "%{customdata[2]:.0f} of %{customdata[4]} countries at peace<extra></extra>")
c.style(fig, 24 * n_onsets + 80, hovermode="closest",
        xaxis=dict(type="log", range=[np.log10(0.8), np.log10(160)], tickvals=[1, 2, 5, 10, 20, 50, 100, 150],
                   title="Rank among countries at peace the year before (1 = highest risk)"),
        yaxis=dict(autorange="reversed", showgrid=False, title=None))
n_back = int((~onsets["is_new"]).sum())
fig.add_hline(y=n_back - 0.5, line_width=1, line_dash="dot", line_color=pal["muted"])
for y0, text in [(0, f"Conflicts coming back ({n_back})"), (n_back, f"New conflicts ({n_onsets - n_back})")]:
    fig.add_annotation(x=np.log10(150), y=labels[y0], text=text, showarrow=False, xanchor="right", yanchor="middle",
                       font=dict(color=pal["muted"], size=12))
fig.update_yaxes(tickfont_color=pal["ink"])
c.chart(fig)
back, new = onsets[~onsets["is_new"]], onsets[onsets["is_new"]]
missed = onsets[(onsets["rank_e2"] > 20) & (onsets["rank_b2"] > 20)]
st.caption(
    f"Each onset is classified by the onset review: an armed group fighting the government for the first time "
    f"(new), the same group back after a pause, fighting coded to the country but located abroad, or a side effect of "
    f"a war between states. **All {len(back)} onsets that were not new conflicts were in both models' top 20.** "
    f"Of the {len(new)} new conflicts, the full model had {int((new['rank_e2'] <= 20).sum())} in its top 20 and "
    f"conflict history alone {int((new['rank_b2'] <= 20).sum())}. Missed by both: "
    f"{', '.join(f'{r.country_name} {r.outcome_year}' for r in missed.itertuples())}, all new conflicts.")

# Does structural data help? ----------------------------------------------------------------------------------
st.subheader("Do structural indicators improve on conflict history?")
SETTINGS = [(1, "validation", "1 year ahead · validation"), (1, "test", "1 year ahead · test"),
            (5, "validation", "5 years ahead · validation"), (5, "test", "5 years ahead · test")]
SERIES = [("e2", "Full model (used for the forecast)", -0.13), ("logit", "Logistic regression, all indicators", 0.13)]
fig = go.Figure()
fig.add_vline(x=0, line_width=1.5, line_color=pal["muted"])
for (key, name, offset), color in zip(SERIES, pal["series"]):
    rows = [m.loc[(h, s, key)] for h, s, _ in SETTINGS]
    gain = [r["vs_b2"] for r in rows]
    fig.add_scatter(
        x=gain, y=[i + offset for i in range(len(SETTINGS))], mode="markers", name=name,
        marker=dict(size=11, color=color, line=dict(color=pal["surface"], width=2)),
        error_x=dict(type="data", symmetric=False, array=[r["vs_b2_hi"] - r["vs_b2"] for r in rows],
                     arrayminus=[r["vs_b2"] - r["vs_b2_lo"] for r in rows], color=color, thickness=2, width=0),
        customdata=np.array([[label, r["vs_b2_lo"], r["vs_b2_hi"]] for (_, _, label), r in zip(SETTINGS, rows)],
                            dtype=object),
        hovertemplate="<b>%{customdata[0]}</b><br>" + name + ": %{x:+.3f}<br>90% interval %{customdata[1]:+.3f} to "
                      "%{customdata[2]:+.3f}<extra></extra>",
    )
c.style(fig, 300, hovermode="closest",
        xaxis=dict(title="Change in precision-recall score versus conflict history alone", zeroline=False,
                   tickformat="+.2f"),
        yaxis=dict(tickvals=list(range(len(SETTINGS))), ticktext=[label for _, _, label in SETTINGS],
                   autorange="reversed", showgrid=False, zeroline=False, title=None))
fig.add_annotation(x=0, y=-0.6, text="Conflict history alone", showarrow=False, xanchor="left", xshift=6,
                   font=dict(color=pal["muted"], size=12))
fig.update_yaxes(tickfont_color=pal["ink"])
c.chart(fig)
crosses = all(m.loc[(h, s, k), "vs_b2_lo"] < 0 < m.loc[(h, s, k), "vs_b2_hi"]
              for h, s, _ in SETTINGS for k, _, _ in SERIES)
st.caption("Each dot is the gain over conflict history alone, with its 90% interval from resampling whole "
           "countries. " + ("Every interval crosses zero, and the sign flips between periods: " if crosses else "")
           + "structural data looked helpful one year ahead on the validation years, then not on the test, and the "
             "reverse five years ahead. Structural pressures carry real information, but it largely duplicates "
             "what past violence already says.")

with st.expander("All models, one year ahead"):
    MODELS = [("b2", "Conflict history alone (3 variables)"), ("e2", "Full model, used for the forecast"),
              ("lgbm", "Gradient-boosted trees, all indicators"), ("logit", "Logistic regression, all indicators"),
              ("b1", "Time at peace only"), ("b0", "Same rate for every country")]
    table = pd.DataFrame([{
        "Model": label,
        "Validation": m.loc[(1, "validation", key), "pr_auc"],
        "Test": m.loc[(1, "test", key), "pr_auc"],
        "Test, 90% interval": f"{m.loc[(1, 'test', key), 'pr_auc_lo']:.2f}–{m.loc[(1, 'test', key), 'pr_auc_hi']:.2f}",
        "Ranking (ROC-AUC)": m.loc[(1, "test", key), "roc_auc"],
        "Onsets in top 20": m.loc[(1, "test", key), "recall_top20"] * 100,
    } for key, label in MODELS])
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        "Validation": st.column_config.NumberColumn(
            "PR-AUC, validation", format="%.2f",
            help="Onsets of 2012–2017, used to compare models and choose settings"),
        "Test": st.column_config.NumberColumn("PR-AUC, test", format="%.2f",
                                              help=f"Onsets of {first_test}–{last_test}, evaluated once"),
        "Ranking (ROC-AUC)": st.column_config.NumberColumn(format="%.2f", help="Test period. 0.5 = chance"),
        "Onsets in top 20": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100,
                                                            help="Test period"),
    })
    st.caption("PR-AUC (precision-recall) rewards putting the few real onsets at the very top of the list: it is "
               "the main score for rare events. ROC-AUC measures the ranking as a whole. Accuracy is meaningless "
               "here: predicting \"no conflict\" everywhere would be 98% accurate.")

# What the onsets are -----------------------------------------------------------------------------------------
st.subheader("New conflicts are a shrinking share of onsets")
decades = review.assign(decade=review["onset_year"] // 10 * 10).groupby("decade")["verdict"].agg(
    onsets="size", new=lambda v: int((v == "new").sum()))
decades["share"] = decades["new"] / decades["onsets"]
decades["label"] = [f"{d}s" if d > 1940 else "1947–49" for d in decades.index]
decades.loc[decades.index.max(), "label"] = f"{decades.index.max()}–{int(review['onset_year'].max()) % 100:02d}"
fig = go.Figure(go.Bar(
    x=decades["label"], y=decades["share"] * 100, marker_color=pal["accent"], marker_cornerradius=3,
    customdata=decades[["new", "onsets"]].to_numpy(),
    hovertemplate="%{x}: %{y:.0f}% new conflicts<br>%{customdata[0]} of %{customdata[1]} onsets<extra></extra>",
))
c.style(fig, 280, showlegend=False, bargap=0.3, yaxis=dict(ticksuffix="%", range=[0, 100], title=None),
        xaxis=dict(title=None, showgrid=False))
c.chart(fig)
st.caption(f"Share of civil-conflict onsets that are new armed conflicts, by decade of the onset "
           f"({len(review)} onsets, {int(review['onset_year'].min())}–{int(review['onset_year'].max())}). The rest are "
           "the same conflicts coming back, fighting located abroad, or side effects of wars between states. Part of "
           "the early share comes from decolonisation and from UCDP's history starting in 1946; the fall since 1990 is "
           "what matters: conflict history predicts most onsets today because most are conflicts coming back.")

# The two pre-registered re-tests ---------------------------------------------------------------------------------
st.subheader("Two pre-registered re-tests")
rt = c.retests().set_index(["study", "analysis", "model"])
RETEST_ROWS = [
    ("peace2", "primary", "e2", "2011–2024 · onset after real peace · full model", True),
    ("peace2", "S1", "e2", "2011–2024 · new armed conflicts · full model", False),
    ("pre1990", "primary", "e2", "1960–1989 · new armed conflicts · full model", True),
    ("pre1990", "primary", "lgbm", "1960–1989 · new armed conflicts · LightGBM", False),
]
fig = go.Figure()
fig.add_vline(x=0, line_width=1.5, line_color=pal["muted"])
for i, (study, analysis, model, label, is_primary) in enumerate(RETEST_ROWS):
    r = rt.loc[(study, analysis, model)]
    color = pal["accent"] if is_primary else pal["reference"]
    fig.add_scatter(
        x=[r["vs_b2"]], y=[i], mode="markers", showlegend=False,
        marker=dict(size=12 if is_primary else 9, color=color, symbol="circle" if is_primary else "circle-open",
                    line=dict(width=2, color=color)),
        error_x=dict(type="data", symmetric=False, array=[r["vs_b2_hi"] - r["vs_b2"]],
                     arrayminus=[r["vs_b2"] - r["vs_b2_lo"]], color=color, thickness=2, width=0),
        hovertemplate=f"<b>{label}</b><br>{int(r['onsets'])} events · "
                      f"{'primary test' if is_primary else 'pre-registered secondary'}<br>"
                      f"Gain over conflict history: {r['vs_b2']:+.3f}<br>90% interval {r['vs_b2_lo']:+.3f} to "
                      f"{r['vs_b2_hi']:+.3f}<extra></extra>")
c.style(fig, 250, hovermode="closest",
        xaxis=dict(title="Change in precision-recall score versus conflict history alone", zeroline=False,
                   tickformat="+.2f"),
        yaxis=dict(tickvals=list(range(len(RETEST_ROWS))),
                   ticktext=[f"{lbl} ({int(rt.loc[(s, a, mo), 'onsets'])})" for s, a, mo, lbl, _ in RETEST_ROWS],
                   autorange="reversed", showgrid=False, title=None))
fig.update_yaxes(tickfont_color=pal["ink"])
c.chart(fig)
pre = rt.loc[("pre1990", "primary", "e2")]
st.markdown(
    "The review suggested sharper questions, so two tests were **pre-registered**: target, models, years and decision "
    "rule committed before any model was run, then **run once**. Filled dots are the primary tests, open dots "
    "pre-registered secondary analyses.\n"
    f"- **2011–2024, onsets after at least two years of peace, fought at home:** inconclusive. No gain shows once the "
    f"easy restarts are removed. [Protocol]({c.REPO}/blob/main/docs/preregistration_peace2.md)\n"
    f"- **1960–1989, new armed conflicts, on years no model had seen:** inconclusive, narrowly "
    f"({pre['vs_b2']:+.3f}, interval {pre['vs_b2_lo']:+.3f} to {pre['vs_b2_hi']:+.3f}). Every comparison favoured "
    f"the models with structural indicators, and LightGBM's interval is above zero. But new conflicts stay close to "
    f"unforecastable: the best score is under three times random. "
    f"[Protocol]({c.REPO}/blob/main/docs/preregistration_pre1990.md)"
)

# VIEWS and stress tests --------------------------------------------------------------------------------------
left, right = st.columns(2, gap="large")
with left:
    st.subheader("Compared with VIEWS")
    st.markdown(
        "[VIEWS](https://viewsforecasting.org) (Uppsala University and PRIO) is the reference system for "
        "forecasting political violence. On one narrow task, **spotting new civil conflicts in 2022–2025 among "
        "countries at peace**, this project's models rank the onsets higher:\n"
        "- on this project's definition: precision-recall 0.26–0.42, against 0.12 for VIEWS (0.25 when VIEWS is "
        "scored year by year);\n"
        "- on VIEWS's own event data (UCDP GED): 0.18–0.24, against 0.08;\n"
        "- using only the data published at the time, as VIEWS did: 0.41 for the full model."
    )
    with st.container(border=True):
        st.markdown(
            "**Suggestive, not conclusive.** It rests on 10–11 onsets. A simple rule, ranking countries by last "
            "year's deaths, also beats VIEWS here with final data. And VIEWS is built for another job: forecasting "
            f"fatalities, most of them in ongoing wars. This says nothing about VIEWS overall. "
            f"[Comparability audit]({c.VIEWS_AUDIT})"
        )
with right:
    st.subheader("Stress-tested")
    st.markdown(
        f"- **No peeking at the future.** A forensic audit found no feature that encodes the outcome, and no "
        f"preprocessing step that sees test data. [Audit]({c.AUDIT})\n"
        "- **Real-time replay.** Re-run with only the data published when each forecast would have been made, the "
        "conflict-history models lose no skill.\n"
        "- **Known limits.** Only about half of the onsets since 1991 are new conflicts, so much of the skill is "
        "anticipating conflicts that come back. Conflicts are coded to the contested government, not to where the "
        "fighting happens. Annual data cannot see coups or contested elections. And a few dozen events cannot "
        "separate models that differ by less than a few hundredths."
    )

st.info("**Next check: scoring 2026.** When UCDP publishes its 2026 data (version 27.1, expected mid-2027), this "
        "forecast, the one on onsets after real peace (stored before the data's release), and VIEWS's will be scored "
        "on events none had seen.", icon=":material/event_upcoming:")

# Method ------------------------------------------------------------------------------------------------------
st.subheader("How it's built")
steps = [
    ("Data", "Nine international datasets, loaded into Snowflake or a local DuckDB file and harmonised with dbt "
             "into one panel: 176 states, 1990–2025 (an optional build goes back to 1946), tested at every layer."),
    ("Features", "About 60 per country-year: conflict history, neighbours, governance, economy, demography, "
                 "ethnic exclusion, inequality, public finances, and cliodynamic indices."),
    ("Models", "Baselines, logistic regression, LightGBM and ensembles, compared year by year with time-aware "
               "validation and a locked test. Every run tracked in MLflow."),
    ("Theory", "Peter Turchin's structural-demographic theory: mass mobilization, elite competition and state "
               "fiscal distress, combined into a Political Stress Index."),
]
for col, (title, text) in zip(st.columns(4), steps):
    with col.container(border=True, height="stretch"):
        st.markdown(f"**{title}**")
        st.caption(text)
st.markdown(f"Python · Snowflake · dbt · scikit-learn · LightGBM · SHAP · MLflow · Streamlit. "
            f"[Read the write-up]({c.WRITE_UP}) · [Browse the code]({c.REPO})")
