import os
import pandas as pd
from pandas import DataFrame

from etl_script.utility import init_db

from sqlalchemy.engine import Engine
from sqlalchemy import text

from typing import List


def load_ods_to_dtm(
    df_ods: DataFrame, target_schema_name: str, target_table_name: str, engine: Engine
) -> None:

    sql_truncate_target: str = (
        f"TRUNCATE TABLE {target_schema_name}.{target_table_name} RESTART IDENTITY"
    )

    sql_target_schema: str = (
        f"SELECT * FROM {target_schema_name}.{target_table_name} LIMIT 0"
    )

    df_target: DataFrame = pd.read_sql(sql=sql_target_schema, con=engine)

    if df_ods.columns.equals(df_target.columns):
        with engine.connect() as conn:
            conn.execute(text(sql_truncate_target))
        df_ods.to_sql(
            name=target_table_name,
            con=engine,
            schema=target_schema_name,
            index=False,
            if_exists="append",
        )


def process_dtm_dimension(
    source_stg_table_name: str,
    source_schema_name: str,
    target_schema_name: str,
    engine: Engine,
) -> None:

### test open_meteo_district
### d_open_meteo_district
    source_table_name: str = "ods_openmeteo_district"
    target_table_name: str = "d_openmeteo_district"

    sql_ods: str = f"""
        SELECT *
        FROM {source_schema_name}.{source_table_name}
    """

    df_ods: DataFrame = pd.read_sql(sql_ods, con=engine)
    load_ods_to_dtm(df_ods, target_schema_name, target_table_name, engine)

    ### d_wmo_code
    source_table_name: str = "ods_wmo_code"
    target_table_name: str = "d_wmo_code"

    sql_ods: str = f"""
        SELECT *
        FROM {source_schema_name}.{source_table_name}
    """

    df_ods: DataFrame = pd.read_sql(sql_ods, con=engine)
    load_ods_to_dtm(df_ods, target_schema_name, target_table_name, engine)

if __name__ == "__main__":

    script_name: str = os.path.basename(__file__)
    print(f"[EXECUTING SCRIPT] {script_name}")

    engine: Engine = init_db()

    source_schema_name: str = "ods"

    target_schema_name: str = "dtm"

    source_stg_table_name: str = "stg_open_meteo"
    
    process_dtm_dimension(
        source_stg_table_name, source_schema_name, target_schema_name, engine
    )
