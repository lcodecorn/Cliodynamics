# Pre-registration: new armed conflicts before 1990

*Written 2026-12-27, before any model is trained or scored on the years before 1990. Results are reported whatever they show. Any change to this protocol after it is committed must be dated, justified and listed in section 10, with the original analysis reported alongside. Execution notes go in a separate file, so that this one keeps its fingerprint.*

## 1. Question

Do structural indicators improve on conflict history in forecasting **new armed conflicts**: a government and an armed group fighting each other at 25 or more battle-related deaths for the first time?

**Why this target.** In the years already studied (1990–2025), conflict history anticipated almost every onset that was not a new conflict: relapses, restarts and conflicts fought abroad. New conflicts are where the two kinds of models differ:
- in the onset review, the full model put 12 of the 22 new conflicts of 2012–2025 in its yearly top 20, against 9 for conflict history alone ([reports/onset_review.md](../reports/onset_review.md));
- in notebook 09, new armed conflicts were the secondary analysis closest to a gain;
- in notebook 10 (exploratory), they were the only setting where every structural model pointed above conflict history.

All of that rests on 24 events in years that have been looked at several times. **This test uses years that no model of the project has been evaluated on.**

## 2. Why the years before 1990 are a fresh test

- **No model of the project has been trained or scored on them.** Notebooks 03–10 use the 1990–2025 panel only.
- **What has been seen:** the coverage of each source by decade ([docs/data_quality.md](data_quality.md)), the onset counts, and the onset review's verdicts ([reports/onset_review_pre1990.csv](../reports/onset_review_pre1990.csv)). The verdicts define the target; they say nothing about how any model ranks these countries.
- **The model settings were chosen in notebook 04 on 1990–2016 data, and are not changed.** That uses no outcome from the test years.

## 3. Data

- **Panel:** `MARTS.FCT_COUNTRY_YEAR_PANEL` of the **extended DuckDB build**, 1946–2025: 11,528 country-years, 180 countries ([docs/warehouse_migration.md](warehouse_migration.md)).
  - It lives in its own file, `data/warehouse/war_prediction_1946.duckdb`. It is built from `dbt/war_prediction/` with `uv run dbt build --profiles-dir profiles --target duckdb_1946 --vars '{panel_start_year: 1946, cliodynamic_exact_ties: true}'`, on one DuckDB thread so that every build is identical.
  - The default build stays the original 1990–2025 panel.
  - It includes the tie-correct cliodynamic indices (`cliodynamic_exact_ties`), which differ from the Snowflake panel used by notebooks 03–10.
  - Its content fingerprint (`cliodynamics.targets_1946.panel_fingerprint`) is fixed in section 9; notebook 11 refuses to run on any other content.
- **Coverage before 1990:**
  - Conflict history, V-Dem governance, EPR ethnic exclusion and borders are complete from 1946.
  - UN population data starts in 1950, the World Bank in 1960 (76% coverage in the 1960s), inequality data is sparse before 1980, and IMF fiscal data (hence the cliodynamic indices) starts in 1980.
  - **This test therefore measures mostly governance, demography, ethnic exclusion and early economic data against conflict history.** Missing features enter as in notebook 04: median imputation with missing-value indicators. A feature missing in every row of a training window is dropped for that window (scikit-learn's default).
- **History before 1946 is censored:** `years_since_conflict` counts from 1946 or independence. Conflict history alone is therefore weaker in the first years, which is one reason the evaluation starts in 1960.

## 4. Target

`new_armed_conflict_t1`, built by [src/cliodynamics/targets_1946.py](../src/cliodynamics/targets_1946.py), which calls the unchanged `cliodynamics.targets.add_targets` with both review files:

| Rows | Value |
|---|---|
| At risk: no civil conflict in *t*, outcome known | 1 if the review marks the onset of *t+1* as a new armed conflict (`new_armed_conflict = yes`), else 0 |
| In civil conflict in *t*, or outcome unknown | excluded (null) |

A new armed conflict is a government–group pair that reaches 25 deaths for the first time, at home, and is not a by-product of a war between states. A year where the main fighting is a relapse but a new pair also crosses the threshold counts (Iran 1979). Relapses, restarts and onsets fought abroad are 0: no new armed conflict happened.

**Counts in the evaluation years** (feature years 1960–1989): 3,557 at-risk country-years, **88 new armed conflicts**, 44 in 1960–1974 and 44 in 1975–1989. The first training window (1946–1959) has 23.

## 5. Models

The six models of notebook 04, **with the settings frozen there, no new search** (`cliodynamics.modeling`):

| Model | Settings |
|---|---|
| B0 · constant rate | training rate |
| B1 · time at peace | rate by years of peace (notebook 04's bins), prior 10 |
| B2 · conflict history | logistic regression on log years since the last conflict, conflict years since 1946 and neighbours in conflict, C = 1.0 |
| Logistic regression, all features | the three history features and 50 structural features, C = 0.1 |
| LightGBM, all features | 4 leaves, 50 minimum samples per leaf, 400 trees, learning rate 0.03, subsample 0.8, column sample 0.7, L2 1.0, seed 0 |
| **E2** · ensemble | equal-weight average of the logistic regression (all features) and LightGBM on the three history features |

## 6. Evaluation

- **Rolling origin, expanding window, inside the years before 1990.** Each feature year *Y* from 1960 to 1989 is forecast by a model trained on the at-risk rows with *t < Y*, starting in 1946. **No row from 1990 or later is used, for training or anything else.**
- **Evaluation years:** feature years 1960–1989 pooled (onsets of 1961–1990), 88 events.
- **Primary metric:** PR-AUC.
- **Primary comparison:** E2 against B2, the paired difference in PR-AUC with a 90% interval from 1,000 bootstrap resamples of whole countries (seed 0), as in notebooks 04 and 09.
- **Decision rule, fixed in advance:**
  - the 90% interval of E2 − B2 lies above 0: **structural features improve the forecast of new armed conflicts** (before 1990);
  - it lies below 0: they make it **worse**;
  - otherwise: **inconclusive**.
- **Other metrics, every model:** ROC-AUC, top-20 recall, Brier skill against B0, calibration slope.
- **Power, stated in advance.** 88 events is almost four times notebook 09's 24, so the interval should be markedly narrower than there. A difference of a few hundredths of PR-AUC may still be inside it.

## 7. Secondary analyses

Pre-registered. Each is reported with its interval; none changes the decision of section 6.

- **S1, LightGBM against B2,** on the primary target. LightGBM with all features was the strongest model on new armed conflicts in notebook 10; it is tested here rather than promoted.
- **S2, onset after real peace** (`onset_peace2_home_t1`, notebook 09's target, on these years): E2 against B2. 89 events.
- **S3, onsets possibly fought abroad excluded.** France 1961, South Africa 1966, Mauritania and Morocco 1975, flagged by the review, are set to null. 84 events.
- **S4, medium-confidence verdicts excluded:** onsets whose verdict has medium confidence (24 of the 138 before 1990) are set to null. 77 events.
- **S5, the two halves separately:** 1960–1974 and 1975–1989, 44 events each.
- **S6, every onset** (`conflict_onset_t1`, the original target): E2 against B2. 110 events.

**Not tested:** the cliodynamic indices as a separate model and the neighbour-spread features (notebook 10 found no lead for either), and any other model or target. Anything else is reported as exploratory.

## 8. What will not be done

- No hyperparameter search, feature selection, recalibration or change of model on these years.
- No change of evaluation years, target, metric, bootstrap or decision rule after the results are seen.
- **Notebook 11 is run once.** A re-run is allowed only to fix a bug unrelated to the results. It must be logged in the execution record with the reason, and the first run's results reported alongside.
- No pooling with the 1990–2025 results to reach a conclusion: those years have been seen.

## 9. Frozen inputs

Notebook 11 recomputes these fingerprints (SHA-256) before training any model, logs them in a first MLflow run, and stops if one differs:

| Input | SHA-256 |
|---|---|
| Panel content (`panel_fingerprint`, extended DuckDB build) | `76fc857dab4b2a9d9079fd0f02b49ec5bd1eb1554297905a8eccc2047effebde` |
| `reports/onset_review_pre1990.csv` | `d7f2458212e16641acc05637dcecb415e969c7c7d4c5cd4a4968027a7b60d1be` |
| `reports/onset_review.csv` | `900a1b966518e46bdf705963b44a31ea8ced821a73d28f638d265650869131bd` |
| `src/cliodynamics/targets_1946.py` | `5b84a687308dfee219ea072848328e2f35df3c74cb5b90232dc5a2337b3f209e` |
| `src/cliodynamics/targets.py` | `57b8c919f420d66dae48adad753cab5a8a28f246d598ead95ee71c2ce70c6934` |
| `src/cliodynamics/modeling.py` | `8fa15412474fe7474866f8c3399c5d23f992645d296e048665574756e10ae2d9` |

The fingerprint of this document is logged in the same run.

## 10. Changes after registration

*None so far.*

## Implementation

- **Notebook:** `11_pre1990_test.ipynb`, run once, with MLflow experiment `conflict-onset-pre1990`.
- **Implementation check first:** the shared module reproduces notebook 09's primary results, as in notebook 10.
- **Order:**
  1. fingerprints;
  2. the primary analysis and its decision;
  3. S1–S6;
  4. findings written from the outputs.
- **Execution record:** `docs/preregistration_pre1990_execution.md`.

## How to read the result

- **"Improve"** would mean that, in the Cold War era, governance, demography and ethnic exclusion foresaw new conflicts better than conflict history alone. It would not show the same for today, when IMF and inequality data exist and new conflicts are rarer.
- **"Worse"** would mean that adding these indicators to conflict history hurts the forecast of new conflicts, even with nearly four times more events.
- **"Inconclusive"** would put an upper bound on any gain: the width of the interval.
