"""Export what the app reads to Parquet files in app/data/.

The snapshot lets the app run without Snowflake: on Streamlit Community Cloud, or after the Snowflake
trial ends. Only what the app displays is exported, not the full panel:
- QUERIES (data_source.py), from Snowflake;
- EVALUATION_TABLES, from the local MLflow store (mlflow.db, mlruns/): the test-period forecasts and
  the evaluation metrics of notebooks 04 (one-year horizon) and 06 (five-year horizon), the metrics of the
  pre-registered re-tests (notebooks 09 and 11); and the onset review's verdicts (reports/).

app/data/ is a clone of a separate private GitHub repository and is ignored by this one. The hosted app
downloads the snapshot from that private repository (see data_source.py).

Run from the project root after a dbt build or a new forecast (notebook 05), then publish the snapshot:
    uv run python app/export_snapshot.py
    cd app/data && git add -A && git commit -m "Snapshot <date>" && git push

When Snowflake is unavailable (for example after the trial ends), --offline builds the panel from the
notebooks' cache data/processed/panel.parquet (a full copy of MARTS.FCT_COUNTRY_YEAR_PANEL) and keeps the
other Snowflake tables from the current snapshot. The MLflow tables are always rebuilt.
    uv run python app/export_snapshot.py --offline
"""
import decimal
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(ROOT / "ingestion"))
from data_source import PANEL_COLUMNS, QUERIES, SNAPSHOT_DIR  # noqa: E402

PANEL_CACHE = ROOT / "data" / "processed" / "panel.parquet"

# The evaluation record: one experiment per horizon, as logged by notebooks 04 and 06
EXPERIMENTS = {1: "conflict-onset", 5: "conflict-onset-5y"}
# Models shown in the app, by MLflow run name (lowercase, "·" separators)
MODELS = {
    "b0": "b0 · constant rate",
    "b1": "b1 · time at peace",
    "b2": "b2 · conflict history logit",
    "logit": "logit · history + all structural",
    "lgbm": "lightgbm · history + all structural",
    "e2": "ensemble e2 · logit (all structural) + lightgbm (history only)",
}
METRICS = ["pr_auc", "pr_auc_lo", "pr_auc_hi", "vs_b2", "vs_b2_lo", "vs_b2_hi", "roc_auc", "recall_top20", "rows"]
# The pre-registered re-tests, each run once (docs/preregistration_peace2.md, docs/preregistration_pre1990.md)
RETESTS = {"peace2": "conflict-onset-peace2", "pre1990": "conflict-onset-pre1990"}
REVIEW_FILES = ("reports/onset_review_pre1990.csv", "reports/onset_review.csv")


def to_plain_types(df: pd.DataFrame) -> pd.DataFrame:
    """Snowflake NUMBER columns arrive as Python Decimals: store them as floats."""
    for col in df.columns:
        values = df[col].dropna()
        if df[col].dtype == object and len(values) and values.map(lambda v: isinstance(v, decimal.Decimal)).all():
            df[col] = df[col].astype(float)
    return df


def official_runs(mlflow, experiment: str) -> pd.DataFrame:
    """The app's models in the first batch that ran the locked test, with validation runs of that batch.

    The test period is evaluated once: the earliest test batch is the official result. Later batches
    (re-runs, see reports/initial_audit.md R8-R9) are ignored.
    """
    runs = mlflow.search_runs(experiment_names=[experiment])
    runs = runs[runs["tags.stage"].isin(["validation", "test"])].copy()
    batch = runs.loc[runs["tags.stage"] == "test", "tags.batch"].min()
    runs = runs[runs["tags.batch"] == batch]
    runs["name"] = runs["tags.mlflow.runName"].str.lower()
    runs["model"] = runs["name"].map({name: key for key, name in MODELS.items()})
    runs = runs[runs["model"].notna()]
    counts = runs.groupby(["tags.stage", "model"]).size()
    assert (counts == 1).all() and len(counts) == 2 * len(MODELS), \
        f"{experiment}: expected one run per model and stage, got\n{counts}"
    return runs


def evaluation_tables() -> dict[str, pd.DataFrame]:
    os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
    import mlflow

    mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
    metrics, predictions = [], None
    for horizon, experiment in EXPERIMENTS.items():
        runs = official_runs(mlflow, experiment)
        table = runs[["model", "tags.stage", "tags.batch", "run_id"]].rename(
            columns={"tags.stage": "stage", "tags.batch": "batch"})
        for metric in METRICS:
            table[metric] = runs[f"metrics.{metric}"]
        # Number of positive rows: distinct onsets at one year, positive country-years at five years
        positives = "metrics.onsets" if "metrics.onsets" in runs else "metrics.positives"
        table["positives"] = runs[positives]
        metrics.append(table.assign(horizon=horizon))

        if horizon == 1:  # per-country forecasts of the one-year test period, for E2 and B2
            frames = []
            with tempfile.TemporaryDirectory() as folder:
                for key in ("e2", "b2"):
                    run_id = runs.loc[(runs["model"] == key) & (runs["tags.stage"] == "test"), "run_id"].iloc[0]
                    path = mlflow.MlflowClient().download_artifacts(run_id, "test_predictions.csv", folder)
                    frame = pd.read_csv(path).rename(columns={"p": f"p_{key}"})
                    frame[f"rank_{key}"] = frame.groupby("year")[f"p_{key}"].rank(ascending=False, method="min")
                    frames.append(frame.set_index(["iso3", "country_name", "year", "y"]))
            predictions = pd.concat(frames, axis=1).reset_index().rename(columns={"y": "onset_next_year"})
    return {"backtest_predictions": predictions, "evaluation_metrics": pd.concat(metrics, ignore_index=True),
            "retest_metrics": retest_metrics(mlflow), "onset_review": onset_review()}


def retest_metrics(mlflow) -> pd.DataFrame:
    """Every model of every analysis of the two pre-registered re-tests, from their single run.

    Notebook 09 logs the difference from B2 as vs_b2, notebook 11 as vs_ref: both become vs_b2 here.
    """
    tables = []
    for study, experiment in RETESTS.items():
        runs = mlflow.search_runs(experiment_names=[experiment])
        runs = runs[runs["tags.stage"].isin(["evaluation", "test"])].copy()
        assert runs["tags.batch"].nunique() == 1, f"{experiment}: a pre-registered test must have a single run"
        # Run names are "<analysis> · <model>", and some analysis names contain " · " themselves
        names = [n[len(a) + 3:] for n, a in zip(runs["tags.mlflow.runName"], runs["tags.analysis"])]
        runs["model"] = pd.Series(names, index=runs.index).str.lower().map({name: key for key, name in MODELS.items()})
        assert runs["model"].notna().all(), f"{experiment}: unknown model names"
        diff = "vs_ref" if "metrics.vs_ref" in runs else "vs_b2"
        table = pd.DataFrame({
            "study": study, "analysis": runs["tags.analysis"], "model": runs["model"], "batch": runs["tags.batch"],
            "target": runs["params.target"], "years": runs["params.years"],
            **{m: runs[f"metrics.{m}"] for m in ("pr_auc", "pr_auc_lo", "pr_auc_hi", "roc_auc", "recall_top20", "rows",
                                                  "onsets")},
            "vs_b2": runs[f"metrics.{diff}"],
            "vs_b2_lo": runs[f"metrics.{diff}_lo"], "vs_b2_hi": runs[f"metrics.{diff}_hi"],
        })
        tables.append(table)
    return pd.concat(tables, ignore_index=True)


def onset_review() -> pd.DataFrame:
    """The onset review's verdicts, 1947-2025 (both files), without the free-text reasons."""
    review = pd.concat([pd.read_csv(ROOT / f) for f in REVIEW_FILES], ignore_index=True)
    assert not review.duplicated(["iso3", "onset_year"]).any()
    return review[["iso3", "onset_year", "verdict", "confidence", "new_armed_conflict"]]


def warehouse_tables(offline: bool) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    """The QUERIES tables and where each came from."""
    if not offline:
        from sf import query_df
        return {name: to_plain_types(query_df(sql)) for name, sql in QUERIES.items()}, \
            {name: "snowflake" for name in QUERIES}
    tables, origin = {}, {}
    for name in QUERIES:
        if name == "panel":
            tables[name] = pd.read_parquet(PANEL_CACHE, columns=PANEL_COLUMNS)
            origin[name] = f"notebook cache {PANEL_CACHE.relative_to(ROOT).as_posix()}"
        else:
            tables[name] = pd.read_parquet(SNAPSHOT_DIR / f"{name}.parquet")
            origin[name] = "kept from the previous snapshot"
    return tables, origin


def main() -> None:
    offline = "--offline" in sys.argv[1:]
    SNAPSHOT_DIR.mkdir(exist_ok=True)
    manifest = {"exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "tables": {}}
    tables, origin = warehouse_tables(offline)
    tables.update(evaluation_tables())
    for name, df in tables.items():
        df.to_parquet(SNAPSHOT_DIR / f"{name}.parquet", index=False)
        manifest["tables"][name] = {"rows": len(df), "columns": list(df.columns),
                                    "source": origin.get(name, "reports/" if name == "onset_review" else "mlflow")}
        print(f"{name}: {len(df):,} rows ({manifest['tables'][name]['source']})")
    manifest["forecast_mlflow_run_id"] = str(tables["onset_forecast"]["mlflow_run_id"].iloc[0])
    (SNAPSHOT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Snapshot written to {SNAPSHOT_DIR}")


if __name__ == "__main__":
    main()
