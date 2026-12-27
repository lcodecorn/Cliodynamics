# Forensic audit of the Cliodynamics project: overview

*Audit date: 2026-12-05. State audited: commit `52c24f5` plus the uncommitted working-tree changes to `README.md`, `docs/*.md` and `notebooks/07_views_comparison.ipynb`. No model code, notebook, dataset or MLflow run was modified.*

*Updated 2026-12-13 with the results of the real-time-feasible backtest (notebook 08), which was built after the audit as a separate experiment. The original findings are kept as written. Where the backtest changes them, the change is marked **Update** and detailed in [section 5](#5-update-2026-12-13-real-time-feasible-backtest).*

**Central question.** Why do this project's models appear to outperform VIEWS? Is it a genuine predictive improvement, or is it explained by leakage, evaluation design, target differences or metric choices?

**Short answer.**
- No data leakage was found in the classic sense: no target leaks into the features, no preprocessing is fitted on test data, and no random splits are used.
- The backtests are not real-time, however. They use data published after the forecast date, and that is confirmed.
- The apparent superiority over VIEWS comes mostly from comparing **different tasks**, scored on the project's own definition and with metric choices that penalize VIEWS. The models are scored as pseudo-out-of-sample backtests, against VIEWS's real-time forecasts, on 10 onsets.
- On the narrow task "rank ACD civil-conflict onsets among countries at peace", the project's history-based models do rank the onsets higher than VIEWS's expected fatalities. A **zero-parameter persistence rule also beats VIEWS on this task**, so the result says more about the mismatch between VIEWS's purpose and this task than about the project's models.
- **Update (2026-12-13).** A real-time-feasible backtest (notebook 08) re-ran the frozen models with only the data published when each forecast would have been issued.
  - The history-based models lose no skill.
  - Their gap over VIEWS's real-time runs **does not shrink**: E2 has PR-AUC 0.409 against 0.119.
  - The information asymmetry therefore does not explain the gap.
  - The persistence rule, rebuilt from the data available in real time, only matches VIEWS (0.128). Part of its advantage came from revised data.
  - The remaining explanations are the task, the target and the location rule.

Companion reports:

| Report | Scope |
|---|---|
| [data_leakage_audit.md](data_leakage_audit.md) | Temporal, vintage, preprocessing and target leakage |
| [target_audit.md](target_audit.md) | Construction and validity of the one-year and five-year targets |
| [evaluation_audit.md](evaluation_audit.md) | Splits, validation, test hygiene, uncertainty, metrics |
| [views_comparability_audit.md](views_comparability_audit.md) | What VIEWS forecasts and whether the comparison is fair |
| [onset_review.md](onset_review.md) | Added 2026-12-26: what each onset is (new conflict, relapse, restart, fought abroad, spillover), test period reviewed |
| [audit_checks/](audit_checks/) | Read-only scripts that reproduce every number quoted in these reports |
| [notebooks/08_realtime_backtest.ipynb](../notebooks/08_realtime_backtest.ipynb) | Real-time-feasible backtest, added after the audit (section 5) |

Labels used throughout:
- **Confirmed**: verified in code, data or outputs.
- **Potential risk**: plausible mechanism, not verified or not quantifiable with the data in the repository.
- **Not supported**: tested, no evidence found.

---

## 1. What was inspected

| Area | Files | Method |
|---|---|---|
| Data acquisition | `ingestion/*.py` (9 loaders, crosswalk, Snowflake helper) | Read in full; checked year filters, version constants, transformations |
| Transformations | `dbt/war_prediction/models/**`, `macros/**`, `tests/**` | Read the SQL of every staging, intermediate and mart model used by the panel |
| Panel | `data/processed/panel.parquet` (cached copy of `MARTS.FCT_COUNTRY_YEAR_PANEL`) | Rebuilt both targets from `conflict_t` independently; checked contiguity, duplicates, coverage by year |
| Notebooks | `01`–`07` | Every code cell and saved output dumped to text and read; key results recomputed |
| Experiment tracking | `mlflow.db`, `mlruns/` | Listed every batch, stage and run; compared repeated batches; reloaded test predictions |
| Raw files | `data/raw/ucdp`, `data/raw/ucdp_ged`, `data/raw/views` | Used to reproduce notebook 07 |
| External | UCDP/PRIO ACD 22.1, 23.1, 24.1, 25.1 (downloaded to a temporary folder); VIEWS website documentation | Label revision analysis; VIEWS task definition |
| Documentation | `README.md`, `docs/*.md`, git history | Checked claims against outputs |

---

## 2. Dependency map

```
RAW FILES (data/raw/, not committed)                          LOADERS (ingestion/)            SNOWFLAKE RAW
 UCDP/PRIO ACD 26.1 ............................................ load_ucdp_acd.py ......... RAW_UCDP_ACD
 V-Dem v16 (8 indicators, years >= 1989) ....................... load_vdem.py ............. RAW_VDEM_COUNTRY_YEAR
 WDI bulk 2026-11-21 (12 indicators, >= 1989) .................. load_wdi.py .............. RAW_WDI_COUNTRY_YEAR
 WPP 2024 medium (age groups + indicators, 1989-2025) .......... load_wpp.py .............. RAW_WPP_*
 EPR Core 2021 ................................................. load_epr.py .............. RAW_EPR_CORE
 WID bulk 2026-11-26 (4 series, >= 1989) ....................... load_wid.py .............. RAW_WID_INEQUALITY
 IMF WEO Apr 2025 (4 series, 1989-2025) ........................ load_weo.py .............. RAW_WEO_FISCAL
 COW contiguity 3.2 (to 2016) .................................. load_cow_contiguity.py ... RAW_COW_CONTIGUITY
 GW list (to 2017) ............................................. build_crosswalk.py ....... dbt seed country_crosswalk

DBT
 staging:       stg_ucdp__conflict_year -> stg_ucdp__country_year (type 3/4 by gwno_loc)
                stg_vdem / stg_wdi / stg_wpp / stg_wid / stg_weo / stg_epr / stg_cow
 intermediate:  int_country_year_spine (dim_country x years <= last UCDP year)
                int_conflict_history (UCDP since 1946, years <= t)          -> years_since_conflict, n_conflict_years
                int_land_neighbors (COW type 1, 2016 carried forward) -> int_neighbor_conflict (neighbors' conflict_t at t)
                int_epr_country_year (EPR 2021 carried forward to 2025)
                int_cliodynamic_components -> int_cliodynamic_indices (cume_dist within year, geometric mean, PSI)
                                           -> int_cliodynamic_indices_dynamic (change vs mean of t-5..t-1)
 mart:          fct_country_year_panel: features at t + conflict_incidence_t1, conflict_onset_t1 (lead),
                conflict_onset_5y, years_to_onset_5y (5-row forward window)

NOTEBOOKS (read data/processed/panel.parquet, a cache of the mart)
 01, 02  EDA on all years 1990-2024 (no split)
 03      cliodynamic indices: univariate AUCs on all years; one split train 1990-2010 / test 2011-2024
 04      one-year onset: rolling origin; dev 1990-2010, validation 2011-2016, locked test 2017-2024
         -> MLflow experiment conflict-onset (4 validation batches, 1 test batch, 2026-11-27)
 05      2026 forecast with E2 (trained on 1990-2024), fills unpublished 2025 values -> Snowflake ML.ONSET_FORECAST -> app/data
 06      five-year onset: rolling origin with 5-year gap; validation 2006-2012, test 2013-2020
         -> MLflow experiment conflict-onset-5y (2 identical test batches, 2026-12-02)
 07      VIEWS comparison: test predictions read from MLflow + VIEWS API runs + UCDP GED 26.1 (downloaded by the notebook)
```

### Missing, undocumented, duplicated or irreproducible steps

| # | Finding | Status |
|---|---|---|
| R1 | **Results depend on files outside version control.** Notebook 07 reads the test predictions from the local `mlflow.db`/`mlruns/` (git-ignored), and notebook 05 checks itself against them. Without that store, the VIEWS comparison and the forecast check cannot be rerun from the repository without first rerunning notebook 04. | Confirmed |
| R2 | **Runs were logged from uncommitted code.** Notebook 04 runs carry `git_commit = 3c1f32c-dirty` and notebook 06 runs `7ca5cb7-dirty`. The exact code that produced the logged numbers is not recoverable from git. | Confirmed |
| R3 | **The current VIEWS conclusions exist only in uncommitted changes.** The GED re-test, the yearly PR-AUC and the claim "the gap narrows but remains significant" are not in the committed history. The committed README called the VIEWS result "suggestive rather than conclusive". | Confirmed (`git diff`, `git show HEAD:README.md`) |
| R4 | **External data with no frozen copy.** The VIEWS API is described by its own README as "alpha". Runs are downloaded on demand and cached only locally. If a run changes or disappears, notebook 07 cannot be reproduced. The same applies to the GED download. | Potential risk |
| R5 | **The panel needs Snowflake.** It is rebuilt only through Snowflake and dbt. The parquet cache is the only offline copy, and notebook 06 forces `load_panel(refresh=True)`. | Confirmed |
| R6 | **Duplicated logic.** `load_panel`, `set_style`, `rolling_forecast`, `yearly_rank`, the bootstrap and `evaluate` are copied into notebooks 04, 06 and 07 with small differences (for example, 07 ranks by `forecast_year`). `src/cliodynamics/` is a placeholder (`print("Hello from cliodynamics!")`). A fix in one copy does not reach the others. | Confirmed |
| R7 | **Incomplete citations.** V-Dem, COW, EPR and WID still carry TODOs in `docs/sources.md`. This is documentation, not validity. | Confirmed |
| R8 | **The five-year test was run twice** (batches 10:11:50 and 10:18:41 on 2026-12-02). The two batches are metric-for-metric identical (same commit, deterministic code), so the test was not tuned. **Update:** by 2026-12-13 the 10:11:50 batch had been marked deleted in MLflow (34 runs). | Confirmed, benign |
| R9 | **Update. The one-year test was run a second time on 2026-12-13** (batch 11:23:06, commit `52c24f5-dirty`, 9 test and 32 validation runs). All models are identical to the first test batch except LightGBM with all structural features: its forecasts for feature years 2020–2021 differ by up to 0.036 (test PR-AUC 0.3115 and 0.3174). Its variant trained without flagged rows also differs (0.2555 and 0.2535). The cause was not found, and the code of the first run is not in git (R2). Notebooks 07 and 08 read the latest test batch, so a re-run of notebook 07 now gives LightGBM 0.426 instead of 0.420 in the VIEWS window. E2, B2 and VIEWS are unchanged. `audit_checks/audit_views.py` stays on the first batch. | Confirmed (MLflow; notebook 08 check 2) |
| R10 | **Update. Notebook 04 computes `log(1 + years_since_conflict)` in half precision.** The panel stores `years_since_conflict` as int8, so `np.log1p` returns float16, about 3 significant digits. B2's inputs reach scikit-learn as float16. Refitting B2 in float64 moves its probabilities by at most 3×10⁻⁴. | Confirmed, negligible effect |

---

## 3. Prioritized issue table

Severity scale:
- **Critical:** invalidates a headline claim.
- **High:** materially biases a headline claim.
- **Medium:** biases secondary results or prevents verification.
- **Low:** minor or theoretical.

| ID | Issue | Status | Severity | Evidence | Consequence | Recommended correction |
|---|---|---|---|---|---|---|
| V1 | **The VIEWS comparison scores different tasks.** VIEWS forecasts monthly state-based fatalities where deaths occur, for all countries, 1–36 months ahead. The project forecasts ACD civil-conflict onset (coded by contested government or territory) one year ahead, for countries at peace. VIEWS is scored by its expected fatalities on the project's target and the project's at-risk subset. | Confirmed | **Critical** (for the claim "outperforms VIEWS") | Notebook 07 sections 1–5; VIEWS FAQ and model page | "Outperforms VIEWS" is not supported. Only "ranks ACD civil onsets among peaceful countries higher than VIEWS's fatality forecast" is. | Restate the claim. Run a comparison on a task both systems target (section 6 of [views_comparability_audit.md](views_comparability_audit.md)). |
| V2 | **A naive persistence rule also beats VIEWS.** Ranking at-risk countries by GED state-based deaths in year t (no model) gives PR-AUC 0.161 on the ACD outcome and 0.165 on GED, against 0.119 and 0.077 for VIEWS. Its ROC-AUC (0.897 / 0.882) is above VIEWS and above most project models. | Confirmed | High | `audit_checks/audit_views.py` | Beating VIEWS on this subset does not show strong modelling. VIEWS's ranking among peaceful countries is weak by construction. | Always report trivial baselines (persistence, B1) next to VIEWS. **Update:** with real-time Candidate data, persistence only matches VIEWS (0.128 vs 0.119; §5). |
| T1 | **One-year pauses count as onsets.** 46 of 152 onsets (30%) follow a single year below 25 deaths; 4 of the 10 VIEWS-window onsets do too. In that window, the 14 rows with `years_since_conflict = 1` (2.5% of rows) have a 29% onset rate, against 1.1% elsewhere. History models put them at the top (median rank 2.5, against 6.5 for VIEWS). | Confirmed | High | `audit_targets.py`, `audit_views.py` | Much of the measured skill is predicting the restart of intermittent, low-intensity conflicts, not new conflicts. This favors history-based models and PR-AUC in particular. | Report results for onsets after at least 2 (and 5) years of peace, and for new conflicts, alongside the current target. |
| L1 | **Backtests are not real-time.** Every feature comes from 2025–2026 vintages, revised after the fact. Year-t structural values were not published at the end of year t. In the current vintage, 2025 coverage is 0% for infant mortality, tax revenue and wealth share, 5% for tertiary enrollment, and 2024 tertiary enrollment is 47%. UCDP ACD for year t appears only around mid-t+1. | Confirmed | High | `docs/data_quality.md` §3; `audit_targets.py`; `docs/refresh.md` | Backtest skill overstates real-time skill. The comparison with VIEWS's real-time runs is asymmetric. | Build a real-time-feasible backtest: lag features by their publication delay and use first-release UCDP (see [data_leakage_audit.md](data_leakage_audit.md)). **Update:** done in notebook 08. The history-based models lose no skill. Structural revisions remain untested (§5). |
| L2 | **UCDP labels and history are revised after the fact.** Between ACD 22.1–25.1 and 26.1, 1–3 onset labels flip per release, 3–10 civil-conflict country-years change, and years since conflict changes for up to 3 countries. **Rwanda 2022**, one of the 10 VIEWS-window onsets, is absent from ACD 23.1. Tajikistan 2018, a test onset, first appears in 25.1. With first-release labels, LightGBM's VIEWS-window PR-AUC drops from 0.420 to 0.346 and E2's from 0.268 to 0.231; VIEWS moves from 0.119 to 0.125. | Confirmed | High | `audit_ucdp_rev.py`, `audit_firstrelease.py` | One revised label moves headline numbers by up to 0.07, and revisions systematically favor a model trained and scored on the final vintage. | Score on first-release labels as the primary real-time evaluation, and on final labels as a sensitivity check. **Update:** done in notebook 08, with models also trained on the releases of the time (§5). |
| E1 | **Very few events, many comparisons.** 10 onsets (ACD) or 11 (GED) in the VIEWS window. Five project models are compared, across 3 row subsets and 2 aggregations, with unadjusted 90% country-bootstrap intervals. The "significant" claims rest on lower bounds of +0.005 to +0.03. | Confirmed | High | Notebook 07 cells 10, 13, 23 | "Significantly better than VIEWS" is not robust. | Pre-specify one model, one metric and one outcome. Adjust or avoid significance language. |
| E2 | **Pooled PR-AUC penalizes VIEWS.** The comparison pools 4 runs from 3 VIEWS model generations whose fatality scales differ. VIEWS's yearly PR-AUC (0.248 ACD) is about twice its pooled value (0.119). The README headline quotes the pooled 0.12. | Confirmed | Medium–High | Notebook 07 cell 23; `audit_views.py` | Exaggerates the gap. | Make per-year (or within-year rank) metrics the headline. |
| E3 | **Analysis choices made after seeing results.** The GED re-test, the yearly metric and the interstate-war exclusion were added after the first comparison. The README wording then moved from "suggestive" to "significant". | Confirmed (git) | Medium | `git diff` on notebook 07 and README | Forking-paths risk in the strength of the conclusion. | Freeze the protocol before scoring the 2026 forecasts. |
| T2 | **Location coding of the target.** ACD assigns a conflict to the government or territory contested, not to where the fighting happens. Test "civil onsets" include USA 2019 (vs al-Qaida, fought abroad), Rwanda 2019/2022 (FDLR, mostly in DR Congo) and Russia 2023 (cross-border raids, Wagner mutiny). | Confirmed | Medium | `UcdpPrioConflict_v26_1.csv`; `audit_targets.py` | The target is not "civil war breaking out on the territory". VIEWS forecasts where deaths occur, so it is penalized on these rows. | Document this; add a territorial or GED-located variant of the target. |
| T3 | **Repeated onsets of the same conflict.** Angola–FLEC counts as 3 test onsets (2019, 2022, 2024), Israel–Hamas as 2, Rwanda–FDLR as 2. | Confirmed | Medium | ACD 26.1 | There are fewer effective independent events than the onset count suggests, and intervals are too narrow. | Report distinct conflicts; resample by conflict as well as by country. |
| L3 | **Expert-coded and modeled inputs may carry hindsight.** V-Dem v16 codes past years retrospectively, and its top feature (physical integrity) relates closely to violence. WPP and WID back-estimate past values with later information. | Potential risk | Medium | Source documentation; SHAP in notebook 04 | Could inflate structural-model skill. It does not affect B2, which also beats VIEWS. | Use archived vintages (V-Dem v12–v15) for the years each was current, where feasible. |
| P1 | **Train/serve mismatch in the live forecast.** The 2026 forecast fills unpublished 2025 values with each country's latest figure, while training rows had complete data. Missing indicators remain active (Ukraine unemployment: +0.55 log-odds each). The mean probability moves from 0.017 to 0.025 with the fill. | Confirmed | Medium | Notebook 05 cells 6, 16, findings | Live forecasts are generated differently from the backtests that validate them. | Train on features lagged as they will be available at forecast time. |
| E4 | **The test period was not untouched.** Notebook 03 evaluated models on 2011–2024, and notebook 02 explored all years. Feature groups and index design were chosen afterwards, and E2 was picked for production after the test. | Confirmed (acknowledged in notebook 04) | Medium–Low | Notebook 03 cell 8; notebook 04 cells 3, 71 | Mild optimism for structural models. It does not explain the VIEWS gap, since B2 is history-only. | Declare 2025 onward as the first untouched period. |
| C1 | **Cliodynamic index construction.** Ranks are cross-sectional only, so not comparable over time. The set of countries ranked changes by year: tertiary-excess ranks use 82 countries in 2024 and 9 in 2025. Sub-indices need only 2 of 3–4 components, so their meaning varies. Dynamic indices are built from smoothed or modeled series. | Confirmed | Low–Medium | dbt models; `audit_targets.py` | Indices are weaker than their parts. The 2025 values feeding the 2026 forecast are distorted. | See [target_audit.md](target_audit.md) §6. |
| L4 | **Missingness as look-ahead** (year-t data never compiled because of a t+1 conflict). | Not supported | Low | `audit_missing.py`: newly missing values are not more frequent before onsets (all p ≥ 0.07) | — | Keep monitoring; drop missing indicators in a real-time setup. |
| V3 | **VIEWS secondary score built on a different event.** `P(any month ≥25)` treats a per-country-month 25-death threshold as if it were the yearly per-dyad ACD threshold. | Confirmed | Low | VIEWS FAQ; notebook 07 cell 4 | That score is a poor proxy. The notebook already treats it as secondary. | Keep it secondary, or drop it. |

---

## 4. Final assessment

### 1. Is there confirmed data leakage?

**No target leakage and no preprocessing leakage.**
- Imputation, scaling, hyperparameter choice and recalibration are fitted only on training years. Every fold refits a cloned pipeline.
- Features use only information up to year t, and the targets reproduce exactly from `conflict_t`.
- The five-year evaluation keeps the required five-year gap.

**Temporal leakage in the broad sense is confirmed.**
- **Publication lag:** backtests use year-t data that was not published at the end of year t.
- **Vintage:** backtests use final, revised 2026 vintages of every source, including UCDP labels that were added years later (Rwanda 2022, Tajikistan 2018).

This look-ahead is disclosed in the documentation, but it is not quantified. Its size here is moderate: a single revised label moves PR-AUC by up to 0.07.

### 2. Is the evaluation methodology valid?

**Internally, mostly yes.**
- Rolling origin with an expanding window, no random splits, and country-level bootstrap.
- A validation period kept separate from a test period that was run once.
- For the five-year target, a gap that matches the horizon.

This is better than most work in the field. Its limits:
- It is a pseudo-real-time backtest (L1, L2).
- The test period was not pristine (E4).
- Uncertainty is understated: repeated onsets of the same conflict, few events, multiple comparisons (T3, E1).

**The VIEWS comparison is not a valid test of "which system forecasts better"** (V1, E2, E3).

### 3. Are the metrics appropriate?

**Mostly.**
- Accuracy is never used.
- PR-AUC is the primary metric, next to ROC-AUC, Brier skill, calibration slope and intercept, and top-20 recall.

**Gaps:**
- No log loss.
- No precision@K, false alarms per year, or recall at a fixed precision.
- No per-year reporting in the main tables.
- No event-level (distinct conflict) scoring.

In the VIEWS comparison, pooling PR-AUC across runs is inappropriate (E2). Only ranking metrics can be compared there, because the two systems' probabilities refer to different events. Details are in [evaluation_audit.md](evaluation_audit.md) §5.

### 4. Is the comparison against VIEWS fair?

**No.** It differs on every axis:
- the outcome (ACD civil onset vs GED fatalities);
- the place a conflict is assigned to (contested government vs place of death);
- the threshold (25 per conflict-year vs 25 per country-month);
- the population (countries at peace vs all countries);
- the time unit (year vs month);
- the information set (revised backtest vs real-time);
- the aggregation (pooled across three VIEWS model generations).

The notebook discloses several of these. The headline still presents the gap as significant.

### 5. Which issues could explain the apparent superiority?

In order of estimated weight:

1. **Task mismatch (V1, V2).** Among peaceful countries, VIEWS's expected fatalities are led by places with violence that is not an ACD civil onset, or with no qualifying violence at all: Ukraine, Lebanon, Mexico, Brazil, Tanzania. A trivial persistence rule beats VIEWS on these rows.
2. **The target rewards predicting restarts of intermittent conflicts (T1, T3).** These rows dominate the top of the project's rankings, and PR-AUC rewards exactly that.
3. **Location coding (T2).** Several ACD onsets have their fighting elsewhere (Rwanda, USA, Russia), which VIEWS, forecasting where deaths occur, cannot rank highly.
4. **Pooled metric (E2).** It roughly halves VIEWS's score.
5. **Information asymmetry (L1, L2).** Final data and retroactive labels favor the backtest. **Update:** measured in notebook 08, this does not explain the gap. With real-time information, E2 and B2 beat VIEWS by more than in the backtest (§5).
6. **Small samples and post-hoc analysis choices (E1, E3).** They turn a noisy difference into "significant".

**What is likely genuine:**
- The project's models are carefully validated, onset-specific models. Their probabilities over-forecast in 2022–2025: a mean of 2.9% against an observed 1.8%.
- On onsets after at least 2 years of peace (6 onsets), E2 still has PR-AUC 0.33 against 0.11 for VIEWS.

The evidence supports a narrow claim: on this task, simple conflict-history models rank ACD civil onsets above VIEWS's fatality forecast. It does not support "outperforms VIEWS".

### 6. What must be corrected before further model development?

1. **Restate the VIEWS claim** in the README, write-up and notebook 07. Drop "significant". Report per-year metrics and the persistence baseline.
2. **Build a real-time-feasible evaluation:**
   - features lagged to what was published at the forecast date;
   - UCDP history and at-risk status from the release available then;
   - scoring on first-release labels, with final labels as a sensitivity check.

   **Update:** done for UCDP and for publication lags in notebook 08. Past vintages of the structural sources are still missing.
3. **Add target variants and report all of them:**
   - onset after at least 2 and at least 5 years of peace;
   - new-conflict onset;
   - a location-based (GED) variant;
   - event-level counts.
4. **Define a fair comparison task with VIEWS** before scoring the 2026 forecasts, and pre-register it: one model, one outcome, one metric, per-year.
5. **Make results reproducible:**
   - commit the code before logged runs;
   - export the test and forecast predictions to a versioned location;
   - freeze copies of the VIEWS runs and GED used;
   - move shared evaluation code into `src/cliodynamics`.
6. **Treat 2025 onward as the first untouched test period.**

---

## 5. Update 2026-12-13: real-time-feasible backtest

Correction 2 of §4.6 was built as a separate experiment.
- **New files:** `ingestion/download_ucdp_vintages.py` (archived ACD releases 18.1–25.1 and the monthly UCDP Candidate releases for 2018–2025), `src/cliodynamics/realtime.py` and `notebooks/08_realtime_backtest.ipynb`.
- **MLflow:** 30 runs in a new experiment, `conflict-onset-realtime` (batch 2026-12-13 16:11:06).
- **Unchanged:** no existing model code, notebook, dataset or run.

### What was run

The six frozen models of notebook 04 (B0, B1, B2, Logit, LightGBM, E2) keep the settings chosen on validation. Each forecast for year Y is issued in January of Y.

| Step | Conflict history and at-risk status | Structural features | Training labels |
|---|---|---|---|
| R0 | ACD 26.1 to Y−1 (notebook 04) | Year Y−1, current download | ACD 26.1 |
| R1 | as R0 | Lagged to their publication: Y−2, or Y−3 for the slowest series | ACD 26.1 |
| R2 | ACD release of January Y (to Y−2), plus UCDP Candidate events for Y−1: **the information VIEWS had** | as R1 | that release |
| R3 | ACD release of January Y only (to Y−2) | as R1 | that release |

- **Scoring:** notebook 04's at-risk rows, with final labels (ACD 26.1) and first-release labels.
- **Faithfulness check:** rebuilt features and labels equal the dbt panel exactly. R0 reproduces notebook 04's 2026-12-13 test forecasts (R9, R10).
- **Not undone:** structural data are lagged but come from the current vintage, so their revisions remain (L3).

### Results

Pooled PR-AUC, final labels, forecast years 2021–2025 (700 country-years, 11 onsets). Change from R0 is a paired difference with a 90% country-bootstrap interval.

| Model | R0 | R1 | R2 | R3 | R2 − R0 | R3 − R0 |
|---|---|---|---|---|---|---|
| B2 | 0.339 | 0.341 | 0.323 | 0.392 | −0.016 (−0.090, +0.089) | +0.053 (0.000, +0.175) |
| E2 | 0.279 | 0.267 | 0.351 | 0.320 | +0.072 (−0.015, +0.142) | +0.041 (−0.087, +0.208) |
| Logit | 0.262 | 0.302 | 0.321 | 0.388 | +0.058 (−0.030, +0.138) | +0.126 (−0.036, +0.286) |
| LightGBM (all structural) | 0.377 | 0.208 | 0.324 | 0.253 | −0.053 (−0.264, +0.258) | −0.124 (−0.301, +0.076) |

- **2019–2025 (20 onsets; R2 not available):** B2 0.400 / 0.400 / 0.426 and E2 0.313 / 0.324 / 0.349 for R0 / R1 / R3.
- **First-release labels:** B2 0.349 (R0), 0.293 (R2) and 0.366 (R3); E2 0.275, 0.295 and 0.281. All intervals include 0.
- **Top 10 per year:** 8 of 11 onsets for every history-based model in every step.
- **Probability quality:** Brier score and log loss are unchanged.

### VIEWS comparison with real-time forecasts

Forecast years 2022–2025, 563 country-years, 10 onsets, final labels:

| Score | Pooled PR-AUC | Yearly mean | vs VIEWS (90% interval) |
|---|---|---|---|
| E2, real time (R2) | 0.409 | 0.480 | +0.290 (+0.031, +0.521) |
| B2, real time (R2) | 0.364 | 0.436 | +0.244 (+0.008, +0.440) |
| E2, backtest (R0, as in notebook 07) | 0.268 | 0.420 | +0.148 (−0.027, +0.375) |
| B1, real time (R2) | 0.212 | 0.226 | +0.093 (−0.092, +0.314) |
| Persistence, real-time Candidate deaths in Y−1 | 0.128 | 0.199 | +0.009 (−0.083, +0.083) |
| VIEWS, expected fatalities | 0.119 | 0.248 | — |

With first-release labels (9 onsets), E2 R2 scores 0.354 against VIEWS 0.125 (+0.229, interval −0.033 to +0.471).

### What changes in the audit's findings

| ID | Audit finding | Update |
|---|---|---|
| L1 | Backtest skill overstates real-time skill. | **Not supported for the history-based models.** B2 and E2 score as well or better with information that was available in real time. For structural models, publication lags hurt LightGBM (0.377 → 0.208) and help the logistic regression (0.262 → 0.302), with every interval including 0. Revisions of structural data remain untested. |
| L2 | Revisions favor a model trained and scored on the final vintage. | Training on the releases of the time and scoring on first-release labels moves B2 and E2 by −0.06 to +0.07. Every interval includes 0 (one bound is 0.000). Revisions change individual numbers, but in both directions. |
| V2 | A no-model persistence rule beats VIEWS. | Partly revised. Built from final GED, it scores 0.161. Built from the Candidate data available in real time, it scores 0.128, level with VIEWS (0.119). The weakness of VIEWS on this task is still shown by B1 and the history-based models, but no longer by a rule with no fitted parameters. |
| §4.5 item 5 | Information asymmetry is one explanation of the gap. | **Removed.** The gap is larger in real time (+0.290 for E2) than in the backtest (+0.148). It also rests on 10 onsets: the move from R0 to R2 itself shows how much a few ranks change the result. |
| [views_comparability_audit.md](views_comparability_audit.md) §5 | Why VIEWS ranks Mexico and Brazil high could not be determined. | **A plausible cause.** UCDP Candidate data codes state-based events whose conflict is not yet identified under placeholder conflicts (`XXX<country code>`). Counting them puts Mexico (2021, 2022, 2024) and Brazil (2022–2024) in conflict. Whether VIEWS's input uses these events was not verified. |
| T1 | One-year pauses favor history-based models. | **Reinforced.** In real time, several of these restarts still looked like ongoing conflicts. With the January ACD release, these are Israel 2021, Rwanda and Angola 2022, Iran 2023 and Angola 2024; with Candidate data, Uganda 2022. The models rank such countries first either way, which is why real-time information costs them nothing. |

### Revised answer to question 5

In order of estimated weight, the apparent superiority over VIEWS is explained by:
1. the task mismatch (V1);
2. the onset target's restarts after one-year pauses (T1, T3);
3. ACD's location rule (T2);
4. pooling across VIEWS model generations (E2);
5. the small number of events and post-hoc analysis choices (E1, E3).

Information asymmetry (L1, L2) is no longer on the list. The narrow claim stands, and is now real-time: on this target and these rows, simple conflict-history models rank ACD civil onsets above VIEWS's fatality forecast, with the kind of information VIEWS had (except that structural data are not first releases).
