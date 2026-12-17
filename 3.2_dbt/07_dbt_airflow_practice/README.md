# 07 — Bài tập tổng hợp Airflow + dbt: Employee & Sales

Project kết hợp Airflow 3.1 và dbt trên PostgreSQL. Hai DAG độc lập mô phỏng
nguồn và pipeline xử lý: DAG nguồn lúc 12:00 giờ Việt Nam tạo 10 giao dịch
ngẫu nhiên rồi upsert vào Bronze; DAG xử lý lúc 00:00 ngày hôm sau, lấy dữ
liệu ngày trước đó để kiểm tra Bronze, chạy dbt, xác nhận Gold rồi phát Asset.
DAG hạ nguồn nghe Asset và upsert báo cáo ngày. Các bảng customer và employee
demo có 10 dòng ổn định; không cần CSV.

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

- `airflow/dags/daily_bronze_generator.py`: DAG tạo dữ liệu chạy lúc 12:00.
- `airflow/dags/employee_sales_pipeline_dag.py`: DAG xử lý chạy lúc 00:00 ngày
  hôm sau theo giờ Việt Nam.
- `airflow/dags/sales_gold_consumer.py`: DAG consumer được kích hoạt bằng Asset.
- `airflow/src/employee_sales_pipeline.py`: sinh giao dịch demo, upsert/kiểm
  tra Bronze, xác nhận Gold và upsert báo cáo.
- `sql/01_create_bronze.sql`: tạo các bảng Bronze và khóa chống trùng.
- `dbt_project.yml`, `models/`, `snapshots/`, `macros/`: staging, snapshot,
  fact incremental, data tests và unit test tính doanh thu.
- `tests/`: kiểm tra ngày nghiệp vụ theo giờ Việt Nam và dữ liệu sinh lặp an toàn.

Mỗi ngày có 10 giao dịch với ID được tạo từ ngày nghiệp vụ và số thứ tự.
Random generator được seed theo ngày nên retry hoặc chạy lại cùng ngày tạo
đúng cùng dữ liệu; Bronze và `fact_sales` dùng khóa upsert để không thêm trùng.
Incremental model đọc lại cửa sổ 7 ngày gần watermark. Bảng báo cáo hạ nguồn
dùng `sales_date` làm khóa và upsert thay vì append.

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

Mở Airflow UI và bật cả `p07_daily_bronze_generator` lẫn
`p07_employee_sales_pipeline`. Cả hai dùng timezone `Asia/Ho_Chi_Minh`.
DAG nguồn chạy lúc 12:00 và chỉ tạo/nạp dữ liệu Bronze:

```text
generate_and_ingest_bronze
```

DAG xử lý chạy lúc 00:00, lấy dữ liệu Bronze của ngày hôm trước rồi chạy tuần tự:

```text
validate_bronze → exercise_retry → run_dbt → confirm_gold
```

`confirm_gold` chỉ phát Asset sau khi xác nhận đủ 10 giao dịch và không trùng
cho ngày nghiệp vụ. DAG `p07_sales_gold_consumer` được kích hoạt từ Asset đó.

Để cố ý làm `exercise_retry` lỗi một lần, trigger upstream trong UI với cấu hình
JSON `{"simulate_failure_once": true}`. Lần đầu task báo lỗi, Airflow retry và
lần sau thành công; dữ liệu Bronze được upsert theo ID nên chạy lại cùng ngày
không sinh giao dịch trùng.

## Kiểm tra dữ liệu daily và tính lặp an toàn

DAG nguồn tạo 10 giao dịch cho ngày chạy lúc 12:00. DAG xử lý chạy lúc 00:00
ngày hôm sau, dùng ngày bắt đầu của data interval làm ngày nghiệp vụ để kiểm
tra đủ dữ liệu trước khi chạy dbt. `max_active_runs=1` giới hạn
mỗi DAG một run đồng thời; Bronze, fact và báo cáo đều upsert theo khóa nghiệp
vụ. Có thể chạy lại DAG nguồn cùng ngày để kiểm tra rằng số giao dịch không
tăng thêm.

Kiểm tra Gold cho một ngày cụ thể; kết quả mong đợi là `(10, 10)`:

```sql
SELECT COUNT(*), COUNT(DISTINCT sale_id)
FROM p07_gold.fact_sales
WHERE sale_date = DATE '2026-12-14';

SELECT sale_id, COUNT(*)
FROM p07_gold.fact_sales
WHERE sale_date = DATE '2026-12-14'
GROUP BY sale_id
HAVING COUNT(*) > 1;
```

Truy vấn trùng không được trả về dòng nào. Sau khi consumer DAG chạy, báo cáo
ngày đó có một dòng và tổng 10 giao dịch:

```sql
SELECT COUNT(*), COUNT(DISTINCT sales_date), SUM(sale_count)
FROM p07_consumer.daily_sales_report
WHERE sales_date = DATE '2026-12-14';
```

Kết quả mong đợi là `(1, 1, 10)`.

## Chạy test cục bộ

Các test dữ liệu Python không cần Airflow hoặc kết nối PostgreSQL:

```powershell
python -m pytest 3.2_dbt\07_dbt_airflow_practice\tests -q
```

Để chạy riêng dbt trên máy, cài dependencies theo
`3.2_dbt/README.md`, bảo đảm Bronze đã có dữ liệu, rồi từ thư mục gốc:

```powershell
Set-Location 3.2_dbt\07_dbt_airflow_practice
$env:DBT_PROFILES_DIR = (Resolve-Path profiles).Path
dotenv -f ..\..\.env run -- dbt build --target postgres
```

Bronze được DAG Airflow tạo trực tiếp trong PostgreSQL; project không còn dùng
CSV seeds.

## Tự kiểm tra dbt

- **`merge`** phù hợp để cập nhật/chèn từng dòng theo khóa duy nhất; được dùng
  cho `fact_sales`. Cần dbt-postgres tương thích và PostgreSQL 15 trở lên.
- **`insert_overwrite`** hữu ích khi thay toàn bộ partition của bảng lớn, nhưng
  không nằm trong strategy được dbt-postgres hỗ trợ cho project này.
- **Unit test** kiểm tra phép tính doanh thu trên fixture đầu vào/kết quả kỳ
  vọng; **data test** kiểm tra dữ liệu đã tạo trong warehouse, như khóa null,
  trùng hoặc quan hệ không hợp lệ.
