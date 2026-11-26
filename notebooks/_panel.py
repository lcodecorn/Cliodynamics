"""Shared helpers for the exploratory notebooks: load the panel and set the chart style."""
import sys
from pathlib import Path

import matplotlib as mpl
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ingestion"))
from sf import query_df  # noqa: E402

CACHE = ROOT / "data" / "processed" / "panel.parquet"
TEXT_COLUMNS = {"iso3", "country_name", "region"}

# Reference palette (dataviz skill): categorical slots, ink and chrome
COLORS = {"blue": "#2a78d6", "orange": "#eb6834", "aqua": "#1baf7a", "red": "#e34948"}
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"


def load_panel(refresh: bool = False) -> pd.DataFrame:
    """Read MARTS.FCT_COUNTRY_YEAR_PANEL, cached in data/processed/panel.parquet.

    Use refresh=True after a dbt build to read the new version from Snowflake.
    """
    if CACHE.exists() and not refresh:
        return pd.read_parquet(CACHE)
    df = query_df("select * from MARTS.FCT_COUNTRY_YEAR_PANEL order by iso3, year")
    # Booleans and decimals come back as Python objects: convert them to floats (True = 1.0)
    for col in df.columns:
        if df[col].dtype == object and col not in TEXT_COLUMNS:
            df[col] = pd.to_numeric(df[col].map(_to_float), errors="coerce")
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(CACHE, index=False)
    return df


def _to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def macro_region(region) -> str:
    """Group UN sub-regions into six macro-regions used in conflict research."""
    if not isinstance(region, str):
        return "Other"
    if region in ("Northern Africa", "Western Asia"):
        return "Middle East & North Africa"
    if "Africa" in region:
        return "Sub-Saharan Africa"
    if "Asia" in region:
        return "Asia"
    if "Europe" in region:
        return "Europe"
    if "America" in region or region == "Caribbean":
        return "Americas"
    return "Oceania"


def set_style() -> None:
    """Light, recessive chart chrome: thin grid, no top/right spines, left-aligned titles."""
    mpl.rcParams.update({
        "figure.facecolor": SURFACE,
        "axes.facecolor": SURFACE,
        "savefig.facecolor": SURFACE,
        "axes.edgecolor": AXIS,
        "axes.labelcolor": INK2,
        "axes.titlecolor": INK,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": GRID,
        "grid.linewidth": 0.8,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelcolor": INK2,
        "ytick.labelcolor": INK2,
        "text.color": INK,
        "font.family": "sans-serif",
        "font.sans-serif": ["Segoe UI", "DejaVu Sans", "Arial"],
        "figure.dpi": 110,
        "lines.linewidth": 2,
        "legend.frameon": False,
    })
