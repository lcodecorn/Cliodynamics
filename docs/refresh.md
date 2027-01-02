# Yearly refresh

How to update the data, the forecast and the app when new data is released.

**When:** UCDP publishes a new version of its Armed Conflict Dataset once a year, usually around June. Version 27.1 will add the year 2026, so the 2026 forecast can be scored and a 2027 forecast produced. The other sources have their own schedules:

| Source | Usual release | Changes in the project |
|---|---|---|
| UCDP/PRIO Armed Conflict Dataset | Yearly, around June | `ingestion/load_ucdp_acd.py`: `VERSION`, `SRC` |
| V-Dem | Yearly, around March | `ingestion/load_vdem.py`: `VERSION`, `SRC` |
| IMF World Economic Outlook | April and October | `ingestion/load_weo.py`: `EDITION`, `SRC` |
| World Bank WDI | Several times a year | `ingestion/load_wdi.py`: `DOWNLOADED` |
| World Inequality Database | Yearly | `ingestion/load_wid.py`: `DOWNLOADED` |
| UN World Population Prospects | Every two years (next: 2026) | `ingestion/load_wpp.py`: `REVISION`, file names. **Also** the projection cutoff in `stg_wpp__country_year.sql` (see step 2) |
| EPR Core | Irregular | `ingestion/load_epr.py`: `VERSION`, `SRC` |
| COW Direct Contiguity | Rarely | `ingestion/load_cow_contiguity.py`: `VERSION`, `SRC` |
| Gleditsch-Ward list | Rarely | `ingestion/build_crosswalk.py`, then the dbt seed |
| UCDP GED (comparison with VIEWS only) | Yearly, with the Armed Conflict Dataset | `notebooks/07_views_comparison.ipynb`, section 5: `GED_URL`, `GED_ZIP` (see step 4) |

Not every source needs a new version each year. A refresh is worth doing as soon as the new UCDP version is out.

**Before starting**
- Snowflake is running, and `uv run python ingestion/test_connection.py` works.
- The working tree is clean (`git status`). Working on a branch is a good idea: `git switch -c refresh-ucdp-27-1`.
- MLflow keeps its runs in `mlflow.db`. Do not delete it: notebook 05 checks its settings against the evaluation runs stored there.

---

## 1. Download the new files

Put each file in its folder under `data/raw/`, next to the old one, which you can keep. Provider links and file formats are in [sources.md](sources.md).

## 2. Update the version settings

- **Loaders:** set `VERSION`, `EDITION`, `REVISION`, `DOWNLOADED` and `SRC` at the top of each loader you update (see the table above). `_SOURCE_VERSION` in the `RAW` tables records them.
- **WPP projection cutoff**, only if WPP is updated. In `dbt/war_prediction/models/staging/wpp/stg_wpp__country_year.sql`, the line `a.year > 2023 as wpp_is_projection` must use the new revision's last estimate year (for WPP 2026, probably 2025; check the WPP documentation).
- **[sources.md](sources.md):** update the version, file name, download date and row counts of each updated source.

The other cutoffs adjust automatically:
- the panel ends at the last UCDP year;
- EPR and COW contiguity are carried forward after their last year;
- WEO estimates are read from the file's `Estimates Start After` column.

## 3. Load and rebuild

From the project root, run the loaders of the updated sources, for example:

```bash
uv run python ingestion/load_ucdp_acd.py
uv run python ingestion/load_vdem.py
```

Then rebuild everything in dbt and check that all tests pass:

```bash
cd dbt/war_prediction
uv run --env-file ../../.env dbt build
cd ../..
```

**Common test failures after a new version**
- A source **renamed a column**: fix the staging model.
- **A new state** appears, or a country code changes: check `dim_country` and the crosswalk.
- The tests `assert_ucdp_locations_in_dim_country` and `assert_contiguity_codes_in_spine` list codes that do not match the panel. Some are expected (microstates, states that ended before 1990); new ones should be checked.

## 4. Score the previous forecast

**Do this before step 5**, which replaces the forecast in Snowflake and in `app/data/`. Once the new UCDP version covers the forecast year, compare the forecast with what happened:

```python
import sys

import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

sys.path.insert(0, "ingestion")
from sf import query_df

old = pd.read_parquet("app/data/onset_forecast.parquet")  # the forecast being scored (still the old snapshot)
year = int(old["forecast_year"].iloc[0])
outcome = query_df(f"select iso3, conflict_t from MARTS.FCT_COUNTRY_YEAR_PANEL where year = {year}")
scored = old[old["status"] == "at_risk"].merge(outcome, on="iso3", how="left")
scored["onset"] = pd.to_numeric(scored["conflict_t"]).fillna(0)
onsets = scored[scored["onset"] == 1].sort_values("rank_e2")
print(f"{len(onsets)} onsets in {year}; E2 expected {scored['p_e2'].sum():.1f}, B2 {scored['p_b2'].sum():.1f}")
print(onsets[["country_name", "rank_e2", "p_e2", "rank_b2", "p_b2", "interstate_war"]].to_string(index=False))
if 0 < len(onsets) < len(scored):
    for model in ["p_e2", "p_b2"]:
        print(model, "PR-AUC", round(average_precision_score(scored["onset"], scored[model]), 3),
              "| ROC-AUC", round(roc_auc_score(scored["onset"], scored[model]), 3))
```

**VIEWS's forecast for the same year** was already downloaded by notebook 07 (`data/raw/views/`). To score it too, add the forecast year to `RUNS` in notebook 07 if needed, then follow the same approach as the snippet above: rank VIEWS's expected fatalities among the same at-risk countries.

**Both forecasts on VIEWS's own definition (UCDP GED).** Notebook 07 also scores both systems on an outcome built from UCDP's event data: 25 or more state-based deaths located in the country in the year, after fewer than 25 the year before (section 5 of the notebook). To score the previous forecast this way:

1. **Point notebook 07 to the new GED release.** GED comes out with the Armed Conflict Dataset, and version 27.1 adds 2026. In section 5, change the version in `GED_URL` and `GED_ZIP` (for example `ged261-csv.zip` → `ged271-csv.zip`). The notebook downloads the new file on its next run. Check the file name on ucdp.uu.se/downloads first.
2. **Run notebook 07** up to the end of section 6, which builds `both`: the forecasts of E2 and VIEWS for the countries at peace in the year before the forecast year.
3. **Score both forecasts** in a new cell at the end:

```python
year = 2026  # the forecast year being scored
assert ged["year"].max() >= year, "GED does not cover the forecast year yet"
scored_ged = both.assign(ged_deaths_t=ged_deaths(both.assign(t=year - 1), "t"),
                         ged_deaths_t1=ged_deaths(both.assign(t=year), "t"))
scored_ged = scored_ged[scored_ged["ged_deaths_t"] < GED_THRESHOLD].copy()  # GED at risk
scored_ged["ged_onset"] = (scored_ged["ged_deaths_t1"] >= GED_THRESHOLD).astype(int)
print(f"{scored_ged['ged_onset'].sum()} GED onsets among {len(scored_ged)} countries")
if 0 < scored_ged["ged_onset"].sum() < len(scored_ged):
    for score in ["p_e2", "views_fatalities"]:
        print(score, "PR-AUC", round(average_precision_score(scored_ged["ged_onset"], scored_ged[score]), 3))
print(scored_ged[scored_ged["ged_onset"] == 1][["country_name", "rank_e2_common", "rank_views", "ged_deaths_t1"]])
```

This is the first comparison on VIEWS's definition where neither system had any information about the outcome. Update [sources.md](sources.md) with the new GED version and download date.

With only a few onsets a year, PR-AUC and ROC-AUC for a single year are very noisy. The table of onsets and their ranks says more:
- Were they in the top 20?
- Did E2 rank them higher than B2?

Record the result in the write-up, as the first truly out-of-sample check of the model. The previous forecast also stays in MLflow (run "Forecast 2026 · E2", artifact `forecast.csv`) and in the git history of `app/data/`.

## 5. Produce the new forecast

1. **Reload the panel in the notebooks.** They read a cached copy, so delete `data/processed/panel.parquet` (it is rebuilt from Snowflake on the next run), or call `load_panel(refresh=True)` once.
2. **In notebook 05**, set `DATA_REFRESHED = True` in section 3, then run the whole notebook. It:
   - checks that the model settings still match the E2 run evaluated on the test period;
   - reports how much the 2024 forecasts moved with the revised data (a rank correlation close to 1 is expected);
   - trains on every year with a known outcome;
   - forecasts the next year;
   - logs the run to MLflow;
   - replaces `ML.ONSET_FORECAST` and `ML.ONSET_FORECAST_CONTRIBUTIONS`.
3. **Read the outputs.** The table of unpublished values in section 2 shows which variables were filled with each country's latest figure. Rewrite the findings cell: it describes the previous run.

The notebook keeps "2026" in its file name. The years shown in the app come from the data, except the "2026 outlook" label of the first page in `app/streamlit_app.py`. Rename them (`05_forecast_<year>.ipynb`, the page title) if you want the names to match. Then update the links in the README and in this file.

**Do not re-run notebooks 04 and 06 in a routine refresh.** They are the evaluation record: models chosen on a validation period, then tested once on a locked period. Re-running them on new data would change those results, and choosing anything after seeing them would turn the test period into a second validation period. Re-evaluate deliberately, with a new locked period, every few years at most.

## 6. Update the app

```bash
uv run python app/export_snapshot.py                               # writes app/data/ from Snowflake and MLflow
CLIO_DATA_SOURCE=snapshot uv run streamlit run app/streamlit_app.py   # check the app on the snapshot
```

On Windows PowerShell, set the variable first: `$env:CLIO_DATA_SOURCE = "snapshot"; uv run streamlit run app/streamlit_app.py`. Without Snowflake, add `--offline` to the export (see the README, step 11).

Check every page: the forecast year and watch list (2026 outlook), a country at peace, one in civil conflict and one at war with another state (Countries), the latest year on the map (History), and the track record. Once the forecast has been scored (step 4), add the result to the **Track record** page, which announces it as the next check.

Then **publish the snapshot to the private data repository** (`app/data/` is its local clone). The hosted app downloads it again on its next data load, within an hour at most. To apply it at once, use **Reboot** in the app's menu on Streamlit Community Cloud.

```bash
cd app/data
git add -A
git commit -m "Snapshot <date>"
git push
cd ../..
```

Before pushing, run the checks locally: `uv run ruff check . && uv run pytest`. They include the app's pages on the new snapshot.

Then commit and push the code and notebooks of the main repository as usual. GitHub Actions runs the same checks; when they pass, it moves the `deploy` branch and Streamlit Community Cloud redeploys the app (README, step 12). If a check fails, the hosted app keeps the last version that passed.

The workflow's secret `CLIO_DATA_TOKEN` (repository **Settings → Secrets and variables → Actions**) expires like the app's: replace both together.

The token in the app's secrets (`CLIO_DATA_TOKEN`) has an expiry date. When it expires, the hosted app can no longer download the snapshot. Create a new read-only token for the private repository and replace it in the app's **Settings → Secrets**.

## 7. Update the documentation

- [sources.md](sources.md): versions and download dates (step 2).
- [data_quality.md](data_quality.md): rerun the queries at the end of the file and update the tables.
- [definitions.md](definitions.md): the coverage counts quoted for UCDP 26.1 (for example, the rows of `conflict_onset_5y`).
- [write_up.md](write_up.md) and the [README](../README.md): the forecast section, the watch list and the score of the previous forecast (step 4).

Then commit, for example: `git commit -m "Refresh data to UCDP 27.1 and produce the 2027 forecast"`.

---

## Checklist

- [ ] New files downloaded to `data/raw/`
- [ ] Loader settings updated; WPP projection cutoff updated if WPP changed
- [ ] Loaders run; `dbt build` passes
- [ ] Previous forecast scored and recorded (before the new forecast)
- [ ] GED link in notebook 07 updated to the new release; both systems scored on the GED outcome
- [ ] Panel cache deleted; notebook 05 run with `DATA_REFRESHED = True`; findings rewritten
- [ ] Snapshot exported; app checked locally; `uv run pytest` passes; pushed; CI green; live app checked
- [ ] sources.md, data_quality.md, definitions.md, write-up and README updated
