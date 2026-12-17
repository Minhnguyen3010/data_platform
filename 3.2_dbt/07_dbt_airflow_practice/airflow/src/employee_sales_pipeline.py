import os
import random
import re
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any


PROJECT_DIR = Path(__file__).resolve().parents[2]
BRONZE_SCHEMA = "p07_bronze"
VIETNAM_TZ = timezone(timedelta(hours=7), name="Asia/Ho_Chi_Minh")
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
CUSTOMER_CITIES = (
    "Hanoi",
    "Ho Chi Minh City",
    "Da Nang",
    "Can Tho",
    "Hue",
    "Hai Phong",
    "Nha Trang",
    "Vung Tau",
    "Quy Nhon",
    "Bien Hoa",
)
CUSTOMER_SEGMENTS = ("Consumer", "Corporate", "Small Business")
EMPLOYEE_DEPARTMENTS = ("Sales", "Operations", "Support", "Marketing")
PRODUCTS = (
    ("P001", "Notebook", 125.00),
    ("P002", "Desk Lamp", 80.00),
    ("P003", "Office Chair", 220.00),
    ("P004", "Monitor", 310.00),
    ("P005", "Keyboard", 45.00),
    ("P006", "Webcam", 95.00),
    ("P007", "Headset", 70.00),
    ("P008", "Printer", 180.00),
    ("P009", "USB Hub", 25.00),
    ("P010", "Microphone", 150.00),
)

# resolve_business_date: Lấy ngày kinh doanh từ một lần chạy Airflow theo giờ địa phương Việt Nam.
def resolve_business_date(
    data_interval_end: datetime | None,
    logical_date: datetime | None,
) -> date:
    """Resolve the business date from an Airflow run in Vietnam local time."""
    run_at = data_interval_end or logical_date
    if run_at is None or run_at.tzinfo is None:
        raise ValueError(
            "Airflow run needs a timezone-aware interval end or logical date."
        )
    return run_at.astimezone(VIETNAM_TZ).date()


# _dimension_rows: Xây dựng các bảng chiều demo ổn định mà không cần đọc các tệp seed.
def _dimension_rows() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Build stable demo dimensions without reading seed files."""
    customers = [
        {
            "customer_id": f"C{index:03d}",
            "first_name": f"Customer{index}",
            "last_name": "Demo",
            "email": f"customer{index:03d}@example.test",
            "city": CUSTOMER_CITIES[index - 1],
            "customer_segment": CUSTOMER_SEGMENTS[
                (index - 1) % len(CUSTOMER_SEGMENTS)
            ],
            "updated_at": "2026-01-01 00:00:00",
        }
        for index in range(1, 11)
    ]
    employees = [
        {
            "employee_id": f"E{index:03d}",
            "first_name": f"Employee{index}",
            "last_name": "Demo",
            "email": f"employee{index:03d}@example.test",
            "department": EMPLOYEE_DEPARTMENTS[
                (index - 1) % len(EMPLOYEE_DEPARTMENTS)
            ],
            "hire_date": f"2020-{(index - 1) % 12 + 1:02d}-01",
            "updated_at": "2026-01-01 00:00:00",
        }
        for index in range(1, 11)
    ]
    return customers, employees


def generate_daily_sales(business_date: date) -> list[dict[str, str]]:
    """Generate ten reproducible random sales for one Vietnam business date."""
    generator = random.Random(business_date.toordinal())
    updated_at = datetime.combine(business_date, time(12, 0))
    rows = []
    for row_number in range(1, 11):
        sale_id = business_date.toordinal() * 100 + row_number
        product_id, product_name, unit_price = generator.choice(PRODUCTS)
        rows.append(
            {
                "sale_id": str(sale_id),
                "order_id": f"SO{sale_id}",
                "sale_date": business_date.isoformat(),
                "customer_id": f"C{generator.randint(1, 10):03d}",
                "employee_id": f"E{generator.randint(1, 10):03d}",
                "product_id": product_id,
                "product_name": product_name,
                "quantity": str(generator.randint(1, 5)),
                "unit_price": f"{unit_price:.2f}",
                "discount_amount": f"{generator.choice((0, 5, 10, 15)):.2f}",
                "updated_at": (
                    updated_at + timedelta(minutes=row_number - 1)
                ).isoformat(sep=" "),
            }
        )
    return rows


def _upsert_rows(
    cursor: Any,
    table_name: str,
    columns: tuple[str, ...],
    key_column: str,
    rows: list[dict[str, str]],
) -> None:
    """Insert generated rows or update the matching business key on replay."""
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
    connection: Any, business_date: date
) -> tuple[int, int, int]:
    """Generate demo rows and upsert them into the isolated Bronze tables."""
    setup_sql = (PROJECT_DIR / "sql" / "01_create_bronze.sql").read_text(
        encoding="utf-8"
    )
    customers, employees = _dimension_rows()
    sales = generate_daily_sales(business_date)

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
    connection: Any, business_date: date
) -> tuple[int, int, int]:
    """Check dimensions and the ten generated sales for one business date."""
    expected_sales = {
        row["sale_id"] for row in generate_daily_sales(business_date)
    }

    with connection.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM p07_bronze.bronze_customers")
        customer_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM p07_bronze.bronze_employees")
        employee_count = cursor.fetchone()[0]
        cursor.execute(
            """
            SELECT sale_id
            FROM p07_bronze.bronze_sales
            WHERE sale_date = %s
            ORDER BY sale_id
            """,
            (business_date,),
        )
        actual_sales = {str(row[0]) for row in cursor.fetchall()}

    if customer_count < 10 or employee_count < 10:
        raise ValueError("Bronze customers and employees must each have 10 rows.")
    if actual_sales != expected_sales:
        raise ValueError(
            f"Bronze sales differ from the generated business-date rows: "
            f"expected {len(expected_sales)}, found {len(actual_sales)}."
        )
    return customer_count, employee_count, len(actual_sales)


def verify_gold(connection: Any, business_date: date) -> int:
    """Confirm Gold contains exactly the generated sales for one business date."""
    expected_sales = sorted(
        int(row["sale_id"]) for row in generate_daily_sales(business_date)
    )

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT sale_id
            FROM p07_gold.fact_sales
            WHERE sale_date = %s
            ORDER BY sale_id
            """,
            (business_date,),
        )
        actual_sales = [row[0] for row in cursor.fetchall()]

    if actual_sales != expected_sales:
        raise ValueError(
            f"Gold sales differ from the generated business-date rows: "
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
