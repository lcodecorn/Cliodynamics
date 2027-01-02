"""Load the UCDP/PRIO Armed Conflict Dataset, unchanged, into RAW.RAW_UCDP_ACD."""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
VERSION = "26.1"  # the version you downloaded
SRC = ROOT / "data" / "raw" / "ucdp" / "UcdpPrioConflict_v26_1.csv"  # actual file name

# Everything as text: RAW keeps the file as delivered, types are set in dbt staging.
# This also keeps multi-country codes like "625, 626" intact.
df = pd.read_csv(SRC, dtype=str)

print(f"Rows: {len(df):,}  |  years {df['year'].min()} to {df['year'].max()}")
print("Columns:", ", ".join(df.columns))

load_df(df, "raw_ucdp_acd", source_version=f"ucdp_acd_v{VERSION}")
