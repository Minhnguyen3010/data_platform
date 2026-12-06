import csv
import os
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any


PROJECT_DIR = Path(__file__).resolve().parents[2]
BRONZE_SCHEMA = "p07_bronze"
CUSTOMER_COLUMNS = (
    "customer_id",
    "first_name",
    "last_name",
    "email",
    "city",
    "customer_segment",
    "updated_at",
)
EMPLOYEE_COLUMNS = (
    "employee_id",
    "first_name",
    "last_name",
    "email",
    "department",
    "hire_date",
    "updated_at",
)
SALE_COLUMNS = (
    "sale_id",
    "order_id",
    "sale_date",
    "customer_id",
    "employee_id",
    "product_id",
    "product_name",
    "quantity",
    "unit_price",
    "discount_amount",
    "updated_at",
)


def resolve_data_interval(
    start: datetime | None,
    end: datetime | None,
    logical_date: datetime | None,
) -> tuple[datetime, datetime]:
    """Resolve an Airflow interval, using its logical date for manual runs."""
    if start is None or end is None:
        raise ValueError("Airflow did not provide data interval boundaries.")
    if start != end:
        if start.tzinfo is None or end.tzinfo is None or start >= end:
            raise ValueError("Airflow data interval must be valid and timezone-aware.")
        return start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    if logical_date is None or logical_date.tzinfo is None:
        raise ValueError("A manual run needs a timezone-aware logical date.")

    run_day = logical_date.astimezone(timezone.utc).date()
    day_start = datetime.combine(run_day, time.min, timezone.utc)
    return day_start, day_start + timedelta(days=1)


def _read_csv(file_name: str) -> list[dict[str, str]]:
    """Read one checked-in Bronze fixture without changing the source file."""
    path = PROJECT_DIR / "seeds" / file_name
    with path.open(newline="", encoding="utf-8") as csv_file:
        return list(csv.DictReader(csv_file))


def sales_rows_for_interval(
    start: datetime, end: datetime
) -> list[dict[str, str]]:
    """Select only sales whose business date belongs to the Airflow interval."""
    if start.tzinfo is None or end.tzinfo is None or start >= end:
        raise ValueError("A valid timezone-aware interval is required.")

    start_date = start.astimezone(timezone.utc).date()
    end_date = end.astimezone(timezone.utc).date()
    return [
        row
        for row in _read_csv("bronze_sales.csv")
        if start_date <= date.fromisoformat(row["sale_date"]) < end_date
    ]


def _upsert_rows(
    cursor: Any,
    table_name: str,
    columns: tuple[str, ...],
    key_column: str,
    rows: list[dict[str, str]],
) -> None:
    """Insert fixture rows or update the matching business key on replay."""
    identifier = re.compile(r"^[a-z_][a-z0-9_]*$")
    if not identifier.fullmatch(table_name) or any(
        not identifier.fullmatch(column) for column in columns
    ):
        raise ValueError("Unsafe SQL identifier in Bronze ingestion.")

    column_sql = ", ".join(columns)
    placeholders = ", ".join(["%s"] * len(columns))
    updates = ", ".join(
        f"{column} = EXCLUDED.{column}"
        for column in columns
        if column != key_column
    )
    statement = (
        f"INSERT INTO {BRONZE_SCHEMA}.{table_name} ({column_sql}) "
        f"VALUES ({placeholders}) ON CONFLICT ({key_column}) "
        f"DO UPDATE SET {updates}"
    )
    cursor.executemany(
        statement,
        [tuple(row[column] for column in columns) for row in rows],
    )


def ingest_bronze(
    connection: Any, start: datetime, end: datetime
) -> tuple[int, int, int]:
    """Load dimensions and the interval's sales into isolated Bronze tables."""
    setup_sql = (PROJECT_DIR / "sql" / "01_create_bronze.sql").read_text(
        encoding="utf-8"
    )
    customers = _read_csv("bronze_customers.csv")
    employees = _read_csv("bronze_employees.csv")
    sales = sales_rows_for_interval(start, end)
    if not sales:
        raise ValueError("No Bronze sales exist for this data interval.")

    with connection.cursor() as cursor:
        cursor.execute(setup_sql)
        _upsert_rows(
            cursor,
            "bronze_customers",
            CUSTOMER_COLUMNS,
            "customer_id",
            customers,
        )
        _upsert_rows(
            cursor,
            "bronze_employees",
            EMPLOYEE_COLUMNS,
            "employee_id",
            employees,
        )
        _upsert_rows(cursor, "bronze_sales", SALE_COLUMNS, "sale_id", sales)
    return len(customers), len(employees), len(sales)


def validate_bronze(
    connection: Any, start: datetime, end: datetime
) -> tuple[int, int, int]:
    """Check dimension seed sizes and that this interval's sales arrived once."""
    expected_sales = {
        row["sale_id"] for row in sales_rows_for_interval(start, end)
    }
    start_date = start.astimezone(timezone.utc).date()
    end_date = end.astimezone(timezone.utc).date()

    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM p07_bronze.bronze_customers")
        customer_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM p07_bronze.bronze_employees")
        employee_count = cursor.fetchone()[0]
        cursor.execute(
            """
            SELECT sale_id
            FROM p07_bronze.bronze_sales
            WHERE sale_date >= %s AND sale_date < %s
            ORDER BY sale_id
            """,
            (start_date, end_date),
        )
        actual_sales = {str(row[0]) for row in cursor.fetchall()}

    if customer_count < 10 or employee_count < 10:
        raise ValueError("Bronze customers and employees must each have 10 rows.")
    if actual_sales != expected_sales:
        raise ValueError(
            f"Bronze sales differ from the interval fixture: "
            f"expected {len(expected_sales)}, found {len(actual_sales)}."
        )
    return customer_count, employee_count, len(actual_sales)


def verify_gold(
    connection: Any, start: datetime, end: datetime
) -> int:
    """Confirm Gold contains exactly the expected unique sales for the interval."""
    expected_sales = sorted(
        int(row["sale_id"]) for row in sales_rows_for_interval(start, end)
    )
    start_date = start.astimezone(timezone.utc).date()
    end_date = end.astimezone(timezone.utc).date()

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT sale_id
            FROM p07_gold.fact_sales
            WHERE sale_date >= %s AND sale_date < %s
            ORDER BY sale_id
            """,
            (start_date, end_date),
        )
        actual_sales = [row[0] for row in cursor.fetchall()]

    if actual_sales != expected_sales:
        raise ValueError(
            f"Gold sales differ from the interval fixture: "
            f"expected {expected_sales}, found {actual_sales}."
        )
    return len(actual_sales)


def refresh_downstream_report(connection: Any) -> int:
    """Upsert daily Gold totals so repeated Asset runs do not duplicate dates."""
    with connection.cursor() as cursor:
        cursor.execute(
            "CREATE SCHEMA IF NOT EXISTS p07_consumer"
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS p07_consumer.daily_sales_report (
                sales_date date PRIMARY KEY,
                sale_count integer NOT NULL,
                gross_revenue numeric(14, 2) NOT NULL,
                net_revenue numeric(14, 2) NOT NULL,
                refreshed_at timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        cursor.execute(
            """
            INSERT INTO p07_consumer.daily_sales_report (
                sales_date,
                sale_count,
                gross_revenue,
                net_revenue,
                refreshed_at
            )
            SELECT
                sale_date,
                COUNT(*),
                SUM(gross_revenue),
                SUM(net_revenue),
                CURRENT_TIMESTAMP
            FROM p07_gold.fact_sales
            GROUP BY sale_date
            ON CONFLICT (sales_date) DO UPDATE SET
                sale_count = EXCLUDED.sale_count,
                gross_revenue = EXCLUDED.gross_revenue,
                net_revenue = EXCLUDED.net_revenue,
                refreshed_at = EXCLUDED.refreshed_at
            """
        )
        return cursor.rowcount


def open_postgres_connection() -> Any:
    """Open PostgreSQL using Airflow container environment configuration."""
    import psycopg

    host = os.environ.get("DBT_POSTGRES_HOST") or os.environ.get("POSTGRES_HOST")
    database = os.environ.get("POSTGRES_NAME")
    user = os.environ.get("POSTGRES_USER")
    password = os.environ.get("POSTGRES_PASSWORD")
    port = os.environ.get(
        "DBT_POSTGRES_PORT", os.environ.get("POSTGRES_PORT", "5432")
    )
    missing = [
        name
        for name, value in (
            ("PostgreSQL host", host),
            ("PostgreSQL database", database),
            ("PostgreSQL user", user),
            ("PostgreSQL password", password),
        )
        if not value
    ]
    if missing:
        raise RuntimeError("Missing connection configuration: " + ", ".join(missing))

    return psycopg.connect(
        host=host,
        port=int(port),
        dbname=database,
        user=user,
        password=password,
    )
