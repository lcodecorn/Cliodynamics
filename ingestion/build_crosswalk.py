"""Build the country crosswalk dbt seed from the Gleditsch-Ward independent states list.

Existence rule: a state counts in year t if it exists on 31 December of t.
Coverage: every state that exists in START_YEAR or later (the first year of the panel).
"""
from pathlib import Path

import country_converter as coco
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw" / "gw" / "iisystem.dat"
OUT = ROOT / "dbt" / "war_prediction" / "seeds" / "country_crosswalk.csv"
START_YEAR = 1946  # first panel year (dbt var panel_start_year); 1990 before the panel was extended

# GW entities where name matching is unreliable or a convention is needed.
ISO3_OVERRIDES = {
    260: "DEU",  # German Federal Republic, unified Germany after 1990
    315: "CSK",  # Czechoslovakia (historical code, ends 1992)
    340: "SRB",  # Serbia, from 2006
    345: "SRB",  # Yugoslavia / Serbia and Montenegro, to 2006
    347: "XKX",  # Kosovo (not an official ISO code; used by the World Bank)
    365: "RUS",  # Russia / Soviet Union
    625: "SDN",  # Sudan
    626: "SSD",  # South Sudan
    678: "YEM",  # Yemen (unified)
    713: "TWN",  # Taiwan
    816: "VNM",  # Vietnam
    # States that ended before 1990. Codes follow V-Dem's country_text_id, so V-Dem joins on them;
    # Tibet is not in V-Dem and gets a user-assigned code (X prefix, as XKX for Kosovo).
    265: "DDR",  # German Democratic Republic, 1949-1989
    511: "ZZB",  # Zanzibar, 1963
    680: "YMD",  # Yemen, People's Republic of (South Yemen), 1967-1989
    711: "XTB",  # Tibet, to 1949
    817: "VDR",  # Vietnam, Republic of (South Vietnam), 1954-1974
}
# Historical entities with no modern ISO code: UN M49 code (where one existed) and UN region
HISTORICAL = {
    "CSK": (None, "Eastern Europe"),
    "DDR": (278, "Eastern Europe"),
    "ZZB": (None, "Eastern Africa"),
    "YMD": (720, "Western Asia"),
    "XTB": (None, "Eastern Asia"),
    "VDR": (None, "South-eastern Asia"),
}

gw = pd.read_csv(
    SRC, sep="\t", header=None, encoding="latin-1",
    names=["gwcode", "gw_abbr", "country_name", "start_date", "end_date"],
)
for col in ["gw_abbr", "country_name", "start_date", "end_date"]:
    gw[col] = gw[col].astype(str).str.strip()
gw["start_date"] = pd.to_datetime(gw["start_date"], format="%d:%m:%Y")
gw["end_date"] = pd.to_datetime(gw["end_date"], format="%d:%m:%Y")

# Existence on 31 December
gw["first_year"] = gw["start_date"].dt.year
ends_dec31 = (gw["end_date"].dt.month == 12) & (gw["end_date"].dt.day == 31)
gw["last_year"] = gw["end_date"].dt.year - (~ends_dec31).astype(int)

# States whose end date equals the file's coverage cutoff still exist
cutoff = gw["end_date"].max()
gw.loc[gw["end_date"] == cutoff, "last_year"] = 9999

gw = gw[gw["last_year"] >= START_YEAR].copy()

# ISO3 from names, then overrides
NF = "NOT_FOUND"
iso3 = coco.convert(names=gw["country_name"].tolist(), to="ISO3", not_found=NF)
gw["iso3"] = pd.Series(iso3, index=gw.index).replace(NF, pd.NA)
gw["iso3"] = gw["gwcode"].map(ISO3_OVERRIDES).fillna(gw["iso3"])

iso3_list = gw["iso3"].fillna(NF).tolist()
un = coco.convert(names=iso3_list, src="ISO3", to="UNcode", not_found=NF)
gw["un_m49"] = pd.to_numeric(pd.Series(un, index=gw.index), errors="coerce").astype("Int64")
region = coco.convert(names=iso3_list, src="ISO3", to="UNregion", not_found=NF)
gw["region"] = pd.Series(region, index=gw.index).replace(NF, pd.NA)

for code, (m49, region_name) in HISTORICAL.items():
    gw.loc[gw["iso3"] == code, "region"] = region_name
    if m49 is not None:
        gw.loc[gw["iso3"] == code, "un_m49"] = m49
# --- Checks to read before trusting the output ---
print(f"File coverage cutoff: {cutoff.date()}  |  states kept: {len(gw)}")

missing = gw[gw["iso3"].isna()]
print(f"\nNo ISO3 match ({len(missing)}):")
print(missing[["gwcode", "country_name"]].to_string(index=False) if len(missing) else "  none")

dup_gw = gw[gw["gwcode"].duplicated(keep=False)]
print(f"\nDuplicate gwcodes ({len(dup_gw)}):")
print(dup_gw[["gwcode", "country_name", "first_year", "last_year"]].to_string(index=False) if len(dup_gw) else "  none")

print("\nISO3 codes shared by several GW entities (check that years do not overlap):")
shared = gw[gw["iso3"].duplicated(keep=False)].sort_values(["iso3", "first_year"])
columns = ["iso3", "gwcode", "country_name", "first_year", "last_year"]
print(shared[columns].to_string(index=False) if len(shared) else "  none")

cols = ["gwcode", "iso3", "country_name", "gw_abbr", "start_date", "end_date",
        "first_year", "last_year", "un_m49", "region"]
OUT.parent.mkdir(parents=True, exist_ok=True)
gw[cols].sort_values("gwcode").to_csv(OUT, index=False, date_format="%Y-%m-%d")
print(f"\nWrote {OUT}")
