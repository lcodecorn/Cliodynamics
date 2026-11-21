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
