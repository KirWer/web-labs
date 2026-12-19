from datetime import timedelta

import pendulum

from airflow import DAG
from airflow.operators.python import PythonOperator

from pipeline.diagnostics import (
    check_environment,
    check_directories,
    check_database,
    generate_diagnostic_report
)


default_args = {
    "owner": "kir",
    "retries": 3,
    "retry_delay": timedelta(seconds=15)
}


with DAG(
    dag_id="lab8_system_check",
    description="Проверка инфраструктуры лабораторной работы № 8",
    default_args=default_args,
    start_date=pendulum.datetime(
        2026, 1, 1,
        tz="Europe/Moscow"
    ),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["lab8", "diagnostics", "system"]
) as dag:

    environment = PythonOperator(
        task_id="check_environment",
        python_callable=check_environment
    )

    directories = PythonOperator(
        task_id="check_directories",
        python_callable=check_directories
    )

    database = PythonOperator(
        task_id="check_database",
        python_callable=check_database
    )

    report = PythonOperator(
        task_id="generate_report",
        python_callable=generate_diagnostic_report
    )

    environment >> [directories, database] >> report