import os

import pandas as pd
from pandas import DataFrame

from etl_script.utility import init_db

from sqlalchemy import text
from sqlalchemy.engine import Engine

from typing import List


def process_ods_table(
    source_schema_name: str,
    source_table_name: str,
    target_schema_name: str,
    target_table_name: str,
    engine: Engine,
) -> None:
    """"""
    # fetch ods_d_date (date_actual)
    sql_ods_d_date: str = f"""
        SELECT
            date_id, date_actual
        FROM ods.ods_d_date
    """


    df_ods_d_date: DataFrame = pd.read_sql(sql=sql_ods_d_date, con=engine)


    stg_columns: List[str] = [
        "snapshot_date", "contract", "last", "change", "open", "high", "low", "previous", "volume", "oi", "mo"
    ]

    sql_stg: str = f"""
        SELECT
            {", ".join(stg_columns)}
        FROM {source_schema_name}.{source_table_name}
    """

    df_stg: DataFrame = pd.read_sql(sql=sql_stg, con=engine)
    df_stg["change"] = df_stg["change"].replace("unch", None)
    # Merge with date_id
    df_stg = pd.merge(
        left=df_stg,
        right=df_ods_d_date[["date_id", "date_actual"]],
        left_on="snapshot_date",
        right_on="date_actual",
        how="left",
    )



    ods_columns = [
        "date_id", "contract", "last", "change", "open", "high", "low", "previous", "volume", "oi", "mo"
    ]

    df_final = df_stg[ods_columns]

    # insert ods table
    df_final.to_sql(
        name=target_table_name,
        con=engine,
        schema=target_schema_name,
        index=False,
        if_exists="append",
    )


if __name__ == "__main__":

    script_name: str = os.path.basename(__file__)
    print(f"[EXECUTING SCRIPT] {script_name}")

    engine: Engine = init_db()

    target_schema_name: str = "ods"
    target_table_name: str = "ods_barchart_london_robusta"

    with engine.begin() as conn:
        sql_truncate_ods: str = (
            f"TRUNCATE TABLE {target_schema_name}.{target_table_name}"
        )
        conn.execute(text(sql_truncate_ods))

    source_schema_name: str = "stg"
    source_table_name: str = "stg_barchart_london_robusta"
    process_ods_table(
        source_schema_name,
        source_table_name,
        target_schema_name,
        target_table_name,
        engine,
    )
