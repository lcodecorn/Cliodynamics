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
