"""Load selected WID inequality series into RAW.RAW_WID_INEQUALITY (long format)."""
from pathlib import Path

import country_converter as coco
import pandas as pd

from warehouse import load_df  # Snowflake or local DuckDB, chosen by WAREHOUSE (see warehouse.py)

ROOT = Path(__file__).resolve().parents[1]
WID_DIR = ROOT / "data" / "raw" / "wid" / "wid_all_data"
DOWNLOADED = "2026-11-26"  # date of the bulk download

VARIABLES = ["sptinc992j", "shweal992j"]     # pre-tax income share, net wealth share (adults, equal split)
PERCENTILES = ["p90p100", "p99p100", "p0p50"]

frames = []
for f in sorted(WID_DIR.glob("WID_data_*.csv")):
    code = f.stem.removeprefix("WID_data_")
    if len(code) != 2:          # skip sub-national files such as WID_data_US-CA.csv
        continue
    d = pd.read_csv(f, sep=";", usecols=["variable", "percentile", "year", "value"])
    d = d[d["variable"].isin(VARIABLES) & d["percentile"].isin(PERCENTILES) & (d["year"] >= 1945)]  # panel from 1946
    d["country_iso2"] = code    # from the file name: keeps Namibia's "NA" as text
    frames.append(d)

df = pd.concat(frames, ignore_index=True)

# ISO2 -> ISO3. WID regional codes (QB, XF, OA...) have no ISO3 and are dropped.
NF = "NOT_FOUND"
codes = sorted(df["country_iso2"].unique())
iso3 = dict(zip(codes, coco.convert(names=codes, src="ISO2", to="ISO3", not_found=NF)))
df["iso3"] = df["country_iso2"].map(iso3)
dropped = sorted(c for c, v in iso3.items() if v == NF)
df = df[df["iso3"] != NF]

print(f"Rows: {len(df):,}  |  countries: {df['iso3'].nunique()}  |  "
      f"years {df['year'].min()} to {df['year'].max()}")
print(f"Codes dropped (regions / no ISO3): {len(dropped)}")
print(df.groupby(["variable", "percentile"]).size().to_string())

load_df(df[["country_iso2", "iso3", "variable", "percentile", "year", "value"]],
        "raw_wid_inequality", source_version=f"wid_bulk_{DOWNLOADED}")
