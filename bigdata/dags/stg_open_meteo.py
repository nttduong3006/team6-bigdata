from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator

SCRIPT_STG_PATH = "bigdata/etl_script/_1_stg/stg_openmeteo_download.py"
SCRIPT_LOAD_PATH = "bigdata/etl_script/_1_stg/stg_open_meteo.py"
SCRIPT_LOAD_ODS = "bigdata/etl_script/_2_ods/ods_open_meteo.py"
SCRIPT_LOAD_DTM = "bigdata/etl_script/_3_dtm/f_open_meteo.py"

default_args = {
    "owner": "duong",
    "depends_on_past": False,
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="weather_pipeline",
    default_args=default_args,
    description="Download and load weather data to staging",
    schedule="30 6 * * *",
    start_date=datetime(2025, 10, 13),
    catchup=False,
    tags=["weather", "etl", "vn_research"],
) as dag:

    download_task = BashOperator(
        task_id="stg_openmeteo_download",
        bash_command="python {SCRIPT_STG_PATH}'",
    )

    load_stg = BashOperator(
        task_id="stg_open_meteo",
        bash_command="python {SCRIPT_LOAD_PATH}'",
    )

    load_ods = BashOperator(
        task_id="ods_open_meteo",
        bash_command="python {SCRIPT_LOAD_ODS}'",
    )

    load_dtm = BashOperator(
        task_id="f_open_meteo",
        bash_command="python {SCRIPT_LOAD_DTM}'",
    )

    download_task >> load_stg >> load_ods >> load_dtm
