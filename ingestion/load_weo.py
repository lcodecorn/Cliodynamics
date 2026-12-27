"""Load selected IMF World Economic Outlook fiscal series into RAW.RAW_WEO_FISCAL (long format).

The WEO "entire dataset" file has an .xls extension but is tab-separated text in UTF-16 encoding.
"""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
EDITION = "apr2025"  # the WEO edition you downloaded
SRC = ROOT / "data" / "raw" / "weo" / "weoapr2025all.xls"

SUBJECTS = [
    "GGXWDG_NGDP",  # general government gross debt, % of GDP
    "GGXCNL_NGDP",  # general government net lending/borrowing, % of GDP
    "GGR_NGDP",     # general government revenue, % of GDP
    "GGX_NGDP",     # general government total expenditure, % of GDP
]

df = pd.read_csv(SRC, sep="\t", encoding="utf-16-le", dtype=str)

# Drop the footer line ("International Monetary Fund, World Economic Outlook Database, ...")
df = df[df["ISO"].notna()]
df = df[df["WEO Subject Code"].isin(SUBJECTS)]

year_cols = [c for c in df.columns if c.isdigit() and 1945 <= int(c) <= 2025]  # panel years only (WEO starts in 1980)
long = (
    df.melt(id_vars=["ISO", "WEO Subject Code", "Units", "Scale", "Estimates Start After"],
            value_vars=year_cols, var_name="year", value_name="value")
      .rename(columns={"ISO": "iso_weo", "WEO Subject Code": "subject_code",
                       "Units": "units", "Scale": "scale",
                       "Estimates Start After": "estimates_start_after"})
)
long = long[long["value"].notna()]  # values stay as text ("1,234.5", "n/a"); cleaned in dbt staging

print(f"Rows: {len(long):,}  |  countries: {long['iso_weo'].nunique()}  |  "
      f"years {long['year'].min()} to {long['year'].max()}")
print(long.groupby("subject_code").size().to_string())

load_df(long, "raw_weo_fiscal", source_version=f"weo_{EDITION}")
