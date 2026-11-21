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
- **Used in:** `ingestion/load_vdem.py` → `RAW.RAW_VDEM_COUNTRY_YEAR` (identifier columns plus 8 indicators, years 1989 onward, all as text) → `stg_vdem__country_year`
- **Variables used:** `v2x_polyarchy`, `v2x_libdem`, `v2x_regime`, `v2x_civlib`, `v2x_clphy`, `v2csreprss`, `v2x_corr`, `v2x_rule`
- **Country matching:** `country_text_id` is used as ISO3, except `CZE` up to 1992, which is mapped to `CSK` (Czechoslovakia). Non-sovereign units (e.g. Somaliland, Zanzibar, Palestine/Gaza) do not match the panel and are left out.

## World Bank World Development Indicators (WDI)

- **Citation:** World Bank. 2026. *World Development Indicators*. Washington, DC: The World Bank. License: CC BY 4.0.
- **Provider:** World Bank, datacatalog.worldbank.org (World Development Indicators, bulk CSV download)
- **Version:** bulk download of 2026-11-21 (WDI has no version number; the download date identifies the release)
- **Files:** `WDICSV.csv` (data: one row per economy and indicator, one column per year) and `WDICountry.csv` (economy metadata, used to drop aggregates). The other files in the zip (`WDISeries.csv`, footnotes, notes) are kept for reference.
- **Downloaded:** 2026-11-21
- **Local path:** `data/raw/wdi/` (not committed)
- **Used in:** `ingestion/load_wdi.py` → `RAW.RAW_WDI_COUNTRY_YEAR` (long format: `iso3`, `indicator_code`, `year`, `value`, years 1989 onward) → `stg_wdi__country_year` (pivoted to one column per indicator)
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
