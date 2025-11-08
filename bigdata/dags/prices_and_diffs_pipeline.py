from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator


SCRIPT_LOAD_PATH = "bigdata/etl_script/_1_stg/stg_vn_prices_and_diffs.py"
SCRIPT_LOAD_ODS = "bigdata/etl_script/_2_ods/ods_vn_prices_and_diffs.py"
SCRIPT_LOAD_DTM = "bigdata/etl_script/_3_dtm/f_vn_prices_and_diffs.py"

default_args = {
    "owner": "duong",
    "depends_on_past": False,
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="prices_and_diffs_pipeline",
    default_args=default_args,
    description="Download and load prices_and_diffs data to staging",
    schedule="0 7 * * *",
    start_date=datetime(2025, 10, 13),
    catchup=False,
    tags=["prices","diffs", "etl", "vn_research"],
) as dag:


    load_stg = BashOperator(
        task_id="stg_vn_prices_and_diffs",
        bash_command= "python {SCRIPT_LOAD_PATH}'",
    )

    load_ods = BashOperator(
        task_id="ods_vn_prices_and_diffs",
        bash_command="python {SCRIPT_LOAD_ODS}'",
    )

    load_dtm = BashOperator(
        task_id="f_vn_prices_and_diffs",
        bash_command= "python {SCRIPT_LOAD_DTM}'",
    )

    load_stg >> load_ods >> load_dtm
