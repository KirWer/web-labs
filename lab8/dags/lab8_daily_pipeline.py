from datetime import timedelta
import pendulum
from airflow import DAG
from airflow.models.param import Param
from airflow.operators.python import PythonOperator
from pipeline.daily import run, alert

with DAG(
    "lab8_daily_pipeline",
    start_date=pendulum.datetime(2026, 1, 1, tz="Europe/Moscow"),
    schedule="0 3 * * *",
    catchup=False,
    is_paused_upon_creation=True,
    max_active_runs=1,
    params={
        "online": Param(True, type="boolean", description="Получать статьи Wikipedia"),
        "fault": Param("none", enum=["none", "empty", "type", "quarantine"], type="string")
    },
    default_args={"owner": "kir", "retries": 3, "retry_delay": timedelta(seconds=20),
                  "on_failure_callback": alert, "execution_timeout": timedelta(minutes=10)},
    tags=["lab8"],
) as dag:
    tasks = [
        PythonOperator(task_id=name, python_callable=run, op_kwargs={"stage": name})
        for name in ("collect", "clean", "enrich", "load", "report")
    ]
    for before, after in zip(tasks, tasks[1:]):
        before >> after
