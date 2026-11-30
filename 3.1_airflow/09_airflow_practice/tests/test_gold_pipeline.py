import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_DIR / "dags"))

from gold_pipeline import (  # noqa: E402
    check_gold,
    ingest_orders,
    initialize_database,
    open_database,
    resolve_data_interval,
    transform_gold,
    validate_orders,
)


def test_manual_run_uses_logical_date_when_interval_is_empty():
    logical_date = datetime(2025, 1, 2, 15, tzinfo=timezone.utc)

    start, end = resolve_data_interval(logical_date, logical_date, logical_date)

    assert start == datetime(2025, 1, 2, tzinfo=timezone.utc)
    assert end == datetime(2025, 1, 3, tzinfo=timezone.utc)


def test_scheduled_interval_is_unchanged():
    start = datetime(2025, 1, 2, tzinfo=timezone.utc)
    end = datetime(2025, 1, 3, tzinfo=timezone.utc)

    assert resolve_data_interval(start, end, start) == (start, end)


def test_backfilling_seven_days_twice_does_not_duplicate_rows(tmp_path):
    database = tmp_path / "gold.sqlite"
    first_day = datetime(2025, 1, 1, tzinfo=timezone.utc)

    with open_database(database) as connection:
        initialize_database(connection, LAB_DIR / "sql" / "01_setup.sql")
        for _ in range(2):
            for offset in range(7):
                start = first_day + timedelta(days=offset)
                end = start + timedelta(days=1)
                ingest_orders(connection, start, end)
                assert validate_orders(connection, start, end) == 2
                transform_gold(
                    connection,
                    start,
                    end,
                    LAB_DIR / "sql" / "02_transform_gold.sql",
                )
                assert check_gold(connection, start, end) == 1

        bronze_rows = connection.execute(
            "SELECT COUNT(*) FROM bronze_orders"
        ).fetchone()[0]
        gold_rows, distinct_days = connection.execute(
            "SELECT COUNT(*), COUNT(DISTINCT sales_date) FROM gold_daily_sales"
        ).fetchone()

    assert bronze_rows == 14
    assert gold_rows == distinct_days == 7
