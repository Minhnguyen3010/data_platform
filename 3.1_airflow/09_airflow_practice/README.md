# Lab 09 — Airflow thực hành: pipeline tới Gold

Lab dùng dữ liệu mẫu trong SQLite để tập trung vào luồng Airflow, không cần
cài thêm database.

## Luồng dữ liệu

```text
ingest → validate → transform bằng SQL → confirm Gold
                                      ↓
                              phát Asset event
                                      ↓
                         DAG downstream chạy
```

- `ingest`: tạo 2 đơn hàng mẫu cho mỗi ngày.
- `validate`: kiểm tra đủ đơn hàng và dữ liệu hợp lệ.
- `transform`: chạy SQL tổng hợp vào bảng Gold.
- `confirm_gold`: kiểm tra bảng Gold rồi phát Asset.
- `gold_sales_downstream`: được lập lịch bởi Asset của bảng Gold.

Chạy lại không sinh dòng trùng vì `order_id` là khóa chính và ingestion dùng
`INSERT OR IGNORE`; bảng Gold có khóa chính `sales_date` và SQL cập nhật ngày
đã tồn tại.

## Chạy DAG và backfill

Khởi động Airflow theo hướng dẫn ở [README của Airflow](../README.md), bật DAG
`gold_sales_pipeline` trên giao diện Airflow và trigger một lần. Xem Graph để
theo dõi bốn task chạy tuần tự; khi `confirm_gold` thành công, DAG
`gold_sales_downstream` sẽ được scheduler kích hoạt theo Asset.

Khi trigger thủ công tạo interval rỗng, pipeline dùng ngày UTC của `logical_date`
làm một ngày dữ liệu `[00:00, 00:00 ngày kế tiếp)`. Interval của lịch và backfill
được giữ nguyên.

Để chạy backfill cho 7 ngày từ 01/01 đến 07/01/2025, chạy lệnh sau từ thư mục
gốc repository. Chạy lệnh lần thứ hai để kiểm tra chạy lại an toàn:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml exec airflow-scheduler airflow backfill create --dag-id gold_sales_pipeline --from-date 2025-01-01 --to-date 2025-01-07 --reprocess-behavior completed
```

Sau khi cả hai lượt hoàn tất, kiểm tra dữ liệu:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml exec airflow-worker python -c 'import sqlite3; c=sqlite3.connect("/opt/airflow/output/gold_sales.sqlite"); print(c.execute("SELECT COUNT(*), COUNT(DISTINCT sales_date), SUM(order_count), ROUND(SUM(gross_amount), 2) FROM gold_daily_sales WHERE sales_date >= ? AND sales_date < ?", ("2025-01-01", "2025-01-08")).fetchone())'
```

Kết quả mong đợi: `(7, 7, 14, 140.0)` — 7 ngày Gold, không trùng ngày,
14 đơn hàng.

Chạy test kiểm tra idempotency từ thư mục gốc:

```powershell
python -m pytest 3.1_airflow\09_airflow_practice\tests -q
```
