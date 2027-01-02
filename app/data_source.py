"""Where the app reads its data. In order:

1. Snowflake, when it is configured (credentials in .env, locally).
2. The local snapshot folder app/data/, when present. This folder is a clone of a separate, private
   GitHub repository holding only the snapshot files; it is ignored by this repository.
3. The same snapshot downloaded from the private repository, when the settings CLIO_DATA_REPO
   (for example "owner/Cliodynamics-app-data") and CLIO_DATA_TOKEN (a read-only token) are set,
   as environment variables or Streamlit secrets. This is how the app runs on Streamlit Community Cloud.
   Files are downloaded to a temporary folder and downloaded again only when manifest.json changes.

CLIO_DATA_SOURCE forces a source: "snowflake", "snapshot" (local, then private repository) or "remote"
(private repository only). Optional: CLIO_DATA_REF (branch, default "main"), CLIO_DATA_PATH (folder in the
repository, default its root).

QUERIES and EVALUATION_TABLES are the single list of what the app reads. export_snapshot.py exports
QUERIES from Snowflake and EVALUATION_TABLES from the local MLflow store (the evaluation record of
notebooks 04 and 06). The MLflow tables exist only in the snapshot, so they are always read from it.
"""
import json
import os
import sys
import tempfile
import urllib.request
from pathlib import Path

import pandas as pd

APP_DIR = Path(__file__).resolve().parent
ROOT = APP_DIR.parent
SNAPSHOT_DIR = APP_DIR / "data"
REMOTE_CACHE = Path(tempfile.gettempdir()) / "cliodynamics_app_data"

PANEL_COLUMNS = [
    "iso3", "country_name", "region", "year", "conflict_t", "civil_war_t", "interstate_conflict_t",
    "conflict_onset_t1", "years_since_conflict", "no_conflict_since_1946", "n_neighbors_in_conflict",
    "vdem_physical_integrity", "wpp_youth_bulge_15_24", "vdem_political_corruption",
    "vdem_electoral_democracy", "epr_excluded_pop_share", "epr_is_carried_forward", "clio_psi",
]
QUERIES = {
    "panel": f"select {', '.join(PANEL_COLUMNS)} from MARTS.FCT_COUNTRY_YEAR_PANEL",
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
# Built by export_snapshot.py: test-period forecasts (E2, B2), evaluation metrics and re-test metrics (MLflow),
# and the onset review's verdicts (reports/)
EVALUATION_TABLES = ("backtest_predictions", "evaluation_metrics", "retest_metrics", "onset_review")
SNAPSHOT_TABLES = (*QUERIES, *EVALUATION_TABLES)
SNOWFLAKE_SETTINGS = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PRIVATE_KEY_PATH"]


def _setting(name: str) -> str | None:
    """A setting from the environment, or from Streamlit secrets when running in Streamlit."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:  # not running in Streamlit, or no secrets file
        return None


def _choice() -> str:
    return (_setting("CLIO_DATA_SOURCE") or "auto").lower()


def _snowflake_query_df():
    """Return sf.query_df if Snowflake is configured and its driver is installed, else None."""
    if _choice() in ("snapshot", "remote"):
        return None
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass
    if _choice() != "snowflake" and not all(os.environ.get(k) for k in SNOWFLAKE_SETTINGS):
        return None
    try:
        sys.path.insert(0, str(ROOT / "ingestion"))
        from sf import query_df
        return query_df
    except ImportError:
        return None


def _download(repo: str, path: str, ref: str, token: str | None) -> bytes:
    headers = {"Accept": "application/vnd.github.raw", "User-Agent": "cliodynamics-app"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(f"https://api.github.com/repos/{repo}/contents/{path}?ref={ref}",
                                     headers=headers)
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def _remote_snapshot_dir() -> Path | None:
    """Download the snapshot from the private repository: every table when its manifest changed, otherwise only
    tables missing from the cache (a table added to SNAPSHOT_TABLES after the cache was filled)."""
    repo = _setting("CLIO_DATA_REPO")
    if not repo:
        return None
    token, ref = _setting("CLIO_DATA_TOKEN"), _setting("CLIO_DATA_REF") or "main"
    prefix = (_setting("CLIO_DATA_PATH") or "").strip("/")
    path = lambda file: f"{prefix}/{file}" if prefix else file  # noqa: E731
    REMOTE_CACHE.mkdir(parents=True, exist_ok=True)
    manifest = _download(repo, path("manifest.json"), ref, token)
    cached = REMOTE_CACHE / "manifest.json"
    changed = not cached.exists() or cached.read_bytes() != manifest
    for name in SNAPSHOT_TABLES:
        target = REMOTE_CACHE / f"{name}.parquet"
        if changed or not target.exists():
            part = REMOTE_CACHE / f"{name}.parquet.part"
            part.write_bytes(_download(repo, path(f"{name}.parquet"), ref, token))
            part.replace(target)
    if changed:
        cached.write_bytes(manifest)  # last: an interrupted download is retried on the next call
    return REMOTE_CACHE


def _snapshot_dir() -> Path:
    if _choice() != "remote" and (SNAPSHOT_DIR / "manifest.json").exists():
        return SNAPSHOT_DIR
    remote = _remote_snapshot_dir()
    if remote is not None:
        return remote
    raise FileNotFoundError(
        "No data source: configure Snowflake (.env), export the snapshot to app/data/ "
        "(uv run python app/export_snapshot.py), or set CLIO_DATA_REPO and CLIO_DATA_TOKEN."
    )


def load(name: str) -> tuple[pd.DataFrame, str]:
    """Read one of SNAPSHOT_TABLES. Returns the data and a short description of the source used."""
    query_df = _snowflake_query_df() if name in QUERIES else None
    unavailable = ""
    if query_df is not None:
        try:
            return query_df(QUERIES[name]), "Snowflake (live)"
        except Exception as error:  # unreachable warehouse, expired trial, network...
            unavailable = f" (Snowflake unavailable: {type(error).__name__})"
    folder = _snapshot_dir()
    data = pd.read_parquet(folder / f"{name}.parquet")
    exported = json.loads((folder / "manifest.json").read_text(encoding="utf-8")).get("exported_at", "unknown date")
    return data, f"snapshot exported {exported}{unavailable}"
