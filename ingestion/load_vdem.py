"""Load selected V-Dem country-year columns into RAW.RAW_VDEM_COUNTRY_YEAR."""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
VERSION = "16"  # the version you downloaded
SRC = ROOT / "data" / "raw" / "vdem" / "V-Dem-CY-Full+Others-v16.csv"  # actual file name

ID_COLS = ["country_name", "country_text_id", "country_id", "COWcode", "year"]
FEATURE_COLS = [
    "v2x_polyarchy",   # electoral democracy index
    "v2x_libdem",      # liberal democracy index
    "v2x_regime",      # Regimes of the World (0-3)
    "v2x_civlib",      # civil liberties index
    "v2x_clphy",       # physical violence index (higher = more respect for physical integrity)
    "v2csreprss",      # CSO repression (higher = LESS repression)
    "v2x_corr",        # political corruption index
    "v2x_rule",        # rule of law index
]

# Only the needed columns: the full file has ~4,000.
df = pd.read_csv(SRC, usecols=ID_COLS + FEATURE_COLS, dtype=str)
df = df[df["year"].astype(int) >= 1945]  # panel from 1946; 1945 kept for lags

print(f"Rows: {len(df):,}  |  units: {df['country_text_id'].nunique()}  |  "
      f"years {df['year'].min()} to {df['year'].max()}")

load_df(df, "raw_vdem_country_year", source_version=f"vdem_v{VERSION}")
