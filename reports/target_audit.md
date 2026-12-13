# Target audit

*Part of the forensic audit of 2026-12-05 (overview: [initial_audit.md](initial_audit.md)). The checks are reproduced by [audit_checks/audit_targets.py](audit_checks/audit_targets.py) and [audit_checks/audit_ucdp_rev.py](audit_checks/audit_ucdp_rev.py). This report also covers the cliodynamic indices (section 6), the constructed variables closest to the project's theory. Updated 2026-12-13 with results from notebook 08 (marked **Update**).*

## Summary

- **The targets are built exactly as documented.** Both onset targets were rebuilt independently from `conflict_t`, with 0 mismatches. The country-year spine has no gaps and no duplicates.
- **The definitions do not match the forecasting problem as it is described.** "Onset of civil armed conflict" here mostly means **a country's ACD civil-conflict indicator switching from 0 to 1**:
  - 30% of onsets are restarts after a single year below 25 deaths;
  - the same conflict can produce several onsets;
  - a conflict counts where the contested government or territory is, not where the fighting is.
- **Conflict recurrence and conflict termination are not separate targets.** Recurrence is mixed into the onset target. `conflict_incidence_t1` exists but is not modelled.
- **Labels are revised by UCDP after the fact.** 1 to 3 onset labels change per release, including within the test and VIEWS windows.

---

## 1. Definitions as implemented

| Target | Definition | Where |
|---|---|---|
| `conflict_t` | 1 if any UCDP/PRIO ACD conflict of **type 3 (intrastate) or 4 (internationalized intrastate)** lists the country in `gwno_loc` in year t, else 0 | [stg_ucdp__country_year.sql:15](../dbt/war_prediction/models/staging/ucdp/stg_ucdp__country_year.sql#L15); [fct_country_year_panel.sql:60](../dbt/war_prediction/models/marts/fct_country_year_panel.sql#L60) |
| `conflict_onset_t1` (one-year onset) | Null if `conflict_t = 1`. Otherwise `conflict_t` of the next row of the same `iso3`. | [fct_country_year_panel.sql:180-183](../dbt/war_prediction/models/marts/fct_country_year_panel.sql#L180-L183) |
| `conflict_onset_5y` (five-year onset) | Null if `conflict_t = 1` or if the next five years are not all present. Otherwise the maximum of `conflict_t` over t+1…t+5. | [fct_country_year_panel.sql:186-191](../dbt/war_prediction/models/marts/fct_country_year_panel.sql#L186-L191) |
| Conflict recurrence | **Not a separate target.** Recurrences are onsets with a short `years_since_conflict`. | — |
| Conflict termination | **Not built.** `conflict_incidence_t1` exists, but no model uses it. | — |

**Battle-death threshold.** ACD includes a conflict-year when **one conflict (dyad aggregation)** reaches at least 25 battle-related deaths in the calendar year. Deaths from different conflicts in the same country are not added together. This differs from VIEWS and from the GED-based outcome in notebook 07, which add all state-based deaths in the country (see [views_comparability_audit.md](views_comparability_audit.md)).

**Country assignment.** `gwno_loc` is the location of the incompatibility: the government or territory contested. When it lists several codes, each country is counted.

## 2. Verification

| Check | Result |
|---|---|
| Rebuild `conflict_onset_t1` from `conflict_t` | Identical for all 6,170 rows |
| Rebuild `conflict_onset_5y` | Identical. 4,368 rows, 10.0% positive, feature years up to 2020. |
| Gaps in the year sequence of any `iso3` (`lead()` assumes none) | None |
| Duplicate `iso3`-year | None |
| At-risk sample | 4,933 rows, 152 onsets (3.08%), feature years 1990–2024. Matches notebook 04. |
| Identifier consistency | Serbia and Yugoslavia share `SRB` with one GW code per year, so the series is continuous. Czechoslovakia ends in 1992. Sudan and South Sudan are separate. dbt tests check that UCDP locations exist in `dim_country`. |
| States that disappeared before 1990 | South Vietnam and South Yemen conflicts are missing from their successors' history. This is documented in `docs/definitions.md` and affects history features only. |

## 3. What the onset target actually contains

### 3.1 One-year pauses

Distribution of the 152 onsets by `years_since_conflict` in year t:

| Years since last conflict year | 1 | 2 | 3–5 | 6–10 | 11–20 | 21+ |
|---|---|---|---|---|---|---|
| Onsets | 46 | 15 | 25 | 20 | 13 | 31 |

- **30% of all onsets (46) are a conflict dropping below 25 deaths for one year and coming back.** 41% follow at most two years of peace.
- By period:
  - test 2017–2024: 10 of 25 have a one-year pause;
  - VIEWS window 2022–2025: 4 of 10.
- In the VIEWS window, the 14 at-risk rows with `years_since_conflict = 1` have an onset rate of **29%**, against 1.1% for all other rows.

Requiring a minimum peace spell changes the size of the problem:

| Definition | At-risk rows | Onsets |
|---|---|---|
| Current: peace in t | 4,933 | 152 |
| At least 2 years of peace | 4,728 | 104 |
| At least 3 years | 4,592 | 89 |
| At least 5 years | 4,365 | 66 |

`docs/definitions.md` documents the rule ("A conflict that pauses for one year and resumes counts as a new onset"). Much of the onset literature, and UCDP's own onset datasets, require a minimum gap (commonly 2 years, with 5 or 10 as alternatives) or count only new conflicts. With the current rule, a large part of what is "forecast" is the **flickering of low-intensity conflicts around the 25-death threshold**, which conflict history predicts easily.

**Update (2026-12-13, notebook 08).** In real time, the forecaster in January of Y only has the ACD release covering up to Y−2, so several of these restarts did not even look like onsets.
- With that release, Israel 2021, Rwanda and Angola 2022, Iran 2023 and Angola 2024 still appear as countries in conflict at the last known year.
- With Candidate data for Y−1, Uganda 2022 did too.

The models rank these countries first in every information set. This is why real-time information costs the history-based models nothing. Part of what the target counts as onsets are conflicts that, in the data available at the time, had not yet ended.

### 3.2 The same conflict counted several times

The ACD conflicts behind the 25 test onsets (2018–2025):

| Conflict | Onsets counted |
|---|---|
| Angola – FLEC-FAC (Cabinda), territorial, intensity 1 | 3 (2019, 2022, 2024), each after one year below threshold |
| Israel – Hamas / PIJ | 2 (2018, 2021) |
| Rwanda – FDLR | 2 (2019, 2022) |
| Others | One each |

There are 21 distinct conflicts behind 25 onsets. The country bootstrap partly accounts for this, because the same country is resampled together. Reports should still state the number of distinct conflicts.

### 3.3 Where a conflict counts

Some test-period "civil onsets" are located in a country where little or none of the fighting occurred:

| Onset | ACD conflict | Where the fighting mostly was |
|---|---|---|
| USA 2019 | Government of the USA vs al-Qaida (type 4) | Abroad |
| Rwanda 2019, 2022 | Government of Rwanda vs FDLR | Largely in DR Congo (notebook 07, GED: 6 deaths in Rwanda in 2022) |
| Russia 2023 | Russia vs LSR, RDK, Wagner | Cross-border raids from Ukraine and the Wagner mutiny |
| Uganda 2022 | Uganda vs IS (ADF) | GED: 25 deaths in Uganda; much of the ADF's activity is in DR Congo |

This follows UCDP's rules and is not an error. But the target is "an armed conflict over this state's government or territory reached 25 deaths". That is not the same as "violence broke out on this territory". A system that forecasts where deaths occur, as VIEWS does, will rank these cases low.

### 3.4 Countries already in conflict, interstate wars, missing years

- **Countries in conflict in t are excluded** from onset (null). This is the standard approach. The consequence: a second conflict starting while another is ongoing is never an onset. For example, a new insurgency in a country already at war is invisible to the target.
- **Interstate wars are not civil conflicts.** Russia and Ukraine stay "at risk" during their war (2022–2025). Their features are shaped by the war, for example Ukraine's military spending and unpublished unemployment. In 2024–2025, VIEWS ranks Ukraine 1st among at-risk countries.
- **Missing observations.** Zeros mean "no ACD conflict recorded". The spine ends at the last UCDP year, so 2025 has no target. There are no missing labels inside the panel.

## 4. Five-year target

- **Construction is correct.** The window must be complete (null otherwise, including for states that end inside the window). It is consistent with the one-year target, which dbt tests.
- **Overlapping windows:**
  - one onset makes up to five consecutive at-risk rows positive (435 positive rows from 146 distinct onsets);
  - notebook 06 handles this correctly: it trains on `year <= Y − 5` and uses a country bootstrap;
  - **its positive rows are not independent events.** PR-AUC on rows rewards repeatedly flagging the same country before one onset.
- The five-year target inherits the one-year pause issue and the location issue. A one-year pause inside the window is enough to make all preceding at-risk rows positive.

## 5. UCDP revisions and label validity

Comparing ACD 22.1–25.1 with 26.1 (details in [data_leakage_audit.md](data_leakage_audit.md) §1.2):
- Each release differs from 26.1 by 3 to 10 civil-conflict country-years since 1990, and by 1 to 3 onset labels.
- Changes inside the evaluation windows:
  - **Rwanda 2022 added** (an onset in the VIEWS window);
  - **Tajikistan 2018–2019 added** (the Tajikistan 2018 test onset did not exist before release 25.1);
  - Indonesia 2019–2020 added;
  - Uganda 2018–2019 removed;
  - Colombia 2017 added.
- Conflicts close to 25 deaths are the most fragile. In GED 26.1, Angola had 20 state-based deaths located in it in 2022, Uganda 25 in 2022 and Angola 25 in 2024. All three are ACD onsets near the threshold.

The labels are valid as UCDP's current view. They are **not** the labels a forecaster would have been scored against at the time, and they move most where onsets are rare and close to the threshold.

**Update (2026-12-13, notebook 08).** Scoring on first-release labels for forecast years 2021–2025 (11 onsets) leaves the results roughly unchanged:
- B2 0.349 and E2 0.275, against 0.339 and 0.279 on final labels, with notebook 04's information;
- similar with real-time information.

The label revisions shift individual numbers but do not favor one information set systematically.

## 6. Cliodynamic indices

Implementation: [int_cliodynamic_components.sql](../dbt/war_prediction/models/intermediate/int_cliodynamic_components.sql), [cliodynamic_index.sql](../dbt/war_prediction/macros/cliodynamic_index.sql), [int_cliodynamic_indices_dynamic.sql](../dbt/war_prediction/models/intermediate/int_cliodynamic_indices_dynamic.sql).

| Question | Finding |
|---|---|
| Are percentile ranks computed correctly? | **Yes.** `cume_dist()` per component and year, ascending in "pressure", so the highest pressure is 1. Orientation is applied before ranking (bottom-50% share, fiscal balance and revenue negated). The geometric mean is well defined, because `cume_dist` is never 0. PSI is the product of the three sub-indices. All match `docs/definitions.md`. |
| Is the normalization appropriate? | **Partly.** Within-year ranks remove units and use only same-year data, which is good for leakage. But they discard absolute levels and are not comparable over time: if every country worsens, no rank changes. The ranked population changes by year: **tertiary-excess ranks use 118–120 countries in 2018–2020, 82 in 2024 and 9 in 2025**. A sub-index needs only 2 of its 3–4 components, so its composition varies by country and year. Multiplying three sub-indices in [0,1] compresses PSI toward 0 and makes it driven by the weakest sub-index. |
| Do dynamic indicators use only the past? | **Yes.** The change is computed against the mean of t−5…t−1, with at least 3 values, within `iso3`. The spine is gap-free, so row windows equal year windows. Several inputs are smoothed or modeled series (WPP, WID, ILO-modeled unemployment), so year-to-year changes are partly artifacts. The SQL comment and `docs/definitions.md` say so. |
| Do composites improve predictive performance? | **No reliable gain.** Notebook 04 (validation): history + cliodynamic indices is +0.033 PR-AUC over B2 (90% interval −0.003 to +0.065). Notebook 06 (five-year validation): −0.026. In the full models, the indices compete with their own raw components, which are also included. |
| Do raw components outperform composites? | **Yes.** Notebook 03: level PSI has a univariate ROC-AUC of 0.61, below youth bulge (0.72) and political corruption (0.71). With structural features only on 2011–2024, raw components reach PR-AUC 0.127, level sub-indices 0.059 and dynamic sub-indices 0.044. Two components point the "wrong" way across countries (urban share 0.32, tertiary enrollment 0.29), so they dilute the indices. |
| Do structural indicators add information beyond conflict history? | **Not reliably.** One-year horizon: +0.07 on validation, −0.08 on test (logit, all structural). Five-year horizon: −0.026 on validation, +0.048 on test. Every interval includes 0. Structural-only models roughly match history-only models, so the information mostly overlaps. |
| Caveat on notebook 03's evidence | The univariate AUCs pool all years 1990–2024 in-sample, and the model comparison is one split whose test (2011–2024) includes the later locked test period. These are descriptive associations, not out-of-sample predictive evidence. |

**Explanatory vs predictive value.**
- The level PSI is associated with onset: the rate rises from 1.1% in its lowest quintile to 4.0% in its highest. This is consistent with structural-demographic theory as a **cross-sectional, explanatory** statement: high-pressure countries are more conflict-prone.
- It has no demonstrated **predictive** value one or five years ahead once conflict history is known. The dynamic PSI, closest to the theory's mechanism, has no one-year signal (AUC 0.49).
- Neither result tests the theory on the time scale it describes, decades. Neither should be read as evidence for or against it.

## 7. Does the target match the intended problem?

| Intended problem (README) | What the target measures | Gap |
|---|---|---|
| "Onset of civil armed conflict" | The ACD civil-conflict indicator switching from 0 to 1 | It includes restarts after one quiet year (30%) and repeated onsets of the same conflict |
| On the country's territory | Conflict over this state's government or territory | Fighting abroad counts (USA, Rwanda). Fighting on the territory over another state's government does not (Lebanon, Israel–Hezbollah). |
| New conflicts | Any 0→1 transition at country level | New conflicts in countries already at war are invisible |

## 8. Recommended corrections (no target changed yet)

1. **Keep `conflict_onset_t1` as is** for continuity, and **add documented variants** next to it, without replacing it:
   - `onset_peace2` and `onset_peace5`: onset after at least 2 or at least 5 years of peace;
   - `onset_new_conflict`: a conflict ID never active before in that country;
   - a GED-located variant: at least 25 state-based deaths on the territory, after fewer than 25.
2. **Report results for every variant**, with the number of distinct conflicts.
3. **Store which ACD release each label came from.** Keep the first-release label next to the final one.
4. **For the five-year target,** add event-level scoring: each onset counted once, for example by the best rank in the five years before it.
5. **For the indices:**
   - require all components, or report index coverage by year;
   - do not compute ranks for years with small country sets (2024–2025 tertiary enrollment);
   - test the indices only against their own raw components, not as additions to them.
