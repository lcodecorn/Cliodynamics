# Data leakage audit

*Part of the forensic audit of 2026-12-05 (overview: [initial_audit.md](initial_audit.md)). Reproduce the checks with the scripts in [audit_checks/](audit_checks/). Updated 2026-12-13 with the real-time-feasible backtest of notebook 08 (§1.4); the original findings are kept.*

The project states that it predicts conflict in t+1 "using only data available in t". This report tests that claim in three ways:
- **temporal:** when each input was actually available;
- **preprocessing:** whether any fitted step sees test data;
- **target:** whether any feature encodes the outcome.

## Summary

| Kind | Verdict |
|---|---|
| Target leakage (a feature encodes the t+1 outcome) | **Not found.** Every feature uses data up to year t. Targets are built with forward windows used only for the outcome. |
| Preprocessing leakage (imputation, scaling, selection, tuning on test data) | **Not found in code.** One informal exception: feature and index design was informed by notebooks 02 and 03, which looked at all years. |
| Temporal leakage: publication lag | **Confirmed.** Backtests use year-t values that were not published at the end of year t. **Update:** removing it costs the history-based models nothing (§1.4). |
| Temporal leakage: data vintage and revisions | **Confirmed.** All sources are 2025–2026 vintages, revised after the fact. UCDP revisions change onset labels inside the test and VIEWS windows. **Update:** for UCDP, training and scoring on the releases of the time does not lower skill materially (§1.4). Structural revisions remain untested. |
| Leakage through missingness | **Not supported** by the data (tested). |
| Hindsight in expert-coded or modeled sources (V-Dem, WPP, WID, EPR) | **Potential risk**, not quantifiable without archived vintages. |

---

## 1. Temporal leakage: dataset by dataset

"Earliest realistic availability" is when values for reference year t could first have been used. Where the repository or provider pages give no exact date, this is stated as uncertain. No dates were invented.

| Source (version used) | Variables | Reference year | Publication cycle | Revisions | Earliest realistic availability of year-t values | Evidence and uncertainty |
|---|---|---|---|---|---|---|
| **UCDP/PRIO ACD 26.1** | `conflict_t`, targets, conflict history, neighbors in conflict | Calendar year t | Yearly. `docs/refresh.md` says "usually around June". The internal file timestamps of releases 22.1–25.1 are 21–31 March of the following year. | Yes: retroactive additions and removals of conflict-years (quantified in §2) | **Spring to mid t+1.** Not at the end of t. In real time at the end of t, only the previous release (to t−1) plus the monthly UCDP Candidate data exist. | Release month: zip timestamps (confirmed) and docs. The exact public release day for each version was not verified. |
| **UCDP GED 26.1** (notebook 07 only) | Outcome on VIEWS's definition | Event date | Yearly with the ACD. Monthly Candidate data in between. | Yes: final GED revises Candidate events | Final: spring to mid t+1. Candidate: about 1 month after the event. | VIEWS FAQ says it uses Candidate data monthly and evaluates on final GED. |
| **V-Dem v16** | 8 governance indices (`vdem_*`), corruption in `clio_sfd` | Calendar year t | Yearly. `docs/refresh.md` says "around March". | **Yes, every version.** Expert ratings of past years are recoded, coders change, and the measurement model is re-estimated. | About March t+1 for a first estimate. The v16 values for 2017–2024 were coded in 2025–2026, after the test onsets. | Release month from repository docs. The size of revisions between versions was not measured (old versions not downloaded). |
| **World Bank WDI** (bulk 2026-11-21) | 12 economic and social indicators | Calendar year t | Continuous, several updates a year | Yes: national accounts, ILO-modeled unemployment, SIPRI military spending, enrollment | **Typically t+1 to t+2, depending on the indicator.** Some never arrive. | In this download, 2025 values are present for 0% of countries (infant mortality, tax revenue), 5% (tertiary enrollment), 88% (inflation), 94% (GDP growth). For 2024, tertiary enrollment is 47% and tax revenue 52%. (`docs/data_quality.md` §3; `audit_targets.py`) |
| **World Inequality Database** (bulk 2026-11-26) | Top 10% and top 1% income shares, bottom 50% share, top 10% wealth share | Calendar year t | Yearly bulk updates | **Yes.** Recent years are extrapolated, and many countries are imputed from regional patterns and revised later. | Uncertain. Values exist for 2025 (99%) but are WID extrapolations, not observations, and carry no flag. | `docs/sources.md`, `docs/data_quality.md`. No WID vintage history was examined. |
| **IMF WEO April 2025** | Debt, balance, revenue, expenditure (`weo_*`), the `clio_sfd` index | Calendar year t | April and October | Yes, every edition | First estimate in the April or October t+1 edition. "Actual" data comes later: `Estimates Start After` is 2022 for Albania in this edition. | One edition is used for all years. Values for 2017–2023 are 2025 revisions. 2024 values are estimates first published in April 2025, four months into forecast year 2025. |
| **UN WPP 2024** | Youth bulge, median age, growth, fertility, life expectancy, migration | Calendar year t | Every two years | **Yes, the whole series is re-estimated each revision**, including past years, using later censuses and surveys | A WPP revision published after t contains t as an estimate. Before that, only projections. | Values for 2024–2025 are projections made in 2024 (flagged `wpp_is_projection`). Estimates for 2017–2023 come from the 2024 revision. |
| **EPR Core 2021** | Ethnic exclusion (`epr_*`), excluded population share in `clio_emp` | Calendar year, coded by periods | Irregular | Yes. Periods are recoded in later versions. | Data ends in 2021 and is carried forward to 2025 (flagged) | Whether period boundaries are set with knowledge of later conflict (for example the `SELF-EXCLUSION` status) was not verified. Potential risk. |
| **COW contiguity 3.2** | Land neighbors | Year | Rare | Minimal | Borders change rarely. Carried forward after 2016 (flagged). | Low risk. |

### 1.1 Confirmed: publication-lag look-ahead (L1)

- **Mechanism.** In rolling-origin backtests, the forecast for t+1 uses the year-t value of every feature, as it appears in the 2026 download. In reality, many of these values did not exist when the forecast would have been made, at the end of t or early t+1.
- **Evidence.** The current vintage itself shows what is unavailable about 11 months after a year ends: 2025 infant mortality, tax revenue and wealth share at 0%, tertiary enrollment at 5%.
- **How the project handles it.**
  - Notebook 04 (cell 3) acknowledges that "the panel holds the latest revision of each source … real-time performance would be somewhat lower".
  - Notebook 05 handles the live forecast by filling missing 2025 values with each country's latest figure.
  - The backtests are never run under the same constraint.
- **Effect on the VIEWS comparison.** Structural models (Logit, LightGBM, E2) benefit. **B2 does not** use any structural source, and B2 also beats VIEWS. So publication lag in structural data cannot be the main explanation of the VIEWS result.
- **The same timing problem for UCDP.** ACD for year t appears in spring or mid t+1. A real-time version of B2 would need either the Candidate data for t or a forecast issued months into t+1. Notebook 07 already notes that the comparison "favors this project's models on timing". The size of that advantage is not measured.

### 1.2 Confirmed: vintage and revision effects in UCDP (L2)

Older ACD releases were compared with v26.1 on the panel's country-years (`audit_ucdp_rev.py`):

| Release (data to) | Civil-conflict country-years changed, 1990 onward | Onset labels flipped | At-risk status changed | Years since conflict changed in the last year |
|---|---|---|---|---|
| 22.1 (2021) | 10 (COL 2017, HRV 1994, IDN 2019–20, SEN 2001, TJK 2018–19, UGA 2018–19, YEM 2008) | 2 of 4,367 (TJK 2017→2018, YEM 2007→2008) | 10 | TJK 10→2, UGA 2→4, ZAF 33→32 |
| 23.1 (2022) | 10 (same, plus **RWA 2022 added later**) | 3 of 4,509 (+ **RWA 2021→2022**) | 9 | RWA 2→0, TJK 11→3 |
| 24.1 (2023) | 7 | 2 of 4,650 | 7 | TJK 12→4 |
| 25.1 (2024) | 3 | 1 of 4,791 | 3 | none |

- **Rwanda 2022** is one of the 10 ACD onsets in the VIEWS comparison, ranked 4th by E2 and 18th by VIEWS. It was **not a conflict-year in the release published in 2023**. It was added later.
- **Tajikistan 2018** is an onset of the locked test period. It was not in any release before 25.1.
- **Uganda 2018–2019** were conflict-years in 22.1 and were removed later. This changes Uganda's years since conflict at the time its 2022 onset was forecast.

Scoring the VIEWS window with the labels of the **first release covering each year** (23.1 for 2022 … 26.1 for 2025) changes one label, Rwanda 2022 from 1 to 0 (`audit_firstrelease.py`):

| Score | PR-AUC, v26.1 labels | PR-AUC, first-release labels |
|---|---|---|
| LightGBM, all structural | 0.420 | 0.346 |
| B2, conflict history | 0.292 | 0.282 |
| E2 | 0.268 | 0.231 |
| Logit, all structural | 0.259 | 0.225 |
| VIEWS, expected fatalities | 0.119 | 0.125 |

The ordering survives, but one retroactive label moves the best model by 0.07. Training also uses v26.1 history, so the models' features embed the same revisions. This could not be undone without retraining, which was out of scope.

### 1.3 Potential risks that were not quantified

- **V-Dem hindsight.**
  - V-Dem codes past years retrospectively. A coder rating Benin's or Togo's 2021 physical-integrity score in 2025 knows about the 2022 insurgency.
  - `vdem_physical_integrity` is the strongest single feature in the LightGBM SHAP analysis (notebook 04, section 6.4). That makes this the most important unquantified risk for the *structural* models.
  - **Test:** rebuild the panel with the V-Dem version available in each forecast year (v12 for 2022 … v15 for 2025) and compare.
- **WPP and WID reconstruction.** Both re-estimate past years with later information. WID extrapolates recent years and carries no estimate flag. The effect on yearly features is probably small, but unmeasured.
- **EPR coding.** Status changes such as a group becoming `SELF-EXCLUSION` or `STATE COLLAPSE` may be dated with knowledge of the conflict they accompany. This was not verified.

### 1.4 Update 2026-12-13: the real-time-feasible backtest (notebook 08)

[Notebook 08](../notebooks/08_realtime_backtest.ipynb) re-runs notebook 04's frozen models with forecasts issued in January of Y.
- **Publication lags:** structural features are lagged to their publication: the value for Y−2, or Y−3 for tertiary enrollment, tax revenue and four cliodynamic indices (`clio_emp`, `clio_psi` and their dynamic versions).
- **UCDP:** conflict history, at-risk status and training labels come from the ACD release available then. R2 also adds the UCDP Candidate events for Y−1, which is what VIEWS used.
- **Scoring:** on final and first-release labels.

Details and the full tables are in [initial_audit.md §5](initial_audit.md#5-update-2026-12-13-real-time-feasible-backtest).

| Pooled PR-AUC, 2021–2025, 11 onsets | B2 | E2 | LightGBM, all structural |
|---|---|---|---|
| R0: notebook 04's information | 0.339 | 0.279 | 0.377 |
| R1: + publication lags | 0.341 | 0.267 | 0.208 |
| R2: ACD release of the time + Candidate | 0.323 | 0.351 | 0.324 |
| R3: ACD release of the time only | 0.392 | 0.320 | 0.253 |

- **L1 (publication lag), measured.**
  - It does not inflate the history-based models: B2 is unchanged by the lags, since it uses no structural feature.
  - For structural models, the effect is unstable: LightGBM loses 0.169 (90% interval −0.351 to +0.029), and the logistic regression gains 0.039.
  - No clear inflation can be shown with 11 onsets.
- **L2 (UCDP vintage), measured.**
  - With conflict history, at-risk status and training labels from the release available at the time, B2 and E2 change by −0.06 to +0.07, with intervals that include 0. This holds on final and first-release labels.
  - The reason: the onsets that are easiest to forecast are restarts after a one-year pause, and in real time several of them still looked like ongoing conflicts. The model ranks them first either way.
- **Real-time conflict status from Candidate data is accurate.** For 2020–2024, it agrees with the first ACD release on 153 country-years in conflict, adds 4 and misses 15.
  - Candidate's placeholder conflicts (`XXX<country code>`, events not yet attributed to a conflict) must be left out. Counting them puts Mexico and Brazil in conflict.
- **What is not measured.**
  - Revisions of the structural sources (V-Dem, WDI, WEO, WID, WPP, EPR): no past vintages are in the project.
  - The V-Dem hindsight risk of §1.3 is therefore still open.

---

## 2. Preprocessing leakage

| Check | Result | Evidence |
|---|---|---|
| Imputation fitted on all data | **No.** `SimpleImputer` sits inside a scikit-learn pipeline that is cloned and fitted on the training rows of each fold. | Notebook 04 cells 7, 11, 22 (`sklearn_model`, `logit_model`); notebook 06 cell 7 |
| Normalization uses test rows | **No.** `StandardScaler` is in the same per-fold pipeline. | Same |
| Feature selection uses test labels | **No automatic selection.** Feature groups are fixed lists. But notebooks 02 and 03 computed univariate AUCs and a 2011–2024 split before the groups and index components were fixed, and notebook 04 acknowledges that "the test years are not perfectly untouched". | Notebook 03 cells 4, 8; notebook 04 cell 3 |
| PCA before splitting | Not used | — |
| Target encoding | B1's onset rates by peace spell are computed from training rows only, with smoothing. | Notebook 04 cell 11 |
| Hyperparameters tuned on test rows | **No.** `C` and the LightGBM grid were chosen on validation 2011–2016 only. The test was run once with frozen settings. MLflow holds a single test batch for the one-year target. | Notebook 04 cells 24, 33, 61; MLflow |
| Thresholds tuned on test labels | **No thresholds.** Top-20 is fixed in advance. | — |
| Recalibration | Fitted only on out-of-sample forecasts of earlier years, and not used in the end. | Notebook 04 cell 51 |
| Rolling statistics include the future | **No.** Dynamic indices use `rows between 5 preceding and 1 preceding` by `iso3` ([int_cliodynamic_indices_dynamic.sql:24](../dbt/war_prediction/models/intermediate/int_cliodynamic_indices_dynamic.sql#L24)). The spine has no gaps (verified), so row windows equal year windows. | `audit_targets.py`: 0 gaps |
| Cross-sectional percentile ranks | Ranks (`cume_dist`) are computed **within year across countries**. They use other countries' same-year features, never labels or later years ([cliodynamic_index.sql:16](../dbt/war_prediction/macros/cliodynamic_index.sql#L16)). Not leakage. The ranked population changes by year, which is a validity issue (see [target_audit.md](target_audit.md) §6). | dbt |
| Early stopping on test data | Not used. A fixed number of trees. | Notebook 04 cell 33 |
| Five-year horizon | Training rows satisfy `year <= Y − 5`, so every training window is closed by the forecast year ([notebook 06](../notebooks/06_five_year_horizon.ipynb), `rolling_forecast`, with an assert). Correct. | Notebook 06 cell 7 |

---

## 3. Target leakage

| Check | Result |
|---|---|
| Conflict history | `last_conflict_year` uses `c.year <= s.year` ([int_conflict_history.sql:28](../dbt/war_prediction/models/intermediate/int_conflict_history.sql#L28)). No future years. |
| Neighbors in conflict | Uses neighbors' `civil_conflict` in the **same year t**. |
| Same-year conflict variables | `civil_war_t`, `n_civil_conflicts_t` and `interstate_conflict_t` are not in any model's feature list. `interstate_conflict_t` is used only to flag rows in notebook 07. |
| Target construction | `lead(conflict_t)` over `iso3` ([fct_country_year_panel.sql:179-183](../dbt/war_prediction/models/marts/fct_country_year_panel.sql#L179-L183)). Reproduced exactly from `conflict_t`, with 0 mismatches. No gaps or duplicate country-years. |
| Five-year target | A forward window of 5 rows, null when incomplete. Reproduced exactly. |
| Flags (`wpp_is_projection` and others) | Not used as features (decision recorded in notebook 04, cell 21). |
| Missingness indicators | Included as features. Tested whether values becoming missing in year t anticipate an onset in t+1, for example statistics never compiled because of a conflict. Onset rows are *not* more often newly missing: 0–14 of 151 vs 0–253 of 4,641, all Fisher p ≥ 0.07. Higher overall missingness among onset rows is persistent and country-level, not a sign of look-ahead. **Not supported.** (`audit_missing.py`) |
| UCDP revisions of labels | Confirmed (§1.2). This is a label-validity and vintage issue, not a feature encoding the outcome. |

---

## 4. Live forecast: train/serve mismatch (related)

This does not affect the backtests, but it affects the 2026 forecast that the app and notebook 07 present.
- The models were trained on rows with complete, revised data.
- Notebook 05 fills unpublished 2025 values with each country's latest figure from 2022–2024. Values still missing after the fill (for example Ukraine's unemployment) activate missing indicators worth about +0.55 log-odds each.
- The fill raises the mean probability from 0.017 to 0.025, while leaving the ranking almost unchanged (rank correlation 0.985).
- The live forecasts are therefore produced by a different data process from the one validated in the backtest.

---

## 5. Recommended corrections

1. **A real-time-feasible backtest.** **Update:** done in notebook 08 for publication lags and UCDP vintages (§1.4). The structural vintages are still missing.
   - For each forecast year Y, build the feature matrix as it would have looked at the forecast date: each source lagged by its publication delay (for example WDI, WID and WEO at t−1 or t−2), or taken from the archived vintage.
   - Use the ACD release available then for history and at-risk status, or GED Candidate-based history if the forecast is issued in January.
   - Train the same way, so training and forecasting see the same information.
2. **Score twice:** on first-release labels (the real-time view) and on final labels (the truth as now known). Report both. **Update:** done in notebook 08.
3. **Archive the source vintages actually used** (file hashes in `sources.md`), so the panel can be rebuilt.
4. **V-Dem vintage test** for the structural models (§1.3).
5. **Drop missing-value indicators, or define them from the real-time vintage,** so that missingness means "not yet published" consistently in training and forecasting.
