"""Where the loaders write and the notebooks read: Snowflake or the local DuckDB warehouse.

The warehouse is chosen by the WAREHOUSE environment variable (or .env):
- "duckdb" (default): a single file, data/warehouse/war_prediction.duckdb (DUCKDB_PATH overrides it).
  No account or credentials needed. dbt builds on the same file (dbt/war_prediction/profiles/profiles.yml).
- "snowflake": the original warehouse, through sf.py (credentials in .env).

Both expose the same two functions with the same behaviour: load_df writes a RAW table with upper-case
column names plus _SOURCE_VERSION and _LOADED_AT; query_df returns a DataFrame with lower-case columns.
"""
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def backend() -> str:
    choice = os.environ.get("WAREHOUSE", "duckdb").lower()
    assert choice in ("duckdb", "snowflake"), f"WAREHOUSE must be duckdb or snowflake, not {choice!r}"
    return choice


def duckdb_path() -> Path:
    path = os.environ.get("DUCKDB_PATH")
    return Path(path) if path else ROOT / "data" / "warehouse" / "war_prediction.duckdb"


def _duckdb(read_only: bool = False):
    import duckdb
    path = duckdb_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(str(path), read_only=read_only)


def load_df(df: pd.DataFrame, table: str, source_version: str, schema: str = "RAW") -> None:
    """Replace schema.table with df, like sf.load_df (write_pandas with auto_create_table and overwrite).

    Column types follow the DataFrame, as write_pandas does: text for the loaders that read files as strings,
    numbers for WDI, WID and WPP, which keep their numeric values.
    """
    if backend() == "snowflake":
        from sf import load_df as snowflake_load_df
        return snowflake_load_df(df, table, source_version=source_version, schema=schema)
    df = df.copy()
    df.columns = [c.upper() for c in df.columns]
    df["_SOURCE_VERSION"] = source_version
    df["_LOADED_AT"] = pd.Timestamp.now(tz="UTC").isoformat()
    with _duckdb() as con:
        con.execute(f"create schema if not exists {schema}")
        con.register("incoming", df)
        con.execute(f"create or replace table {schema}.{table.upper()} as select * from incoming")
        con.unregister("incoming")
    print(f"Loaded {len(df):,} rows into {schema}.{table.upper()} ({duckdb_path().name})")


def query_df(sql: str, schema: str = "MARTS") -> pd.DataFrame:
    """Run a query and return the result as a DataFrame with lower-case column names."""
    if backend() == "snowflake":
        from sf import query_df as snowflake_query_df
        return snowflake_query_df(sql, schema=schema)
    with _duckdb(read_only=True) as con:
        con.execute(f"set schema '{schema}'")
        df = con.execute(sql).df()
    df.columns = [c.lower() for c in df.columns]
    return df
