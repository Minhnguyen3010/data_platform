import logging
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from airflow.sdk import Asset, dag, get_current_context, task

from gold_pipeline import (
    check_gold,
    database_path,
    ingest_orders,
    initialize_database,
    open_database,
    resolve_data_interval,
    transform_gold,
    validate_orders,
)

logger = logging.getLogger(__name__)
GOLD_TABLE = Asset("training://warehouse/gold_daily_sales")
LAB_DIR = Path(__file__).resolve().parents[1]


# DAG chính điều phối pipeline ingest, validate, transform và xác nhận dữ liệu Gold.
@dag(
    dag_id="gold_sales_pipeline",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule="@daily",
    catchup=False,
    tags=["practice", "gold"],
)
def gold_sales_pipeline():
    # Chuyển đổi interval chạy của Airflow thành khoảng thời gian dữ liệu UTC.
    def interval(context):
        return resolve_data_interval(
            context["data_interval_start"],
            context["data_interval_end"],
            context.get("logical_date"),
        )

    # Task nạp dữ liệu mẫu Bronze theo khoảng thời gian của lần chạy.
    @task
    def ingest() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database(database_path()) as connection:
            initialize_database(connection, LAB_DIR / "sql" / "01_setup.sql")
            count = ingest_orders(connection, start, end)
        logger.info("Ingested %s sample orders.", count)

    # Task kiểm tra số lượng và tính hợp lệ của dữ liệu Bronze.
    @task
    def validate() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database(database_path()) as connection:
            count = validate_orders(connection, start, end)
        logger.info("Validated %s orders.", count)

    # Task tổng hợp dữ liệu Bronze thành bảng Gold bằng SQL.
    @task
    def transform() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database(database_path()) as connection:
            transform_gold(
                connection,
                start,
                end,
                LAB_DIR / "sql" / "02_transform_gold.sql",
            )
        logger.info("Updated the Gold table with SQL.")

    # Task xác nhận dữ liệu Gold và phát Asset để kích hoạt DAG downstream.
    @task(outlets=[GOLD_TABLE])
    def confirm_gold() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database(database_path()) as connection:
            count = check_gold(connection, start, end)
        logger.info("Confirmed %s Gold days; publishing the table asset.", count)

    ingest() >> validate() >> transform() >> confirm_gold()


# DAG downstream được Airflow tự chạy khi Asset Gold được cập nhật.
@dag(
    dag_id="gold_sales_downstream",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule=[GOLD_TABLE],
    catchup=False,
    tags=["practice", "asset"],
)
def gold_sales_downstream():
    # Task đọc bảng Gold và xác nhận pipeline upstream đã tạo dữ liệu.
    @task
    def read_gold() -> None:
        with open_database(database_path()) as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM gold_daily_sales"
            ).fetchone()[0]
        if count == 0:
            raise ValueError("The Gold table has no rows.")
        logger.info("Asset triggered downstream; Gold has %s days.", count)

    read_gold()


gold_sales_pipeline_dag = gold_sales_pipeline()
gold_sales_downstream_dag = gold_sales_downstream()
