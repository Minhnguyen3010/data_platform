# 07 — Bài tập tổng hợp Airflow + dbt: Employee & Sales

Project kết hợp Airflow 3.1 và dbt trên PostgreSQL. Airflow nạp Bronze theo
data interval, kiểm tra dữ liệu, chạy dbt, xác nhận Gold rồi phát Asset.
DAG hạ nguồn nghe Asset và upsert báo cáo ngày. Dữ liệu mẫu có ít nhất 10 dòng
và 7 cột cho mỗi bảng Bronze.

![Luồng Airflow và dbt](flow.svg)

## Luồng bảng

| Layer | PostgreSQL schema | Bảng |
|---|---|---|
| Bronze | `p07_bronze` | `bronze_customers`, `bronze_employees`, `bronze_sales` |
| Staging | `p07_staging` | `stg_customers`, `stg_employees`, `stg_sales` |
| Snapshot | `p07_snapshots` | `dim_customer` (SCD Type 2) |
| Gold | `p07_gold` | `fact_sales` (incremental, `merge`) |
| Consumer | `p07_consumer` | `daily_sales_report` |

Profile dbt đặt schema gốc riêng là `p07`; dbt ghép schema gốc với schema
từng layer. Vì vậy các bảng bài tập không trùng các bảng `raw`, `staging`,
`marts` hay `snapshots` của những project khác trong cùng database.

## Thành phần

- `airflow/dags/employee_sales_dags.py`: DAG upstream theo ngày và DAG
  downstream được kích hoạt bằng Asset.
- `airflow/src/employee_sales_pipeline.py`: nạp/kiểm tra Bronze, xác nhận
  Gold và upsert báo cáo.
- `sql/01_create_bronze.sql`: tạo các bảng Bronze và khóa chống trùng.
- `dbt_project.yml`, `models/`, `snapshots/`, `macros/`: staging, snapshot,
  fact incremental, data tests và unit test tính doanh thu.
- `tests/`: kiểm tra xử lý data interval và dữ liệu dùng cho backfill 7 ngày.

`fact_sales` dùng `sale_id` làm khóa upsert. Incremental model đọc lại cửa sổ
7 ngày gần watermark để có thể cập nhật an toàn khi chạy lại backfill. Bảng
báo cáo hạ nguồn dùng `sales_date` làm khóa và upsert thay vì append.

## Phân biệt schema với project khác

Không chỉ đổi tên DAG: các bảng thực sự nằm trong namespace riêng `p07_*`.
Tên cơ sở `p07` được khai báo trong `profiles/profiles.yml`; project đặt schema
riêng cho Bronze, staging, Gold và snapshot. Các bảng dùng tên nghiệp vụ rõ
ràng bên trong các schema này.

## Chạy Airflow

Từ thư mục gốc repository, bảo đảm `.env` đã có PostgreSQL và Airflow settings
được cấu hình. Compose dùng chung Airflow stack và database PostgreSQL `db`;
project này được mount riêng tại `/opt/airflow/dags/dbt`:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml up -d --build airflow-apiserver airflow-scheduler airflow-dag-processor airflow-worker airflow-triggerer
```

Image Airflow cài `psycopg` theo constraints của Airflow. Để tránh xung đột
dependency (`protobuf`) giữa constraints này và `dbt-postgres 1.11.0`, dbt được
cài trong virtualenv riêng `/home/airflow/dbt-venv` và DAG gọi đúng executable
trong môi trường đó.

Mở Airflow UI, bật `p07_employee_sales_pipeline`, sau đó trigger để xem task
chạy tuần tự:

```text
ingest_bronze → validate_bronze → exercise_retry → run_dbt → confirm_gold
```

`confirm_gold` chỉ phát Asset sau khi xác nhận giao dịch trong interval đã có
đủ và không trùng. DAG `p07_sales_gold_consumer` được scheduler kích hoạt từ
Asset đó.

Để cố ý làm `exercise_retry` lỗi một lần, trigger upstream trong UI với logical
date `2026-01-05` và cấu hình JSON
`{"simulate_failure_once": true}`. Lần đầu task báo lỗi, Airflow retry và lần
sau thành công; xem attempt và log của task trong UI. Dùng logical date có dữ
liệu để ingestion không bị rỗng.

## Backfill 7 ngày và kiểm tra không trùng

Seed có 2 giao dịch mỗi ngày từ 5 đến 11/01/2026. Chạy backfill ngày đó:

```powershell
docker compose --env-file .env --profile airflow -f 1.4_linux_git_docker\docker\docker-compose.yml exec airflow-scheduler airflow backfill create --dag-id p07_employee_sales_pipeline --from-date 2026-01-05 --to-date 2026-01-11 --reprocess-behavior completed
```

Chạy lại cùng lệnh để kiểm tra tính lặp an toàn. `max_active_runs=1` giữ các
interval theo thứ tự; ingestion dùng `ON CONFLICT`, còn fact và báo cáo dùng
upsert theo khóa nghiệp vụ.

Kiểm tra Gold: kết quả mong đợi là `(14, 14)` — 14 giao dịch và 14 `sale_id`
duy nhất. Truy vấn dưới đây không được trả về dòng nào:

```sql
SELECT sale_id, COUNT(*)
FROM p07_gold.fact_sales
WHERE sale_date >= DATE '2026-01-05'
  AND sale_date < DATE '2026-01-12'
GROUP BY sale_id
HAVING COUNT(*) > 1;
```

Kiểm tra bảng consumer: có 7 ngày, mỗi ngày một dòng; truy vấn nhóm theo
`sales_date` không được có kết quả trùng.

```sql
SELECT COUNT(*), COUNT(DISTINCT sales_date)
FROM p07_consumer.daily_sales_report
WHERE sales_date >= DATE '2026-01-05'
  AND sales_date < DATE '2026-01-12';

SELECT sales_date, COUNT(*)
FROM p07_consumer.daily_sales_report
WHERE sales_date >= DATE '2026-01-05'
  AND sales_date < DATE '2026-01-12'
GROUP BY sales_date
HAVING COUNT(*) > 1;
```

Kết quả mong đợi lần lượt là `(7, 7)` và không có dòng nào.

Airflow có thể xử lý Asset event từ backfill khác nhau tùy phiên bản/cấu hình.
Kiểm tra Asset Events và lịch sử DAG hạ nguồn sau backfill. Nếu backfill không
phát event, chạy lại upstream cho một ngày mẫu và xác nhận `confirm_gold` phát
Asset, rồi quan sát DAG hạ nguồn được scheduler kích hoạt.

## Chạy test cục bộ

Các test dữ liệu Python không cần Airflow hoặc kết nối PostgreSQL:

```powershell
python -m pytest 3.2_dbt\07_dbt_airflow_practice\tests -q
```

Để chạy riêng dbt trên máy, cài dependencies theo
`3.2_dbt/README.md`, bảo đảm PostgreSQL đang chạy, rồi từ thư mục gốc:

```powershell
Set-Location 3.2_dbt\07_dbt_airflow_practice
$env:DBT_PROFILES_DIR = (Resolve-Path profiles).Path
dotenv -f ..\..\.env run -- dbt seed --target postgres
dotenv -f ..\..\.env run -- dbt build --exclude resource_type:seed --target postgres
```

`dbt seed` ở chế độ độc lập nạp toàn bộ fixture; DAG Airflow thì nạp theo từng
data interval và bỏ qua dbt seeds khi gọi `dbt build`.

## Tự kiểm tra dbt

- **`merge`** phù hợp để cập nhật/chèn từng dòng theo khóa duy nhất; được dùng
  cho `fact_sales`. Cần dbt-postgres tương thích và PostgreSQL 15 trở lên.
- **`insert_overwrite`** hữu ích khi thay toàn bộ partition của bảng lớn, nhưng
  không nằm trong strategy được dbt-postgres hỗ trợ cho project này.
- **Unit test** kiểm tra phép tính doanh thu trên fixture đầu vào/kết quả kỳ
  vọng; **data test** kiểm tra dữ liệu đã tạo trong warehouse, như khóa null,
  trùng hoặc quan hệ không hợp lệ.
