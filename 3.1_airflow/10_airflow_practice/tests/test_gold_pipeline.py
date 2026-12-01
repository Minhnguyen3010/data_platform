import sys
from datetime import datetime, timezone
from pathlib import Path

LAB_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB_DIR / "dags"))

from gold_pipeline import resolve_data_interval  # noqa: E402


def test_manual_run_uses_logical_date_when_interval_is_empty():
    logical_date = datetime(2025, 1, 2, 15, tzinfo=timezone.utc)

    start, end = resolve_data_interval(logical_date, logical_date, logical_date)

    assert start == datetime(2025, 1, 2, tzinfo=timezone.utc)
    assert end == datetime(2025, 1, 3, tzinfo=timezone.utc)


def test_scheduled_interval_is_unchanged():
    start = datetime(2025, 1, 2, tzinfo=timezone.utc)
    end = datetime(2025, 1, 3, tzinfo=timezone.utc)

    assert resolve_data_interval(start, end, start) == (start, end)
