import os
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from typing import Iterator

import psycopg


def resolve_data_interval(
    start: datetime | None,
    end: datetime | None,
    logical_date: datetime | None,
) -> tuple[datetime, datetime]:
    """Chuan hoa interval chay thanh khoang thoi gian du lieu hop le."""
    if start is None or end is None:
        raise ValueError("Airflow did not provide data interval boundaries.")
    if start != end:
        return start, end
    if logical_date is None:
        raise ValueError("A manual run needs a logical date to select its data day.")

    run_day = logical_date.astimezone(timezone.utc).date()
    day_start = datetime.combine(run_day, datetime.min.time(), timezone.utc)
    return day_start, day_start + timedelta(days=1)


def _utc_dates(start: datetime, end: datetime) -> tuple[date, date]:
    """Kiem tra timezone va chuyen interval ve ngay UTC."""
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Airflow data intervals must include a timezone.")

    start_day = start.astimezone(timezone.utc).date()
    end_day = end.astimezone(timezone.utc).date()
    if start_day >= end_day:
        raise ValueError("Data interval start must be before its end.")
    return start_day, end_day


@contextmanager
def open_database() -> Iterator[psycopg.Connection]:
    """Mo ket noi PostgreSQL tu cac bien cau hinh .env va dong no sau khi xu ly."""
    connection = psycopg.connect(
        host=os.environ["POSTGRES_HOST"],
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", os.environ["POSTGRES_NAME"]),
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(connection: psycopg.Connection, setup_sql) -> None:
    """Khoi tao schema Bronze va Gold bang SQL Postgres."""
    with connection.cursor() as cursor:
        cursor.execute(setup_sql.read_text(encoding="utf-8"))


def ingest_orders(
    connection: psycopg.Connection, start: datetime, end: datetime
) -> int:
    """Nap hai don hang mau moi ngay va bo qua neu khoa da ton tai."""
    first_day, end_day = _utc_dates(start, end)
    orders = []
    day = first_day
    while day < end_day:
        created_at = day.isoformat()
        orders.extend(
            [
                (f"order-{created_at}-1", created_at, 12.50, "COMPLETED"),
                (f"order-{created_at}-2", created_at, 7.50, "COMPLETED"),
            ]
        )
        day += timedelta(days=1)

    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO bronze_orders (order_id, created_at, amount, status)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (order_id) DO NOTHING
            """,
            orders,
        )
    return len(orders)


def validate_orders(
    connection: psycopg.Connection, start: datetime, end: datetime
) -> int:
    """Kiem tra du don hang hop le trong interval du lieu."""
    first_day, end_day = _utc_dates(start, end)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*),
                   SUM(CASE WHEN amount < 0 OR status != 'COMPLETED' THEN 1 ELSE 0 END)
            FROM bronze_orders
            WHERE created_at >= %s AND created_at < %s
            """,
            (first_day.isoformat(), end_day.isoformat()),
        )
        count, invalid = cursor.fetchone()
    expected = (end_day - first_day).days * 2
    if count != expected or invalid:
        raise ValueError(f"Expected {expected} valid orders; found {count}.")
    return count


def transform_gold(
    connection: psycopg.Connection,
    start: datetime,
    end: datetime,
    transform_sql,
) -> None:
    """Chay SQL tong hop du lieu Bronze thanh bang Gold."""
    first_day, end_day = _utc_dates(start, end)
    with connection.cursor() as cursor:
        cursor.execute(
            transform_sql.read_text(encoding="utf-8"),
            {
                "interval_start": first_day.isoformat(),
                "interval_end": end_day.isoformat(),
            },
        )


def check_gold(
    connection: psycopg.Connection, start: datetime, end: datetime
) -> int:
    """Xac nhan ban ghi Gold khop tong va so ngay mong doi."""
    first_day, end_day = _utc_dates(start, end)
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT order_count, gross_amount
            FROM gold_daily_sales
            WHERE sales_date >= %s AND sales_date < %s
            """,
            (first_day.isoformat(), end_day.isoformat()),
        )
        rows = cursor.fetchall()
    expected_days = (end_day - first_day).days
    if len(rows) != expected_days or any(
        count != 2 or float(amount) != 20.0 for count, amount in rows
    ):
        raise ValueError("Gold totals do not match the sample orders.")
    return len(rows)
