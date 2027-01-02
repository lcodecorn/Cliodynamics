"""Load EPR Core (group-period format) into RAW.RAW_EPR_CORE."""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
VERSION = "2021"  # the version you downloaded
SRC = ROOT / "data" / "raw" / "epr" / "EPR-2021.csv"  # actual file name

df = pd.read_csv(SRC, dtype=str)

# 'from', 'to' and 'group' are reserved words in SQL: rename them, nothing else changes
df = df.rename(columns={"from": "from_year", "to": "to_year", "group": "group_name"})

print(f"Rows: {len(df):,}  |  states: {df['gwid'].nunique()}  |  "
      f"years {df['from_year'].min()} to {df['to_year'].max()}")
print("Columns:", ", ".join(df.columns))
print(df["status"].value_counts().to_string())

load_df(df, "raw_epr_core", source_version=f"epr_core_{VERSION}")
