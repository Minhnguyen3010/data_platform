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
    transform_gold,
    validate_orders,
)

logger = logging.getLogger(__name__)
GOLD_TABLE = Asset("training://warehouse/gold_daily_sales")
LAB_DIR = Path(__file__).resolve().parents[1]


@dag(
    dag_id="gold_sales_pipeline",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule="@daily",
    catchup=False,
    tags=["practice", "gold"],
)
def gold_sales_pipeline():
    @task
    def ingest() -> None:
        context = get_current_context()
        with open_database(database_path()) as connection:
            initialize_database(connection, LAB_DIR / "sql" / "01_setup.sql")
            count = ingest_orders(
                connection,
                context["data_interval_start"],
                context["data_interval_end"],
            )
        logger.info("Ingested %s sample orders.", count)

    @task
    def validate() -> None:
        context = get_current_context()
        with open_database(database_path()) as connection:
            count = validate_orders(
                connection,
                context["data_interval_start"],
                context["data_interval_end"],
            )
        logger.info("Validated %s orders.", count)

    @task
    def transform() -> None:
        context = get_current_context()
        with open_database(database_path()) as connection:
            transform_gold(
                connection,
                context["data_interval_start"],
                context["data_interval_end"],
                LAB_DIR / "sql" / "02_transform_gold.sql",
            )
        logger.info("Updated the Gold table with SQL.")

    @task(outlets=[GOLD_TABLE])
    def confirm_gold() -> None:
        context = get_current_context()
        with open_database(database_path()) as connection:
            count = check_gold(
                connection,
                context["data_interval_start"],
                context["data_interval_end"],
            )
        logger.info("Confirmed %s Gold days; publishing the table asset.", count)

    ingest() >> validate() >> transform() >> confirm_gold()


@dag(
    dag_id="gold_sales_downstream",
    start_date=datetime(2025, 1, 1, tzinfo=timezone.utc),
    schedule=[GOLD_TABLE],
    catchup=False,
    tags=["practice", "asset"],
)
def gold_sales_downstream():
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
