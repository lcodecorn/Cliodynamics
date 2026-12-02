"""Export the tables the app reads from Snowflake to Parquet files in app/data/.

The snapshot lets the app run without Snowflake: on Streamlit Community Cloud, or after the Snowflake
trial ends. Only what the app displays is exported (see QUERIES in data_source.py), not the full panel.

app/data/ is a clone of a separate private GitHub repository and is ignored by this one. The hosted app
downloads the snapshot from that private repository (see data_source.py).

Run from the project root after a dbt build or a new forecast (notebook 05), then publish the snapshot:
    uv run python app/export_snapshot.py
    cd app/data && git add -A && git commit -m "Snapshot <date>" && git push
"""
import decimal
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(APP_DIR))
sys.path.insert(0, str(APP_DIR.parent / "ingestion"))
from data_source import QUERIES, SNAPSHOT_DIR  # noqa: E402
from sf import query_df  # noqa: E402


def to_plain_types(df: pd.DataFrame) -> pd.DataFrame:
    """Snowflake NUMBER columns arrive as Python Decimals: store them as floats."""
    for col in df.columns:
        values = df[col].dropna()
        if df[col].dtype == object and len(values) and values.map(lambda v: isinstance(v, decimal.Decimal)).all():
            df[col] = df[col].astype(float)
    return df


def main() -> None:
    SNAPSHOT_DIR.mkdir(exist_ok=True)
    manifest = {"exported_at": datetime.now(timezone.utc).strftime("%Y-%m-%d"), "tables": {}}
    for name, sql in QUERIES.items():
        df = to_plain_types(query_df(sql))
        df.to_parquet(SNAPSHOT_DIR / f"{name}.parquet", index=False)
        manifest["tables"][name] = {"rows": len(df), "columns": list(df.columns)}
        print(f"{name}: {len(df):,} rows")
    forecast = pd.read_parquet(SNAPSHOT_DIR / "onset_forecast.parquet")
    manifest["forecast_mlflow_run_id"] = str(forecast["mlflow_run_id"].iloc[0])
    (SNAPSHOT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Snapshot written to {SNAPSHOT_DIR}")


if __name__ == "__main__":
    main()
