# VIEWS comparability audit

*Part of the forensic audit of 2026-12-05 (overview: [initial_audit.md](initial_audit.md)). Every VIEWS number below comes from the VIEWS run files downloaded by notebook 07 (`data/raw/views/`) or from VIEWS's own documentation. No VIEWS result was estimated or invented. Recomputations: [audit_checks/audit_views.py](audit_checks/audit_views.py), [audit_checks/audit_firstrelease.py](audit_checks/audit_firstrelease.py). Updated 2026-12-13 with the real-time comparison of [notebook 08](../notebooks/08_realtime_backtest.ipynb) (marked **Update**); the original findings are kept.*

## Summary

- **VIEWS and this project do not forecast the same thing.** VIEWS forecasts the **number of state-based battle deaths per country-month**, where they occur, 1–36 months ahead, for every country. It also gives the probability of at least **25 deaths in a country-month**.
- This project forecasts whether a **country at peace** will have an **ACD civil conflict** (located by contested government or territory, 25 deaths per conflict-year) **in the next calendar year**.
- Notebook 07 recognizes this and compares rankings only. The comparison is nonetheless **not equivalent** on:
  - the outcome;
  - the location rule;
  - the threshold;
  - the population;
  - the time unit;
  - the information set (real-time vs revised backtest);
  - the aggregation across three VIEWS model generations.
- **Verdict.** The comparison shows that, **among countries at peace, VIEWS's expected-fatality ranking is a weak predictor of ACD civil onsets**. A rule with no fitted parameters also beats it. It does **not** show that the project forecasts conflict better than VIEWS.
- **Update (2026-12-13).** With forecasts built only from information available in real time, the project's models still rank these onsets well above VIEWS:
  - E2 0.409 and B2 0.364, against VIEWS 0.119;
  - inputs: the ACD release of the time plus UCDP Candidate events, as VIEWS used.

  The information set is therefore not what separates the two. The persistence rule, rebuilt from real-time Candidate data, only matches VIEWS (0.128). The verdict above is unchanged.

---

## 1. What VIEWS predicts (verified)

Sources: [VIEWS fatalities002 model page](https://viewsforecasting.org/model/fatalities002/), [VIEWS FAQ / definitions](https://viewsforecasting.org/methodology/definitions), [VIEWS models archive](https://viewsforecasting.org/models/), [VIEWS API README](https://github.com/prio-data/views_api). Checked on 2026-12-05.

| Aspect | VIEWS | Source |
|---|---|---|
| Violence type | State-based conflict as defined by UCDP: "inter- or intrastate armed conflicts over government or territory", with at least one government party. **Includes wars between states.** | fatalities002 page |
| Main outcome | "Point predictions for the number of fatalities per country-month and PRIO-GRID month" | fatalities002 page |
| Probability outcome | "Predicted probability of at least 25 battle-related deaths (BRDs) per country-month and at least 1 BRD per PRIO-GRID-month" | fatalities002 page; FAQ |
| Horizon | 1–36 months, "a rolling 3-year window" | fatalities002 page; FAQ |
| Units | Country-month (Gleditsch & Ward list with CShapes boundaries); PRIO-GRID 0.5° cells for Africa and the Middle East | FAQ; fatalities002 page |
| Real-time input | UCDP Candidate data monthly, "a monthly substitute for the UCDP GED data", up to the last month available | FAQ |
| Run names | "The name of each data release … reflects the last month of input data". For example, `fatalities002_2023_08_t01` uses data to August 2023 and forecasts September 2023 to August 2026. | FAQ |
| Model generations | `fatalities001` "in use between January 2022 – March 2023". `fatalities002` since early 2023. `fatalities003` released in November 2025, alongside `fatalities002`. | Models archive; fatalities002 page |
| Evaluation | Data split into partitions for "true forecasting" and for "evaluating historic forecasts". Calibration and testing periods of 48 months each. Forecasts evaluated against the "final and annual UCDP GED dataset". | FAQ |
| Evaluation metrics | **Not verified in this audit.** The fatalities002 documentation PDF could not be read as text. | — |
| Archived forecasts | Available through the API by run name (alpha API) | API README; notebook 07 |

**Were the runs real-time?** Each run's model generation was operational when its name says it was produced:
- `fatalities001_2021_12` and `_2022_12` fall inside fatalities001's January 2022 – March 2023 period;
- `fatalities002_2023_12` and `_2024_12` fall after fatalities002's early-2023 release;
- `fatalities003_2025_12` falls after its November 2025 release.

That is consistent with genuine real-time forecasts. No page states explicitly that these runs were not regenerated later, so this is **likely but not confirmed**.

## 2. What the project predicts

`conflict_onset_t1`: among countries with no ACD civil conflict in year t, whether at least one ACD conflict of type 3 or 4 located in the country (contested government or territory) reaches 25 battle deaths in t+1. Forecasts for 2022–2025 are notebook 04's test-period backtests, made in November 2026 from 2025–2026 data vintages. Details in [target_audit.md](target_audit.md).

## 3. Equivalence of the two tasks

| Dimension | Project | VIEWS (as scored in notebook 07) | Equivalent? | Who benefits |
|---|---|---|---|---|
| Event | 0→1 switch of the ACD civil-conflict indicator | Count of state-based deaths | **No** | Project. Its model is trained on the event it is scored on. |
| Conflicts counted | Intrastate (types 3 and 4) | All state-based, including interstate | No. Notebook 07 tests this by dropping interstate-war rows and by a GED outcome. | Project on the ACD outcome |
| Where a conflict counts | Contested government or territory (`gwno_loc`) | Where each death occurs | **No.** Rwanda 2022, USA 2019 and Russia 2023 count where little fighting occurred; Lebanon 2023–2025 is the reverse. | Project on the ACD outcome |
| Threshold | 25 per conflict per calendar year | Expected deaths (no threshold); probability of 25 per country-*month* | **No.** Notebook 07's `P(any month ≥ 25)` is a stricter event than 25 a year. | Project |
| Population scored | Countries at peace by ACD in t (about 140 a year) | VIEWS is built for all 191 countries, and most fatalities occur in ongoing wars | **No.** The subset is defined by the project's own construct. | Project |
| Time unit | Calendar year | 12 monthly forecasts summed (steps 1–12) | Acceptable for ranking. Summing monthly expected deaths gives a valid yearly expected count. | Neutral |
| Forecast issued | Nominally the end of year t. **Real-time impossible**: ACD for year t appears in spring or mid t+1, and many structural series 1–2 years later. | Run with data to December t, issued in January t+1 | **No** | Project |
| Information set | Final UCDP 26.1 (with retroactive labels) and revised 2025–2026 structural data | Real-time UCDP Candidate data | **No** | Project. **Update:** measured in notebook 08, it does not favor the project (§5). |
| Labels used for scoring | UCDP 26.1, the same vintage used for training | — | Rwanda 2022 was added after the release of 2023 | Project (§5) |
| Model consistency across years | One model specification, rolling retraining | Three generations (001, 002, 002 and 003 for 2026) with different output scales | Pooling is unfair to VIEWS (§5) | Project |
| Model selection | 5 project models shown; the best is LightGBM (not the chosen model) | One VIEWS score (plus one secondary) | No: best-of-several selection | Project |

**Monthly vs annual.** Aggregating VIEWS's monthly forecasts to a year is **not the main problem**. Summing 12 monthly expected fatalities is a legitimate yearly score for ranking. The unfairness comes from the outcome, the location rule, the threshold, the population and the information set. The secondary score `1 − Π(1 − p_month)` is the probability of at least one month with 25+ deaths. It is a different event from 25 deaths in a year, and it ranks worse, as expected.

**Implementation details worth noting** (not errors):
- For `fatalities001` runs, the notebook converts `sc_cm_sb_main` with `expm1`, assuming it is ln(1 + fatalities). The `fatalities003` file pairs `main_mean_ln` and `main_mean` exactly in that relationship (for example 2.185 → 7.89). The meaning of the `fatalities001` column was not confirmed from VIEWS documentation.
- `expm1` of a log-scale point prediction is not an expected value. For ranking within one run this barely matters; across runs it adds to the scale problem.
- All 563 project country-years matched a VIEWS country by Gleditsch-Ward code.

## 4. Results reproduced

The notebook 07 numbers were reproduced exactly:
- ACD outcome: 563 rows, 10 onsets. E2 0.268, B2 0.292, LightGBM 0.420, VIEWS 0.119 PR-AUC.
- GED outcome: 551 rows, 11 onsets. E2 0.199, B2 0.187, VIEWS 0.077.

## 5. Stress tests of the comparison

| Test | Result | Reading |
|---|---|---|
| **Naive persistence** (GED state-based deaths in t) | PR-AUC 0.161 (ACD), 0.165 (GED); ROC-AUC 0.897, 0.882. VIEWS: 0.119, 0.077; 0.852, 0.787. | A rule with no fitted parameters beats VIEWS on this subset. The subset and task, not the project's modeling, explain most of the gap. **Update:** this uses final GED. Built from the Candidate data available in real time, persistence scores 0.128, level with VIEWS (+0.009, 90% interval −0.083 to +0.083). |
| **Per-year instead of pooled** | VIEWS 0.248 (ACD), 0.116 (GED). E2 0.420, 0.231; B2 0.356, 0.231. | Pooling halves VIEWS's score. The headline "0.12 for VIEWS" uses the pooled value. |
| **Within-year percentile ranks, pooled** | VIEWS 0.110; E2 0.255; B2 0.209 (ACD) | Once scales are removed the gap remains. It is not only a scale artifact. |
| **First-release UCDP labels** (one change: Rwanda 2022 → 0) | VIEWS 0.125; E2 0.231; B2 0.282; LightGBM 0.346 | The gap shrinks. The best model loses 0.074 from one retroactive label. |
| **Leave one onset out** | Minimum gap E2 − VIEWS +0.114, B2 − VIEWS +0.086 | No single onset creates the gap |
| **Onsets after ≥ 2 years of peace** (6 onsets) | E2 0.334, B2 0.209, VIEWS 0.106 | The gap is not only due to restarts after one quiet year, but rests on 6 events |
| **Update: real-time project forecasts** (notebook 08, R2: ACD release of the time plus Candidate events for Y−1; structural data lagged to publication) | E2 0.409 (yearly 0.480), B2 0.364 (0.436), B1 0.212. vs VIEWS: E2 +0.290 (90% interval +0.031 to +0.521), B2 +0.244 (+0.008 to +0.440). First-release labels: E2 0.354, VIEWS 0.125 (+0.229, −0.033 to +0.471). | The gap is larger than with notebook 04's backtest forecasts (+0.148). The information asymmetry does not explain it. The difference between the two runs (0.268 vs 0.409 for E2, from a few changed ranks) also shows how unstable 10 onsets are. |
| **Where the hits are** | Top 5 per year: E2 7/10, B2 6/10, VIEWS 3/10. Top 20: all 7/10, persistence 8/10. | The whole difference is in the first five places. 4 of the 10 onsets are restarts after one quiet year: 14 such rows, a 29% onset rate, median rank 2.5 for E2 and 6.5 for VIEWS. |
| **VIEWS's top places without an onset** | Ukraine (interstate war), Lebanon (Israel–Hezbollah, ACD-coded under Israel), Mexico, Brazil, Venezuela, Ecuador, Tanzania (no GED state-based deaths the next year) | These are the rows where VIEWS's purpose (all state-based fatalities) and its candidate input data diverge from the scored target. Why VIEWS ranks Mexico and Brazil high cannot be determined from these files. **Update:** UCDP Candidate data codes state-based events whose conflict is not yet identified under placeholder conflicts (`XXX<country code>`). Counting them puts Mexico (2021, 2022, 2024) and Brazil (2022–2024) in conflict. This is a plausible cause, but whether VIEWS's input uses these events was not verified. |

## 6. Which issues explain the apparent superiority

In order of estimated weight. The weights are qualitative judgements, based on the tests above:

1. **Task and population mismatch.** VIEWS ranks by expected fatalities, which among peaceful countries are led by places with violence that is not an ACD civil onset. Shown by the persistence rule, which beats VIEWS with no model.
2. **The target rewards restarts of intermittent conflicts**, which conflict-history models place first. PR-AUC puts most weight on the first ranks. Shown by the top-5 hits and the 14 one-year-pause rows.
3. **Location rule.** ACD onsets fought elsewhere (Rwanda, Russia 2023) are hits for history models and misses for a model of where deaths occur.
4. **Pooling across VIEWS model generations**, which halves VIEWS's PR-AUC.
5. **Information asymmetry.** Revised data and retroactive labels; a backtest against real-time forecasts. **Update:** removed. Measured in notebook 08, it does not explain the gap (§5).
6. **Small sample, several models and post-hoc analyses** (GED re-test and yearly metric added after the first result), presented as "significant".

**What survives:** in every test, the project's history-based models rank these specific onsets above VIEWS. That is a fair, narrow finding about one task. It is not evidence of general superiority.

## 7. What a fair comparison requires

1. **Pre-register the 2026 scoring now**, before UCDP 27.1 and GED 27.1 are published. Both forecasts are already frozen (`ML.ONSET_FORECAST`, `fatalities003_2025_12_t01`). Fix in advance:
   - the outcome(s);
   - the rows;
   - VIEWS's score;
   - the metric (per-year);
   - the baselines (B1, persistence).

   This is the only comparison in which neither system had information about the outcome. It will have very few onsets, so plan to accumulate several years.
2. **Score both systems on a task both claim to forecast**, for example *at least 25 GED state-based deaths located in the country in year Y*, for **all** countries (not only those at peace). The project would need a model for this outcome. Report onset and continuation separately.
3. **If the onset task is kept,** define the at-risk set from GED (fewer than 25 located deaths in t), not from ACD. Use VIEWS's own probability output with a threshold consistent with the outcome, and report per-year rankings.
4. **Give the project's forecasts a real-time information set** (**Update:** done in notebook 08, except for past vintages of the structural data):
   - UCDP Candidate or first-release data for t;
   - structural features lagged to their publication;
   - first-release labels.
5. **Always include trivial baselines** (persistence, time at peace) next to VIEWS. If they also beat VIEWS, the difference is about the task.
6. **Freeze copies** of the VIEWS runs and GED files used, with their download date, because the API is in alpha.
7. **Wording.** Use "on this task, ranked X higher than VIEWS's fatality forecasts", not "outperforms VIEWS".
