# Definitions

## Country universe

The set of countries in the panel comes from the Gleditsch-Ward (GW) list of independent states (see `sources.md`). The crosswalk has one row per GW state entity (`gwcode`), and each entity is mapped to an ISO3 code. It is built by `ingestion/build_crosswalk.py` into the dbt seed `country_crosswalk`, and exposed as `dim_country`.

Only states that exist in 1990 or later are kept. Microstates (the separate GW microstates list) are not included in v1.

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

The onset target (`conflict_onset_t1`: conflict in t+1 and no conflict in t) is defined in Phase 2.
