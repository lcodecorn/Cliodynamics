# Cliodynamics: Global Conflict Risk Explorer

[![CI](https://github.com/lcodecorn/Cliodynamics/actions/workflows/ci.yml/badge.svg)](https://github.com/lcodecorn/Cliodynamics/actions/workflows/ci.yml)

**Which countries are most at risk of a new civil conflict next year, and do the slow-building pressures that historians describe help tell them apart?**

Cliodynamics turns nine international datasets into a single view of **176 states from 1990 to 2025**: their conflict history, politics, economy, demography and public finances. On that foundation it forecasts the **onset of civil armed conflict one year ahead**, and puts the results in an interactive web app.

### [Open the Global Conflict Risk Explorer](https://cliodynamics-3cvuyu74pekh7fzbdvnyhr.streamlit.app)

| Page | What you can do |
|---|---|
| **2026 outlook** | The 142 countries at peace in 2025, ranked by their risk of a new civil conflict in 2026: a risk map, a watch list comparing the full model with conflict history alone, the countries where structural data changes the ranking most, and the project's three findings. |
| **Countries** | Any country's conflict history since 1990, its 2026 forecast and rank, the factors that push its risk up or down, and six indicators over time against the median of all countries. Shareable by URL (`?country=TCD`). |
| **History** | Civil conflicts and wars between states on a world map, year by year since 1990. Switch the map to structural indicators, listed by how well each one alone ranks the next year's onsets. |
| **Track record** | How the models did on the locked test period: where each of the 25 onsets of 2018–2025 ranked the year before, grouped into new conflicts and conflicts coming back; whether structural data improves on conflict history (one and five years ahead); the share of new conflicts by decade since 1947; the two pre-registered re-tests; the comparison with VIEWS, the audit and the method. |

The app needs no database, notebook or code: it is the layer meant for readers. The data warehouse, transformations and models behind it are described in the rest of this page. The method and results are in the **[write-up](docs/write_up.md)**.

### The question

> Can conflict history and structural-demographic indicators identify where a new civil armed conflict will break out one year ahead?

The structural features follow Peter Turchin's *structural-demographic theory*. In that theory, political instability grows out of three interacting pressures:

- **Mass mobilization potential**: popular immiseration, urbanization and youth bulges
- **Elite mobilization potential**: elite overproduction and intra-elite competition
- **State fiscal distress**: debt, deficits and weak revenue

These are combined into a **Political Stress Index (PSI)**, and its predictive signal is tested against the raw variables and against conflict history alone.

### What we found, in short

- **Conflict history is the strongest signal.** Using it alone, a simple model puts 80% of the onsets of 2017–2024 in each year's top-20 list.
- **Structural pressures carry real information, but do not reliably improve the forecast** beyond what past violence already says, one year or five years ahead.
- **The PSI has a moderate signal, weaker than some of its own parts**, such as the youth bulge.

Details and caveats are in [Findings so far](#findings-so-far).

**What this is, and is not.** This is an exploratory research and forecasting project. Its probabilities are relative risk estimates from models tested on a few dozen onsets. It is not an operational early-warning system, and it does not replace expert analysis of any country.

---

## At a glance

| | |
|---|---|
| **Product** | Global Conflict Risk Explorer, a Streamlit web app: conflict history since 1990 and the 2026 risk forecast |
| **Unit of analysis** | Country-year |
| **Coverage** | 176 states (Gleditsch-Ward list), 1990 to 2025. An optional extended build covers 1946–2025 (181 states), for the pre-1990 test |
| **Target** | Onset of civil armed conflict in *t+1* (UCDP/PRIO, at least 25 battle-related deaths a year), using only data available in *t* |
| **Features** | About 60 columns: conflict history, neighbors in conflict, democracy and governance, economy, demography, ethnic exclusion, inequality, public finances, and cliodynamic indices |
| **Stack** | Python (uv) · Snowflake or DuckDB · dbt Core · Jupyter · scikit-learn · LightGBM · SHAP · MLflow · Streamlit |
| **Status** | Complete: data panel, cliodynamic indices, models evaluated on a locked test period, a 2026 forecast, a five-year-horizon extension, a real-time backtest, and an app online |

## How it works

1. **Collect:** Python loaders bring nine provider datasets into Snowflake (`ingestion/`).
2. **Harmonize:** every source is mapped to one list of countries, the Gleditsch-Ward list of independent states.
3. **Transform:** dbt builds the country-year panel, tested at each layer (`dbt/war_prediction/`).
4. **Engineer:** conflict history, neighbors in conflict and the cliodynamic indices are derived in dbt.
5. **Evaluate:** models are compared with time-aware validation and a locked test period, all tracked in MLflow (`notebooks/04`, `06`, `08`).
6. **Forecast:** the chosen model writes the next year's forecast back to Snowflake (`notebooks/05`).
7. **Explore:** the Streamlit app shows conflict history and the forecast (`app/`).

---

## Architecture

```
 Raw files from providers          Python loaders              Snowflake (database WAR_PREDICTION)
 (data/raw/, not committed)        (ingestion/)
 ┌─────────────────────────┐      ┌───────────────────┐       ┌──────────────────────────────────────────┐
 │ UCDP · V-Dem · WDI ·    │ ───▶ │ load_*.py         │ ───▶  │ RAW           one table per source       │
 │ COW · WPP · EPR · WID · │      │ (pandas +         │       │   │                                      │
 │ IMF WEO · GW list       │      │  write_pandas)    │       │   ▼  dbt                                 │
 └─────────────────────────┘      └───────────────────┘       │ STAGING       typed, harmonized (views)  │
             │                                                │   ▼                                      │
             └── build_crosswalk.py ──▶ dbt seed ───────────▶ │ INTERMEDIATE  spine, history, neighbors, │
                 (country_crosswalk.csv)                      │               EPR, cliodynamic indices   │
                                                              │   ▼                                      │
                                                              │ MARTS         fct_country_year_panel,    │
                                                              │               dim_country, missingness   │
                                                              └──────────────────────────────────────────┘
                                                                            │
                                                         ┌──────────────────┴──────────────────┐
                                                         ▼                                     ▼
                                                  notebooks/ (EDA)                  app/ (Streamlit explorer)
```

Every source is harmonized to one country universe, the **Gleditsch-Ward list of independent states**, through `dim_country`. UCDP uses GW codes, so this list defines the country identifiers of the prediction target. The existence rule, ISO3 mapping and edge cases (Yugoslavia/Serbia, Czechoslovakia, Kosovo, Sudan/South Sudan, etc.) are documented in [docs/definitions.md](docs/definitions.md).

---

## Data sources

Raw data is **not included** in this repository. Each file must be downloaded from its provider (see the next section). Full citations, versions, exact file names and country-matching rules are in [docs/sources.md](docs/sources.md).

| Domain | Source | Version used | Panel prefix |
|---|---|---|---|
| Country universe | Gleditsch & Ward, list of independent states | to 2017-12-31 | `dim_country` |
| Conflict (target) | UCDP/PRIO Armed Conflict Dataset | 26.1 | `conflict_*`, `civil_war_t` |
| Democracy and governance | V-Dem Country-Year | v16 | `vdem_*` |
| Economy and society | World Bank WDI (bulk CSV) | 2026-11-21 | `wdi_*` |
| Borders | COW Direct Contiguity | 3.2 | `n_land_neighbors`, `*_neighbors_in_conflict` |
| Demography | UN World Population Prospects | 2024, medium variant | `wpp_*` |
| Ethnic exclusion | Ethnic Power Relations (EPR Core) | 2021 | `epr_*` |
| Inequality | World Inequality Database | 2026-11-26 | `wid_*` |
| Public finances | IMF World Economic Outlook | April 2025 | `weo_*` |

The comparison with VIEWS (notebook 07) also uses two sources outside the panel: **VIEWS forecasts** (country-month, from its API) and the **UCDP Georeferenced Event Dataset (GED) 26.1**. The notebook downloads both itself.

**Flags for non-observed values.** Some values are projections, estimates or carried forward rather than observed: `wpp_is_projection`, `weo_is_estimate`, `epr_is_carried_forward` and `is_carried_forward` for borders. Each is flagged, so the modeling phase can decide how to treat them and avoid leaking a provider's own forecast into the model.

---

## Repository layout

```
.
├── app/
│   ├── streamlit_app.py          entry point: navigation and page layout
│   ├── views/                    the four pages: overview, country, history, track_record
│   ├── common.py                 shared data loading, display names, colors and chart styling
│   ├── data_source.py            reads Snowflake when configured, otherwise the snapshot below
│   ├── export_snapshot.py        exports what the app displays (Snowflake + MLflow evaluation record) to app/data/
│   ├── data/                     (not in this repo) clone of the private repo holding the app's snapshot
│   └── requirements.txt          app-only dependencies, for Streamlit Community Cloud
├── dbt/war_prediction/           dbt project
│   ├── macros/                   cliodynamic_index, cow_to_gw, schema naming, feature lists
│   ├── models/
│   │   ├── staging/<source>/     one folder per source: sources.yml, models.yml, stg_*.sql
│   │   ├── intermediate/         country-year spine, conflict history, neighbors, EPR, indices
│   │   └── marts/                fct_country_year_panel, dim_country, missingness marts,
│   │                             interstate conflicts by country-year (for the app)
│   ├── seeds/                    country_crosswalk.csv (generated by ingestion/build_crosswalk.py)
│   └── tests/                    custom data tests
├── docs/
│   ├── write_up.md               project write-up: method, results, 2026 forecast, limitations
│   ├── refresh.md                yearly refresh checklist: new data, scoring, new forecast, app
│   ├── figures/                  charts used in the write-up
│   ├── definitions.md            definitions of every target, feature and index
│   ├── sources.md                citations, versions, files and matching rules for each source
│   ├── data_quality.md           missingness report
│   └── warehouse_migration.md    Snowflake and DuckDB: how to run each, checks, differences
├── ingestion/
│   ├── sf.py                     Snowflake helpers: connect, load_df, query_df
│   ├── test_connection.py        connection smoke test
│   ├── build_crosswalk.py        GW list → country crosswalk seed
│   ├── download_ucdp_vintages.py archived UCDP releases for notebook 08 (→ data/raw/ucdp_vintages/)
│   └── load_<source>.py          one loader per source → RAW schema
├── notebooks/                    each notebook is self-contained (its first code cell
│   │                             loads the panel and sets the chart style)
│   ├── 01_conflict_overview.ipynb
│   ├── 02_features_vs_onset.ipynb
│   ├── 03_cliodynamic_indices.ipynb
│   ├── 04_modeling.ipynb         rolling-origin evaluation, baselines, logistic regression,
│   │                             LightGBM + SHAP, ensembles, locked test, all runs in MLflow
│   ├── 05_forecast_2026.ipynb    2026 forecast with the chosen model → Snowflake ML.ONSET_FORECAST
│   ├── 06_five_year_horizon.ipynb  onset within five years: same models, five-year gap, pre-registered test
│   ├── 07_views_comparison.ipynb   comparison with VIEWS forecasts on the same country-years (2022–2026),
│   │                               on this project's target and on VIEWS's own definition (UCDP GED)
│   ├── 08_realtime_backtest.ipynb  notebook 04's models re-run with only the data published at forecast time
│   ├── 09_peace2_target.ipynb    pre-registered test on onsets after 2+ years of peace, fought at home
│                                   (docs/preregistration_peace2.md); 2026 forecast on that target
│   ├── 10_exploratory_leads.ipynb  exploratory: five-year horizon, small theory-driven models, neighbour spread;
│                                   leads for the next pre-registered test
│   ├── 11_pre1990_test.ipynb     pre-registered test on new armed conflicts, 1960–1989, with the extended build
│                                   (docs/preregistration_pre1990.md)
│   ├── 12_survival_exploratory.ipynb  exploratory: discrete-time hazard and competing-risks models (new conflict
│                                   vs conflict coming back), risk over 1–5 years from one model
│   └── 13_cause_specific_hazards.ipynb  exploratory: one model per kind of onset, frailty, five-year recalibration
├── reports/                      audit of leakage, targets, evaluation and the VIEWS comparison
├── src/cliodynamics/             shared code: models and evaluation, targets, conflict features by UCDP release
├── tests/                        protocol fingerprints, targets, models, notebooks, data download, app pages
├── .github/workflows/ci.yml      checks on every push; deploys the app when they pass (step 12)
├── pyproject.toml / uv.lock      Python environment (dev tools: pytest, ruff)
└── .env.example                  template for Snowflake credentials
```

---

## Getting started

> **Two warehouses.** The pipeline runs on **Snowflake** (as built) or on a local **DuckDB** file, which needs no account and is the default since the Snowflake trial ended. With DuckDB, skip steps 3 and 4; load with the same commands (step 6, `WAREHOUSE=duckdb`); build with `uv run dbt build --profiles-dir profiles` (step 7). Details and the checks against Snowflake: [docs/warehouse_migration.md](docs/warehouse_migration.md).

### 1. Prerequisites

- Python 3.13 and [uv](https://docs.astral.sh/uv/)
- A Snowflake account, unless you use DuckDB (above). The project was built on a trial account with an X-Small warehouse set to auto-suspend after 60 seconds.

### 2. Python environment

```bash
uv sync
```

### 3. Snowflake authentication (key pair)

The project uses key-pair authentication. No password is stored anywhere.

Generate an RSA key pair outside the repository, for example in `~/.ssh`:

```bash
openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out ~/.ssh/rsa_key.p8 -nocrypt   # private key
openssl rsa -in ~/.ssh/rsa_key.p8 -pubout -out ~/.ssh/rsa_key.pub                          # public key
```

Register the public key with your Snowflake user. Paste the key body without the `BEGIN`/`END` lines:

```sql
alter user <your_user> set rsa_public_key = 'MIIBIjANBgkq...';
```

Create the database and schemas:

```sql
create database if not exists WAR_PREDICTION;
create schema if not exists WAR_PREDICTION.RAW;
create schema if not exists WAR_PREDICTION.STAGING;
create schema if not exists WAR_PREDICTION.INTERMEDIATE;
create schema if not exists WAR_PREDICTION.MARTS;
```

### 4. Credentials

Copy the template and fill it in. `.env` is git-ignored.

```bash
cp .env.example .env
uv run python ingestion/test_connection.py   # prints current user, role, warehouse, database
```

dbt reads the same variables. Create `~/.dbt/profiles.yml`, which lives outside the repository:

```yaml
war_prediction:
  target: dev
  outputs:
    dev:
      type: snowflake
      account: "{{ env_var('SNOWFLAKE_ACCOUNT') }}"
      user: "{{ env_var('SNOWFLAKE_USER') }}"
      private_key_path: "{{ env_var('SNOWFLAKE_PRIVATE_KEY_PATH') }}"
      role: "{{ env_var('SNOWFLAKE_ROLE') }}"
      warehouse: "{{ env_var('SNOWFLAKE_WAREHOUSE') }}"
      database: "{{ env_var('SNOWFLAKE_DATABASE') }}"
      schema: STAGING
      threads: 4
```

dbt does not read `.env` by itself. Export the variables in your shell before running dbt, or use a tool such as `uv run --env-file .env dbt ...`.

### 5. Download the raw data

Place each file at the path its loader expects. Provider links and exact file names are in [docs/sources.md](docs/sources.md).

| Path | File(s) |
|---|---|
| `data/raw/gw/` | `iisystem.dat` |
| `data/raw/ucdp/` | `UcdpPrioConflict_v26_1.csv` |
| `data/raw/vdem/` | `V-Dem-CY-Full+Others-v16.csv` |
| `data/raw/wdi/` | `WDICSV.csv`, `WDICountry.csv` (bulk CSV zip) |
| `data/raw/cow/` | `contdird.csv` |
| `data/raw/wpp/` | `WPP2024_PopulationByAge5GroupSex_Medium.csv.gz`, `WPP2024_Demographic_Indicators_Medium.csv.gz` |
| `data/raw/epr/` | `EPR-2021.csv` |
| `data/raw/wid/wid_all_data/` | `WID_data_*.csv`, `WID_countries.csv` (full bulk download) |
| `data/raw/weo/` | `weoapr2025all.xls` (tab-separated UTF-16 text, despite the extension) |

To use a newer version, update the `VERSION` / `EDITION` / `SRC` constants at the top of the loader. Also check the year cutoffs described in [docs/sources.md](docs/sources.md).

### 6. Load into Snowflake

```bash
uv run python ingestion/build_crosswalk.py      # regenerates the dbt seed (already committed)
uv run python ingestion/load_ucdp_acd.py
uv run python ingestion/load_vdem.py
uv run python ingestion/load_wdi.py
uv run python ingestion/load_cow_contiguity.py
uv run python ingestion/load_wpp.py
uv run python ingestion/load_epr.py
uv run python ingestion/load_wid.py
uv run python ingestion/load_weo.py
```

Each loader writes one `RAW.RAW_*` table, all columns as text, plus `_SOURCE_VERSION` and `_LOADED_AT` columns for lineage.

### 7. Build the panel with dbt

```bash
cd dbt/war_prediction
dbt deps          # installs dbt_utils
dbt build         # seeds, models and tests (Snowflake; for DuckDB: dbt build --profiles-dir profiles)
dbt docs generate && dbt docs serve   # optional: lineage graph and column docs
```

### 8. Explore

```bash
uv run jupyter lab notebooks/                    # or open the notebooks in VS Code
uv run streamlit run app/streamlit_app.py        # run from the project root
```

The notebooks cache the panel in `data/processed/panel.parquet`. After a new `dbt build`, call `load_panel(refresh=True)` in the notebook's first code cell to reload it from Snowflake. Run the notebooks from anywhere inside the project: each one finds the project root by looking for `pyproject.toml`.

### 9. Compare models in MLflow

`04_modeling.ipynb` logs every model it evaluates to a local MLflow experiment, `conflict-onset`. Each run records its settings, metrics, feature list, validation predictions and charts. The runs are stored in `mlflow.db` and `mlruns/`, both git-ignored. To browse and compare them, run this from the project root, then open http://127.0.0.1:5000:

```bash
uv run mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Runs are tagged by `stage` (`validation`, `test`, `forecast`), `role` (`baseline`, `search`, `ablation`, `candidate`, `robustness`, `production`), `family` and `batch` (one batch per notebook execution). For example, the search `tags.role = 'candidate'` lists the competing models.

### 10. Produce the forecast

`05_forecast_2026.ipynb` trains the chosen model (ensemble E2) on every year with a known outcome. It forecasts the next year's onsets and writes them to `ML.ONSET_FORECAST` in Snowflake, which the app's **2026 outlook** and **Countries** pages read. Run notebook 04 first: the forecast notebook checks its settings against the E2 run that notebook 04 logged on the test period in MLflow. It also checks that it reproduces that run's test forecasts.

### 11. Run the app without Snowflake, and publish it

The app reads Snowflake when it is configured (`.env`). Otherwise, or if Snowflake cannot be reached, it reads a small **snapshot** of what it displays. The page footer says which source it used. The **Track record** page also reads the evaluation record of notebooks 04 and 06 (test-period forecasts and metrics), which `export_snapshot.py` takes from the local MLflow store: it exists only in the snapshot.

**The snapshot is not published in this repository.** It lives in a separate **private** GitHub repository, cloned locally as `app/data/` (git-ignored here).
- **Locally**, the app reads `app/data/`.
- **On Streamlit Community Cloud**, it downloads the snapshot from the private repository with a read-only token. The token is stored in the app's secrets (`CLIO_DATA_REPO`, `CLIO_DATA_TOKEN`), never in the code. The files are downloaded again only when the snapshot changes.

Refresh and publish the snapshot after a dbt build or a new forecast:

```bash
uv run python app/export_snapshot.py
cd app/data && git add -A && git commit -m "Snapshot <date>" && git push
```

If Snowflake is unavailable (for example after the trial ends), `uv run python app/export_snapshot.py --offline` builds the panel from the notebooks' cache (`data/processed/panel.parquet`) and keeps the other Snowflake tables from the current snapshot.

To test the snapshot locally: `CLIO_DATA_SOURCE=snapshot uv run streamlit run app/streamlit_app.py`. The app's theme is in `.streamlit/config.toml`.

**Publishing on Streamlit Community Cloud** (free): sign in at [share.streamlit.io](https://share.streamlit.io) with GitHub, create an app from this repository on the **`deploy` branch** (step 12), and set the main file path to `app/streamlit_app.py`. The hosted app installs only `app/requirements.txt`. In the app's **Settings → Secrets**, add:

```toml
CLIO_DATA_REPO = "<owner>/<private-data-repo>"
CLIO_DATA_TOKEN = "<fine-grained token with read-only access to that repository's contents>"
```

Never add Snowflake credentials to a public app.

### 12. Checks and deployment

Every push and pull request runs the checks in [.github/workflows/ci.yml](.github/workflows/ci.yml) on GitHub Actions:

| Check | What it catches |
|---|---|
| **Protocol** (`tests/test_protocol.py`) | An edit to a pre-registered file: both pre-registrations, the target code, the shared model code, the onset reviews and the frozen 2026 forecast must match the SHA-256 fingerprints recorded before their analysis ran. |
| **Targets and models** | Errors in the target definitions (peace of two years, onsets at home), in the review files, or in the rolling forecast (a model trained on outcomes not yet known at forecast time). |
| **Notebooks** | A notebook saved with an error. Notebooks are never re-run by CI. |
| **Data and app** | A table the app reads that is missing from the snapshot, or a page that raises an exception. The app runs headless on the real snapshot, downloaded from the private data repository. |
| **dbt** | Broken references, YAML or macros, in the 1990 and the 1946 builds (`dbt parse`, no data needed). |
| **Lint** | Unused imports, syntax problems and other mistakes (ruff). |

Run them locally before pushing: `uv run ruff check . && uv run pytest`.

**Deployment.** The hosted app follows the **`deploy`** branch, not `main`. When every check passes on `main`, the last job moves `deploy` to that commit and Streamlit Community Cloud redeploys. A commit that fails a check never reaches the hosted app. A daily run also checks the app's code against the latest snapshot in the data repository, so a snapshot that breaks the app is reported within a day.

The workflow needs the same two settings as the hosted app, as repository secrets (**Settings → Secrets and variables → Actions**): `CLIO_DATA_REPO` and `CLIO_DATA_TOKEN`. Without them, the tests that need the snapshot are skipped on pull requests and fail on `main`.

### 13. Yearly refresh

When UCDP releases a new version (usually around June), follow **[docs/refresh.md](docs/refresh.md)**: download and load the new files, rebuild with dbt, **score the previous forecast** against what happened, produce the next forecast with notebook 05, and update the app snapshot. Notebooks 04 and 06 are the evaluation record and are not re-run in a routine refresh.

---

## Targets

| Column | Meaning |
|---|---|
| `conflict_t` | 1 if the country has a civil armed conflict (UCDP type 3 or 4, at least 25 battle deaths) in year *t* |
| `conflict_incidence_t1` | `conflict_t` in year *t+1*. Null when the outcome is not yet known. |
| `conflict_onset_t1` | 1 = peace in *t*, conflict in *t+1*; 0 = peace in both years; **null if already in conflict in *t*** (not at risk) |

Every feature is measured in year *t*, so the panel can be used to forecast *t+1* without leakage. Full definitions are in [docs/definitions.md](docs/definitions.md).

## Cliodynamic indices

| Index | Components (oriented so that higher = more pressure) |
|---|---|
| `clio_mmp` Mass Mobilization Potential | low bottom-50% income share, urban share, youth bulge |
| `clio_emp` Elite Mobilization Potential | tertiary enrollment relative to income level, youth unemployment, top-1% income share, excluded ethnic population |
| `clio_sfd` State Fiscal Distress | government debt, fiscal deficit, low revenue, political corruption |
| `clio_psi` Political Stress Index | `clio_mmp × clio_emp × clio_sfd` |

Each component is converted to a percentile rank within its year, so only same-year data is used. Each sub-index is the geometric mean of its component ranks. A **dynamic** version (`clio_dyn_*`) measures how fast pressure is rising compared with the country's own previous 5 years.

---

## Findings so far

The full story (method, results, the 2026 forecast and limitations) is in the **[write-up](docs/write_up.md)**. Key points are below; see [docs/data_quality.md](docs/data_quality.md) for coverage.

- **Onsets are rare**, as expected for this kind of event. Accuracy is therefore meaningless, and the project uses PR-AUC and calibration instead.
- **Conflict history is the strongest predictor.** In notebook 04, each year is forecast by a model retrained only on earlier years. On the locked test period (2017–2024, 25 onsets), a logistic regression on three conflict-history features reaches a **PR-AUC of 0.34** (a random model scores 0.02) and puts 80% of onsets in each year's top-20 list.
- **Structural features do not reliably improve the one-year forecast.** No model with structural features (logistic regression, LightGBM, ensembles) beats conflict history on PR-AUC on the test, even though they led on validation. The best ensemble ranks slightly better (ROC-AUC 0.93, 84% of onsets in the top 20) and catches some onsets after a long peace that history misses.
- **A five-year horizon does not change this.** Forecasting onset within five years (notebook 06), structural features again give no reliable gain: the small difference from conflict history changes sign between the validation and test periods, and they do not help for long-peaceful countries.
- **Removing the easy cases does not reveal a hidden gain either.**
  - **Most onsets are not new conflicts.** A review of all 152 onsets ([reports/onset_review.md](reports/onset_review.md)) found that 47% are relapses, restarts after a single quiet year, or conflicts fought mostly abroad. Conflict history anticipates almost all of them.
  - **The re-test.** It covers onsets after at least two years of peace, fought at home (notebook 09, [pre-registered](docs/preregistration_peace2.md)), with 30 onsets in 2011–2024.
  - **The result is inconclusive:** the full model's PR-AUC difference from conflict history is −0.014 (90% interval −0.058 to +0.047).
  - **The closest thing to a gain** is on genuinely new armed conflicts: +0.045 (−0.005 to +0.114), on 24 events.
- **A fresh test before 1990 points the same way, without settling it.**
  - **The test.** An optional build extends the panel back to 1946. Each year of 1960–1989 is forecast with only earlier years, on 88 new armed conflicts. It was pre-registered and run once (notebook 11, [pre-registration](docs/preregistration_pre1990.md)).
  - **Inconclusive, narrowly.** The full model's gain over conflict history is +0.012 in PR-AUC (90% interval −0.002 to +0.037).
  - **But every comparison is positive.** LightGBM with structural features clears zero (+0.023, interval +0.008 to +0.052).
  - **New conflicts stay close to unforecastable one year ahead:** the best PR-AUC is under three times random.
- **On one narrow task, the models rank onsets higher than VIEWS**, the reference system for forecasting political violence (notebook 07).
  - **The task:** spotting civil-conflict onsets in 2022–2025 among countries at peace.
  - **On this project's target:** a PR-AUC of 0.26–0.42, against 0.12 for VIEWS's fatality forecasts. Averaged year by year, VIEWS reaches 0.25.
  - **On VIEWS's own definition** (UCDP's event data, GED): 0.18–0.24 against 0.08.
  - **With real-time data** (notebook 08), the models use only what was published at the time, as VIEWS did. The gap remains: 0.41 for the ensemble against 0.12.
  - **This is suggestive, not conclusive.** It rests on 10–11 onsets, and the uncertainty intervals are wide. The tasks also differ: VIEWS forecasts all state-based fatalities where they occur, most of them in ongoing wars, so this says nothing about VIEWS overall. Details in [reports/views_comparability_audit.md](reports/views_comparability_audit.md).
- **The level PSI carries a moderate signal.** The onset rate rises from 1.1% in the lowest PSI quintile to 4.0% in the highest (ROC-AUC 0.61). Several of its own components do better on their own, however: youth bulge (0.72) and political corruption (0.71).
- **The dynamic PSI has no signal one year ahead** (AUC 0.49). Turchin's theory describes pressures that build over decades. The exact year of an onset depends on short-term triggers that the panel does not capture.
- **Missing data is not random.** Countries in conflict (Somalia, Afghanistan, Syria, South Sudan…) are among the least covered. Missingness is therefore kept and flagged, not silently imputed.

---

## Roadmap

- [x] **Phase 0–1**: setup, country crosswalk, first panel (UCDP, V-Dem, WDI)
- [x] **Phase 2**: target engineering and conflict history features
- [x] **Phase 3**: structural data (COW, WPP, EPR, WID, IMF WEO) and missingness marts
- [x] **Phase 4**: exploratory analysis and first Streamlit page
- [x] **Phase 5**: cliodynamic indices (level and dynamic)
- [x] **Phase 6**: modeling. Rolling-origin evaluation, baselines, logistic regression, LightGBM with SHAP, ensembles, a recalibration check, MLflow tracking, and a single run on the locked test period. Comparison with VIEWS forecasts is moved to the extensions.
- [x] **Phase 7**: output and communication. The 2026 forecast (ensemble E2) is in Snowflake and in the app, with a map, a watch list, and country profiles showing what drives each forecast. The app was later redesigned around the findings, with a track-record page. The [write-up](docs/write_up.md) covers method, results and limitations.
- [x] Extension: five-year horizon (onset within 5 years, notebook 06). Structural features give no reliable gain over conflict history at this horizon either.
- [x] Extension: comparison with VIEWS (notebook 07). On onsets in 2022–2025 among countries at peace, this project's models rank the onsets higher than VIEWS's fatality forecasts, on this project's target and on VIEWS's own definition built from UCDP GED (10 and 11 onsets).
- [x] Extension: forensic audit and real-time backtest (`reports/`, notebook 08). The conflict-history models lose no skill when restricted to the data published at forecast time, and the gap over VIEWS remains on this narrow task.
- [x] Extension: onset review and pre-registered re-test (`reports/onset_review.md`, notebook 09). Every onset is classified as new, relapse, restart, fought abroad or spillover. On onsets after at least two years of peace, fought at home, structural features give no reliable gain (inconclusive); the closest thing to a gain is on genuinely new armed conflicts.
- [x] Extension: DuckDB warehouse and pre-registered test before 1990 (`docs/warehouse_migration.md`, notebook 11). The pipeline runs locally without Snowflake. An optional build extends the panel to 1946. On 88 new armed conflicts of 1960–1989, structural features rank new conflicts better in every comparison, but the primary test is inconclusive (+0.012, interval −0.002 to +0.037).
- [ ] Extensions: score the 2026 forecasts (both systems) with UCDP 27.1, interstate dyad-years, country-month data, sub-national units, a PSI deep dive for France

---

## Data licensing and citation

This repository contains **code and documentation only**. All data belongs to its providers and is subject to their terms. If you use the data, cite each source as listed in [docs/sources.md](docs/sources.md). The committed seed `country_crosswalk.csv` is derived from the Gleditsch-Ward list and the UN M49 classification.

## References

- Turchin, P. (2003). *Historical Dynamics: Why States Rise and Fall*. Princeton University Press.
- Goldstone, J. A. (1991). *Revolution and Rebellion in the Early Modern World*. University of California Press.
- Urdal, H. (2006). "A Clash of Generations? Youth Bulges and Political Violence." *International Studies Quarterly* 50(3).
- Cederman, L.-E., Wimmer, A. & Min, B. (2010). "Why Do Ethnic Groups Rebel? New Data and Analysis." *World Politics* 62(1).

## License

This project is licensed under the MIT License - see the [LICENSE](https://github.com/lcodecorn/Cliodynamics/blob/main/LICENSE.txt) file for details.
