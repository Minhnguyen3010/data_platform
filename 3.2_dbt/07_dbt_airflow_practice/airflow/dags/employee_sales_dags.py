import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from airflow.sdk import Asset, dag, get_current_context, task

PROJECT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_DIR / "airflow" / "src"))

from employee_sales_pipeline import (  # noqa: E402
    ingest_bronze as load_bronze_data,
    open_postgres_connection,
    refresh_downstream_report,
    resolve_data_interval,
    validate_bronze as check_bronze_data,
    verify_gold,
)

logger = logging.getLogger(__name__)
DBT_EXECUTABLE = Path("/home/airflow/dbt-venv/bin/dbt")
GOLD_FACT_SALES = Asset("training://p07/gold/fact_sales")


def _current_interval() -> tuple[datetime, datetime]:
    """Get the current Airflow data interval, including manual-run fallback."""
    context = get_current_context()
    return resolve_data_interval(
        context.get("data_interval_start"),
        context.get("data_interval_end"),
        context.get("logical_date"),
    )


@dag(
    dag_id="p07_employee_sales_pipeline",
    start_date=datetime(2026, 1, 5, tzinfo=timezone.utc),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,
    params={"simulate_failure_once": False},
    tags=["practice", "employee-sales", "dbt"],
)
def employee_sales_pipeline():
    """Orchestrate Bronze ingestion through tested Gold publication."""
    @task
    def ingest_bronze() -> None:
        """Load the current interval's source files into the Bronze schema."""
        start, end = _current_interval()
        with open_postgres_connection() as connection:
            counts = load_bronze_data(connection, start, end)
        logger.info(
            "Bronze ingested: %s customers, %s employees, %s sales.",
            *counts,
        )

    @task
    def validate_bronze() -> None:
        """Check source row counts and interval sales before transformation."""
        start, end = _current_interval()
        with open_postgres_connection() as connection:
            counts = check_bronze_data(connection, start, end)
        logger.info(
            "Bronze validation passed: %s customers, %s employees, %s interval sales.",
            *counts,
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
                "--exclude",
                "resource_type:seed",
                "--target-path",
                "/tmp/p07-dbt-target",
            ],
            cwd=PROJECT_DIR,
            env=env,
            check=True,
        )

    @task(outlets=[GOLD_FACT_SALES])
    def confirm_gold() -> None:
        """Verify Gold for this interval and emit its Asset only after success."""
        start, end = _current_interval()
        with open_postgres_connection() as connection:
            count = verify_gold(connection, start, end)
        logger.info(
            "Gold confirmed for interval %s to %s: %s sales. Publishing Asset.",
            start,
            end,
            count,
        )

    ingest = ingest_bronze()
    quality_check = validate_bronze()
    retry_check = exercise_retry()
    transform = run_dbt()
    gold_check = confirm_gold()
    ingest >> quality_check >> retry_check >> transform >> gold_check


@dag(
    dag_id="p07_sales_gold_consumer",
    start_date=datetime(2026, 1, 5, tzinfo=timezone.utc),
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


employee_sales_pipeline_dag = employee_sales_pipeline()
sales_gold_consumer_dag = sales_gold_consumer()
