import os
import time
from datetime import datetime
import pandas as pd
from pandas import DataFrame
from sqlalchemy.engine import Engine
from sqlalchemy import text, inspect
import pytz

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

def get_table_columns(engine: Engine, schema: str, table: str) -> list:
    """Lấy danh sách cột từ bảng trong DB theo đúng thứ tự."""
    insp = inspect(engine)
    cols = [col["name"] for col in insp.get_columns(table, schema=schema)]
    return cols

def insert_into_stg(
    source_path: str,
    temp_table_name: str,
    target_schema_name: str,
    target_table_name: str,
    script_name: str,
    engine: Engine,
) -> None:

    # Lấy danh sách cột của bảng tmp
    tmp_columns = get_table_columns(engine, "stg_tmp", temp_table_name)

    source_files = SharePoint__list_files_in_folder(source_path)
    for source_file_SP in source_files:

        start_time = time.process_time()
        hcm_tz = pytz.timezone(HCM_TIMEZONE)
        now = datetime.now(hcm_tz).strftime(DATETIME_FORMAT)

        print(f"[PROCESSING FILE] {source_file_SP.properties['ServerRelativeUrl']}")
        SharePoint__download_file(LOCAL_TMP_DATA_DIR, source_file_SP)

        source_file_name = source_file_SP.properties["Name"]
        source_file_path = os.path.join(LOCAL_TMP_DATA_DIR, source_file_name)

        # Đọc toàn bộ cột có trong file Excel
        df: DataFrame = pd.read_excel(
            source_file_path,
            sheet_name="FOB record",
            header=0,
            dtype=object
        ).tail(30)

        if df.shape[1] >= 19:
            df = df.drop(df.columns[18], axis=1)  # 17 vì index bắt đầu từ 0

        # Chỉ lấy số cột bằng số cột DB, theo thứ tự
        num_cols_to_use = min(len(tmp_columns), df.shape[1])
        df_full = pd.DataFrame(columns=tmp_columns)
        df_full[tmp_columns[:num_cols_to_use]] = df.iloc[:, :num_cols_to_use]

        # In mapping thứ tự cột
        print("Mapping thứ tự cột Excel -> DB:")
        for i in range(num_cols_to_use):
            print(f"{df.columns[i]} -> {tmp_columns[i]}")

        df = df_full

        if "ldn_date" in df.columns:
            df["ldn_date"] = pd.to_datetime(df["ldn_date"], errors="coerce", dayfirst=True)
            # format lại nếu muốn lưu dưới dạng string chuẩn
            df["ldn_date"] = df["ldn_date"].dt.strftime("%Y-%m-%d")

        source_row = df.shape[0]

        temp_schema_name = "stg_tmp"
        sql_truncate_stg_tmp = f"TRUNCATE TABLE {temp_schema_name}.{temp_table_name} RESTART IDENTITY"

        sql_delete_duplicate = f""" 
        DELETE FROM {target_schema_name}.{target_table_name} A
        WHERE EXISTS (
            SELECT 1 
            FROM {temp_schema_name}.{temp_table_name} B
            WHERE 
                COALESCE(A.ldn_date, '0') = COALESCE(B.ldn_date, '0')
                AND COALESCE(A.trading_month, '0') = COALESCE(B.trading_month, '0')
        )"""

        sql_insert_stg = f"""
        INSERT INTO {target_schema_name}.{target_table_name} ({', '.join(tmp_columns)}, snapshot_date, created_at_dwh)
        SELECT 
            {', '.join(tmp_columns)},
            CAST(ldn_date as DATE) AS snapshot_date,
            '{now}'::timestamp as created_at_dwh
        FROM {temp_schema_name}.{temp_table_name} A
        WHERE NOT EXISTS (
            SELECT 1 
            FROM {target_schema_name}.{target_table_name} B 
            WHERE 
                COALESCE(A.ldn_date, '0') = COALESCE(B.ldn_date, '0')
                AND COALESCE(A.trading_month, '0') = COALESCE(B.trading_month, '0')
        )
        """

        with engine.connect() as conn:
            conn.execute(text(sql_truncate_stg_tmp))

            # Insert vào stg_tmp
            sql_start_executing_time = time.process_time()
            df.to_sql(
                name=temp_table_name,
                con=engine,
                schema=temp_schema_name,
                if_exists="append",
                index=False,
            )
            print(f"Insert to stg_tmp: time: {time.process_time() - sql_start_executing_time}")

            # Xóa duplicate
            sql_start_executing_time = time.process_time()
            deleted_file_date = conn.execute(text(sql_delete_duplicate))
            print(f"Deleted duplicates: {deleted_file_date.rowcount} - time: {time.process_time() - sql_start_executing_time}")

            # Insert vào stg
            sql_start_executing_time = time.process_time()
            inserted_result = conn.execute(text(sql_insert_stg))
            print(f"Inserted rows: {inserted_result.rowcount} - time: {time.process_time() - sql_start_executing_time}")

        target_row = df.shape[0]
        duration = time.process_time() - start_time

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
    script_name = os.path.basename(__file__)
    print(f"[EXECUTING SCRIPT] {script_name}")

    engine: Engine = init_db()
    target_schema_name = "stg"

    try:
        target_table_name = "stg_vn_prices_and_diffs"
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
