import os
import time
from datetime import datetime

import pandas as pd
from pandas import DataFrame
from etl_script.constants import LOCAL_TMP_DATA_DIR, DATETIME_FORMAT, HCM_TIMEZONE
from etl_script.SharePoint_utility import (
    SharePoint__download_file,
    SharePoint__list_files_in_folder,
    SharePoint__move_file_to_archive,
)

from etl_script.utility import (
    remove_tmp_data_files,
    init_db,
    get_metadata,
    checking_logs,
)
from sqlalchemy.engine import Engine
from sqlalchemy import text
import pytz
from typing import List


def insert_into_stg(
    source_path: str,
    temp_table_name: str,
    target_schema_name: str,
    target_table_name: str,
    script_name: str,
    engine: Engine,
) -> None:

    source_files = SharePoint__list_files_in_folder(source_path)
    for source_file_SP in source_files:

        start_time: float = time.process_time()
        hcm_tz = pytz.timezone(HCM_TIMEZONE)
        now: str = datetime.now(hcm_tz).strftime(DATETIME_FORMAT)

        source_row: int = 0
        target_row: int = 0

        print(f"[PROCESSING FILE] {source_file_SP.properties['ServerRelativeUrl']}")
        SharePoint__download_file(LOCAL_TMP_DATA_DIR, source_file_SP)

        source_file_name: str = source_file_SP.properties["Name"]

        if "openmeteo" not in source_file_name or not source_file_name.endswith(".csv"):
            print(f"[SKIPPED FILE] {source_file_name}")
            continue

        source_file_path: str = os.path.join(LOCAL_TMP_DATA_DIR, source_file_name)

        # load CSV vào DataFrame
        df: DataFrame = pd.read_csv(
            source_file_path, header=0, dtype=object, encoding="utf-8"
        )

        # Lấy danh sách cột trong DB theo thứ tự
        with engine.connect() as conn:
            db_columns = conn.execute(text(f"""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = '{target_schema_name}'
                AND table_name = '{target_table_name}'
                ORDER BY ordinal_position
            """)).fetchall()
        db_columns = [c[0] for c in db_columns]

        # Loại bỏ các cột kỹ thuật để mapping từ CSV
        insert_columns = [c for c in db_columns if c not in ("snapshot_date", "created_at_dwh")]

        # Map cột CSV theo thứ tự DB (không quan trọng tên)
        df.columns = insert_columns[:len(df.columns)]

        source_row = df.shape[0]

        temp_schema_name: str = "stg_tmp"
        sql_truncate_stg_tmp: str = f"""
            TRUNCATE TABLE {temp_schema_name}.{temp_table_name} RESTART IDENTITY
        """

        sql_delete_duplicate = f""" 
        DELETE FROM {target_schema_name}.{target_table_name} A
        WHERE EXISTS (
            SELECT 1 
            FROM {temp_schema_name}.{temp_table_name} B
            WHERE 
                COALESCE(A.time, '0') = COALESCE(B.time, '0') AND
                COALESCE(A.district, '0') = COALESCE(B.district, '0') AND
                COALESCE(A.province, '0') = COALESCE(B.province, '0') AND
                COALESCE(A.country, '0') = COALESCE(B.country, '0')
        )
        """

        # INSERT dữ liệu vào target table với snapshot_date và created_at_dwh
        sql_insert_stg = f"""
        INSERT INTO {target_schema_name}.{target_table_name} ({', '.join(insert_columns)}, snapshot_date, created_at_dwh)
        SELECT 
            {', '.join(insert_columns)},
            CAST(A.time as DATE) AS snapshot_date,
            '{now}'::timestamp as created_at_dwh
        FROM {temp_schema_name}.{temp_table_name} A
        WHERE NOT EXISTS (
            SELECT 1 
            FROM {target_schema_name}.{target_table_name} B 
            WHERE 
                COALESCE(A.time, '0') = COALESCE(B.time, '0') AND
                COALESCE(A.district, '0') = COALESCE(B.district, '0') AND
                COALESCE(A.province, '0') = COALESCE(B.province, '0') AND
                COALESCE(A.country, '0') = COALESCE(B.country, '0')
        )
        """

        with engine.connect() as conn:
            # Xóa dữ liệu cũ trong staging
            conn.execute(text(sql_truncate_stg_tmp))

            # Insert DataFrame vào staging
            sql_start_executing_time = time.process_time()
            df.to_sql(
                name=temp_table_name,
                con=engine,
                schema=temp_schema_name,
                if_exists="append",
                index=False,
            )
            print(f"Insert to stg_tmp: time: {time.process_time() - sql_start_executing_time}")

            # Xóa duplicate trong target
            sql_start_executing_time = time.process_time()
            deleted_file_date = conn.execute(text(sql_delete_duplicate))
            print(f"Updated file_date: {deleted_file_date.rowcount} - time: {time.process_time() - sql_start_executing_time}")

            # Insert vào target
            sql_start_executing_time = time.process_time()
            inserted_result = conn.execute(text(sql_insert_stg))
            print(f"Inserted rows: {inserted_result.rowcount} - time: {time.process_time() - sql_start_executing_time}")

        target_row = df.shape[0]
        duration: float = time.process_time() - start_time

        checking_logs(
            script_name,
            source_file_name,
            target_schema_name,
            target_table_name,
            source_row,
            target_row,
            duration,
            now,
            engine,
        )
        try:
            SharePoint__move_file_to_archive(source_file_SP)
            remove_tmp_data_files([source_file_path])
        except Exception as error:
            print(f"[ERROR] File {source_file_path} is not Archiving - {error}")


if __name__ == "__main__":

    script_name: str = os.path.basename(__file__)
    print(f"[EXECUTING SCRIPT] {script_name}")

    engine: Engine = init_db()

    target_schema_name: str = "stg"

    try:
        target_table_name: str = "stg_open_meteo"

        source_path, temp_table_name = get_metadata(
            target_schema_name, target_table_name, engine
        )
        insert_into_stg(
            source_path,
            temp_table_name,
            target_schema_name,
            target_table_name,
            script_name,
            engine,
        )
    except Exception as error:
        print(f"[FAILED] target_table_name not founded - {error}")
