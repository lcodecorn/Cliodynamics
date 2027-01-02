import os
import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas
from dotenv import load_dotenv

load_dotenv()

def connect(schema="RAW"):
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=schema,
        enable_server_session_keep_alive_auto_detection=False,
    )

def load_df(df: pd.DataFrame, table: str, source_version: str, schema="RAW"):
    df = df.copy()
    df.columns = [c.upper() for c in df.columns]
    df["_SOURCE_VERSION"] = source_version
    df["_LOADED_AT"] = pd.Timestamp.now(tz="UTC").isoformat()
    with connect(schema) as con:
        write_pandas(con, df, table.upper(), auto_create_table=True,
                     overwrite=True, quote_identifiers=False)
    print(f"Loaded {len(df):,} rows into {schema}.{table.upper()}")


def query_df(sql: str, schema="MARTS") -> pd.DataFrame:
    """Run a query and return the result as a DataFrame with lowercase column names."""
    with connect(schema) as con:
        df = con.cursor().execute(sql).fetch_pandas_all()
    df.columns = [c.lower() for c in df.columns]
    return df
