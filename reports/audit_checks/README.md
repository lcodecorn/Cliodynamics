# Audit checks

Read-only scripts used to verify the numbers in the audit reports (`reports/*.md`). They read the existing panel cache, MLflow store and raw files, and write only to a work directory you choose. They do not modify any model code, notebook, dataset or MLflow run.

Run from the project root with the project environment. `WORK` is any empty folder outside `data/`, for example a temporary directory.

| Script | What it checks | Command |
|---|---|---|
| `dump_nb.py` | Dumps every notebook's code and saved outputs to text | `uv run python -I reports/audit_checks/dump_nb.py notebooks WORK` |
| `audit_targets.py` | Rebuilds `conflict_onset_t1` and `conflict_onset_5y` from `conflict_t`; onset composition by years since conflict; feature coverage by year | `uv run python -I reports/audit_checks/audit_targets.py . WORK` |
| `audit_views.py` | Reproduces notebook 07 from the MLflow test predictions and the VIEWS/GED files; pooled vs yearly vs within-year rank metrics; naive GED persistence score; leave-one-onset-out; recall@K | `uv run python -I reports/audit_checks/audit_views.py . WORK` |
| `audit_ucdp_rev.py` | Compares civil-conflict country-years, onset labels and years since conflict between older UCDP/PRIO ACD releases and v26.1 | `uv run python -I reports/audit_checks/audit_ucdp_rev.py . WORK/ucdp_old` |
| `audit_firstrelease.py` | Rescores the VIEWS window with the labels of the first ACD release covering each forecast year (needs the output of `audit_views.py`) | `uv run python -I reports/audit_checks/audit_firstrelease.py . WORK` |
| `audit_missing.py` | Tests whether feature values that become missing in year t anticipate an onset in t+1 | `uv run python -I reports/audit_checks/audit_missing.py .` |
| `audit_onsets.py` | Builds the onset ledger: what each onset is (armed groups, past activity against the same government, share of deaths in the country, threshold, interstate co-occurrence). No model output. Writes `onset_ledger.csv` and `onset_groups.csv`. Add `duckdb` to read the 1946–2025 panel of the DuckDB warehouse | `uv run python -I reports/audit_checks/audit_onsets.py . reports duckdb` |
| `audit_onset_review.py` | Joins the manual verdicts of `reports/onset_review.csv` with the validation and test ranks of E2 and B2 (official MLflow runs listed in `app/data/evaluation_metrics.parquet`) | `uv run python -I reports/audit_checks/audit_onset_review.py .` |
| `audit_warehouse_parity.py` | Compares the panel and interstate marts built on DuckDB with the Snowflake-built copies, value by value (docs/warehouse_migration.md) | `uv run python -I reports/audit_checks/audit_warehouse_parity.py .` |

`audit_ucdp_rev.py` and `audit_firstrelease.py` need older ACD releases in `WORK/ucdp_old/`, named `acd_221.zip`, `acd_231.zip`, `acd_241.zip`, `acd_251.zip`. They were downloaded on 2026-12-05 from `https://ucdp.uu.se/downloads/ucdpprio/ucdp-prio-acd-<version>-csv.zip` (for example `ucdp-prio-acd-231-csv.zip`).

`audit_views.py` reads the test predictions of MLflow batch `2026-11-27 11:00:05` from the artifact paths stored in `mlflow.db`, so it only runs on the machine that holds that store.

**Update 2026-12-13.**
- A second test batch of notebook 04 (`2026-12-13 11:23:06`) now exists. Its LightGBM (all structural) forecasts for feature years 2020–2021 differ from the first batch's.
- `audit_views.py` stays on the first batch, so its numbers match the reports. Changing the batch string reproduces the updated values: LightGBM 0.426 instead of 0.420; every other row is unchanged.
- The real-time-feasible backtest is not a script here. It lives in `notebooks/08_realtime_backtest.ipynb` and `src/cliodynamics/realtime.py`, with archived UCDP releases from `ingestion/download_ucdp_vintages.py`.
