# Evaluation audit

*Part of the forensic audit of 2026-12-05 (overview: [initial_audit.md](initial_audit.md)). Numbers are recomputed with [audit_checks/](audit_checks/) from the MLflow store and the panel cache. Updated 2026-12-13 (marked **Update**); the original findings are kept.*

## Summary

- **The internal evaluation design is sound and above the usual standard:**
  - rolling-origin, expanding-window forecasts;
  - no random splits;
  - per-fold preprocessing;
  - a validation period for every choice;
  - a locked test run once;
  - country-clustered bootstrap with paired differences;
  - a gap equal to the horizon for the five-year target.
- **Its weaknesses:**
  - it is a pseudo-real-time backtest on revised data (see [data_leakage_audit.md](data_leakage_audit.md));
  - the test period had been looked at before it was locked;
  - uncertainty is understated: 25–29 onsets, repeated conflicts, many comparisons.
- **The VIEWS comparison (notebook 07) is evaluated less rigorously than notebook 04.** It pools rankings across incompatible VIEWS runs, adds analyses after seeing results, and reports "significance" from 10–11 onsets across 5 models.
- **The metrics are appropriate for rare events.** No accuracy. PR-AUC is primary, with ROC-AUC, Brier skill, calibration and top-K recall. Log loss, precision@K, false alarms per year and per-year reporting are missing.

---

## 1. Splits and validation procedures

| Notebook | Procedure | Random row-level split? | Verdict |
|---|---|---|---|
| 02 | EDA on all at-risk rows 1990–2024 (standardized differences, quintiles) | — | Descriptive. It informed feature choice using the test years. |
| 03 | Univariate AUC on all rows. One temporal split: train 1990–2010, test 2011–2024. `class_weight="balanced"`. | No | Its "test" overlaps notebook 04's validation **and** locked test, so the structural-feature and index design were chosen after seeing 2011–2024. Acknowledged in notebook 04 (cell 3). |
| 04 | Feature years: development 1990–2010, validation 2011–2016, test 2017–2024. Each year Y is forecast by a model trained on `year < Y`, with an assert. | No | Correct. A training row with t = Y−1 has its outcome in Y, which is known when forecasting Y+1 from year-Y features. |
| 05 | Final model trained on 1990–2024, forecast from 2025 features | — | Not an evaluation. It reproduces the test forecasts of the E2 run before forecasting, which is a good check. |
| 06 | Validation 2006–2012, test 2013–2020; training rows `year <= Y − 5`, with an assert | No | Correct for overlapping five-year windows. The test outcome years (2014–2025) overlap periods studied in notebooks 03 and 04, as notebook 06 acknowledges. |
| 07 | No training. It reuses notebook 04's test forecasts for feature years 2021–2024 and VIEWS runs. | — | See section 4. |

### Hyperparameter selection and holdout contamination

- **Logistic `C`:** a grid of 6 values on validation; chosen value 0.1 (PR-AUC between 0.345 and 0.355 for C from 0.03 to 1).
- **LightGBM:** 8 combinations on validation. The most constrained one wins.
- **Ensemble weights:** equal and fixed in advance. The weight sweep was not used for the choice.
- **MLflow shows a single one-year test batch** (`2026-11-27 11:00:05`, 9 runs), after 4 validation batches the same morning. **Update:** a second test batch was logged on 2026-12-13 by a re-run of notebook 04 (`11:23:06`). It is identical to the first except LightGBM with all structural features, whose forecasts for feature years 2020–2021 differ (test PR-AUC 0.3115 and 0.3174; [initial_audit.md](initial_audit.md) R9). Nothing was re-tuned. The validation batches differ in run counts (28, 30, 32, 32), so the protocol was iterated on validation, which is legitimate.
- **Five-year test:** two batches, 10:11:50 and 10:18:41. They are **identical to the last digit** for every run, so this was a deterministic re-execution, not tuning. **Update:** the 10:11:50 batch has since been marked deleted in MLflow.
- **Contamination after the test:** the production model was chosen *after* the test (E2 over B2, notebook 04 findings). This does not bias the reported test numbers, but E2's later use, including in notebook 07, is a post-test selection.

## 2. Dependence structure

| Source of dependence | How it is handled | Remaining issue |
|---|---|---|
| Repeated observations of the same country | Bootstrap resamples whole countries (notebooks 04, 06, 07) | Appropriate |
| Repeated onsets of the same conflict | Partly absorbed by the country bootstrap | Angola–FLEC is 3 test onsets, Israel 2, Rwanda 2. There are 21 distinct conflicts behind 25 test onsets. Event counts in the text overstate the evidence. |
| Temporal dependence | Expanding window, a gap for five years | Years are pooled into one PR-AUC. Period-level shifts (onset rate 3.4% in validation, 2.2% in test) change every model's PR-AUC. Notebook 04 adjusts by reporting lift. |
| Overlapping five-year windows | A 5-year training gap; positive rows and distinct onsets both reported | Row-level PR-AUC still counts one onset up to five times |
| Ties within a year | Random tie-breaking in `yearly_rank` (fixed seed) | Fine. B0 and B1 have many ties, so their top-K recall varies with the seed. |

## 3. Where performance may be inflated

| # | Mechanism | Direction | Evidence | Size |
|---|---|---|---|---|
| 1 | Revised, complete data in backtests (publication lag and vintage) | Inflates every model. Structural ones more, B2 less. | [data_leakage_audit.md](data_leakage_audit.md) §1 | One revised UCDP label moves the VIEWS-window PR-AUC by up to 0.074. Structural vintage effects are unmeasured. **Update:** the real-time backtest (notebook 08) finds no inflation for B2 and E2. Structural models move by −0.17 to +0.13, in both directions and within noise. |
| 2 | Test years seen in notebooks 02 and 03 before the design was frozen | Inflates structural models | Notebook 03 cell 8 | Small. Structural models did *not* beat B2 on the test, so the effect is bounded. |
| 3 | The onset definition counts one-year pauses | Inflates every history-based model relative to a "new conflict" task | [target_audit.md](target_audit.md) §3.1. In the test, 10 of 25 onsets have `years_since_conflict = 1`. | B2 lift 15.1 on the test vs 8.4 on validation, which notebook 04 links to the share of relapses (76% vs 62%) |
| 4 | Selecting the best of several models after the fact (VIEWS comparison) | Inflates the "project vs VIEWS" gap | Notebook 07 reports a range 0.26–0.42, and LightGBM (0.420) was not the chosen model | The chosen model E2 scores 0.268 |
| 5 | Small-sample metrics | Either direction | 10 onsets. With one onset, PR-AUC equals 1/rank. | Per-year PR-AUC for 2023 and 2025 (GED) rests on a single onset each |

## 4. The VIEWS comparison as an evaluation

Reproduced exactly from MLflow test predictions and the cached VIEWS files: 563 rows, 10 ACD onsets; 551 rows, 11 GED onsets.

### 4.1 Aggregation across runs

VIEWS's four runs come from three model generations: `fatalities001` gives a log-scale output, `fatalities002` `main_mean`. Their fatality levels differ: summed over countries, 70,539, 38,609, 57,402 and 79,674 expected deaths for 2022–2025. **A pooled PR-AUC ranks a 2022 country against a 2024 country on different scales.** The project's models keep one consistent probability scale.

| Score | ACD pooled | ACD yearly mean | ACD pooled on within-year percentile ranks | GED pooled | GED yearly mean |
|---|---|---|---|---|---|
| LightGBM, all structural | 0.420 | 0.522 | 0.372 | 0.238 | 0.244 |
| B2, conflict history | 0.292 | 0.356 | 0.209 | 0.187 | 0.231 |
| E2 | 0.268 | 0.420 | 0.255 | 0.199 | 0.231 |
| Logit, all structural | 0.259 | 0.379 | 0.250 | 0.183 | 0.246 |
| B1, time at peace | 0.173 | 0.216 | 0.177 | 0.147 | 0.151 |
| **VIEWS, expected fatalities** | **0.119** | **0.248** | 0.110 | **0.077** | **0.116** |
| VIEWS, P(any month ≥ 25) | 0.099 | 0.249 | 0.111 | 0.063 | 0.118 |
| **Naive GED persistence** (deaths in t) | 0.161 | 0.238 | 0.144 | 0.165 | 0.171 |

- The README and write-up headline uses **pooled** values (VIEWS 0.12). The yearly mean doubles VIEWS's score. On the ACD outcome, yearly VIEWS (0.248) is level with the persistence rule (0.238) and above B1 (0.216).
- Converting each system to within-year ranks does not help VIEWS. The gap is not only a scale artifact, but it is smaller than the headline suggests.
- **A rule with no fitted parameters** (GED state-based deaths in t, ties broken by recency) beats VIEWS on both outcomes and on ROC-AUC: 0.897 (ACD) and 0.882 (GED), against 0.852 and 0.787. **Update:** built from the Candidate data available in real time, it scores 0.128 pooled (ACD), 0.199 yearly and 0.867 ROC-AUC, level with VIEWS.
- **Update:** notebooks 07 and 08 read the latest notebook 04 test batch. Re-run after 2026-12-13, notebook 07 gives LightGBM 0.426 (pooled), 0.527 (yearly) and 0.381 (within-year ranks) instead of the values in the table. The other rows are unchanged.

### 4.2 Robustness of the gap

| Test | E2 − VIEWS | B2 − VIEWS |
|---|---|---|
| Main (ACD, pooled) | +0.148 | +0.173 |
| Leave one onset out (minimum over the 10) | +0.114 | +0.086 |
| First-release ACD labels (Rwanda 2022 → 0) | +0.106 | +0.157 |
| Onsets after ≥ 2 peace years only (549 rows, 6 onsets) | +0.228 | +0.103 |
| GED outcome, pooled | +0.122 | +0.111 |
| GED outcome, yearly mean | +0.115 | +0.115 |
| **Update:** real-time project forecasts (notebook 08, R2), ACD pooled | +0.290 | +0.244 |
| **Update:** real-time forecasts, first-release labels | +0.229 | +0.209 |

**The direction of the gap is robust; its size is not.** Every row rests on 6–11 onsets.

### 4.3 Where the gap is

| K (per year) | E2 hits | B2 hits | VIEWS hits | Persistence hits | False alarms per year at K |
|---|---|---|---|---|---|
| 5 | 7 / 10 | 6 / 10 | 3 / 10 | 4 / 10 | 3.2 (E2) to 4.2 (VIEWS) |
| 10 | 7 | 7 | 5 | 5 | 8.2 to 8.8 |
| 20 | 7 | 7 | 7 | 8 | 18.2 |

- The whole difference is in the **top 5 per year**. At top 20 every system catches 7 of 10, and persistence catches 8.
- In the top 5, E2's hits are dominated by restarts of conflicts that paused for one year (Angola 2022 and 2024, Rwanda 2022, Iran 2023). The 14 rows with one year of peace hold 4 of the 10 onsets; the median rank of those rows is 2.5 for E2 and 6.5 for VIEWS.
- With about 1.8% of rows positive (2.5 onsets a year), a watch list of 20 countries carries about 18 false alarms a year for every system.

### 4.4 Significance claims

- Notebook 07 reports "significantly better" when the 90% paired country-bootstrap interval excludes 0.
- Lower bounds on the GED outcome are +0.007 to +0.029, with 11 onsets.
- With 5 models × 3 row subsets (all, no interstate war, GED) × 2 aggregations, several intervals excluding 0 is expected even with modest true differences. No adjustment was made.
- The bootstrap resamples about 140 countries, of which about 10 carry an onset, so the PR-AUC distribution is coarse.
- **Post-hoc choices:** the committed version of notebook 07 (`52c24f5`) had no GED re-test, no yearly metric and no "significant" claim; the README called the result "suggestive rather than conclusive". These analyses were added in uncommitted changes after the first result. That is not wrong in itself, but it raises the evidence bar for the strengthened conclusion.

## 5. Metrics

**Prevalence:**
- one-year onset: 3.1% of at-risk rows overall, 2.2% in the test, 1.8% in the VIEWS window;
- five-year onset: 10%.

| Metric | Used? | Appropriate for rare conflict onsets? | Recommendation |
|---|---|---|---|
| Accuracy | No | No: 97% accuracy by predicting "no onset" | Keep out |
| ROC-AUC | Yes, secondary | Partly. Insensitive to prevalence and dominated by the many easy negatives. All models are 0.85–0.93, so it barely separates them. | Keep as secondary |
| **PR-AUC (average precision)** | Yes, primary | Yes for ranking at the top. Unstable with 10–30 positives (one onset can move it by 0.05–0.1), and not comparable across periods with different prevalence. | Keep. Report per year, with lift (PR-AUC ÷ prevalence) and the number of distinct events. |
| Brier score and Brier skill | Yes (notebooks 04, 06) | Yes for probability quality. Only meaningful when the forecast probabilities refer to the same event as the outcome, so it cannot be computed for VIEWS here. | Keep. Add a decomposition into reliability and resolution. |
| Log loss | No | Yes. It penalizes confident misses, which matter for "surprise" onsets (Haiti 2024 at p = 0.005). | Add |
| Calibration (slope, intercept, reliability by fifths) | Yes | Yes. It already revealed the shift from under- to over-forecasting between periods. In the VIEWS window, E2's mean forecast is 2.9% against 1.8% observed. | Keep. Add intervals. |
| Precision@K, Recall@K | Top-20 recall only | Yes: closest to a watch-list use | Report K = 5, 10, 20 per year, with precision |
| Recall at fixed precision | No | Useful for operational thresholds. Unstable with so few positives. | Add for pooled periods only |
| False alarms per year | No | Yes. It makes the cost of a watch list explicit (about 18 a year at K = 20). | Add |
| Event-level metrics | No | Needed for the five-year target and repeated conflicts | Add: the best rank before each distinct onset |

## 6. Recommended corrections

1. **Pre-specify the protocol** for every remaining comparison, in particular the scoring of the 2026 forecasts: one primary model (E2 or B2), one outcome, one metric (per-year PR-AUC or precision@10), the baselines (B1, persistence), and how VIEWS's score is built.
2. **Report per-year metrics as the headline.** Use pooled metrics only for models on a consistent scale.
3. **Report the number of distinct conflicts** and resample by conflict as well as by country.
4. **Replace "significant" with interval statements.** If tests are kept, adjust for the number of comparisons.
5. **Add log loss, precision@K, recall@K, false alarms per year, and event-level metrics** for the five-year target.
6. **Rerun notebook 04's protocol on a real-time-feasible panel** ([data_leakage_audit.md](data_leakage_audit.md) §5), as a separate experiment that does not overwrite the existing one. **Update:** done in notebook 08 (MLflow experiment `conflict-onset-realtime`). See [initial_audit.md](initial_audit.md) §5.
7. **Declare 2025 onward the first untouched test period,** and do not revisit 2017–2024 for model selection.
