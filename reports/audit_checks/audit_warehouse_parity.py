"""Compare the marts built on DuckDB with the copies built on Snowflake (read-only).

- MARTS.FCT_COUNTRY_YEAR_PANEL (DuckDB, years 1990 onward) against data/processed/panel.parquet, the notebooks' cache of the
  Snowflake mart (2026-12-02): rows, columns, and every value (relative tolerance 1e-9);
- MARTS.FCT_INTERSTATE_CONFLICT_COUNTRY_YEAR (DuckDB) against app/data/interstate_conflicts.parquet (Snowflake export).

    uv run python -I reports/audit_checks/audit_warehouse_parity.py .

Expected differences are documented in docs/warehouse_migration.md.
"""
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

root = Path(sys.argv[1])
con = duckdb.connect(str(root / "data/warehouse/war_prediction.duckdb"), read_only=True)
# The Snowflake cache covers 1990-2025; the DuckDB panel starts in 1946 (dbt var panel_start_year)
new = con.execute("select * from MARTS.FCT_COUNTRY_YEAR_PANEL where year >= 1990").df()
new.columns = new.columns.str.lower()
old = pd.read_parquet(root / "data/processed/panel.parquet")
key = ["iso3", "year"]
print(f"rows: duckdb {len(new):,} | snowflake cache {len(old):,}")
print("columns only in one:", sorted(set(new.columns) ^ set(old.columns)))
m = old.merge(new, on=key, how="outer", suffixes=("_sf", "_dd"), indicator=True)
print("keys:", m["_merge"].value_counts().to_dict())
m = m[m["_merge"] == "both"]

report = []
for c in sorted(set(old.columns) & set(new.columns) - set(key)):
    a, b = m[f"{c}_sf"], m[f"{c}_dd"]
    na = a.isna() != b.isna()
    if a.dtype == object or b.dtype == object:
        diff = (a.astype(str) != b.astype(str)) & a.notna() & b.notna()
        report.append((c, int(na.sum()), int(diff.sum()), np.nan))
    else:
        x, y = pd.to_numeric(a, errors="coerce").astype(float), pd.to_numeric(b, errors="coerce").astype(float)
        both = x.notna() & y.notna()
        d = (x - y).abs()[both]
        rel = (d / x.abs().clip(lower=1e-12)[both])
        report.append((c, int(na.sum()), int((rel > 1e-9).sum()), float(d.max()) if len(d) else 0.0))
r = pd.DataFrame(report, columns=["column", "null_mismatch", "value_mismatch", "max_abs_diff"])
print(f"\n{len(r)} shared columns; identical: {int(((r.null_mismatch == 0) & (r.value_mismatch == 0)).sum())}")
print(r[(r.null_mismatch > 0) | (r.value_mismatch > 0)].to_string(index=False))

# Interstate conflict mart against the app's Snowflake export
new_i = con.execute("select iso3, year, interstate_conflicts from MARTS.FCT_INTERSTATE_CONFLICT_COUNTRY_YEAR where year >= 1990").df()
new_i.columns = new_i.columns.str.lower()
old_i = pd.read_parquet(root / "app/data/interstate_conflicts.parquet")
old_i.columns = old_i.columns.str.lower()
j = old_i.merge(new_i, on=["iso3", "year"], how="outer", suffixes=("_sf", "_dd"), indicator=True)
print("\ninterstate mart keys:", j["_merge"].value_counts().to_dict(),
      "| label mismatches:", int((j["interstate_conflicts_sf"] != j["interstate_conflicts_dd"])[j["_merge"] == "both"].sum()))
