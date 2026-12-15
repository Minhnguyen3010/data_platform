import logging
import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pendulum

from airflow.sdk import Asset, dag, get_current_context, task

PROJECT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_DIR / "airflow" / "src"))

from employee_sales_pipeline import (  # noqa: E402
    ingest_bronze as load_bronze_data,
    open_postgres_connection,
    refresh_downstream_report,
    resolve_business_date,
    validate_bronze as check_bronze_data,
    verify_gold,
)

logger = logging.getLogger(__name__)
DBT_EXECUTABLE = Path("/home/airflow/dbt-venv/bin/dbt")
GOLD_FACT_SALES = Asset("training://p07/gold/fact_sales")


def _current_business_date() -> date:
    """Get the business date for this run in Vietnam local time."""
    context = get_current_context()
    return resolve_business_date(
        context.get("data_interval_end"),
        context.get("logical_date"),
    )


def _pipeline_business_date() -> date:
    """Get the daily interval's date, which is yesterday when the run starts."""
    context = get_current_context()
    return resolve_business_date(
        context.get("data_interval_start"),
        context.get("logical_date"),
    )


#p07_daily_bronze_generator: Mô phỏng một hệ thống nguồn hàng ngày 
# bằng cách chèn dữ liệu bán hàng vào Bronze vào buổi trưa.
@dag(
    dag_id="p07_daily_bronze_generator",
    start_date=pendulum.datetime(2026, 1, 5, tz="Asia/Ho_Chi_Minh"),
    schedule="0 12 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["practice", "employee-sales", "bronze", "source-simulator"],
)

#daily_bronze_generator: Mô phỏng một hệ thống nguồn hàng ngày bằng cách chèn dữ liệu bán hàng vào Bronze vào buổi trưa.
def daily_bronze_generator():
    """Simulate a daily source system by inserting sales into Bronze at noon."""
    @task
    def generate_and_ingest_bronze() -> None:
        """Generate ten daily sales and upsert them into the Bronze schema."""
        business_date = _current_business_date()
        with open_postgres_connection() as connection:
            counts = load_bronze_data(connection, business_date)
        logger.info(
            "Generated and upserted %s customers, %s employees, %s sales for %s.",
            *counts,
            business_date,
        )

    generate_and_ingest_bronze()


@dag(
    dag_id="p07_employee_sales_pipeline",
    start_date=pendulum.datetime(2026, 1, 5, tz="Asia/Ho_Chi_Minh"),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    params={"simulate_failure_once": False},
    tags=["practice", "employee-sales", "dbt"],
)
def employee_sales_pipeline():
    """Process the previous day's Bronze batch and publish tested Gold."""
    @task
    def validate_bronze() -> None:
        """Check dimensions and the generated sales before transformation."""
        business_date = _pipeline_business_date()
        with open_postgres_connection() as connection:
            counts = check_bronze_data(connection, business_date)
        logger.info(
            "Bronze validation passed: %s customers, %s employees, %s sales for %s.",
            *counts,
            business_date,
        )

    @task(retries=1, retry_delay=timedelta(seconds=5))
    def exercise_retry() -> None:
        """Fail once only when requested, then succeed on the configured retry."""
        context = get_current_context()
        should_fail = context["params"].get("simulate_failure_once", False)
        if should_fail and context["ti"].try_number == 1:
            raise RuntimeError("Intentional practice failure to demonstrate retry.")
        logger.info("Retry practice task passed on attempt %s.", context["ti"].try_number)

    @task
    def run_dbt() -> None:
        """Run dbt models, snapshots, and tests without writing into the DAG mount."""
        env = os.environ.copy()
        profile_dir = Path("/tmp/p07-dbt-profiles")
        profile_dir.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(
            PROJECT_DIR / "profiles" / "profiles.yml",
            profile_dir / "profiles.yml",
        )
        env["DBT_PROFILES_DIR"] = str(profile_dir)
        env["DBT_POSTGRES_HOST"] = (
            env.get("DBT_POSTGRES_HOST") or env.get("POSTGRES_HOST", "")
        )
        env["DBT_POSTGRES_PORT"] = (
            env.get("DBT_POSTGRES_PORT") or env.get("POSTGRES_PORT", "5432")
        )
        subprocess.run(
            [
                str(DBT_EXECUTABLE),
                "--log-path",
                "/tmp/p07-dbt-logs",
                "build",
                "--target",
                "postgres",
                "--target-path",
                "/tmp/p07-dbt-target",
            ],
            cwd=PROJECT_DIR,
            env=env,
            check=True,
        )

    @task(outlets=[GOLD_FACT_SALES])
    def confirm_gold() -> None:
        """Verify Gold for the business date and emit its Asset after success."""
        business_date = _pipeline_business_date()
        with open_postgres_connection() as connection:
            count = verify_gold(connection, business_date)
        logger.info(
            "Gold confirmed for %s: %s sales. Publishing Asset.",
            business_date,
            count,
        )

    quality_check = validate_bronze()
    retry_check = exercise_retry()
    transform = run_dbt()
    gold_check = confirm_gold()
    quality_check >> retry_check >> transform >> gold_check


@dag(
    dag_id="p07_sales_gold_consumer",
    start_date=pendulum.datetime(2026, 1, 5, tz="Asia/Ho_Chi_Minh"),
    schedule=[GOLD_FACT_SALES],
    catchup=False,
    max_active_runs=1,
    tags=["practice", "employee-sales", "asset"],
)
def sales_gold_consumer():
    """Refresh the daily consumer table whenever the Gold Asset changes."""
    @task
    def upsert_daily_report() -> None:
        """Upsert daily totals so an Asset replay does not add duplicate dates."""
        with open_postgres_connection() as connection:
            count = refresh_downstream_report(connection)
        logger.info("Upserted %s daily report rows from Gold.", count)

    upsert_daily_report()


daily_bronze_generator_dag = daily_bronze_generator()
employee_sales_pipeline_dag = employee_sales_pipeline()
sales_gold_consumer_dag = sales_gold_consumer()
