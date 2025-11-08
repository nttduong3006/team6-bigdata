import os

import pandas as pd
from pandas import DataFrame

from sqlalchemy.engine import Engine
from sqlalchemy import text

from etl_script.utility import init_db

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
        with engine.begin() as conn:
            conn.execute(text(sql_truncate_target))
        df_ods.to_sql(
            name=target_table_name,
            con=engine,
            schema=target_schema_name,
            index=False,
            if_exists="append",
        )

def process_dtm_fact(
    source_schema_name: str,
    source_table_name: str,
    target_schema_name: str,
    target_table_name: str,
    engine: Engine,
) -> None:

    sql_ods: str = f"""
        SELECT f.*
        FROM {source_schema_name}.{source_table_name} f
        where f.mo=2
    """

    df_ods: DataFrame = pd.read_sql(sql_ods, con=engine)
    load_ods_to_dtm(df_ods, target_schema_name, target_table_name, engine)


if __name__ == "__main__":

    script_name: str = os.path.basename(__file__)
    print(f"[EXECUTING SCRIPT] {script_name}")

    engine: Engine = init_db()

    source_schema_name: str = "ods"
    source_table_name: str = "ods_barchart_london_robusta"

    target_schema_name: str = "dtm"
    target_table_name: str = "f_barchart_london_robusta"

    process_dtm_fact(
        source_schema_name,
        source_table_name,
        target_schema_name,
        target_table_name,
        engine,
    )
