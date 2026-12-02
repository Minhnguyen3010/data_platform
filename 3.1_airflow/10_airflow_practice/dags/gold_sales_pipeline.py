import logging
from datetime import datetime, timezone
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))

from airflow.sdk import Asset, dag, get_current_context, task

from gold_pipeline import (
    check_gold,
    ingest_orders,
    initialize_database,
    open_database,
    resolve_data_interval,
    transform_gold,
    validate_orders,
)

logger = logging.getLogger(__name__)
# Lập lịch theo assets
GOLD_TABLE = Asset("training://warehouse/gold_daily_sales_postgres")
LAB_DIR = Path(__file__).resolve().parents[1]


# DAG chinh dieu phoi pipeline du lieu vao PostgreSQL.
@dag(
    dag_id="gold_sales_pipeline_postgres",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule="@daily",
    catchup=True,
    tags=["practice", "gold", "postgres"],
)
def gold_sales_pipeline():
    # Chuyen interval Airflow thanh khoang du lieu UTC.
    def interval(context):
        return resolve_data_interval(
            context["data_interval_start"],
            context["data_interval_end"],
            context.get("logical_date"),
        )

    # Task nap du lieu mau vao bang bronze_orders tren PostgreSQL.
    @task
    def ingest() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database() as connection:
            initialize_database(connection, LAB_DIR / "sql" / "01_setup.sql")
            count = ingest_orders(connection, start, end)
        logger.info("Ingested %s sample orders.", count)

    # Task kiem tra du lieu Bronze trong PostgreSQL.
    @task
    def validate() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database() as connection:
            count = validate_orders(connection, start, end)
        logger.info("Validated %s orders.", count)

    # Task tong hop Bronze thanh bang Gold bang SQL PostgreSQL.
    @task
    def transform() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database() as connection:
            transform_gold(
                connection,
                start,
                end,
                LAB_DIR / "sql" / "02_transform_gold.sql",
            )
        logger.info("Updated the Gold table with PostgreSQL.")

    # Task xac nhan du lieu Gold va phat Asset event.
    @task(outlets=[GOLD_TABLE])
    def confirm_gold() -> None:
        context = get_current_context()
        start, end = interval(context)
        with open_database() as connection:
            count = check_gold(connection, start, end)
        logger.info("Confirmed %s Gold days; publishing the table asset.", count)

    ingest() >> validate() >> transform() >> confirm_gold()


# DAG downstream duoc kich hoat boi Asset cua bang Gold.
@dag(
    dag_id="gold_sales_downstream_postgres",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule=[GOLD_TABLE],
    catchup=True,
    tags=["practice", "asset", "postgres"],
)
def gold_sales_downstream():
    # Task doc va kiem tra bang Gold sau khi Asset duoc cap nhat.
    @task
    def read_gold() -> None:
        with open_database() as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM gold_daily_sales")
                count = cursor.fetchone()[0]
        if count == 0:
            raise ValueError("The Gold table has no rows.")
        logger.info("Asset triggered downstream; Gold has %s days.", count)

    read_gold()


gold_sales_pipeline_dag = gold_sales_pipeline()
gold_sales_downstream_dag = gold_sales_downstream()
