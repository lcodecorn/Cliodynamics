# Warehouses: Snowflake and local DuckDB

*December 2026. The project was built on Snowflake. Since the trial account was suspended (queries refused, December 2026), the same pipeline also runs on **DuckDB**, a single local file that needs no account. Snowflake stays fully supported: nothing was removed.*

## Why DuckDB

- **No account, no cost, no credentials.** The warehouse is one file, `data/warehouse/war_prediction.duckdb` (about 6 MB of raw data, git-ignored).
- **Anyone can rebuild the panel.** The forensic audit flagged that the panel could only be rebuilt through Snowflake ([reports/initial_audit.md](../reports/initial_audit.md), R5).
- **The same dbt project.** Models, tests and seeds are shared. The few Snowflake-specific functions have DuckDB equivalents (below).

## How to run each

| Step | DuckDB (default) | Snowflake |
|---|---|---|
| Choose the warehouse for the loaders | `WAREHOUSE=duckdb` in `.env`, or unset | `WAREHOUSE=snowflake` in `.env` |
| Load the raw files | `uv run python ingestion/load_<source>.py` | same |
| Build with dbt, from `dbt/war_prediction/` | `uv run dbt build --profiles-dir profiles` | `uv run dbt build` (profile in `~/.dbt/profiles.yml`, target `dev`) |
| Query from Python | `warehouse.query_df(sql)` | same, or `sf.query_df(sql)` |

- **Loaders** import `load_df` from [ingestion/warehouse.py](../ingestion/warehouse.py). It writes to DuckDB, or calls [ingestion/sf.py](../ingestion/sf.py) (unchanged) for Snowflake. Column names and types follow Snowflake's `write_pandas`: upper case, plus `_SOURCE_VERSION` and `_LOADED_AT`.
- **The DuckDB dbt profile** is [dbt/war_prediction/profiles/profiles.yml](../dbt/war_prediction/profiles/profiles.yml). It sits in its own folder so that it never overrides the Snowflake profile in `~/.dbt`.
- **Sources** read `database: "{{ target.database }}"`. On Snowflake that is the database of the profile (as before), on DuckDB the warehouse file.

## What changed in the dbt project

| Snowflake construct | On DuckDB | How |
|---|---|---|
| `iff`, `try_to_number`, `try_to_double`, `try_to_date`, `boolor_agg`, `startswith` | Same name, recreated with Snowflake's behaviour | DuckDB SQL macros created at the start of each run (`duckdb_compat`, `on-run-start`); no-op on Snowflake |
| `lateral flatten(input => split(...))` | `unnest(string_split(...))` | dispatch macro `split_to_rows` |
| `listagg(distinct ...) within group (order by ...)` | `string_agg(distinct ... order by ...)` | dispatch macro `string_agg_distinct` |
| `regexp_replace` (replaces every match) | `regexp_replace(..., 'g')` (DuckDB replaces only the first otherwise) | dispatch macro `replace_all` |
| `table(generator(rowcount => n))` | `range(...)` | dispatch macro `year_series` |
| `::float` (64-bit on Snowflake, 32-bit on DuckDB) | `::double`, 64-bit on both | model edit (WPP staging) |

All in [macros/cross_database.sql](../dbt/war_prediction/macros/cross_database.sql). On Snowflake, each dispatch macro renders the original SQL.

## Checks

On DuckDB, `dbt build` passes all 89 models, seeds and tests. The one warning, `assert_contiguity_codes_in_spine` (102 rows), is the expected one documented in [sources.md](sources.md).

The marts were then compared value by value with the Snowflake builds ([reports/audit_checks/audit_warehouse_parity.py](../reports/audit_checks/audit_warehouse_parity.py)):
- **The panel (`fct_country_year_panel`):** same 6,170 rows, same 71 columns. **64 columns identical** in every cell (relative tolerance 1e-9).
- **The interstate conflicts mart:** same 112 country-years, every label identical. This includes multi-government sides such as "United Kingdom, United States of America vs Yemen".

**Expected differences:**

| Columns | Difference | Cause |
|---|---|---|
| `share_neighbors_in_conflict` | at most 5 × 10⁻⁷ | Snowflake rounds integer divisions to 6 decimals; DuckDB does not |
| `clio_emp`, `clio_psi` | at most 0.04; correlation with the Snowflake values 0.9999 | tie-breaking (below) |
| `clio_dyn_mmp`, `clio_dyn_sfd`, `clio_dyn_psi` | correlation 0.96–0.997 | tie-breaking |
| `clio_dyn_emp` | correlation 0.92; 18% of country-years differ by more than 0.05 | tie-breaking |

## Finding: tie-breaking noise in the cliodynamic indices

The indices rank each component among countries in the same year. Two components are computed before ranking:
- the **change** of the dynamic version (value minus the country's average of the five previous years);
- the **tertiary excess** of the level EMP (a difference of two ranks).

When a value does not change, its change should be exactly zero, and all such countries should tie. In floating point, the subtraction leaves residuals of around 1e-17 that differ from country to country. Those residuals break the ties arbitrarily, and differently on each engine. The cases are frequent:
- ethnic exclusion is carried forward unchanged after 2021: 352 changes that should be zero were not;
- political corruption: 197;
- the two income-share components: 261.

**An optional fix.** With the dbt variable `cliodynamic_exact_ties: true` ([macros/tie_safe.sql](../dbt/war_prediction/macros/tie_safe.sql)), both quantities are rounded to 12 decimals before ranking. Ties are then exact and the same on every engine, and no other value changes at any meaningful precision. **By default it is off**, so the SQL is the original. Exact reproduction of the Snowflake values is impossible either way: on DuckDB, the original SQL breaks the ties through DuckDB's own residuals (the differences in the table above).

**What it means for past results.** Notebooks 03 to 10 used the Snowflake panel of 2026-12-02, which still has the arbitrary tie-breaks.
- **The level indices are virtually unaffected** (correlation 0.9999 or more).
- **The dynamic indices were partly noise**, most of all the dynamic EMP. They had no signal one year ahead (notebook 03), and notebook 10 found that the cliodynamic indices lower the forecast. Both are consistent with this.
- **Past results stay as they are.** They are the record of what was run. The pre-1990 test uses the fix, and says so.

## Two builds: the original panel (default) and the extended build

| | Default build | Extended build |
|---|---|---|
| Panel | 1990–2025, 176 states: the original panel | 1946–2025, 181 states (adds East Germany, South Vietnam, South Yemen, Zanzibar, Tibet) |
| Cliodynamic ties | original SQL | exact (`cliodynamic_exact_ties: true`) |
| DuckDB file | `data/warehouse/war_prediction.duckdb` | `data/warehouse/war_prediction_1946.duckdb` |
| Command (from `dbt/war_prediction/`) | `uv run dbt build --profiles-dir profiles` | `uv run dbt build --profiles-dir profiles --target duckdb_1946 --vars '{panel_start_year: 1946, cliodynamic_exact_ties: true}'` |
| Used by | everything up to notebook 10 (through the Snowflake cache), the app | the pre-1990 test ([preregistration_pre1990.md](preregistration_pre1990.md)) |

- **The raw layer is shared.** The loaders keep every year from 1945, which does not change the default panel, since every model is limited to the panel's years.
  - To fill the extended build's file, run the loaders with `DUCKDB_PATH=data/warehouse/war_prediction_1946.duckdb`.
  - Or copy the default file, which already holds the raw tables, and build into the copy.
- **Deterministic builds.** Both DuckDB targets run on one DuckDB thread. With several threads, the geometric means of the cliodynamic indices sum in a varying order, leaving differences around 1e-16, and two builds were not bit-identical. With one thread they are, which lets the pre-1990 test pin the panel by a fingerprint.
- **1990 onwards, the extended build equals the default one with exact ties,** value by value. The one exception is the dynamic cliodynamic indices of 1990–1994, whose five-year look-back reaches the 1980s.
- **Coverage by decade** is in [data_quality.md](data_quality.md); definitions in [definitions.md](definitions.md).

## Not migrated yet

- **The notebooks' panel cache** (`data/processed/panel.parquet`) is still the Snowflake build, the reference for every past result. It is deliberately not overwritten.
- **`app/export_snapshot.py` and the notebooks' `load_panel(refresh=True)`** still read Snowflake through `sf.py`. Moving them to `warehouse.query_df` is a one-line change each, to make when the app snapshot or a notebook is next refreshed from DuckDB.
