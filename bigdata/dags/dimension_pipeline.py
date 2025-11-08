from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.bash import BashOperator


SCRIPT_LOAD_DTM = "bigdata/etl_script/_3_dtm/d_dim.py"

default_args = {
    "owner": "duong",
    "depends_on_past": False,
    "email_on_failure": True,
    "email_on_retry": False,
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="dimension_pipeline",
    default_args=default_args,
    description="Download and load dimension data to dwh",
    schedule="0 5 * * *",
    start_date=datetime(2025, 10, 13),
    catchup=False,
    tags=["dimension", "district", "vn_research"],
) as dag:


    load_dtm = BashOperator(
        task_id="dimension",
        bash_command=f"python {SCRIPT_LOAD_DTM}'",
    )

    load_dtm
