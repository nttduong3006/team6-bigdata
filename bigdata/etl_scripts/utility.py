from pathlib import Path
import os
import pandas as pd
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection, Engine
from sqlalchemy import text

from etl_script.settings import database_config
from etl_script.SharePoint_utility import SharePoint__upload_file
from etl_script.constants import LOCAL_TMP_DATA_DIR


def get_hscode_month_year(vn_customs_file_name: str):
    # Expected file name: ..._vn_customs_0901_YYYYMM.xlsx

    file_name_no_ext = Path(str(vn_customs_file_name)).stem

    file_name_tokens = file_name_no_ext.split("_")

    hs_code = file_name_tokens[-2]
    # hs_code: 0901

    file_date = file_name_tokens[-1]
    # file_date: YYYYMM
    file_year = file_date[0:4]
    file_month = file_date[4:6]

    return hs_code, file_year, file_month, file_date


def remove_tmp_data_files(list_tmp_data_file_path):
    for file_path in list_tmp_data_file_path:
        if os.path.exists(file_path):
            os.remove(file_path)


def init_db() -> Engine:
    db_params = database_config()
    engine = create_engine(
        f"postgresql+psycopg2://{db_params['user']}:{db_params['password']}@{db_params['host']}:{db_params['port']}/{db_params['database']}",
        isolation_level="AUTOCOMMIT",
    )
    return engine


def get_metadata(
    target_schema_name: str, target_table_name: str, engine: Engine
) -> "tuple[str, str]":
    sql = f"""
        SELECT
            source_path
            , temp_table_name
        FROM metadata.stg 
        WHERE target_table_name = '{target_schema_name}.{target_table_name}'
    """
    df_metadata = pd.read_sql(sql=sql, con=engine)

    source_path = df_metadata["source_path"].values[0]
    temp_table_name = df_metadata["temp_table_name"].values[0]

    return source_path, temp_table_name


def checking_logs(
    script_name: str,
    source_name: str,
    target_schema_name: str,
    target_table_name: str,
    source_row: int,
    target_row: int,
    duration: float,
    executed_at: str,
    engine: Engine,
):
    sql_checking_logs = f""" 
        INSERT INTO checking_logs.stg (
            script_name,
            source_name,
            target_table_name,
            source_row,
            target_row,
            duration,
            executed_at) 
        VALUES (
            '{script_name}',
            '{source_name}',
            '{target_schema_name}.{target_table_name}',
            {source_row},
            {target_row},
            {duration},
            '{executed_at}'
        )
    """
    with engine.begin() as conn:
        conn.execute(text(sql_checking_logs))


def upload_tmp_data(sharepoint_path):
    tmp_folder = Path(LOCAL_TMP_DATA_DIR)
    for item in tmp_folder.iterdir():
        if item.is_file():
            print(item)

            try:
                SharePoint__upload_file(
                    file_path=item, target_folder_url=sharepoint_path
                )
                remove_tmp_data_files([item])
            except Exception as error:
                print(f"[FAILED] - Upload to SharePoint: {error}")
