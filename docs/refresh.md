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

The notebook and the app page keep "2026" in their file names. The year shown in their titles and text comes from the data. Rename them (`05_forecast_<year>.ipynb`, `app/pages/2_Risk_forecast_<year>.py`) if you want the names to match. Then update the links in the README and in this file.

**Do not re-run notebooks 04 and 06 in a routine refresh.** They are the evaluation record: models chosen on a validation period, then tested once on a locked period. Re-running them on new data would change those results, and choosing anything after seeing them would turn the test period into a second validation period. Re-evaluate deliberately, with a new locked period, every few years at most.

## 6. Update the app

```bash
uv run python app/export_snapshot.py                               # writes app/data/ from Snowflake
CLIO_DATA_SOURCE=snapshot uv run streamlit run app/streamlit_app.py   # check the app on the snapshot
```

On Windows PowerShell, set the variable first: `$env:CLIO_DATA_SOURCE = "snapshot"; uv run streamlit run app/streamlit_app.py`.

Check both pages: the forecast year, the watch list, a country lookup, and a country at war with another state.

Then **publish the snapshot to the private data repository** (`app/data/` is its local clone). The hosted app downloads it again on its next data load, within an hour at most. To apply it at once, use **Reboot** in the app's menu on Streamlit Community Cloud.

```bash
cd app/data
git add -A
git commit -m "Snapshot <date>"
git push
cd ../..
```

Commit and push the code and notebooks of the main repository as usual. Streamlit Community Cloud redeploys the app automatically.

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
- [ ] Panel cache deleted; notebook 05 run with `DATA_REFRESHED = True`; findings rewritten
- [ ] Snapshot exported; app checked locally; pushed; live app checked
- [ ] sources.md, data_quality.md, definitions.md, write-up and README updated
