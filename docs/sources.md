# Sources

Each source used in the project, with its citation, the exact file used, and where it enters the pipeline.

## Gleditsch-Ward list of independent states

- **Citation:** Gleditsch, Kristian S. & Michael D. Ward. 1999. "A Revised List of Independent States since the Congress of Vienna." *International Interactions* 25(4): 393–413. https://doi.org/10.1080/03050629908434958
- **Provider:** Kristian Skrede Gleditsch, ksgleditsch.com (Data page, "List of independent states")
- **File:** `iisystem.dat` (tab-separated text, Latin-1 encoding), coverage to 31 December 2017
- **Downloaded:** 2026-11-21
- **Local path:** `data/raw/gw/iisystem.dat` (not committed)
- **Used in:** `ingestion/build_crosswalk.py` → dbt seed `country_crosswalk` → `dim_country`
- **Why this source:** UCDP country codes (`gwno_a`, `gwno_loc`) are Gleditsch-Ward codes, so this list defines the country identifiers of the prediction target.

## UCDP/PRIO Armed Conflict Dataset

- **Citation:**
  - Shawn Davies, Therése Pettersson, Magnus Öberg, Organized violence 1989–2025, and violent political protests, Journal of Peace Research, 2026. https://doi.org/10.1093/jopres/xjag046 
  - Gleditsch, Nils Petter, Peter Wallensteen, Mikael Eriksson, Margareta Sollenberg & Håvard Strand. 2002. "Armed Conflict 1946–2001: A New Dataset." *Journal of Peace Research* 39(5): 615–637. https://doi.org/10.1177/0022343302039005007
- **Provider:** Uppsala Conflict Data Program (UCDP), Uppsala University, and Peace Research Institute Oslo (PRIO). ucdp.uu.se/downloads
- **Version:** 26.1
- **File:** `UcdpPrioConflict_v26_1.csv`, 2,816 conflict-year rows, coverage 1946 to 2025
- **Downloaded:** 2026-11-21
- **Local path:** `data/raw/ucdp/UcdpPrioConflict_v26_1.csv` (not committed)
- **Used in:** `ingestion/load_ucdp_acd.py` → `RAW.RAW_UCDP_ACD` (all columns as text, plus `_SOURCE_VERSION` and `_LOADED_AT`)
- **Why this source:** defines the prediction target. A state-based armed conflict enters the dataset in a year when it causes at least 25 battle-related deaths.

## V-Dem (Varieties of Democracy)

- **Citation:**
  - TODO: paste the dataset citation for v16 (Coppedge et al., "V-Dem Country-Year Dataset v16") exactly as given in V-Dem's citation guidance.
  - TODO: paste the measurement model citation (Pemstein et al., "The V-Dem Measurement Model") exactly as given.
- **Provider:** V-Dem Institute, University of Gothenburg. v-dem.net
- **Version:** 16
- **File:** `V-Dem-CY-Full+Others-v16.csv` (Country-Year, Full+Others)
- **Downloaded:** 2026-11-21
- **Local path:** `data/raw/vdem/V-Dem-CY-Full+Others-v16.csv` (not committed)
- **Used in:** `ingestion/load_vdem.py` → `RAW.RAW_VDEM_COUNTRY_YEAR` (identifier columns plus 8 indicators, years 1945 onward, all as text) → `stg_vdem__country_year`
- **Variables used:** `v2x_polyarchy`, `v2x_libdem`, `v2x_regime`, `v2x_civlib`, `v2x_clphy`, `v2csreprss`, `v2x_corr`, `v2x_rule`
- **Country matching:** `country_text_id` is used as ISO3, except `CZE` up to 1992, which is mapped to `CSK` (Czechoslovakia). Non-sovereign units (e.g. Somaliland, Zanzibar, Palestine/Gaza) do not match the panel and are left out.

## World Bank World Development Indicators (WDI)

- **Citation:** World Bank. 2026. *World Development Indicators*. Washington, DC: The World Bank. License: CC BY 4.0.
- **Provider:** World Bank, datacatalog.worldbank.org (World Development Indicators, bulk CSV download)
- **Version:** bulk download of 2026-11-21 (WDI has no version number; the download date identifies the release)
- **Files:** `WDICSV.csv` (data: one row per economy and indicator, one column per year) and `WDICountry.csv` (economy metadata, used to drop aggregates). The other files in the zip (`WDISeries.csv`, footnotes, notes) are kept for reference.
- **Downloaded:** 2026-11-21
- **Local path:** `data/raw/wdi/` (not committed)
- **Used in:** `ingestion/load_wdi.py` → `RAW.RAW_WDI_COUNTRY_YEAR` (long format: `iso3`, `indicator_code`, `year`, `value`, years 1945 onward; WDI starts in 1960) → `stg_wdi__country_year` (pivoted to one column per indicator)
- **Indicators used:**

  | Code | Panel column | Meaning |
  |---|---|---|
  | `NY.GDP.PCAP.KD` | `wdi_gdp_pc_const_usd` | GDP per capita, constant USD |
  | `NY.GDP.MKTP.KD.ZG` | `wdi_gdp_growth` | GDP growth, annual % |
  | `FP.CPI.TOTL.ZG` | `wdi_inflation` | Inflation, consumer prices, annual % |
  | `SL.UEM.TOTL.ZS` | `wdi_unemployment` | Unemployment, % of labor force (ILO modeled) |
  | `SL.UEM.1524.ZS` | `wdi_youth_unemployment` | Youth unemployment, % of labor force aged 15–24 |
  | `SP.POP.TOTL` | `wdi_population` | Population |
  | `SP.URB.TOTL.IN.ZS` | `wdi_urban_share` | Urban population, % of total |
  | `SP.URB.GROW` | `wdi_urban_growth` | Urban population growth, annual % |
  | `SP.DYN.IMRT.IN` | `wdi_infant_mortality` | Infant mortality per 1,000 live births |
  | `SE.TER.ENRR` | `wdi_tertiary_enrollment` | Tertiary school enrollment, % gross |
  | `GC.TAX.TOTL.GD.ZS` | `wdi_tax_revenue_gdp` | Tax revenue, % of GDP |
  | `MS.MIL.XPND.GD.ZS` | `wdi_military_exp_gdp` | Military expenditure, % of GDP |

- **Country matching:** the WDI `Country Code` is used as ISO3. Aggregates (World, regions, income groups) are removed because they have no `Region` in `WDICountry.csv`. Territories and microstates outside the GW list do not match the panel and are left out. WDI does not cover Taiwan (`TWN`), and has no data under Czechoslovakia (`CSK`, 1990–1992); these country-years have missing WDI values.
- **Change from the plan:** the plan used the Snowflake Marketplace. The bulk CSV was used instead because it gives a known, fixed file structure that does not depend on a Marketplace listing or the Snowflake trial. The World Bank API (`wbgapi`) was tried first but the connection to `api.worldbank.org` failed (SSL handshake error).

## COW Direct Contiguity

- **Citation:** Stinnett, Douglas M., Jaroslav Tir, Philip Schafer, Paul F. Diehl & Charles Gochman. 2002. "The Correlates of War Project Direct Contiguity Data, Version 3." *Conflict Management and Peace Science* 19(2): 58–66. https://doi.org/10.1177/073889420201900203 (TODO: check against the citation given on the COW Direct Contiguity page.)
- **Provider:** Correlates of War Project, correlatesofwar.org (Data Sets → Direct Contiguity)
- **Version:** 3.2
- **File:** `contdird.csv` (directed dyad-year: each pair appears twice, once from each side), 82,498 rows, coverage 1816 to 2016
- **Downloaded:** 2026-11-26
- **Local path:** `data/raw/cow/contdird.csv` (not committed)
- **Used in:** `ingestion/load_cow_contiguity.py` → `RAW.RAW_COW_CONTIGUITY` (all columns as text) → `stg_cow__contiguity` → `int_land_neighbors` → `int_neighbor_conflict` → `fct_country_year_panel`
- **Contiguity types (`conttype`):** 1 = land or river border; 2 = separated by up to 12 miles of water; 3 = up to 24 miles; 4 = up to 150 miles; 5 = up to 400 miles. The panel uses type 1 only (see `definitions.md`).
- **COW → GW code mapping** (macro `cow_to_gw`, applied in `stg_cow__contiguity`). COW and GW codes are identical except:

  | COW code | Entity | GW code | Rule |
  |---|---|---|---|
  | 255 | Germany (unified, from October 1990) | 260 | Always |
  | 679 | Yemen (unified, from May 1990) | 678 | Always |
  | 345 | Yugoslavia / Serbia | 340 | From 2006, after Montenegro's independence |

  In 1990, COW lists both West Germany (260) and unified Germany (255), and both the Yemen Arab Republic (678) and unified Yemen (679), so after mapping some pairs appear twice in that year. A few other pairs are listed twice in a single year. `stg_cow__contiguity` keeps one row per pair and year, with the closest contact (lowest `conttype`).
- **Codes not in the panel:** border pairs involving Monaco, Liechtenstein, Andorra and San Marino (microstates, not in the GW main list), and East Germany and South Yemen in 1990 (ended during 1990, so not counted under the 31 December rule), do not match the panel. The test `assert_contiguity_codes_in_spine` lists them as a warning (102 rows).
- **Carry-forward after 2016:** the data ends in 2016. For 2017 to the last panel year, `int_land_neighbors` reuses the 2016 border pairs, as long as both states still exist in the panel that year. Rows created this way have `is_carried_forward = true`. This is reasonable because land borders between sovereign states have not changed since 2016, but any future change in borders or new state would need a data update.

## UN World Population Prospects (WPP)

- **Citation:** United Nations, Department of Economic and Social Affairs, Population Division (2024). *World Population Prospects 2024*.
- **Provider:** UN DESA Population Division, population.un.org/wpp (Download Center, CSV format)
- **Revision:** WPP 2024, medium variant
- **Files:**
  - `WPP2024_PopulationByAge5GroupSex_Medium.csv.gz`: population by 5-year age group (thousands), used for the youth bulge
  - `WPP2024_Demographic_Indicators_Medium.csv.gz`: median age, population growth, fertility, life expectancy, net migration
- **Downloaded:** 2026-11-26
- **Local path:** `data/raw/wpp/` (not committed)
- **Used in:** `ingestion/load_wpp.py` → `RAW.RAW_WPP_POPULATION_BY_AGE` and `RAW.RAW_WPP_DEMOGRAPHIC_INDICATORS` (countries/areas only, regions and income groups removed, years 1945 to 2025; WPP starts in 1950) → `stg_wpp__country_year` → `fct_country_year_panel`
- **Estimates and projections:** in WPP 2024, **values up to 2023 are estimates; values from 2024 on are projections** (medium variant) made in 2024, not observed data. In the panel, this concerns 2024 and 2025 and is flagged by `wpp_is_projection` (see `definitions.md`). The estimates themselves are revised in each WPP revision, so past values are not what was known at the time (relevant for strict real-time forecasting).
- **Country matching:** `ISO3_code` is used as ISO3. Territories and microstates do not match the panel. WPP has no Czechoslovakia series (Czechia and Slovakia are reported separately back in time), so `CSK` 1990–1992 has missing WPP values. Unlike WDI, WPP covers Taiwan.

## Ethnic Power Relations (EPR Core)

- **Citation:**
  - Vogt, Manuel, Nils-Christian Bormann, Seraina Rüegger, Lars-Erik Cederman, Philipp Hunziker & Luc Girardin. 2015. "Integrating Data on Ethnicity, Geography, and Conflict: The Ethnic Power Relations Data Set Family." *Journal of Conflict Resolution* 59(7): 1327–1342. https://doi.org/10.1177/0022002715591215
  - Cederman, Lars-Erik, Andreas Wimmer & Brian Min. 2010. "Why Do Ethnic Groups Rebel? New Data and Analysis." *World Politics* 62(1): 87–119. https://doi.org/10.1017/S0043887109990219
  - (TODO: check both against the citation guidance on the EPR page.)
- **Provider:** International Conflict Research (ICR), ETH Zurich, icr.ethz.ch/data/epr
- **Version:** EPR Core 2021
- **File:** `EPR-2021.csv`, 4,339 rows (one row per ethnic group and period), 181 states, coverage 1946 to 2021
- **Downloaded:** 2026-11-26
- **Local path:** `data/raw/epr/EPR-2021.csv` (not committed)
- **Used in:** `ingestion/load_epr.py` → `RAW.RAW_EPR_CORE` (all columns as text) → `stg_epr__group_period` → `int_epr_country_year` → `fct_country_year_panel`
- **Column renames:** the delivered columns `from`, `to` and `group` are reserved words in SQL, so the loader renames them to `from_year`, `to_year` and `group_name`. No other change is made to the file.
- **Country matching:** EPR uses Gleditsch-Ward codes (`gwid`), so it joins to the panel directly on `gwcode`, without ISO3 matching. EPR states that are not in the panel (ended before 1990 or not in the GW main list) are dropped by the join to the spine.
- **Carry-forward after the last EPR year:** EPR Core 2021 ends in 2021. For 2022 to the last panel year, `int_epr_country_year` reuses each country's groups and statuses as they were in 2021 (the join uses `least(year, last EPR year)`). These country-years are flagged by `epr_is_carried_forward` (see `definitions.md`). Ethnic power configurations change slowly, but any change after 2021 (for example after a coup) is not captured until a newer EPR version is loaded.

## World Inequality Database (WID)

- **Citation:** World Inequality Database (WID), https://wid.world, bulk download of 2026-11-26. (TODO: check the exact citation requested in the WID terms of use or the `README.md` of the download.)
- **Provider:** World Inequality Lab, Paris School of Economics, wid.world (Data → Download, full dataset)
- **Version:** bulk download of 2026-11-26 (WID has no version number; the download date identifies the release)
- **Files:** one file per country or region, `WID_data_XX.csv` (semicolon-separated; columns `country`, `variable`, `percentile`, `year`, `value`, `age`, `pop`), plus `WID_countries.csv` and `README.md`. 696 files in total.
- **Downloaded:** 2026-11-26
- **Local path:** `data/raw/wid/wid_all_data/` (not committed)
- **Used in:** `ingestion/load_wid.py` → `RAW.RAW_WID_INEQUALITY` (long format: `country_iso2`, `iso3`, `variable`, `percentile`, `year`, `value`, years 1945 onward) → `stg_wid__country_year` → `fct_country_year_panel`
- **Series used:** `sptinc992j` (pre-tax national income share) for percentiles `p90p100`, `p99p100` and `p0p50`; `shweal992j` (net personal wealth share) for `p90p100`. `992j` = adults aged 20 and over, income or wealth split equally between spouses (WID's standard series).
- **Changes made by the loader:**
  - Only country files are read: sub-national files (for example `WID_data_US-CA.csv`) are skipped.
  - The ISO2 code is taken from the file name, not from the `country` column, because pandas reads Namibia's code `NA` as a missing value.
  - An `iso3` column is added, converted from ISO2 with `country_converter`. WID regional codes (for example `QB`, `XF`, `OA`) have no ISO3 and are dropped.
- **Country matching:** `iso3` is joined to the panel. Territories and microstates do not match. WID has no Czechoslovakia series, so `CSK` 1990–1992 has missing values.
- **Data quality:** for countries without tax or survey data, WID values are estimated by WID from regional patterns and other countries. Coverage is therefore wide, but the reliability of the values varies a lot between countries.
- **No carry-forward:** years after the last WID year are left null (see `definitions.md`).

## IMF World Economic Outlook (WEO)

- **Citation:** International Monetary Fund. 2025. *World Economic Outlook Database, April 2025*. Washington, DC: IMF.
- **Provider:** International Monetary Fund, imf.org (Data → World Economic Outlook Databases → Entire dataset, by countries)
- **Edition:** April 2025. Newer editions exist; to update, download the new file and change `EDITION` and `SRC` in the loader.
- **File:** `weoapr2025all.xls`, 8,625 rows (one row per country and series), 196 countries, year columns 1980 to 2030. **Despite the `.xls` extension, the file is tab-separated text in UTF-16 encoding**, not an Excel workbook. Its last line is a footer ("International Monetary Fund, World Economic Outlook Database, April 2025") and is dropped by the loader.
- **Downloaded:** 2026-11-26
- **Local path:** `data/raw/weo/weoapr2025all.xls` (not committed)
- **Used in:** `ingestion/load_weo.py` → `RAW.RAW_WEO_FISCAL` (long format: `iso_weo`, `subject_code`, `units`, `scale`, `estimates_start_after`, `year`, `value`; years 1945 to 2025, WEO starts in 1980; values kept as text) → `stg_weo__country_year` → `fct_country_year_panel`
- **Series used** (all in percent of GDP):

  | WEO code | Panel column | Meaning |
  |---|---|---|
  | `GGXWDG_NGDP` | `weo_gov_debt_gdp` | General government gross debt |
  | `GGXCNL_NGDP` | `weo_fiscal_balance_gdp` | General government net lending (+) / borrowing (−) |
  | `GGR_NGDP` | `weo_gov_revenue_gdp` | General government revenue |
  | `GGX_NGDP` | `weo_gov_expenditure_gdp` | General government total expenditure |

- **Value cleaning (in staging):** WEO writes some numbers with a thousands separator (`1,234.5`) and missing values as `n/a` or `--`. Commas are removed and anything that is not a number becomes null.
- **Estimates and projections:** for each country and series, the column `Estimates Start After` gives the last year of actual data (for example 2024 for Afghanistan, 2022 for Albania). Later values are IMF estimates or projections. In the April 2025 edition, **2025 is a projection for every country**. This is flagged by `weo_is_estimate` (see `definitions.md`). Past values are also revised in each edition, so they are not what was known at the time.
- **Country matching:** the WEO `ISO` code is used as ISO3, except Kosovo, which WEO codes as `UVK` and is mapped to `XKX`. West Bank and Gaza (`WBG`), territories and microstates do not match the panel. WEO has no Czechoslovakia series (`CSK` 1990–1992 missing), and the IMF does not cover some non-member countries (for example North Korea and Cuba).

---

# Sources used only in the comparison with VIEWS

These two sources are not loaded into Snowflake and are not part of the panel. Notebook 07 downloads them itself and caches them locally.

## UCDP Georeferenced Event Dataset (GED)

- **Citation:**
  - Sundberg, Ralph & Erik Melander. 2013. "Introducing the UCDP Georeferenced Event Dataset." *Journal of Peace Research* 50(4): 523–532. https://doi.org/10.1177/0022343313484347
  - Shawn Davies, Therése Pettersson, Magnus Öberg, Organized violence 1989–2025, and violent political protests, Journal of Peace Research, 2026. https://doi.org/10.1093/jopres/xjag046
- **Provider:** Uppsala Conflict Data Program (UCDP), Uppsala University. ucdp.uu.se/downloads
- **Version:** 26.1, the same release as the Armed Conflict Dataset above
- **File:** `ged261-csv.zip` (contains `GEDEvent_v26_1.csv`), 417,968 events, coverage 1989 to 2025
- **Downloaded:** 2026-12-05, by notebook 07 from `https://ucdp.uu.se/downloads/ged/ged261-csv.zip`
- **Local path:** `data/raw/ucdp_ged/ged261-csv.zip` (not committed)
- **Used in:** `notebooks/07_views_comparison.ipynb`, section 5, only
- **Columns used:** `type_of_violence` (1 = state-based, kept), `country_id` (Gleditsch-Ward code of the country where the event occurred), `year`, `best` (best estimate of deaths)
- **Why this source:** it is the event data VIEWS is trained on. Summing state-based deaths by the country where they occur gives an outcome on VIEWS's own definition. This differs from the Armed Conflict Dataset, which assigns a conflict to the country whose government or territory is contested and counts intrastate and interstate conflicts separately.
- **Country matching:** `country_id` is matched directly to the panel's `gwcode`. Country-years with no state-based event count as 0 deaths.

## VIEWS forecasts

- **Citation:** Hegre, Håvard et al. 2019. "ViEWS: A political violence early-warning system." *Journal of Peace Research* 56(2): 155–174. https://doi.org/10.1177/0022343319823860
- **Provider:** VIEWS (Violence & Impacts Early-Warning System), Uppsala University and PRIO. viewsforecasting.org, API at `https://api.viewsforecasting.org`
- **License:** CC BY-NC (non-commercial)
- **Runs:** country-month (`cm`), state-based violence (`sb`), one run per forecast year, each made with data up to December of the previous year: `fatalities001_2021_12_t01` (forecast year 2022), `fatalities001_2022_12_t01` (2023), `fatalities002_2023_12_t01` (2024), `fatalities002_2024_12_t01` (2025), `fatalities003_2025_12_t01` (2026)
- **Files:** `<run>_cm_sb.csv`, one per run, downloaded page by page from the API
- **Downloaded:** 2026-12-02, by notebook 07
- **Local path:** `data/raw/views/` (not committed)
- **Used in:** `notebooks/07_views_comparison.ipynb` only
- **Columns used:** predicted fatalities per month (`main_mean`, or `sc_cm_sb_main` on a log scale, ln(1 + fatalities), in the `fatalities001` runs) and the monthly probability of 25 or more battle deaths (`main_dich` or `sc_cm_sb_dich_main`). The notebook sums the 12 monthly predictions into a yearly score.
- **Country matching:** by the `gwcode` column, which uses Gleditsch-Ward codes.
