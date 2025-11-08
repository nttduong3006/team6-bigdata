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

# fetch ods_d_date (date_actual)
    sql_ods_d_date: str = f"""
        SELECT
            date_id
            , date_actual
        FROM ods.ods_d_date
    """
    df_ods_d_date: DataFrame = pd.read_sql(sql=sql_ods_d_date, con=engine)

    stg_columns: List[str] = [
        "report_date", "snapshot_date", "crop_year", "trading_month", "ldn_price_2", "fob_diff_bulk", "g2_hcm_price", "local_g2_in_diff_equi",
        "fx_rate", "faq_upcountry_price", "farmgate_usd_upcountry", "tradable_g2_hcm", "diff_equi", "new_crop", "fdi_purchase", "ldc", "volcafe", "sucafina", "olam",
        "neumann", "dakman", "sucden", "acom", "mercafe", "cofco", "first_trading_month", "ldn_price_1", "spread_1_2", "fx", "farmgate_usd_hcm"
    ]

    sql_stg: str = f"""
        SELECT
            {", ".join(stg_columns)}
        FROM {source_schema_name}.{source_table_name}
    """

    df_stg: DataFrame = pd.read_sql(sql=sql_stg, con=engine)
    # Merge with date_id
    df_stg = pd.merge(
        left=df_stg,
        right=df_ods_d_date[["date_id", "date_actual"]],
        left_on="snapshot_date",
        right_on="date_actual",
        how="left",
    )
    df_stg.rename(columns={"date_id": "ldn_date_id"}, inplace=True)

    ods_columns = [
       "report_date", "ldn_date_id", "crop_year", "trading_month", "ldn_price_2", "fob_diff_bulk", "g2_hcm_price", "local_g2_in_diff_equi",
        "fx_rate", "faq_upcountry_price", "farmgate_usd_upcountry", "tradable_g2_hcm", "diff_equi", "new_crop", "fdi_purchase", "ldc", "volcafe", "sucafina", "olam",
        "neumann", "dakman", "sucden", "acom", "mercafe", "cofco", "first_trading_month", "ldn_price_1", "spread_1_2", "fx", "farmgate_usd_hcm"
    ]

    df_final = df_stg[ods_columns]
    
      # Thay "Tet holidays" và "Public holiday" bằng None (NULL trong DB)
    df_final = df_final.replace(
        to_replace=["Tet holidays", "Public holiday"],
        value=None
    )

    # Ép ldn_price_2 sang số (int hoặc float)
    df_final["ldn_price_2"] = pd.to_numeric(df_final["ldn_price_2"], errors="coerce")

    # Loại bỏ các dòng có ldn_price_2 = 0
    df_final = df_final[df_final["ldn_price_2"] != 0]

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
    target_table_name: str = "ods_vn_prices_and_diffs"

    with engine.connect() as conn:
        sql_truncate_ods: str = (
            f"TRUNCATE TABLE {target_schema_name}.{target_table_name}"
        )
        conn.execute(text(sql_truncate_ods))

    source_schema_name: str = "stg"
    source_table_name: str = "stg_vn_prices_and_diffs"
    process_ods_table(
        source_schema_name,
        source_table_name,
        target_schema_name,
        target_table_name,
        engine,
    )
