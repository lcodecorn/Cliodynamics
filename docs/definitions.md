# Definitions

## Country universe

The set of countries in the panel comes from the Gleditsch-Ward (GW) list of independent states (see `sources.md`). The crosswalk has one row per GW state entity (`gwcode`), and each entity is mapped to an ISO3 code. It is built by `ingestion/build_crosswalk.py` into the dbt seed `country_crosswalk`, and exposed as `dim_country`.

Every state that exists in **1990 or later** is kept: the panel used by every analysis so far. The seed lists every state since 1946, and `dim_country` keeps those that exist in the dbt variable `panel_start_year` (1990 by default) or later. The **extended build**, with `panel_start_year: 1946`, adds the five states that ended before 1990 (below) and is used only by the pre-1990 test ([warehouse_migration.md](warehouse_migration.md)). Microstates (the separate GW microstates list) are not included.

## Existence rule

**A state counts in year t if it exists on 31 December of t.**

- `first_year` is the year of the state's start date.
- `last_year` is the year of its end date if the state ends on 31 December. Otherwise it is the year before.

This rule gives each year exactly one entity per ISO3 code. Examples:

| Entity | GW code | ISO3 | Dates in GW list | Panel years |
|---|---|---|---|---|
| Yugoslavia / Serbia and Montenegro | 345 | SRB | to 5 June 2006 | to 2005 |
| Serbia | 340 | SRB | from 5 June 2006 | 2006 onward |
| Czechoslovakia | 315 | CSK | to 31 Dec 1992 | to 1992 |
| South Sudan | 626 | SSD | from 9 July 2011 | 2011 onward |

## Coverage cutoff of the GW list

The GW file used here ends on **31 December 2017**. That date marks the end of the file's coverage. It does not mean the state ended.

Any state whose end date equals the file's latest end date is treated as **still existing**, and gets `last_year = 9999` (`is_current = true` in `dim_country`). The real end of the panel is set later by the coverage of the conflict data (the country-year spine is capped at the latest UCDP year).

No new sovereign state has appeared since South Sudan (2011), so the 2017 cutoff removes no countries from the panel.

## ISO3 mapping conventions

ISO3 codes come from name matching with `country_converter`. Manual overrides are applied for these GW entities:

| GW code | Entity | ISO3 | Note |
|---|---|---|---|
| 260 | German Federal Republic | DEU | Unified Germany after 1990 |
| 315 | Czechoslovakia | CSK | Historical code, no modern ISO3 |
| 340 | Serbia | SRB | From 2006 |
| 345 | Yugoslavia | SRB | To 2005 |
| 347 | Kosovo | XKX | Not an official ISO code; used by the World Bank |
| 365 | Russia / Soviet Union | RUS | GW treats Russia as the continuation of the USSR |
| 625 | Sudan | SDN | |
| 626 | South Sudan | SSD | |
| 678 | Yemen | YEM | Unified Yemen |
| 713 | Taiwan | TWN | |
| 816 | Vietnam | VNM | |

The states below exist only before 1990, so they appear only in the extended build:

| GW code | Entity | ISO3 | Note |
|---|---|---|---|
| 265 | German Democratic Republic | DDR | 1949–1989; V-Dem's code |
| 511 | Zanzibar | ZZB | 1963 only; V-Dem's code |
| 680 | Yemen, People's Republic of (South Yemen) | YMD | 1967–1989; V-Dem's code |
| 711 | Tibet | XTB | to 1949; not in V-Dem, user-assigned code (X prefix, as XKX) |
| 817 | Vietnam, Republic of (South Vietnam) | VDR | 1954–1974; V-Dem's code |

The GW three-letter abbreviations (`gw_abbr`) are **not** ISO codes and are never used for joins.

## Target variables

Both variables are in `fct_country_year_panel` and are built from the UCDP/PRIO Armed Conflict Dataset (`stg_ucdp__country_year`).

### `conflict_t`

**1 if the country has at least one civil armed conflict in year t, otherwise 0.**

- **Civil armed conflict:** a UCDP state-based conflict of type 3 (intrastate) or type 4 (internationalized intrastate) that reaches at least 25 battle-related deaths in the calendar year. Extrasystemic (type 1) and interstate (type 2) conflicts are excluded.
- **Country assignment:** by `gwno_loc`, the GW code of the country where the conflict takes place. When `gwno_loc` lists several countries (for example `"625, 626"`), the conflict counts for each of them.
- **Zeros:** UCDP only lists conflict-years. A country-year in the spine with no matching UCDP row gets 0.
- **Coverage:** the spine stops at the last year covered by UCDP (2025 in version 26.1), so a 0 always means "no conflict recorded", never "no data yet".

### `conflict_incidence_t1`

**The value of `conflict_t` for the same country in year t+1.** This is the prediction target for the incidence model: using information available in year t, predict whether the country has a civil armed conflict in t+1.

- Computed as `lead(conflict_t)` over each `iso3`, ordered by year. Yugoslavia (to 2005) and Serbia (from 2006) share `SRB`, so the series continues across the change.
- **Null** in the last UCDP year (2025): the outcome is not known yet. These are the rows the model forecasts.
- **Null** in a state's last year of existence (for example Czechoslovakia in 1992), because there is no t+1 row.
- Rows with a null target are excluded from training and evaluation.

### `conflict_onset_t1`

**1 if the country is at peace in year t and has a civil armed conflict in t+1. 0 if it is at peace in both years. Null if it is in conflict in year t.** This is the prediction target for the onset model.

| `conflict_t` | `conflict_t` in t+1 | `conflict_onset_t1` |
|---|---|---|
| 0 | 1 | 1 (onset) |
| 0 | 0 | 0 |
| 1 | 0 or 1 | null |

- **Why null when `conflict_t = 1`:** a country already in conflict is not at risk of an onset. Coding these years as 0 would put ongoing wars among the "no onset" cases and teach the model that being at war predicts peace. Leaving them null removes them from the onset model, which is the standard approach in the onset literature. The incidence target (`conflict_incidence_t1`) covers those years.
- **Also null** in the same cases as `conflict_incidence_t1`: the last UCDP year (2025) and a state's last year of existence.
- **A conflict that pauses for one year and resumes counts as a new onset.** No minimum peace gap is required in this version.

### `conflict_onset_5y`

**1 if the country is at peace in year t and has a civil armed conflict in at least one year from t+1 to t+5. 0 if it stays at peace in all five years. Null if it is in conflict in year t, or if the five-year window is not complete.** This is the target of the five-year horizon (notebook 06). Structural pressure builds over years, so this target tests the cliodynamic features more fairly than the one-year onset.

| `conflict_t` | Conflict in t+1 … t+5 | Window complete | `conflict_onset_5y` |
|---|---|---|---|
| 0 | at least one year | yes | 1 |
| 0 | none | yes | 0 |
| 0 | any | no | null |
| 1 | any | any | null |

- **Complete window:** the country exists in all five following years of the panel. The window is incomplete for the last five UCDP years (2021–2025 with UCDP 26.1), whose outcome is not fully known yet. It is also incomplete for a state that ends within the window, such as Czechoslovakia in 1990–1992. These rows are null rather than 0. Counting only the onsets already observed would make recent years look safer than they are.
- **Consistent with the one-year target:** if `conflict_onset_t1` = 1, then `conflict_onset_5y` = 1. The two targets use the same at-risk rows (peace in t). Both rules are tested in dbt.
- **Overlapping windows.** Consecutive years share most of their window, so a single onset makes up to five consecutive at-risk years positive. For example, Ukraine's 2014 onset makes 2009–2013 positive. Positives are therefore strongly correlated within a country. The evaluation must keep a gap between training and forecast years (training rows need a complete window by the forecast year), and its uncertainty intervals must resample whole countries.
- **Coverage with UCDP 26.1:** 4,368 at-risk country-years with a known outcome (feature years 1990–2020), 10.0% positive. For the same rows, the one-year onset rate is 3.2%.

### `years_to_onset_5y`

**The number of years from t to the first conflict year within t+1 … t+5** (1 to 5), when `conflict_onset_5y` = 1. Otherwise it is null. It equals 1 exactly when `conflict_onset_t1` = 1 (tested in dbt). With UCDP 26.1 the distribution is: 1 year 142, 2 years 94, 3 years 79, 4 years 65 and 5 years 55.

## Conflict history features

Built in `int_conflict_history` and joined into `fct_country_year_panel`. They use the **full UCDP history from 1946**, not only the panel years from 1990, so a country's past conflicts before 1990 are counted. A "conflict year" is a year with `conflict_t = 1` (same definition as above).

### `years_since_conflict`

**The number of years since the country's most recent conflict year, counting year t itself.**

- **0** in a year with conflict.
- Otherwise t minus the last conflict year (for example, last conflict in 2015 gives 5 in 2020).
- **Censoring rule:** if the country has had no conflict since 1946, the count starts from 1946 or from the year the state came into existence, whichever is later: `t − max(1946, first_year)`. These values are a lower bound on the true peace duration, so they are flagged with `no_conflict_since_1946`.

### Related columns

- `no_conflict_since_1946`: true if the country has no conflict year between 1946 and t.
- `n_conflict_years_since_1946`: number of conflict years between 1946 and t, including t.

### Known limitation: states that disappeared

UCDP assigns conflicts to the GW code of the state where they took place. States that ended before 1990 are outside the default panel; in the extended build they are units of their own (South Vietnam `VDR`, South Yemen `YMD`, East Germany `DDR`), with their own conflict history. Either way, their conflicts are **not counted in their successor's history**:

- **South Vietnam** (GW 817, to 1975): the Vietnam War conflict years are in `VDR`'s history, not Vietnam's (`VNM`, GW 816).
- **South Yemen** (GW 680, to May 1990): for example, the 1986 civil war is in `YMD`'s history, not Yemen's (`YEM`, GW 678).
- **East Germany** (GW 265, to October 1990): no UCDP conflicts, so no effect in practice.

**Wars before independence are outside the extended panel.** UCDP locates anti-colonial and independence wars in the territory, which was not yet an independent state: Algeria 1954–61, Kenya 1952–56, Indochina 1946–53, Angola and Mozambique to 1974, and others. These conflict-years have no country-year in the panel. A country's history therefore starts at independence, and `years_since_conflict` counts from independence, not from the end of its war of independence. The dbt test `assert_ucdp_locations_before_1990_outside_states` lists them (a warning, 107 conflict-years).

The same applies to a conflict that took place in a state before a new state split from it (for example, the 1971 Bangladesh war is located in Pakistan, GW 770, so it counts for Pakistan, not Bangladesh). For these countries, `years_since_conflict` may be too high and `n_conflict_years_since_1946` too low.

## Neighbor features

Built in `int_neighbor_conflict` from COW Direct Contiguity (see `sources.md`) and joined into `fct_country_year_panel` on `gwcode` and year.

### Who counts as a neighbor

**Two countries are neighbors in year t if they share a land or river border in t** (COW contiguity type 1). Countries separated only by water (types 2 to 5, up to 400 miles) are not counted.

- **Why land borders only:** the main ways a civil conflict spreads to a neighbor (refugee flows, rebel bases across the border, arms trafficking, ethnic groups split by the border) mostly need a land border. Including sea distances up to 400 miles would make, for example, many island and coastal states "neighbors" with little real exposure.
- Only neighbors that are in the panel count. Microstates (Monaco, Liechtenstein, Andorra, San Marino) are not in the panel, so they are not counted as neighbors of France, Spain, Italy, Switzerland or Austria.
- After 2016 (end of the COW data), the 2016 borders are carried forward (see `sources.md`).

### The four features

| Column | Definition |
|---|---|
| `n_land_neighbors` | Number of land neighbors in year t |
| `n_neighbors_in_conflict` | Number of land neighbors with `conflict_t = 1` (civil armed conflict, same definition as the target) in year t |
| `any_neighbor_in_conflict` | True if `n_neighbors_in_conflict > 0` |
| `share_neighbors_in_conflict` | `n_neighbors_in_conflict / n_land_neighbors` |

All four use year t, the same year as the other features, so they are available when predicting t+1.

### Why the share is null for countries with no land neighbors

Island states such as Japan, Madagascar or New Zealand have `n_land_neighbors = 0`. The share would be 0 / 0, which has no meaningful value. Setting it to 0 would tell the model these countries live in a peaceful neighborhood, which is not the same thing as having no neighborhood. It is therefore left **null**. For these countries, `n_land_neighbors = 0` already carries the information, and the model can use it together with the null share.

## Demographic features (UN WPP)

Built in `stg_wpp__country_year` from WPP 2024 (see `sources.md`) and joined into `fct_country_year_panel` on `iso3` and year.

### Youth bulge

**`wpp_youth_bulge_15_24`: population aged 15–24 divided by population aged 15 and over**, following Urdal (2006, "A Clash of Generations? Youth Bulges and Political Violence", *International Studies Quarterly* 50(3)).

- Computed from the 5-year age groups 15–19 and 20–24 (numerator) and all groups from 15–19 up (denominator).
- **Why adults (15+) as the denominator, not total population:** with total population, a country with high fertility has many young children, which lowers the youth share even when the number of young adults competing for jobs and status is large. Measuring youth against the adult population captures that pressure directly and is the standard definition in the conflict literature.
- Values lie between 0 and 1 (tested in dbt).

`wpp_youth_bulge_15_29` uses the same definition with ages 15–29 as the numerator. It is kept as an alternative for sensitivity checks.

### `wpp_is_projection`

**True if the WPP values for that country-year are UN projections rather than estimates.** In WPP 2024, estimates end in 2023, so the flag is true for 2024 and 2025.

- **Why it matters:** projections are model outputs made in 2024, not observations. Using them as features means the model partly learns from the UN's own forecast.
- The flag applies to all `wpp_` columns in the row. It lets the modeling phase decide explicitly how to treat these years (for example, drop them, keep them with the flag as a feature, or compare results with and without them).
- When a new WPP revision is loaded, the cutoff year in `stg_wpp__country_year` must be updated to that revision's last estimate year.

### Other WPP columns

| Column | Definition |
|---|---|
| `wpp_median_age` | Median age of the population, years |
| `wpp_pop_growth` | Population growth rate, % per year |
| `wpp_fertility_rate` | Total fertility rate, live births per woman |
| `wpp_life_expectancy` | Life expectancy at birth, both sexes, years |
| `wpp_net_migration_thousands` | Net number of migrants, thousands |

## Ethnic exclusion features (EPR)

Built in `int_epr_country_year` from EPR Core (see `sources.md`) and joined into `fct_country_year_panel` on `gwcode` and year. EPR records each politically relevant ethnic group, its share of the country's population (`group_size`, 0 to 1) and its access to executive power (`status`), by period. The periods are expanded to one row per group and year, then aggregated to the country-year.

### What "excluded" means

**A group is excluded if its status is `POWERLESS`, `DISCRIMINATED` or `SELF-EXCLUSION`**, following Cederman, Wimmer & Min (2010):

| Status | Group | Meaning |
|---|---|---|
| `MONOPOLY` | Included | Rules alone, other groups excluded |
| `DOMINANT` | Included | Holds most power, others have token representation |
| `SENIOR PARTNER` | Included | Leading partner in a power-sharing arrangement |
| `JUNIOR PARTNER` | Included | Minor partner in a power-sharing arrangement |
| `POWERLESS` | **Excluded** | Not represented in executive power, but not explicitly discriminated |
| `DISCRIMINATED` | **Excluded** | Actively and intentionally barred from power |
| `SELF-EXCLUSION` | **Excluded** | Has excluded itself from central power (for example by controlling a separatist region) |
| `IRRELEVANT` | Neither | Ethnicity is not politically relevant for this group |
| `STATE COLLAPSE` | Neither | No functioning central government |

### The features

| Column | Definition |
|---|---|
| `epr_n_relevant_groups` | Number of groups whose status is not `IRRELEVANT` |
| `epr_n_excluded_groups` | Number of excluded groups |
| `epr_excluded_pop_share` | Sum of `group_size` over excluded groups: share of the population that is politically excluded (0 to 1) |
| `epr_discriminated_pop_share` | Sum of `group_size` over `DISCRIMINATED` groups only (the most severe form of exclusion) |
| `epr_largest_excluded_group` | `group_size` of the largest excluded group (0 if none). Large excluded groups have more capacity to mobilize than many small ones |
| `epr_monopoly_or_dominant` | True if any group has `MONOPOLY` or `DOMINANT` status (no power sharing at the top) |
| `epr_state_collapse` | True if EPR codes the country as in state collapse |

- In a country where all groups are `IRRELEVANT`, the counts and shares are **0**, not null: EPR has data for the country, and no group is excluded.
- A country-year with **no EPR rows at all** has null values. This is real missingness, kept as null.

### `epr_is_carried_forward`

**True if the EPR values for that country-year are copied from the last EPR year (2021) rather than observed.** In EPR Core 2021 this is the case for 2022 to 2025.

- The flag applies to all `epr_` columns in the row.
- It lets the modeling phase treat these years explicitly, as with `wpp_is_projection`. Carried-forward values miss any change in ethnic power after 2021.
- When a newer EPR version is loaded, the carry-forward automatically starts after its last year.

## Inequality features (WID)

Built in `stg_wid__country_year` from the World Inequality Database (see `sources.md`) and joined into `fct_country_year_panel` on `iso3` and year. All values are shares between 0 and 1.

| Column | WID series | Definition |
|---|---|---|
| `wid_top10_income_share` | `sptinc992j`, `p90p100` | Share of pre-tax national income received by the top 10% of adults |
| `wid_top1_income_share` | `sptinc992j`, `p99p100` | Share received by the top 1% |
| `wid_bottom50_income_share` | `sptinc992j`, `p0p50` | Share received by the bottom 50% |
| `wid_top10_wealth_share` | `shweal992j`, `p90p100` | Share of net personal wealth held by the top 10% |

- **Population:** adults aged 20 and over, with income or wealth split equally between spouses (WID code `992j`).
- **Pre-tax income:** income before taxes and transfers, but after pensions and unemployment insurance. It measures how unequal the market economy is, before redistribution.
- The top 10% and bottom 50% shares do not add up to 1: the middle 40% is not included.
- **Link to the theory:** the top shares measure elite wealth concentration, and the bottom 50% share measures popular immiseration, two drivers in Turchin's structural-demographic theory.

### Missing years are not carried forward

Unlike EPR, WID values are **not** carried forward after the last WID year. They stay null.

- Recent WID years are often extrapolated by WID and revised in later releases, so copying them forward would stack one estimate on another.
- Leaving them null keeps the gap visible in the missingness mart and lets the modeling phase decide how to handle it.

## Fiscal features (IMF WEO)

Built in `stg_weo__country_year` from the IMF World Economic Outlook (see `sources.md`) and joined into `fct_country_year_panel` on `iso3` and year. All values are in percent of GDP and refer to **general government** (central plus regional and local government and social security), which makes them more comparable across countries than central-government-only figures.

| Column | Definition |
|---|---|
| `weo_gov_debt_gdp` | Gross debt of general government |
| `weo_fiscal_balance_gdp` | Net lending (+) or borrowing (−): revenue minus expenditure. Negative values are deficits |
| `weo_gov_revenue_gdp` | Total revenue (taxes, social contributions, grants, other revenue) |
| `weo_gov_expenditure_gdp` | Total expenditure |

**Link to the theory:** these measure state fiscal stress, one of the three drivers in Turchin's structural-demographic theory. A state with high debt, persistent deficits and low revenue has less capacity to pay its army and officials, buy elite loyalty and deliver services.

`weo_gov_revenue_gdp` overlaps with `wdi_tax_revenue_gdp` (WDI). They are not the same measure: WDI covers tax revenue of central government only, WEO covers all revenue of general government. Both are kept; the modeling phase can check whether one is redundant.

### `weo_is_estimate`

**True if at least one of the four WEO values in that country-year is an IMF estimate or projection rather than actual data.**

- A value is an estimate when its year is after the `Estimates Start After` year that WEO gives for that country and series. If that year is unknown, the value is also treated as an estimate (conservative choice).
- The flag is set per row: if any of the four series is estimated, the whole row is flagged.
- **Why it matters:** projections are IMF forecasts. Using them as features would let the model learn partly from the IMF's own view of the future, which is a form of leakage. In the April 2025 edition, all 2025 values are projections, and many 2023–2024 values are estimates.
- As with `wpp_is_projection` and `epr_is_carried_forward`, the flag lets the modeling phase decide explicitly how to treat these rows.

## Cliodynamic indices

Built in `int_cliodynamic_indices` and joined into `fct_country_year_panel` on `gwcode` and year. They are inspired by the Political Stress Index of Turchin's structural-demographic theory (Turchin 2003, *Historical Dynamics*; Goldstone 1991), where political instability results from three interacting pressures:

**PSI = MMP × EMP × SFD**

### Components

Every component is oriented so that **a higher value means more pressure**.

| Index | Turchin's idea | Component | Panel source | Orientation |
|---|---|---|---|---|
| `clio_mmp` Mass Mobilization Potential | Falling relative wages, urbanization, large young cohorts | Low share of income going to the bottom 50% | `wid_bottom50_income_share` | Lower share = more pressure |
| | | Urban population share | `wdi_urban_share` | As is |
| | | Youth bulge, 15–29 as share of 15+ | `wpp_youth_bulge_15_29` | As is |
| `clio_emp` Elite Mobilization Potential | More elite aspirants than elite positions; intra-elite competition | Graduates relative to the economy (see below) | `wdi_tertiary_enrollment`, `wdi_gdp_pc_const_usd` | As is |
| | | Youth unemployment | `wdi_youth_unemployment` | As is |
| | | Top 1% income share | `wid_top1_income_share` | As is |
| | | Population share of excluded ethnic groups (counter-elites) | `epr_excluded_pop_share` | As is |
| `clio_sfd` State Fiscal Distress | State debt and loss of trust in institutions | Government debt | `weo_gov_debt_gdp` | As is |
| | | Fiscal deficit | `weo_fiscal_balance_gdp` | Inverted (deficit = more pressure) |
| | | Low government revenue | `weo_gov_revenue_gdp` | Inverted |
| | | Political corruption (proxy for distrust) | `vdem_political_corruption` | As is |

**Graduates relative to the economy** (`tertiary_excess`): the country's percentile rank in tertiary enrollment minus its percentile rank in GDP per capita, in the same year. Positive values mean more graduates than the country's income level would suggest. Raw enrollment is not used because it mostly measures development: richer countries have both more graduates and less conflict.

### Calculation

1. **Percentile rank within the year.** Each component is converted to its cumulative rank (`cume_dist`, 0 to 1) among all panel countries with a value in the same year. 1 = the most pressure that year. This puts components with different units on one scale, and **uses only same-year data**, so no information from later years enters the index.
2. **Sub-index = geometric mean** of the available component ranks, following Turchin's multiplicative logic (pressure is high only when all parts are high). At least 2 components must be present; otherwise the sub-index is null.
3. **`clio_psi` = `clio_mmp` × `clio_emp` × `clio_sfd`**, null if any sub-index is null. All four indices lie between 0 and 1 (tested in dbt).

The components are built once in `int_cliodynamic_components` (one row per country, year and component, with the oriented value `pressure`). Ranking and combination are done by the macro `cliodynamic_index`, shared by the level and dynamic versions.

### Dynamic version

`clio_dyn_mmp`, `clio_dyn_emp`, `clio_dyn_sfd` and `clio_dyn_psi` (model `int_cliodynamic_indices_dynamic`) measure **how fast pressure is rising in a country compared with its own recent past**, which is closer to Turchin's theory than comparing levels across countries.

1. Each oriented component is replaced by its **change**: the value in year t minus the country's average over years t−5 to t−1 (window by `iso3`, so Yugoslavia and Serbia form one series). At least 3 past values are required; otherwise the change is null. A positive change means pressure is rising.
2. The changes then go through the same steps as the level version: percentile rank within the year, geometric mean per sub-index (at least 2 components), PSI = product.
3. **Ties (optional).** Floating-point residuals around 1e-17 make an unchanged value not quite zero, and break the ties the ranking relies on, arbitrarily and differently on each engine. Ethnic exclusion is carried forward unchanged after 2021, so the residuals decide the rank of many country-years. By default the SQL is unchanged, as in every build used by notebooks 03–10. With the dbt variable `cliodynamic_exact_ties: true`, the change and the tertiary-excess component (a difference of two ranks) are rounded to 12 decimals before ranking, so ties are exact on every engine. The extended build of the pre-1990 test uses it ([warehouse_migration.md](warehouse_migration.md)).

Only past and same-year data is used. The indices need the IMF fiscal data (from 1980) for the fiscal-distress component, so the level PSI starts in the 1980s, and the dynamic indices a few years later. In the 1990–2025 panel used by notebooks 03–10, the dynamic indices start in **1993** and are present for 81–92% of country-years.

### Limits

- **Levels across countries.** The level indices compare countries with each other in the same year. Some components (urban share, tertiary enrollment) mostly measure development across countries, which weakens the level indices.
- **Dynamics over a short window.** The dynamic indices look at changes over 5 years, while Turchin's theory describes pressures building over decades. Several components are smoothed or modeled series (WPP, WID, ILO modeled unemployment), so their year-to-year changes are partly statistical artifacts.
- **Results:** see `notebooks/03_cliodynamic_indices.ipynb`. The level PSI has a moderate signal for onset one year ahead (AUC 0.61); the dynamic PSI has none (0.49). Neither beats its best raw components.
- **Relative, not absolute.** A rank says a country is under more pressure than others that year, not that pressure is high in absolute terms. If all countries worsen together, ranks do not change.
- **Proxies.** Elite overproduction and distrust in institutions have no direct measure in the panel; the components above are approximations.
- `clio_sfd` and `clio_psi` are missing when the WEO fiscal data is missing (about 10% of country-years).
