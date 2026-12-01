import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator


def resolve_data_interval(
    start: datetime | None,
    end: datetime | None,
    logical_date: datetime | None,
) -> tuple[datetime, datetime]:
    """Chuẩn hóa interval chạy thành khoảng thời gian dữ liệu hợp lệ."""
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
    """Kiểm tra timezone và chuyển interval về ngày UTC."""
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Airflow data intervals must include a timezone.")

    start_day = start.astimezone(timezone.utc).date()
    end_day = end.astimezone(timezone.utc).date()
    if start_day >= end_day:
        raise ValueError("Data interval start must be before its end.")
    return start_day, end_day


def database_path() -> Path:
    """Trả về đường dẫn SQLite dùng chung cho pipeline."""
    output_dir = Path(
        os.environ.get(
            "AIRFLOW_LAB_OUTPUT_DIR",
            str(Path(__file__).resolve().parents[1] / "output"),
        )
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir / "gold_sales.sqlite"


@contextmanager
def open_database(path: Path) -> Iterator[sqlite3.Connection]:
    """Mở kết nối SQLite và luôn đóng kết nối sau khi xử lý."""
    connection = sqlite3.connect(path)
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def initialize_database(connection: sqlite3.Connection, setup_sql: Path) -> None:
    """Khởi tạo schema và dữ liệu mẫu từ file SQL."""
    connection.executescript(setup_sql.read_text(encoding="utf-8"))


def ingest_orders(
    connection: sqlite3.Connection, start: datetime, end: datetime
) -> int:
    """Nạp hai đơn hàng mẫu cho mỗi ngày, tránh trùng bằng khóa chính."""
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

    connection.executemany(
        "INSERT OR IGNORE INTO bronze_orders VALUES (?, ?, ?, ?)",
        orders,
    )
    return len(orders)


def validate_orders(
    connection: sqlite3.Connection, start: datetime, end: datetime
) -> int:
    """Kiểm tra đủ đơn hàng hợp lệ trong interval dữ liệu."""
    first_day, end_day = _utc_dates(start, end)
    count, invalid = connection.execute(
        """
        SELECT COUNT(*),
               SUM(CASE WHEN amount < 0 OR status != 'COMPLETED' THEN 1 ELSE 0 END)
        FROM bronze_orders
        WHERE created_at >= ? AND created_at < ?
        """,
        (first_day.isoformat(), end_day.isoformat()),
    ).fetchone()
    expected = (end_day - first_day).days * 2
    if count != expected or invalid:
        raise ValueError(f"Expected {expected} valid orders; found {count}.")
    return count


def transform_gold(
    connection: sqlite3.Connection,
    start: datetime,
    end: datetime,
    transform_sql: Path,
) -> None:
    """Chạy SQL tổng hợp dữ liệu Gold theo interval UTC."""
    first_day, end_day = _utc_dates(start, end)
    connection.execute(
        transform_sql.read_text(encoding="utf-8"),
        {
            "interval_start": first_day.isoformat(),
            "interval_end": end_day.isoformat(),
        },
    )


def check_gold(
    connection: sqlite3.Connection, start: datetime, end: datetime
) -> int:
    """Xác nhận bản ghi Gold khớp số ngày và tổng đơn hàng mong đợi."""
    first_day, end_day = _utc_dates(start, end)
    rows = connection.execute(
        """
        SELECT order_count, gross_amount
        FROM gold_daily_sales
        WHERE sales_date >= ? AND sales_date < ?
        """,
        (first_day.isoformat(), end_day.isoformat()),
    ).fetchall()
    expected_days = (end_day - first_day).days
    if len(rows) != expected_days or any(
        count != 2 or amount != 20.0 for count, amount in rows
    ):
        raise ValueError("Gold totals do not match the sample orders.")
    return len(rows)
