import csv
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR / "airflow" / "src"))

from employee_sales_pipeline import (  # noqa: E402
    resolve_data_interval,
    sales_rows_for_interval,
)


def test_manual_run_uses_one_logical_date():
    logical_date = datetime(2026, 1, 5, 15, tzinfo=timezone.utc)

    start, end = resolve_data_interval(logical_date, logical_date, logical_date)

    assert start == datetime(2026, 1, 5, tzinfo=timezone.utc)
    assert end == datetime(2026, 1, 6, tzinfo=timezone.utc)


def test_seven_day_backfill_has_fourteen_unique_sales():
    start = datetime(2026, 1, 5, tzinfo=timezone.utc)
    end = start + timedelta(days=7)

    rows = sales_rows_for_interval(start, end)
    sale_ids = [row["sale_id"] for row in rows]

    assert len(rows) == 14
    assert len(set(sale_ids)) == 14


def test_each_bronze_fixture_has_ten_rows_and_seven_columns():
    seeds = PROJECT_DIR / "seeds"
    for name in (
        "bronze_customers.csv",
        "bronze_employees.csv",
        "bronze_sales.csv",
    ):
        with (seeds / name).open(newline="", encoding="utf-8") as csv_file:
            rows = list(csv.reader(csv_file))
        assert len(rows) - 1 >= 10
        assert len(rows[0]) >= 7
