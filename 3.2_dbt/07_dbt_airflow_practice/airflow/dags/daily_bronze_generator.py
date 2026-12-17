import logging
import sys
from datetime import date
from pathlib import Path

import pendulum

from airflow.sdk import dag, get_current_context, task

PROJECT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_DIR / "airflow" / "src"))

from employee_sales_pipeline import (  # noqa: E402
    ingest_bronze as load_bronze_data,
    open_postgres_connection,
    resolve_business_date,
)

logger = logging.getLogger(__name__)


# _current_business_date: Lấy ngày kinh doanh cho lần chạy này theo giờ địa phương Việt Nam.
def _current_business_date() -> date:
    """Get the business date for this run in Vietnam local time."""
    context = get_current_context()
    return resolve_business_date(
        context.get("data_interval_end"),
        context.get("logical_date"),
    )


# p07_daily_bronze_generator: Mô phỏng một hệ thống nguồn hàng ngày
# bằng cách chèn dữ liệu bán hàng vào Bronze vào buổi trưa.
@dag(
    dag_id="p07_daily_bronze_generator",
    start_date=pendulum.datetime(2026, 1, 5, tz="Asia/Ho_Chi_Minh"),
    schedule="0 12 * * *",
    catchup=False,
    max_active_runs=1,
    tags=["practice", "employee-sales", "bronze", "source-simulator"],
)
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


daily_bronze_generator_dag = daily_bronze_generator()
