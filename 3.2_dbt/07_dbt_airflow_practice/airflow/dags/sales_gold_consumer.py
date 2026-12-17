import logging
import sys
from pathlib import Path

import pendulum

from airflow.sdk import Asset, dag, task

PROJECT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_DIR / "airflow" / "src"))

from employee_sales_pipeline import (  # noqa: E402
    open_postgres_connection,
    refresh_downstream_report,
)

logger = logging.getLogger(__name__)
GOLD_FACT_SALES = Asset("training://p07/gold/fact_sales")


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


sales_gold_consumer_dag = sales_gold_consumer()
