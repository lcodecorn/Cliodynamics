"""Load COW Direct Contiguity (directed dyad-year), unchanged, into RAW.RAW_COW_CONTIGUITY."""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
VERSION = "3.2"
SRC = ROOT / "data" / "raw" / "cow" / "contdird.csv"  # actual file name

df = pd.read_csv(SRC, dtype=str)

print(f"Rows: {len(df):,}  |  years {df['year'].min()} to {df['year'].max()}")
print("Columns:", ", ".join(df.columns))
print(df["conttype"].value_counts().sort_index().to_string())

load_df(df, "raw_cow_contiguity", source_version=f"cow_contiguity_v{VERSION}")
