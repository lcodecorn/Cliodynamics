# Forecasting civil conflict onset: a cliodynamics-inspired approach

*Phase 7 write-up: question, method, results and limitations. December 2026.*

## Summary

This project builds a country-year panel of conflict history and structural indicators for 176 states (1990–2025) in Snowflake with dbt. It then asks whether the structural pressures described by Peter Turchin's structural-demographic theory help forecast the **onset of civil armed conflict one year ahead**.

- **Conflict history is the dominant signal.** A logistic regression on three conflict-history features reaches a PR-AUC of **0.34** on a locked test period (2017–2024, 25 onsets), where a random model scores 0.02. It puts **80% of onsets** in each year's top-20 list.
- **Structural features do not reliably improve the one-year forecast.** Adding them looked promising on the validation period (PR-AUC +0.07), but the gain did not replicate on the test period. Across both periods (54 onsets), no structural model is significantly better than conflict history alone.
- **They still carry real information, which overlaps with conflict history.** On their own, structural features match conflict history. Governance indicators, especially respect for physical integrity rights, and two of the cliodynamic indices are among the features the models rely on most. Their contribution shows in onsets after a long peace, which conflict history cannot see, and in ranking metrics.
- **The chosen model is E2**, an average of a logistic regression with structural features and LightGBM on conflict history. It ranked countries best in both evaluation periods (ROC-AUC 0.91 and 0.93). It produces the **2026 forecast**: about 3.5 expected onsets among the 142 countries without civil conflict in 2025, led by Chad, Uganda and Russia.
- **Composite indices are weaker than their parts.** The Political Stress Index has a moderate signal (AUC 0.61), below some of its own components, and its "rising pressure" version has none one year ahead. Turchin's theory describes pressures that build over decades, while the exact year of an onset depends on triggers that annual data does not capture.
- **A five-year horizon does not change the picture.** Forecasting onset within five years, where structural pressure should matter more, structural features again give no reliable gain over conflict history. The direction of the small, non-significant difference flips between periods, and the features do not help for long-peaceful countries either (section 8).
- **Much of conflict history's lead comes from what the target counts.** A review of all 152 onsets found that 47% are not new conflicts. They are relapses, restarts after a single quiet year, conflicts fought mostly abroad, or by-products of a war between states. Their share rises from 40% of onsets in 1991–2011 to 72% in 2018–2025, and conflict history anticipates almost all of them (section 10).
- **A pre-registered re-test on onsets after real peace is inconclusive.** On onsets after at least two years of peace, fought at home, the full model does not beat conflict history: PR-AUC difference −0.014, 90% interval −0.058 to +0.047. The closest thing to a gain is on genuinely new armed conflicts: +0.045, interval −0.005 to +0.114.
- **A second pre-registered test, on years no model had seen, points the same way without settling it.** The panel was extended back to 1946. Each year of 1960–1989 was forecast with only earlier years, on 88 new armed conflicts.
  - The full model's gain over conflict history is +0.012 in PR-AUC (90% interval −0.002 to +0.037): **inconclusive by the rule fixed in advance, but every comparison is positive.** LightGBM with structural features (+0.023, interval +0.008 to +0.052) clears zero.
  - New conflicts stay close to unforecastable one year ahead: the best PR-AUC is under three times random (section 11).
- **On one narrow task, its models rank onsets higher than VIEWS**, the reference system for forecasting political violence. The task is spotting new conflicts among countries at peace, not what VIEWS is built for: forecasting fatalities, most of which occur in ongoing wars (section 9).
  - **On this project's target** (civil conflict onsets of 2022–2025): a PR-AUC of 0.26–0.42, against 0.12 for VIEWS's fatality forecasts.
  - **On VIEWS's own definition**, built from UCDP's event data: 0.18–0.24 against 0.08.
  - **With real-time data**, using only what was published when each forecast would have been made, as VIEWS did, the gap remains.
  - **The result is suggestive, not conclusive.** It rests on 10–11 onsets, with wide uncertainty intervals.

---

## 1. Question and approach

**Target.** The onset of a civil armed conflict in year *t+1*, in a country at peace in year *t*. Armed conflict follows the UCDP/PRIO definition: an armed conflict involving the government that causes at least 25 battle-related deaths in a calendar year. Only intrastate conflicts (types 3 and 4) count. Wars between states, such as Russia–Ukraine since 2022, are not civil conflicts (see section 12).

**Unit and sample.** Country-years from 1990. A country already in civil conflict in year *t* cannot have an onset, so it is excluded from the onset sample. Training an onset model on those years would teach it that being at war predicts peace. This leaves **4,933 at-risk country-years and 152 onsets (3.1%)**.

**Theory.** Turchin's structural-demographic theory explains political instability by three interacting pressures:
- **mass mobilization potential:** falling living standards, urbanization and large youth cohorts;
- **elite mobilization potential:** more elite aspirants than elite positions;
- **state fiscal distress:** debt, deficits and weak revenue.

Each pressure is measured with indicators from several sources (section 2) and combined into indices (section 3). Every model is then tested against simple baselines (sections 4 to 6).

## 2. Data and pipeline

| Domain | Source |
|---|---|
| Conflict (target and history) | UCDP/PRIO Armed Conflict Dataset 26.1 |
| Governance | V-Dem v16 |
| Economy, society, military spending | World Bank WDI |
| Demography | UN World Population Prospects 2024 |
| Ethnic exclusion | Ethnic Power Relations (EPR Core 2021) |
| Inequality | World Inequality Database |
| Public finances | IMF World Economic Outlook (April 2025) |
| Borders | COW Direct Contiguity 3.2 |
| Country universe | Gleditsch-Ward list of independent states |

Every source is loaded into Snowflake as raw text. dbt then types, cleans and harmonizes it to one country universe, the **Gleditsch-Ward list**, whose codes UCDP uses. This is the main data-engineering problem of conflict data: Yugoslavia and Serbia, Czechoslovakia, Sudan and South Sudan, or Kosovo all need explicit rules (see [definitions.md](definitions.md)). The final panel has **176 states and about 60 variables**. All definitions and source details are in [definitions.md](definitions.md) and [sources.md](sources.md).

Three rules shape the data:
- **Nothing from the future.** Every feature is measured in year *t* to forecast *t+1*.
- **Non-observed values are flagged, not hidden.** Population projections, IMF estimates and ethnic-power data carried forward after its last year each have a flag.
- **Missing data is kept and modeled.** It is not random: countries in conflict, such as Somalia, Afghanistan, Syria or South Sudan, are among the least covered ([data_quality.md](data_quality.md)). The models therefore receive a missing-value indicator for each feature.

## 3. Cliodynamic indices

Each pressure is built from 3 or 4 components, each converted to a **percentile rank among countries in the same year**:

| Index | Components |
|---|---|
| Mass mobilization potential (MMP) | low bottom-50% income share, urban share, youth bulge |
| Elite mobilization potential (EMP) | tertiary enrollment relative to income level, youth unemployment, top-1% income share, excluded ethnic population |
| State fiscal distress (SFD) | government debt, fiscal deficit, low revenue, political corruption |
| Political Stress Index (PSI) | MMP × EMP × SFD |

A **dynamic** version measures how fast each pressure rises compared with the country's own previous five years.

**Results (notebook 03).**
- **The level PSI has a moderate signal:** the onset rate rises from 1.1% in its lowest quintile to 4.0% in its highest (ROC-AUC 0.61).
- **Some of its own components do better on their own:** youth bulge (0.72) and political corruption (0.71).
- **Two components point the "wrong" way across countries:** urban share and tertiary enrollment mostly measure development, so they dilute the index.
- **The dynamic PSI has no signal one year ahead (0.49).** Structural pressure builds over years or decades; the year an onset happens depends on other factors.

## 4. Evaluation design

With so few onsets, the evaluation design matters as much as the model.

![Conflict onsets per year by evaluation period](figures/onsets_by_period.png)

- **Three periods, defined on the feature year:**
  - **development**, 1990–2010 (98 onsets): training only;
  - **validation**, 2011–2016 (29 onsets): comparing models and choosing settings;
  - **test**, 2017–2024 (25 onsets): **locked**, and evaluated once on models frozen beforehand.
- **Rolling-origin forecasting.** Each year is forecast by a model retrained on all earlier years only, as it would be used in practice.
- **Metrics.**
  - **PR-AUC** (average precision) is the main metric, because positives are rare.
  - **ROC-AUC** measures the overall ranking.
  - **Brier skill** measures the quality of the probabilities, relative to a constant forecast.
  - **Top-20 recall** is the share of onsets that were in that year's 20 highest-risk countries: a practical "watch list" measure.
- **Uncertainty.** 90% intervals come from a bootstrap that resamples whole countries. Two models are compared through the **paired** difference in PR-AUC, which cancels the noise they share.
- **Tracking.** Every model is logged to MLflow with its settings, metrics, features and forecasts: about 30 runs per execution of the modeling notebook.

## 5. Models

| Model | Description |
|---|---|
| B0 · constant rate | Every country gets the training onset rate (no skill) |
| B1 · time at peace | Historical onset rate by years since the last conflict |
| **B2 · conflict history** | Logistic regression on years since the last conflict, conflict years since 1946, and neighbors in conflict |
| Logistic regression | B2's three features plus about 50 structural features (V-Dem, WDI, WPP, EPR, WID, WEO, cliodynamic indices), with missing-value indicators and L2 regularization |
| LightGBM | Gradient-boosted trees, small and strongly regularized, on the same features or on conflict history only |
| **E2 · ensemble** | Average of the logistic regression (all features) and LightGBM (conflict history only) |

The roadmap's first baseline, "conflict last year", cannot work for onset: every at-risk country is at peace in year *t*, so the rule gives everyone the same score. Its natural counterpart is **time since the last conflict**. Countries relapse much more often just after a conflict: 23% had a new onset in the first year after a conflict ended (1990–2010), against 1.3% of countries with no conflict since 1946. This is the "conflict trap".

## 6. Results

### Validation period (feature years 2011–2016, 29 onsets)

| Model | PR-AUC | ROC-AUC | Brier skill | Top-20 recall |
|---|---|---|---|---|
| **E2 · ensemble** | **0.356** | **0.914** | **0.178** | 0.76 |
| Logistic regression, all structural | 0.355 | 0.868 | 0.176 | 0.72 |
| LightGBM, all structural | 0.316 | 0.901 | 0.133 | 0.69 |
| LightGBM, history only | 0.310 | 0.904 | 0.157 | **0.79** |
| B1 · time at peace | 0.324 | 0.823 | 0.122 | 0.66 |
| B2 · conflict history | 0.284 | 0.890 | 0.150 | 0.69 |

- **Structural features looked helpful on validation.** Every feature group added to B2 had a positive effect. The largest came from **governance** (+0.055 PR-AUC) and the **cliodynamic indices** (+0.033). But no interval excluded zero: the full logistic model's +0.071 had an interval of −0.027 to +0.133.
- **LightGBM did not beat the logistic regression.** The hyperparameter search preferred its smallest, most constrained trees, a sign that extra flexibility mostly fits noise with so few onsets.
- **Recalibration was not needed.** E2's probabilities were well calibrated on its own past forecasts (calibration slope 1.01), so recalibration brought nothing.

### Test period: the final result (feature years 2017–2024, 25 onsets)

![PR-AUC on the test period](figures/test_pr_auc.png)

| Model | PR-AUC (90% interval) | Difference from B2 (90% interval) | ROC-AUC | Top-20 recall |
|---|---|---|---|---|
| **B2 · conflict history** | **0.338** (0.19–0.51) | | 0.922 | 0.80 |
| LightGBM, all structural | 0.312 | −0.026 (−0.167 to +0.121) | 0.923 | 0.80 |
| E2 · ensemble | 0.278 | −0.059 (−0.140 to +0.048) | **0.926** | **0.84** |
| Logistic regression, all structural | 0.255 | −0.082 (−0.173 to +0.019) | 0.923 | 0.80 |
| B1 · time at peace | 0.215 | −0.123 (−0.241 to −0.008) | 0.878 | 0.84 |

- **The validation gain of structural features did not replicate.** On the test, conflict history alone has the best PR-AUC. The structural models are below it, though not significantly. E2 keeps the best ranking metrics, by a margin of one onset.
- **The two periods disagree because of the mix of onsets.**
  - Test onsets were mostly **relapses**: 76% came within six years of a previous conflict, against 62% in validation.
  - Conflict history is exactly what predicts relapses, so B2's lift over a random model rose from 8 on validation to 15 on the test.
  - **Onsets after a long peace**, where structural features help, were rarer in the test: 5 of 25 after 15 or more years of peace, against 9 of 29 in validation.
- **Long-peace onsets remain the hard cases.** E2 caught Burkina Faso 2018 (rank 14; rank 32 for B2). Every model missed Tanzania 2020, Benin and Togo 2022, and Haiti 2024.
- **Calibration flips between periods.** The models under-forecast the highest risks on validation (more onsets than past patterns suggested) and over-forecast them on the test (fewer onsets). The overall level of risk shifts from one period to the next in ways that no model trained on the past anticipates.
- **Robustness.** Training without projected, estimated or carried-forward values did not change the conclusions. Performance in the years with such values (2022–2024) matched the earlier test years.

### What the models rely on

![LightGBM importance by feature group](figures/shap_by_group.png)

According to SHAP values, LightGBM relies most on **governance**, more than on economy or conflict history. The single strongest feature is **respect for physical integrity rights**, where political killings, torture and disappearances raise the risk. Next come years since the last conflict, population, neighbors in conflict, rising fiscal distress and the elite mobilization index.

This importance does not contradict the test results. Structural features **substitute for conflict history more than they add to it**: the countries that had conflicts in the past are also the poorer, more repressive and faster-growing ones.

## 7. The 2026 forecast

E2 was retrained on every year with a known outcome (feature years 1990–2024) and applied to 2025. Two checks come first:
- its settings must match the run evaluated on the test period in MLflow;
- the forecasting code must reproduce that run's test forecasts exactly, to within 1e-16.

![2026 watch list](figures/watchlist_2026.png)

- **About 3.5 expected onsets** among 142 countries (the conflict-history model B2 gives 3.9). There were 1 to 5 per year in 2021–2025, and the models over-forecast in quieter periods, so this is best read as an upper estimate. **The ranking is the more reliable output.**
- **The watch list is led by recent conflicts:** Chad (48%), Uganda (45%), Russia (32%), Burundi, Azerbaijan, Algeria, the Republic of the Congo, Ukraine, Libya and Egypt. All had a civil conflict within the last six years. As in the test period, relapse is the main risk.
- **Unpublished 2025 values are filled with each country's latest figure.** Several variables (infant mortality, wealth share, tax revenue) were not yet published for 2025. Without the fill, the missing-value indicators would shift every country at once. The fill changes the overall level but not the ranking: rank correlation 0.985, and 19 of the top 20 countries are the same.
- **Each forecast is broken down into feature contributions** in the app. For example, Ukraine's rank comes largely from its wartime military spending (39.6% of GDP) and from unemployment figures that have not been published since 2022. Part of its risk therefore reflects the interstate war's effects on its data, rather than signals of a new civil conflict.

![What drives Ukraine's forecast](figures/contributions_ukraine.png)

The forecast is stored in Snowflake (`ML.ONSET_FORECAST`, with contributions in `ML.ONSET_FORECAST_CONTRIBUTIONS`). It is shown in the Streamlit app as a risk map, a watch list and a country lookup.

## 8. A five-year horizon

The one-year results leave one fair objection: structural pressure builds over years, so predicting the exact *year* of an onset may be the wrong test. Notebook 06 repeats the analysis for **onset within five years** (`conflict_onset_5y`): a civil conflict in any year from t+1 to t+5, for a country at peace in t. With complete windows up to feature year 2020, this gives 4,368 at-risk country-years, 10% of them positive.

**The evaluation is adapted to overlapping windows.**
- **A five-year gap.** One onset makes up to five consecutive years positive, and a row's outcome is only known five years later. So a forecast made from year Y is trained only on rows up to Y−5.
- **Periods.** Validation covers feature years 2006–2012 and the test 2013–2020.
- **Pre-registration.** The rules for choosing settings and the list of models tested were fixed in the code before any result was seen. The test was then evaluated once.

![Gain from structural features, one-year vs five-year horizon](figures/horizon_comparison.png)

| PR-AUC change relative to B2 | 1 year, validation | 1 year, test | 5 years, validation | 5 years, test |
|---|---|---|---|---|
| Logistic, all structural | +25% | −24% | −6% | +8% |
| Ensemble E2 | +25% | −18% | 0% | +6% |

- **No reliable gain at either horizon.** Every interval includes zero, and the sign flips between periods: structural features led on validation at one year, and on the test at five years.
- **Conflict history still dominates.** At five years, a model with structural features alone is significantly weaker than conflict history on validation (PR-AUC 0.32 vs 0.46).
- **On the test**, the logistic regression with structural features is slightly ahead (0.61 vs 0.57, interval −0.02 to +0.12), but validation pointed the other way.
- **Long-peaceful countries:** structural features do not identify their future conflicts better than conflict history. On validation they were significantly worse for countries at peace for 15 years or more.

Across two horizons and four evaluation periods, structural indicators never reliably add to conflict history. They carry real information, but it largely duplicates what past violence already says. This matches a common finding in conflict forecasting, where past violence and its neighborhood are the strongest predictors.

## 9. Comparison with VIEWS

[VIEWS](https://viewsforecasting.org) (Uppsala University and PRIO) publishes monthly forecasts of state-based conflict fatalities for every country. Notebook 07 compares its forecasts with this project's test-period forecasts, on the same at-risk country-years. Each forecast year 2022–2025 uses the VIEWS run made with data up to the previous December, scored on the onsets of this project's target.

The two systems forecast different things: civil conflict onsets per year here, fatalities in all state-based violence (wars between states included) per month for VIEWS. So only **ranking metrics** are compared, with VIEWS's expected yearly fatalities as its score.

![PR-AUC of both systems, 2022–2025](figures/views_comparison.png)

- **On civil conflict onsets, this project's models rank the onsets higher.**
  - VIEWS reaches a PR-AUC of 0.12. This project's models reach 0.26 to 0.42, with ROC-AUC 0.89–0.90 against 0.85.
  - Every system caught 7 of the 10 onsets in its yearly top 20, so the difference is at the very top of the list.
  - Without the country-years of wars between states (8 onsets left), the 90% interval of the difference from VIEWS excludes zero for every model except B1. For example, E2 is +0.16 (interval +0.03 to +0.41). With 8 onsets, and several models, outcomes and aggregations compared, this is weak evidence.
- **VIEWS's first places go to violence that is not a new civil conflict, or to none at all:**
  - the war in Ukraine;
  - Lebanon, where Israel and Hezbollah fight, but which UCDP's conflict dataset codes under Israel, the government contested;
  - Mexico, Brazil and Tanzania, where no state-based deaths followed (see the re-test below).
  
  VIEWS also ranked some onsets low: Uganda 2022 was 30th, against 3rd for E2. It did better on Benin 2022 (11th, against 32nd).
- **Re-tested on VIEWS's own definition, the result holds.** The comparison above scores VIEWS on this project's target. Notebook 07 also scores the same forecasts on an outcome built from the **UCDP Georeferenced Event Dataset (GED)**, the event data VIEWS is trained on: 25 or more state-based deaths located in the country in the year, after fewer than 25 the year before. Wars between states count, and deaths count in the country where they occur.
  - The two definitions agree on only 5 onsets. GED adds clashes between states (Armenia and Tajikistan 2022, Cambodia 2025), the war in Ukraine reaching Russia (2022) and the fighting in Lebanon (2023). It drops Rwanda 2022, whose fighting with the FDLR was mostly in DR Congo.
  - On the GED outcome (551 country-years, 11 onsets), this project's models reach a PR-AUC of 0.18–0.24, against 0.08 for VIEWS. For every model except B1, the 90% interval of the difference excludes zero, but only just. For example, E2 is +0.12 (interval +0.03 to +0.35) and B2 +0.11 (+0.02 to +0.26).
  - Pooling the four years into one ranking hurts VIEWS most, because its overall level changes between runs and model generations. Averaging the PR-AUC of each year instead doubles VIEWS's score, which stays the lowest on the GED outcome (0.12, against 0.23 for E2 and B2).
  - VIEWS's top places also miss on its own definition. Mexico (1st in 2023 and 2025), Brazil (top 3 every year), Venezuela and Ecuador had no state-based deaths the next year. Mexico, Brazil and Ecuador have heavy non-state, criminal violence in GED, but the comparison cannot show whether that is why VIEWS ranks them high.
- **This is not a verdict on VIEWS.**
  - It is built to forecast fatalities, most of which occur in ongoing wars, and is evaluated on that. Countries at peace, the only rows scored here, are a small part of that task. The GED re-test removes the difference in definitions, not the difference in purpose.
  - Notebook 07 uses this project's backtest forecasts, built from final, revised data, while VIEWS used the monthly data available at the time. Notebook 08 removes that advantage. Its forecasts use only the UCDP releases and preliminary event data available in January of each year, with structural data lagged to their publication. With these forecasts, the gap remains: E2 scores 0.41 against 0.12.
  - Ranking countries by state-based deaths in the previous year, with no model, also does better than VIEWS with final data (0.16). With the data available at the time, it only matches VIEWS (0.13).
  - 10 or 11 onsets are very few.
- **The 2026 forecasts agree only loosely.** Rank correlation is 0.25, with 12 of the top 20 in common. Both put Chad, Uganda, Russia, Ukraine and Algeria in their top 10. Scoring both once UCDP 27.1 is out will give a comparison where neither had information about the outcome.

## 10. What the target counts, and a pre-registered re-test

### Every onset reviewed

The target counts every UCDP onset: a country going from no civil conflict to 25 or more battle deaths. That definition mixes very different events. Each of the 152 onsets was classified by rules written down before any verdict, from UCDP's conflict and event data ([reports/onset_review.md](../reports/onset_review.md)):

| Kind of onset | Onsets | Share | 1991–2011 | 2012–2017 | 2018–2025 |
|---|---|---|---|---|---|
| **New:** an armed group fighting this government for the first time | 81 | 53% | 59 | 15 | 7 |
| **Relapse:** the same group back after two or more quiet years | 35 | 23% | 21 | 6 | 8 |
| **Restart:** the same group back after a single quiet year | 25 | 16% | 14 | 6 | 5 |
| **Abroad:** most of the deaths outside the country (Rwanda–FDLR in DR Congo, United States–al-Qaida) | 9 | 6% | 3 | 2 | 4 |
| **Spillover:** produced by a war between states (Iraq 2004, Russia 2023) | 2 | 1% | 1 | 0 | 1 |

- **New conflicts are a shrinking share of onsets:** 60% in 1991–2011, 52% in 2012–2017, 28% in 2018–2025.
- **Conflict history anticipates almost everything that is not new.** In validation and test, 31 of the 32 onsets that are not new conflicts were in both models' yearly top 20. The exception is Mozambique 2013, Renamo returning after twenty quiet years.
- **New conflicts are where structural features show.** On the 22 new conflicts of validation and test, E2 put 12 in its top 20 against 9 for conflict history alone (median rank 16.5 against 25). The largest gains were Tunisia 2013, Malaysia 2013, Cameroon 2015 and Burkina Faso 2018.
- **This explains why validation and test disagreed** (section 6). New conflicts were 52% of the validation onsets but 28% of the test onsets.
- **Four onsets are closer to wars between states than to civil wars,** although UCDP codes them as civil: DR Congo 1996, Georgia 2008, Ukraine 2014 and Azerbaijan 2020. In each, another state's army fought, but UCDP codes that state only as a supporter.

### The re-test

The review suggested a sharper question: **do structural features help on civil conflicts that break out after real peace, on the country's own territory?** It was tested under a protocol fixed before any model was run ([preregistration_peace2.md](preregistration_peace2.md)):
- **Target:** an onset after at least two years of peace, excluding onsets fought abroad or produced by a war between states. That gives 96 onsets, 30 of them in feature years 2011–2024.
- **Models and evaluation:** the six models of section 5 with their frozen settings, rolling-origin forecasts pooled over 2011–2024.
- **Decision rule, fixed in advance:** E2 against B2 on the paired PR-AUC difference. Structural features "improve" the forecast if the 90% interval lies above zero, "worsen" it if below, and the result is "inconclusive" otherwise.

![Onset after real peace: results](figures/peace2_results.png)

| Analysis | Onsets | E2 − B2 PR-AUC (90% interval) |
|---|---|---|
| **Onset after 2+ years of peace, at home** (primary) | 30 | **−0.014** (−0.058 to +0.047) |
| New armed conflict only | 24 | +0.045 (−0.005 to +0.114) |
| Medium-confidence spillovers kept | 31 | −0.004 (−0.049 to +0.049) |
| Interstate-like onsets excluded | 28 | +0.002 (−0.039 to +0.057) |
| 2011–2016 only | 18 | +0.039 (−0.050 to +0.109) |
| 2017–2024 only | 12 | −0.081 (−0.173 to +0.056) |
| *Original target, same years (exploratory)* | 54 | +0.002 (−0.040 to +0.055) |

- **The primary result is inconclusive.** Conflict history alone reaches a PR-AUC of 0.162, the full model 0.149.
- **This target is much harder:** a PR-AUC around 0.15, against 0.30 on the original target over the same years (a random model scores 0.017). The one-year restarts were the easy cases.
- **Ranking and calibration lean towards E2** without deciding anything: ROC-AUC 0.877 against 0.867, 21 against 19 of the 30 onsets in each year's top 20, and better Brier skill and calibration.
- **The closest thing to a gain is on new armed conflicts.** E2 is +0.045, just short of significance. LightGBM with all structural features is the only model whose interval excludes zero (+0.064, +0.015 to +0.153). It is one comparison among several, so it is a lead, not a finding.
- **The two periods still point in opposite directions,** with 18 and 12 onsets.

Removing the restarts and the onsets fought abroad does not reveal a reliable gain from structural features at the one-year horizon. It does locate where a gain would most likely be found, on genuinely new conflicts, and shows why the evidence is so thin there: about 24 events. As the protocol stated in advance, differences below about 0.1 in PR-AUC cannot be separated with so few onsets.

**A 2026 forecast on this target** was stored before UCDP 27.1 is published, with its date and fingerprint ([reports/forecast_2026_peace2.csv](../reports/forecast_2026_peace2.csv)):
- 140 countries at risk, 2.9 expected onsets;
- led by Chad, Uganda, Ukraine, the Republic of the Congo and Algeria;
- Russia and Burundi are not ranked: each had only one quiet year, so their risk is a restart.

## 11. A fresh test: new armed conflicts before 1990

Every result so far comes from years that were looked at several times. The leads for structural features (section 10 and the exploratory notebook 10) all pointed to **new armed conflicts**, where conflict history has nothing to go on. A clean test needed years no model had seen.

**The extended panel.** An optional build of the panel starts in 1946 ([warehouse_migration.md](warehouse_migration.md)): 11,528 country-years, 180 countries, including five states that ended before 1990 (East Germany, South Vietnam, South Yemen, Zanzibar, Tibet). Conflict history, governance (V-Dem), ethnic exclusion (EPR) and borders are complete from 1946, demography (UN WPP) from 1950. The World Bank starts in 1960, inequality data is sparse before 1980, and IMF fiscal data, hence the cliodynamic indices, starts in 1980 ([data_quality.md](data_quality.md)).

**The onsets before 1990** were reviewed by the same rules as the later ones, adapted to the absence of event data before 1989 ([reports/onset_review.md](../reports/onset_review.md), section 6).
- **New conflicts were about 80% of onsets in every decade before 1990.** Their share then falls steadily: 68% in the 1990s, 55% in the 2000s, 49% in the 2010s, 27% in the 2020s (2020–2025).
- Part of the early share comes from decolonisation (the first conflict of a new state is necessarily new) and from UCDP's history starting in 1946.
- The fall since 1990 is clear: civil conflict has increasingly become the same conflicts coming back.

**The test** was pre-registered and committed before it was written ([preregistration_pre1990.md](preregistration_pre1990.md)), then run once (notebook 11, [execution record](preregistration_pre1990_execution.md)).
- **Inputs pinned:** every input, including the panel's contents, is pinned by a fingerprint.
- **Target:** new armed conflicts, meaning a government and an armed group fighting at 25 or more deaths for the first time.
- **Evaluation:** each feature year 1960–1989 is forecast by the frozen models of section 5, trained only on the years before it, from 1946. No row from 1990 or later is used.
- **Events:** 88 new armed conflicts, almost four times the 24 of section 10.

![New armed conflicts before 1990: results](figures/pre1990_results.png)

| Analysis | Events | Difference from conflict history in PR-AUC (90% interval) |
|---|---|---|
| **Primary: full model E2** | 88 | **+0.012** (−0.002 to +0.037) |
| LightGBM, all features | 88 | **+0.023** (+0.008 to +0.052) |
| Onset after real peace, E2 | 89 | +0.008 (−0.004 to +0.026) |
| Possibly fought abroad excluded, E2 | 84 | +0.015 (−0.004 to +0.041) |
| Medium-confidence verdicts excluded, E2 | 77 | +0.010 (−0.003 to +0.036) |
| 1960–1974, E2 | 44 | +0.014 (+0.003 to +0.033) |
| 1975–1989, E2 | 44 | +0.018 (−0.016 to +0.063) |
| Every onset, E2 | 110 | +0.010 (−0.014 to +0.032) |

- **The primary result is inconclusive, narrowly.** The interval crosses zero at −0.002. It also bounds any gain of E2 from above, at about +0.04.
- **Every comparison points the same way.** All eight estimates are positive, and two intervals are above zero:
  - the pre-registered test of the strongest structural model (LightGBM);
  - the first half of the period.
- **E2 is the weakest of the structural models.** It averages a model with structural features with LightGBM on conflict history only, which has almost nothing to work with for new conflicts. This is an observation after the fact. E2 stayed the primary model because it was fixed in advance, so that the model could not be chosen after seeing results.
- **The absolute level is low.** Conflict history alone barely beats random on new conflicts:
  - PR-AUC 0.034 for conflict history, 0.046 for E2, 0.057 for LightGBM, against 0.021 at random;
  - ROC-AUC 0.57–0.69;
  - 24–32% of new conflicts in each year's top 20, against 19% at random.

  The probabilities are poorly calibrated. Structural features move the forecast from barely better than random to somewhat better than random; no model here is a usable early warning for new conflicts one year ahead.

**What this adds.** Across two eras and two pre-registered tests, structural indicators have not produced a statistically reliable gain over conflict history in the primary comparison. On the question closest to Turchin's theory, though, the direction is now consistent everywhere it was tested:
- in 2011–2025 (section 10 and notebook 10);
- before 1990, on almost four times more events, in years no model had seen.

The structural features of this era are mostly governance, demography and ethnic exclusion; the result does not transfer automatically to today, when conflicts are increasingly relapses.

## 12. Limitations

- **Few events.** 54 onsets across validation and test are too few to separate models whose PR-AUC differs by less than about 0.1. Onsets after real peace number only 30 in the same years (section 10), and new armed conflicts 88 in 1960–1989 (section 11). The conclusions are about what is *not* demonstrated as much as about what is.
- **Onset verdicts rest partly on judgment.** One reviewer made them all, and some have medium or low confidence: successor groups, and links to a war between states.
  - 20 of the 152 verdicts of 1991–2025; 24 of the 138 before 1990.
  - Before 1989 there is no event data, so who led the fighting and where it took place are judged from UCDP's conflict list.
  - Excluding the medium verdicts barely changes either test, but a second review against UCDP's conflict encyclopedia would strengthen them.
- **Civil conflict only.**
  - Wars between states are outside the target. Russia and Ukraine, at war since 2022, count as "without civil conflict": their probability is the risk of a new civil conflict on their territory. The app flags these countries and names the states at war.
  - Conflicts are assigned to the country whose government or territory is contested (UCDP's conflict location), not to every country where the fighting takes place. A conflict fought mostly abroad, such as Rwanda's with the FDLR in DR Congo, counts for Rwanda only.
  - A conflict in a state that disappeared before 1990 (South Vietnam, South Yemen) is not in its successor's history.
  - Wars of independence fought before a state existed (Algeria, Kenya, Indochina…) are outside the panel, so a country's history starts at independence.
- **Data revisions.** The panel holds the latest revision of each source, not the values known at the time. A real-time backtest (notebook 08) applies the publication delays and uses the UCDP releases of the time. It finds no loss for the conflict-history models, but its 11 onsets cannot rule out a small one. It cannot undo revisions of the structural sources, whose past versions are not in the project.
- **Projected and lagged inputs.** For the most recent year, population and fiscal data are projections, ethnic-power data is carried forward from 2021, and some variables are filled from earlier years.
- **Annual data cannot see triggers.** Coups, contested elections, spillover from a neighbor's insurgency (Benin and Togo in 2022) or short cross-border incursions happen within a year and are not in the panel.
- **Contributions are not causes.** Correlated features share their weight, so a feature's contribution describes the model's reasoning, not the effect of that variable.

## 13. Next steps

1. **Score the 2026 forecasts** of this project and of VIEWS once UCDP 27.1 is published ([refresh.md](refresh.md), step 4). That includes the forecast on onsets after real peace (section 10).
2. **More events for new conflicts.** The 1946 extension gave 88 (section 11). Next: the five-year horizon on new armed conflicts, which multiplies the positive cases. Also smaller units, where structural grievances can be matched to the groups that rebel (item 4).
3. **Sub-annual signals** (monthly event data, protests, elections) to capture the triggers that annual structural data misses.
4. **Other units of analysis** (sub-national regions, ethnic groups), where structural grievances can be matched to the groups that actually rebel. Also more direct measures of Turchin's pressures, such as real wages and elite overproduction.
5. **Interstate conflict** as a separate target, at the level of pairs of countries.

## Reproducing the results

The [README](../README.md) describes the setup: Snowflake, dbt and the data downloads. The analysis runs in order:
- [03_cliodynamic_indices.ipynb](../notebooks/03_cliodynamic_indices.ipynb): the indices;
- [04_modeling.ipynb](../notebooks/04_modeling.ipynb): evaluation and models, all runs tracked in MLflow;
- [05_forecast_2026.ipynb](../notebooks/05_forecast_2026.ipynb): the forecast;
- [06_five_year_horizon.ipynb](../notebooks/06_five_year_horizon.ipynb): the five-year horizon, with runs tracked in the MLflow experiment `conflict-onset-5y`;
- [07_views_comparison.ipynb](../notebooks/07_views_comparison.ipynb): the comparison with VIEWS. VIEWS data (CC BY-NC) is downloaded from its API into `data/raw/views/`, and UCDP GED 26.1 from ucdp.uu.se into `data/raw/ucdp_ged/`. Neither is committed.
- [08_realtime_backtest.ipynb](../notebooks/08_realtime_backtest.ipynb): the real-time backtest, with runs tracked in the MLflow experiment `conflict-onset-realtime`. It needs the archived UCDP releases downloaded by `ingestion/download_ucdp_vintages.py` into `data/raw/ucdp_vintages/`, which are not committed.
- [09_peace2_target.ipynb](../notebooks/09_peace2_target.ipynb): the pre-registered re-test on onsets after real peace, with runs tracked in the MLflow experiment `conflict-onset-peace2`. It needs the onset review ([reports/onset_review.csv](../reports/onset_review.csv)), built and checked by `reports/audit_checks/audit_onsets.py` and `audit_onset_review.py`.
- [11_pre1990_test.ipynb](../notebooks/11_pre1990_test.ipynb): the pre-registered test before 1990, with runs tracked in the MLflow experiment `conflict-onset-pre1990`. It needs the extended DuckDB build (`dbt build --profiles-dir profiles --target duckdb_1946 --vars '{panel_start_year: 1946, cliodynamic_exact_ties: true}'`, see [warehouse_migration.md](warehouse_migration.md)) and both onset review files. Do not re-run it: it was run once, as pre-registered.

## References

- Turchin, P. (2003). *Historical Dynamics: Why States Rise and Fall*. Princeton University Press.
- Goldstone, J. A. (1991). *Revolution and Rebellion in the Early Modern World*. University of California Press.
- Gleditsch, N. P. et al. (2002). "Armed Conflict 1946–2001: A New Dataset." *Journal of Peace Research* 39(5).
- Cederman, L.-E., Wimmer, A. & Min, B. (2010). "Why Do Ethnic Groups Rebel? New Data and Analysis." *World Politics* 62(1).
- Urdal, H. (2006). "A Clash of Generations? Youth Bulges and Political Violence." *International Studies Quarterly* 50(3).
- Hegre, H. et al. (2019). "ViEWS: A political violence early-warning system." *Journal of Peace Research* 56(2).
- Sundberg, R. & Melander, E. (2013). "Introducing the UCDP Georeferenced Event Dataset." *Journal of Peace Research* 50(4).
