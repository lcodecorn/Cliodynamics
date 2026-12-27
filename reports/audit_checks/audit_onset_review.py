"""Join the onset review verdicts with the forecasts (run only after the review is recorded).

Reads reports/onset_review.csv and the validation and test forecasts of E2 and B2 from the local MLflow store:
the runs of the first official test batch of notebook 04, as listed in app/data/evaluation_metrics.parquet
(exported by app/export_snapshot.py). Prints the verdict mix of every period, and how each kind of onset
ranked the year before in the validation and test periods (the development years are training data, with
no out-of-sample forecasts).

    uv run python -I reports/audit_checks/audit_onset_review.py .
"""
import os
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(sys.argv[1])
pd.set_option("display.width", 200)
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
import mlflow  # noqa: E402

mlflow.set_tracking_uri(f"sqlite:///{(ROOT / 'mlflow.db').as_posix()}")
runs = pd.read_parquet(ROOT / "app/data/evaluation_metrics.parquet")
runs = runs[(runs["horizon"] == 1) & runs["model"].isin(["e2", "b2"])]

frames = []
with tempfile.TemporaryDirectory() as folder:
    for stage, artifact in [("validation", "validation_predictions.csv"), ("test", "test_predictions.csv")]:
        parts = []
        for key in ("e2", "b2"):
            run_id = runs.loc[(runs["stage"] == stage) & (runs["model"] == key), "run_id"].iloc[0]
            path = mlflow.MlflowClient().download_artifacts(run_id, artifact, folder)
            d = pd.read_csv(path)
            d[f"rank_{key}"] = d.groupby("year")["p"].rank(ascending=False, method="min")
            parts.append(d.set_index(["iso3", "year", "y"])[[f"rank_{key}"]])
        frames.append(pd.concat(parts, axis=1).reset_index().assign(period=stage))
pred = pd.concat(frames)
pred = pred[pred["y"] == 1].assign(onset_year=lambda d: d["year"] + 1)

review = pd.read_csv(ROOT / "reports/onset_review.csv")
ledger = pd.read_csv(ROOT / "reports/onset_ledger.csv")[["iso3", "onset_year", "period", "near_threshold"]]
review = review.merge(ledger, on=["iso3", "onset_year"], how="left", validate="one_to_one")
order = ["new", "relapse", "restart", "abroad", "spillover"]

# Composition of every reviewed period, including development (training years, no out-of-sample forecasts)
print("Verdicts by period (onsets):")
mix = pd.crosstab(review["verdict"], review["period"], margins=True, margins_name="all").reindex(order + ["all"])
print(mix[[c for c in ["development", "validation", "test", "all"] if c in mix]].to_string())
print("\nNew armed conflicts by period:", review[review["new_armed_conflict"] == "yes"].groupby("period").size().to_dict(),
      "| near the threshold:", review[review["near_threshold"]].groupby("period").size().to_dict())

df = review[review["period"].isin(["validation", "test"])].merge(
    pred[["iso3", "onset_year", "rank_e2", "rank_b2"]], on=["iso3", "onset_year"], how="left", validate="one_to_one")
assert df["rank_e2"].notna().all(), "every reviewed validation and test onset must have a forecast"
for label, part in [*df.groupby("period", sort=False), ("both periods", df)]:
    summary = part.groupby("verdict").agg(
        onsets=("iso3", "size"),
        top20_full_model=("rank_e2", lambda r: int((r <= 20).sum())),
        top20_history_alone=("rank_b2", lambda r: int((r <= 20).sum())),
        median_rank_full_model=("rank_e2", "median"),
        median_rank_history_alone=("rank_b2", "median"),
    ).reindex(order).dropna(how="all")
    nac = part[part["new_armed_conflict"] == "yes"]
    print(f"\n== {label}: {len(part)} onsets; top 20, full model {int((part.rank_e2 <= 20).sum())}, history alone "
          f"{int((part.rank_b2 <= 20).sum())}")
    print(summary.to_string())
    print(f"new armed conflicts: {len(nac)}; top 20, full model {int((nac.rank_e2 <= 20).sum())}, history alone "
          f"{int((nac.rank_b2 <= 20).sum())}")

print("\nOther onsets outside the full model's top 20:")
print(df[(df["verdict"] != "new") & (df["rank_e2"] > 20)][["country", "onset_year", "period", "verdict", "rank_e2",
                                                            "rank_b2"]].to_string(index=False))
print("\nNew conflicts, by rank of the full model:")
new = df[df["verdict"] == "new"].sort_values("rank_e2")
print(new[["country", "onset_year", "period", "rank_e2", "rank_b2"]].to_string(index=False))
