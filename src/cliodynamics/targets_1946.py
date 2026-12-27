"""Targets on the 1946–2025 panel, for the pre-registered test before 1990 (docs/preregistration_pre1990.md).

`cliodynamics.targets` is left unchanged (its fingerprint is logged by notebook 09). This module reuses its
`add_targets` with both review files, and adds what the test before 1990 needs:
- the panel of the DuckDB warehouse (1946–2025), with a content fingerprint;
- sensitivity variants: onsets possibly fought abroad, or with a medium-confidence verdict, excluded.
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

from cliodynamics.targets import add_targets

REVIEW_FILES = ("reports/onset_review_pre1990.csv", "reports/onset_review.csv")
# The extended build (dbt target duckdb_1946, vars panel_start_year 1946 and cliodynamic_exact_ties true)
WAREHOUSE = Path("data") / "warehouse" / "war_prediction_1946.duckdb"


def load_reviews(root: Path) -> pd.DataFrame:
    """Both review files, keyed by the feature year t (the onset is in t+1)."""
    parts = []
    for name in REVIEW_FILES:
        r = pd.read_csv(root / name)
        if "possibly_abroad" not in r:
            r["possibly_abroad"] = False  # the 1991–2025 review measured location with GED (verdict `abroad`)
        parts.append(r)
    review = pd.concat(parts, ignore_index=True)
    assert not review.duplicated(["iso3", "onset_year"]).any(), "an onset is in both review files"
    return review.assign(year=review["onset_year"] - 1)


def load_panel_1946(root: Path) -> pd.DataFrame:
    """MARTS.FCT_COUNTRY_YEAR_PANEL of the extended DuckDB build (1946-2025), sorted, with lower-case columns."""
    import duckdb
    with duckdb.connect(str(root / WAREHOUSE), read_only=True) as con:
        panel = con.execute("select * from MARTS.FCT_COUNTRY_YEAR_PANEL order by iso3, year").df()
    panel.columns = panel.columns.str.lower()
    return panel.reset_index(drop=True)


def panel_fingerprint(panel: pd.DataFrame) -> str:
    """SHA-256 of the panel's contents: rows sorted by country and year, values written with 12 significant digits."""
    canonical = panel.sort_values(["iso3", "year"]).to_csv(index=False, float_format="%.12g", lineterminator="\n")
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def add_targets_1946(panel: pd.DataFrame, review: pd.DataFrame, drop_possibly_abroad: bool = False,
                     drop_medium: bool = False) -> pd.DataFrame:
    """The panel with `onset_peace2_home_t1` and `new_armed_conflict_t1` (definitions in cliodynamics.targets).

    drop_possibly_abroad and drop_medium exclude (set to null) the rows whose onset is possibly fought abroad, or
    has a medium-confidence verdict, in both targets: the pre-registered sensitivity analyses S3 and S4.
    """
    df = add_targets(panel, review[["iso3", "year", "onset_year", "verdict", "new_armed_conflict"]])
    flags = review.set_index(["iso3", "year"])
    keys = pd.MultiIndex.from_frame(df[["iso3", "year"]])
    drop = np.zeros(len(df), dtype=bool)
    if drop_possibly_abroad:
        drop |= flags["possibly_abroad"].reindex(keys).eq(True).to_numpy()
    if drop_medium:
        drop |= (flags["confidence"].reindex(keys) == "medium").to_numpy()
    for target in ("onset_peace2_home_t1", "new_armed_conflict_t1"):
        df.loc[drop, target] = np.nan
    return df
