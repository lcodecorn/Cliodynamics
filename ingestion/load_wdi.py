"""Load selected World Bank WDI indicators from the bulk CSV download
into RAW.RAW_WDI_COUNTRY_YEAR (long format: iso3, indicator_code, year, value)."""
from pathlib import Path

import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
WDI_DIR = ROOT / "data" / "raw" / "wdi"
DOWNLOADED = "2026-11-21"  # date of the bulk download

INDICATORS = [
    "NY.GDP.PCAP.KD",     # GDP per capita, constant USD
    "NY.GDP.MKTP.KD.ZG",  # GDP growth, annual %
    "FP.CPI.TOTL.ZG",     # inflation, consumer prices, annual %
    "SL.UEM.TOTL.ZS",     # unemployment, % of labor force (ILO modeled)
    "SL.UEM.1524.ZS",     # youth unemployment, % of labor force 15-24
    "SP.POP.TOTL",        # population
    "SP.URB.TOTL.IN.ZS",  # urban population, % of total
    "SP.URB.GROW",        # urban population growth, annual %
    "SP.DYN.IMRT.IN",     # infant mortality per 1,000 live births
    "SE.TER.ENRR",        # tertiary enrollment, % gross
    "GC.TAX.TOTL.GD.ZS",  # tax revenue, % of GDP
    "MS.MIL.XPND.GD.ZS",  # military expenditure, % of GDP
]

# Countries only: aggregates (regions, income groups, World) have no Region in WDICountry.csv
countries = pd.read_csv(WDI_DIR / "WDICountry.csv", encoding="utf-8-sig",
                        usecols=["Country Code", "Region"])
country_codes = set(countries.loc[countries["Region"].notna(), "Country Code"])

# Files start with a byte-order mark, hence utf-8-sig
wide = pd.read_csv(WDI_DIR / "WDICSV.csv", encoding="utf-8-sig")
wide = wide[wide["Indicator Code"].isin(INDICATORS) & wide["Country Code"].isin(country_codes)]

year_cols = [c for c in wide.columns if c.isdigit() and int(c) >= 1945]  # panel from 1946 (WDI starts in 1960)
df = (
    wide.melt(id_vars=["Country Code", "Indicator Code"], value_vars=year_cols,
              var_name="year", value_name="value")
        .dropna(subset=["value"])
        .rename(columns={"Country Code": "iso3", "Indicator Code": "indicator_code"})
)
df["year"] = df["year"].astype(int)

missing = sorted(set(INDICATORS) - set(df["indicator_code"]))
print(f"Rows: {len(df):,}  |  economies: {df['iso3'].nunique()}  |  "
      f"years {df['year'].min()} to {df['year'].max()}")
print("Indicators not found:", missing if missing else "none")
print(df.groupby("indicator_code").size().to_string())

load_df(df, "raw_wdi_country_year", source_version=f"wdi_bulk_{DOWNLOADED}")
