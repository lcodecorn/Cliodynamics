"""Where the app reads its data: Snowflake when it is configured, otherwise the snapshot in app/data/.

- Locally, with Snowflake credentials in .env, the app reads live tables.
- On Streamlit Community Cloud (no credentials, no Snowflake driver), or if Snowflake cannot be reached
  (for example after the trial ends), it reads the Parquet snapshot written by app/export_snapshot.py.
- Set CLIO_DATA_SOURCE=snapshot or CLIO_DATA_SOURCE=snowflake to force one source.

QUERIES is the single list of what the app reads: export_snapshot.py exports exactly these queries.
"""
import json
import os
import sys
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
SNAPSHOT_DIR = APP_DIR / "data"

QUERIES = {
    "panel": """
        select iso3, country_name, year, conflict_t, civil_war_t, interstate_conflict_t,
               clio_psi, wpp_youth_bulge_15_24, epr_excluded_pop_share, vdem_electoral_democracy,
               wdi_infant_mortality, years_since_conflict
        from MARTS.FCT_COUNTRY_YEAR_PANEL""",
    "interstate_conflicts": """
        select iso3, year, interstate_conflicts
        from MARTS.FCT_INTERSTATE_CONFLICT_COUNTRY_YEAR""",
    "onset_forecast": """
        select * exclude (_source_version, _loaded_at)
        from ML.ONSET_FORECAST""",
    "onset_forecast_contributions": """
        select iso3, component, label, feature_group, value_text, contribution
        from ML.ONSET_FORECAST_CONTRIBUTIONS""",
}
SNOWFLAKE_SETTINGS = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PRIVATE_KEY_PATH"]


def _snowflake_query_df():
    """Return sf.query_df if Snowflake is configured and its driver is installed, else None."""
    choice = os.environ.get("CLIO_DATA_SOURCE", "auto").lower()
    if choice == "snapshot":
        return None
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    if choice != "snowflake" and not all(os.environ.get(k) for k in SNOWFLAKE_SETTINGS):
        return None
    try:
        sys.path.insert(0, str(ROOT / "ingestion"))
        from sf import query_df
        return query_df
    except ImportError:
        return None


def snapshot_info() -> dict:
    path = SNAPSHOT_DIR / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def load(name: str) -> tuple[pd.DataFrame, str]:
    """Read one of QUERIES. Returns the data and a short description of the source used."""
    query_df = _snowflake_query_df()
    unavailable = ""
    if query_df is not None:
        try:
            return query_df(QUERIES[name]), "Snowflake (live)"
        except Exception as error:  # unreachable warehouse, expired trial, network...
            unavailable = f" (Snowflake unavailable: {type(error).__name__})"
    data = pd.read_parquet(SNAPSHOT_DIR / f"{name}.parquet")
    exported = snapshot_info().get("exported_at", "unknown date")
    return data, f"snapshot exported {exported}{unavailable}"
