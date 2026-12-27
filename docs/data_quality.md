# Data quality report

*The review below covers the 1990–2025 panel (built 2026-11-26), the default and the one used by every analysis so far. Coverage of the extended build before 1990 is in the last section.*

Review of missing values in `fct_country_year_panel`, based on the missingness marts `fct_missingness_by_variable` and `fct_missingness_by_country` (built 2026-11-26). Panel: 176 states, 1990 to 2025, 58 variables besides the identifiers (targets, conflict variables, features and flags).

To refresh the numbers, rebuild with `dbt build --select int_panel_presence+` and rerun the three queries at the end of this file.

## Summary

- **Most of the panel is close to complete.** 47 of 58 variables have a value in at least 95% of country-years. UCDP, COW contiguity, EPR and UN WPP are complete; V-Dem is 98%; WID income shares are 99.7%.
- **Two WDI variables are weak:** tertiary enrollment (57%) and tax revenue (59%).
- **The last panel year (2025) has gaps** for several variables because of publication lags. This matters most, because 2025 is the year used to forecast 2026.
- **Missing data is not random:** countries in conflict (Somalia, Afghanistan, Iraq, Syria, South Sudan) are among the least covered. Missingness is therefore informative and should not simply be dropped or filled.

## 1. Missing by design (not a data problem)

| Variable | Share present | Why |
|---|---:|---|
| `conflict_onset_t1` | 0.800 | Null when the country is already in conflict (not at risk), and in 2025 (outcome unknown) |
| `conflict_incidence_t1` | 0.972 | Null in 2025 (outcome unknown) and in a state's last year |
| `share_neighbors_in_conflict` | 0.883 | Null for countries without land neighbors (islands) |
| `weo_is_estimate` | 0.901 | Null when the country-year has no WEO data at all |

## 2. Variables by completeness

| Variable | Share present | Assessment |
|---|---:|---|
| `wdi_tertiary_enrollment` | 0.570 | Weak, and almost empty in 2025 (0.05). Main proxy for elite overproduction, so theoretically important |
| `wdi_tax_revenue_gdp` | 0.589 | Weak, empty in 2025. Overlaps with `weo_gov_revenue_gdp` (0.896) |
| `weo_gov_debt_gdp` | 0.826 | Gaps mostly in the early 1990s; 0.93 or more since 2022 |
| `wdi_military_exp_gdp` | 0.858 | Acceptable |
| Other WEO fiscal series | 0.89 | Acceptable |
| `wdi_inflation` | 0.897 | Acceptable |
| All other variables | 0.96 to 1.00 | Good |

## 3. The last year (2025)

Share of countries with a value, 2022 to 2025, for the variables that drop:

| Variable | 2022 | 2023 | 2024 | 2025 |
|---|---:|---:|---:|---:|
| `wdi_tax_revenue_gdp` | 0.632 | 0.592 | 0.517 | **0.000** |
| `wid_top10_wealth_share` | 0.994 | 0.994 | 0.994 | **0.000** |
| `wdi_infant_mortality` | 0.994 | 0.994 | 0.994 | **0.000** |
| `wdi_tertiary_enrollment` | 0.638 | 0.644 | 0.471 | **0.052** |
| `wdi_inflation` | 0.925 | 0.920 | 0.920 | 0.879 |
| `wdi_gdp_growth`, `wdi_gdp_pc_const_usd` | 0.971 | 0.966 | 0.966 | 0.937 |

**Why it matters:** the model is trained on years where these variables are almost always present, then used on 2025, where they are missing. Predictions for 2026 would then be made on inputs the model rarely saw. This is the publication-lag issue named in the plan's risks section.

**Related point on recent values that are present:** WID income shares are present for 2025 (0.994), but WID has not observed 2025 incomes yet; these are WID extrapolations. WPP (2024–2025) and WEO (2025) values are projections and are flagged (`wpp_is_projection`, `weo_is_estimate`); WID values have no such flag.

## 4. Countries with the most missing data

Average share present across all variables:

| Country | Share | Main reason |
|---|---:|---|
| Czechoslovakia (`CSK`) | 0.489 | Only 1990–1992; no WDI, WPP, WID or WEO series under this code |
| Taiwan (`TWN`) | 0.771 | Not covered by the World Bank (no WDI) |
| Bahamas, Belize, Brunei | 0.81–0.84 | Small states, partly outside V-Dem and other sources |
| North Korea (`PRK`), Cuba (`CUB`) | 0.81–0.85 | Not IMF members (no WEO), limited WDI |
| Kosovo (`XKX`) | 0.858 | Independent since 2008; several sources start late |
| Somalia, Afghanistan, Eritrea, Iraq, Syria, South Sudan | 0.86–0.92 | **Conflict or closed states: data collection breaks down** |

The last group confirms that missingness is related to the outcome being predicted.

## 5. Proposed decisions (to confirm in Phase 6, modeling)

No change is made to the panel itself. These decisions apply when the modeling feature set is built.

| Issue | Proposed decision |
|---|---|
| `wdi_tax_revenue_gdp` | **Drop from the model**; use `weo_gov_revenue_gdp` instead (better coverage, available in 2025) |
| `wdi_tertiary_enrollment` | **Keep with a missingness flag.** Fill gaps with the country's last observed value, limited to a few years, and flag filled values. Compare model results with and without it |
| Variables missing in 2025 (infant mortality, wealth share, tertiary enrollment) | **Use the previous year's value (t−1) for slow-moving variables**, flagged; or lag these features by one more year for all rows so that training and forecasting use the same information |
| Other missing values | **Add missingness flags as features** (`<variable>_missing`), as the plan requires. Tree models (LightGBM) handle remaining nulls; logistic regression needs simple imputation plus the flags |
| Czechoslovakia (`CSK`) | **Exclude from training**: 3 rows, half of the variables missing, no conflict |
| Projection and estimate flags | Test the model with and without `wpp_is_projection`, `weo_is_estimate` and `epr_is_carried_forward` rows, and use the flags as features |

## Queries used

Overall completeness per variable:
```sql
select variable, source,
       round(sum(n_present) / sum(n_countries), 3)  as share_present,
       min(iff(n_present > 0, year, null))          as first_year,
       max(iff(n_present > 0, year, null))          as last_year
from PROJECT_DB.MARTS.FCT_MISSINGNESS_BY_VARIABLE
group by variable, source
order by share_present;
```

Recent years:
```sql
select variable, source,
       max(iff(year = 2022, share_present, null)) as y2022,
       max(iff(year = 2023, share_present, null)) as y2023,
       max(iff(year = 2024, share_present, null)) as y2024,
       max(iff(year = 2025, share_present, null)) as y2025
from PROJECT_DB.MARTS.FCT_MISSINGNESS_BY_VARIABLE
group by variable, source
order by y2025, y2024;
```

Least-covered countries:
```sql
select iso3, country_name, round(avg(share_present), 3) as avg_share_present
from PROJECT_DB.MARTS.FCT_MISSINGNESS_BY_COUNTRY
group by iso3, country_name
order by avg_share_present
limit 20;
```

## Coverage before 1990 (extended build, December 2026)

The extended build (`panel_start_year: 1946`, used by the pre-1990 test) covers 1946–2025: 11,528 country-years, 180 countries. Share of country-years with a value, by decade:

| Decade | Country-years | Countries | V-Dem | UN WPP | EPR | WDI GDP | WDI infant mortality | WID | IMF WEO | PSI |
|---|---|---|---|---|---|---|---|---|---|---|
| 1940s (1946–49) | 304 | 82 | 0.99 | 0.00 | 1.00 | 0.00 | 0.00 | 0.23 | 0.00 | 0.00 |
| 1950s | 864 | 92 | 1.00 | 0.97 | 1.00 | 0.00 | 0.00 | 0.25 | 0.00 | 0.00 |
| 1960s | 1,246 | 136 | 1.00 | 0.97 | 1.00 | 0.76 | 0.81 | 0.22 | 0.00 | 0.00 |
| 1970s | 1,439 | 150 | 1.00 | 0.98 | 1.00 | 0.84 | 0.91 | 0.20 | 0.00 | 0.00 |
| 1980s | 1,505 | 151 | 0.98 | 0.98 | 1.00 | 0.91 | 0.96 | 0.98 | 0.10 | 0.25 |
| 1990s | 1,673 | 171 | 0.98 | 1.00 | 1.00 | 0.97 | 0.99 | 1.00 | 0.47 | 0.69 |

- **Well covered from 1946 or 1950:** conflict history (UCDP), governance (V-Dem), ethnic exclusion (EPR), borders (COW), and demography (UN WPP, from 1950).
- **From 1960:** the World Bank series, sparse at first (76% for GDP per capita in the 1960s).
- **From 1980:** inequality (WID, about 20% coverage before), public finances (IMF WEO), and therefore the cliodynamic indices.
- **A test before 1990 measures mostly conflict history, governance, demography and ethnic exclusion.** The economic and fiscal features enter as missing values with their indicators.

Civil-conflict onsets with a known outcome: 138 in feature years 1946–1989, against 152 in 1990–2024.

