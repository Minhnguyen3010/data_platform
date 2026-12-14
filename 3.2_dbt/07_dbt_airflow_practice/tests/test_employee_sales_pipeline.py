import sys
from datetime import date, datetime, timezone
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR / "airflow" / "src"))

from employee_sales_pipeline import (  # noqa: E402
    generate_daily_sales,
    resolve_business_date,
)


def test_scheduled_run_uses_vietnam_business_date():
    producer_interval_end = datetime(2026, 12, 14, 5, tzinfo=timezone.utc)
    processor_interval_end = datetime(2026, 12, 14, 16, 55, tzinfo=timezone.utc)

    producer_date = resolve_business_date(
        producer_interval_end,
        datetime(2026, 12, 13, tzinfo=timezone.utc),
    )
    processor_date = resolve_business_date(
        processor_interval_end,
        datetime(2026, 12, 13, tzinfo=timezone.utc),
    )

    assert producer_date == date(2026, 12, 14)
    assert processor_date == producer_date


def test_manual_run_falls_back_to_logical_date():
    logical_date = datetime(2026, 12, 14, 5, tzinfo=timezone.utc)

    business_date = resolve_business_date(None, logical_date)

    assert business_date == date(2026, 12, 14)


def test_daily_sales_are_ten_random_but_reproducible_rows():
    business_date = date(2026, 12, 14)

    first_run = generate_daily_sales(business_date)
    retry = generate_daily_sales(business_date)

    assert len(first_run) == 10
    assert len({row["sale_id"] for row in first_run}) == 10
    assert all(row["sale_date"] == "2026-12-14" for row in first_run)
    assert first_run == retry
    assert first_run != generate_daily_sales(date(2026, 12, 15))
