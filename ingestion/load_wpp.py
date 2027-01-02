"""Load UN World Population Prospects (age structure + demographic indicators) into RAW."""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
WPP_DIR = ROOT / "data" / "raw" / "wpp"
REVISION = "2024"  # the revision you downloaded
AGE_FILE = WPP_DIR / "WPP2024_PopulationByAge5GroupSex_Medium.csv.gz"
IND_FILE = WPP_DIR / "WPP2024_Demographic_Indicators_Medium.csv.gz"


def countries_only(df: pd.DataFrame) -> pd.DataFrame:
    """Keep countries/areas (drop regions and income groups), years 1945-2025 (WPP starts in 1950)."""
    keep = (df["LocTypeName"] == "Country/Area") & df["ISO3_code"].notna() & df["Time"].between(1945, 2025)
    return df[keep].drop(columns="LocTypeName")


age = pd.read_csv(AGE_FILE, low_memory=False,
                  usecols=["ISO3_code", "LocTypeName", "Location", "Time",
                           "AgeGrp", "AgeGrpStart", "PopTotal"])
age = countries_only(age)

ind = pd.read_csv(IND_FILE, low_memory=False,
                  usecols=["ISO3_code", "LocTypeName", "Location", "Time",
                           "TPopulation1July", "PopGrowthRate", "MedianAgePop",
                           "TFR", "LEx", "NetMigrations"])
ind = countries_only(ind)

print(f"Age file: {len(age):,} rows | {age['ISO3_code'].nunique()} countries | "
      f"{age['Time'].min()}-{age['Time'].max()}")
print(f"Indicators: {len(ind):,} rows | {ind['ISO3_code'].nunique()} countries")

load_df(age, "raw_wpp_population_by_age", source_version=f"wpp{REVISION}_medium")
load_df(ind, "raw_wpp_demographic_indicators", source_version=f"wpp{REVISION}_medium")
