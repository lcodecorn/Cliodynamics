# Pre-registration: civil-conflict onset after real peace, fought at home

*Written 2026-12-26, after the onset review ([reports/onset_review.md](../reports/onset_review.md)) and **before any model is trained or scored on this target**. Results are reported whatever they show. Any change to this protocol after results are seen must be dated, justified and listed in section 9, and the original analysis reported alongside.*

## 1. Question

Do structural indicators (governance, economy, demography, ethnic exclusion, inequality, public finances, cliodynamic indices) improve on conflict history in forecasting **civil conflicts that break out after real peace, on the country's own territory**?

The original target counted every UCDP onset. The review showed that 46 of its 152 onsets follow a single quiet year in the country, 9 are fought mostly abroad, and 2 are by-products of a war between states. Conflict history predicts the one-year restarts almost by construction, so including them tilts the comparison towards it. This target removes them.

## 2. Target

`onset_peace2_home_t1`, built by [src/cliodynamics/targets.py](../src/cliodynamics/targets.py) from the panel cache and [reports/onset_review.csv](../reports/onset_review.csv):

| Rows | Value |
|---|---|
| At risk: no civil conflict in *t* (`conflict_t = 0`), at least two consecutive years without civil conflict (`years_since_conflict >= 2`), outcome known | 1 if a UCDP civil conflict (types 3–4, 25+ battle-related deaths) is active in *t+1*, else 0 |
| An onset the review classes `abroad` (under half the deaths in the country, GED) or `spillover` (produced by a war between states the country fights) | excluded (null) |
| In civil conflict in *t*, only one year of peace (`years_since_conflict = 1`), or outcome unknown | excluded (null) |

**Counts** (UCDP/PRIO ACD 26.1, panel of 2026-12-02, review of 2026-12-26): 4,720 at-risk country-years and 96 onsets (2.0%):
- feature years 1990–2010: 66 onsets;
- 2011–2016: 18 onsets;
- 2017–2024: 12 onsets.

The 96 are 67 new conflicts and 29 relapses after two or more quiet years. Eight onsets are excluded: Burundi 2019, Mauritania 2010, Rwanda 2009, 2016 and 2019, and the United States 2001 (abroad); Iraq 2004 and Russia 2023 (spillover). 184 rows with a single year of peace leave the at-risk set.

**Frozen inputs.** The panel cache and the review as of this date. A verdict may be corrected only for a documented factual error (for example, after checking UCDP's conflict encyclopedia). Every correction is logged in section 9 with its effect on the results.

## 3. Features

Unchanged from notebook 04: the three conflict-history features (`log_years_since_conflict`, `n_conflict_years_since_1946`, `n_neighbors_in_conflict`) and the 50 structural features. Same preprocessing: median imputation with missing-value indicators, and scaling for the logistic regression. Conflict-history features keep UCDP's coding as published, including conflicts fought abroad: that information is available at forecast time.

## 4. Models

The six models of notebook 04, **with the settings frozen there (no new search on this target)**:

| Model | Settings |
|---|---|
| B0 · constant rate | training onset rate |
| B1 · time at peace | onset rate by years of peace, notebook 04's bins (1, 2, 3–5, 6–10, 11–20, 21+, none since 1946; the one-year bin is empty here), prior 10 |
| B2 · conflict history | logistic regression on the three history features, C = 1.0 |
| Logistic regression, all features | C = 0.1 |
| LightGBM, all features | 4 leaves, 50 minimum samples per leaf, 400 trees, learning rate 0.03, subsample 0.8, column sample 0.7, L2 1.0, seed 0 |
| **E2** · ensemble | equal-weight average of the logistic regression (all features) and LightGBM on the three history features |

## 5. Evaluation

- **Rolling origin, expanding window**, as in notebook 04: each feature year *Y* is forecast by a model trained on the at-risk rows of this target with *t < Y*.
- **Evaluation years: feature years 2011–2024 pooled** (onsets of 2012–2025; 30 onsets in 1,925 rows). Both periods were seen under the original target, so neither is a clean holdout; pooling maximises the number of events. The two periods are also reported separately.
- **Primary metric:** PR-AUC.
- **Primary comparison:** E2 against B2, the paired difference in PR-AUC with a 90% interval from 1,000 bootstrap resamples of whole countries (seed 0), as in notebook 04.
- **Secondary metrics:** ROC-AUC, top-20 recall (share of onsets in each year's 20 highest-risk countries), Brier skill score, calibration slope. Every model is reported, not only E2 and B2.
- **Decision rule, fixed in advance:**
  - the 90% interval of E2 − B2 lies above 0: **structural features improve** the forecast of onsets after real peace;
  - it lies below 0: they make it **worse**;
  - otherwise: **inconclusive**.
- **Expected power, stated in advance.** With about 30 events, differences in PR-AUC smaller than about 0.1 cannot be separated (reports/initial_audit.md, E1). An inconclusive result is the most likely outcome and would not mean "no effect".

## 6. Secondary analyses

These are pre-registered. Anything else is reported as exploratory.

- **S1, new armed conflicts:** the same models and evaluation on `new_armed_conflict_t1`. At risk: every country at peace in *t*. Target: a government–group pair reaches 25 deaths for the first time in *t+1*, at home. 83 events, 24 in 2011–2024.
- **S2, medium-confidence spillovers kept:** Iraq 2004 and Russia 2023 counted as onsets (98 events).
- **S3, interstate-like onsets excluded:** DR Congo 1996, Georgia 2008, Ukraine 2014 and Azerbaijan 2020, which UCDP codes as civil but which are closer to wars between states (92 events).
- **S4:** the 2011–2016 and 2017–2024 periods separately.

## 7. Out-of-sample checks

- The **2026 forecast** on this target: E2 and B2 trained on every year with a known outcome, applied to feature year 2025. It is stored with its date before UCDP/PRIO ACD 27.1 is released (expected mid-2027), then scored. This forecast is made before the data is published, not before the events: 2026 is almost over when it is written.
- From 2027, the same each year, as soon as the year's data allows. With about 2–3 events a year, the out-of-sample evidence accumulates slowly. It is recorded year by year and never used to change the models retroactively.

## 8. What will not be done

- No hyperparameter search, feature selection or recalibration on this target.
- No change of evaluation years, metric, bootstrap or decision rule after results are seen.
- No other target reported as confirmatory.

## 9. Changes after registration

*None so far.*

## Implementation

- **Target:** [src/cliodynamics/targets.py](../src/cliodynamics/targets.py) (`uv run python -m cliodynamics.targets` prints the counts above).
- **Evaluation:** a new notebook, `09_peace2_target.ipynb`, which reuses notebook 04's model and evaluation functions. Runs are logged to the MLflow experiment `conflict-onset-peace2`.
- **Warehouse:** when Snowflake is available again, the review becomes a dbt seed and the target a panel column; the Python module stays the reference until then.
