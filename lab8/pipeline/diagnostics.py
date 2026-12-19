import json
import logging
import platform
from datetime import datetime, timezone
from pathlib import Path

from airflow.settings import engine
from sqlalchemy import text


logger = logging.getLogger(__name__)

BASE_DIR = Path("/opt/airflow")
RESULTS_DIR = BASE_DIR / "results"


def check_environment():
    """Проверка среды выполнения."""

    result = {
        "python_version": platform.python_version(),
        "system": platform.system(),
        "architecture": platform.machine(),
        "status": "success"
    }

    logger.info(
        json.dumps(result, ensure_ascii=False)
    )

    return result


def check_directories():
    """Проверка доступности директорий проекта."""

    directories = [
        BASE_DIR / "data" / "raw",
        BASE_DIR / "data" / "staging",
        BASE_DIR / "data" / "mart",
        BASE_DIR / "data" / "quarantine",
        BASE_DIR / "results",
        BASE_DIR / "logs"
    ]

    checked = []

    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)

        test_file = directory / ".write_test"

        test_file.write_text("OK", encoding="utf-8")
        test_file.unlink()

        checked.append(str(directory))

        logger.info("Directory available: %s", directory)

    return {
        "status": "success",
        "directories_checked": len(checked),
        "directories": checked
    }


def check_database():
    """Проверка подключения к PostgreSQL."""

    with engine.connect() as connection:
        version = connection.execute(
            text("SELECT version()")
        ).scalar()

        database = connection.execute(
            text("SELECT current_database()")
        ).scalar()

        if not version or not database:
            raise RuntimeError(
                "Не удалось получить сведения о PostgreSQL"
            )

    result = {
        "status": "success",
        "database": database,
        "version": version
    }

    logger.info(json.dumps(result, ensure_ascii=False))

    return result


def generate_diagnostic_report(**context):
    """Формирование диагностического отчёта."""

    ti = context["ti"]

    report = {
        "project": "Web Data Analysis — Lab 8",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "run_id": context["run_id"],
        "status": "success",
        "environment": ti.xcom_pull(
            task_ids="check_environment"
        ),
        "directories": ti.xcom_pull(
            task_ids="check_directories"
        ),
        "database": ti.xcom_pull(
            task_ids="check_database"
        )
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    output_file = RESULTS_DIR / "system_check.json"

    with output_file.open("w", encoding="utf-8") as file:
        json.dump(
            report,
            file,
            ensure_ascii=False,
            indent=4
        )

    logger.info("Report saved: %s", output_file)

    return str(output_file)