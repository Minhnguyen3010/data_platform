# 3.2 — SQL transformation với dbt

Lab tập trung vào thành phần có thể triển khai bằng code: project/dbt models,
dependency `source()`/`ref()`, incremental, snapshot SCD2, data/unit tests,
documentation, lineage, packages và cấu hình adapter/CI. Không lặp lại phần
khái niệm thuần lý thuyết.

## Cấu trúc

```text
3.2_dbt/
├── 01_project/          # Project notes và seed CSV
├── 02_models/           # staging → intermediate → marts
├── 03_incremental/      # Incremental event model
├── 04_snapshots/        # Customer history snapshot
├── 05_tests/            # Singular tests
├── 06_adapters/         # Profile mẫu, adapter requirements và CI notes
├── 07_dbt_airflow_practice/ # Bài tập kết hợp Airflow + dbt cho Employee & Sales
├── dbt_project.yml
├── packages.yml
└── requirements.txt
```

## Môi trường và cách gọi dbt

Target mặc định là PostgreSQL, chạy bằng dbt CLI trong virtual environment.
PostgreSQL cần đang chạy, có thể là PostgreSQL cài trên máy hoặc service
`db` trong Docker Compose; dbt không cần chạy trong Docker. Trino/Spark chỉ
cần khi chủ động chọn target tương ứng.

Tạo venv ở thư mục gốc repository, cài adapter rồi khởi động PostgreSQL bằng
Docker Compose nếu chưa có server riêng:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r 3.2_dbt\requirements.txt
docker compose --env-file .env -f 1.4_linux_git_docker\docker\docker-compose.yml up -d db
Set-Location 3.2_dbt
if (-not (Test-Path 06_adapters\profiles\profiles.yml)) {
    Copy-Item 06_adapters\profiles\profiles.yml.example 06_adapters\profiles\profiles.yml
}
$env:DBT_PROFILES_DIR = (Resolve-Path 06_adapters\profiles).Path
dotenv -f ..\.env run -- dbt debug --target postgres
dotenv -f ..\.env run -- dbt deps
dotenv -f ..\.env run -- dbt seed --target postgres
dotenv -f ..\.env run -- dbt build --exclude resource_type:seed --target postgres
```

Ba cách phổ biến để gọi dbt sau khi cài:

1. **Terminal đã activate venv:** gọi trực tiếp `dbt build`, `dbt run`, v.v.
2. **Không activate venv:** từ thư mục `3.2_dbt`, gọi executable:

   ```powershell
   dotenv -f ..\.env run -- ..\.venv\Scripts\dbt.exe build --target postgres
   ```

3. **VS Code:** chọn interpreter `.venv\Scripts\python.exe` bằng
   *Python: Select Interpreter*, mở terminal mới rồi chạy các lệnh dbt như
   cách 1.

`dbt seed` nạp CSV vào schema raw trong PostgreSQL. Sau đó `dbt build` là cách
chạy tổng hợp, gồm models, snapshots và tests được chọn. Các lệnh thường dùng:

```powershell
dotenv -f ..\.env run -- dbt run --select fct_daily_sales --target postgres
dotenv -f ..\.env run -- dbt test --select fct_daily_sales --target postgres
dotenv -f ..\.env run -- dbt snapshot --target postgres
dotenv -f ..\.env run -- dbt docs generate --target postgres
dotenv -f ..\.env run -- dbt docs serve --host 127.0.0.1
```

`dbt run` chỉ chạy models (không seed, snapshot hoặc test); dùng khi dependency
đã được tạo sẵn. `dbt build` phù hợp hơn cho lần chạy đầy đủ. Nếu chạy lại từ
database sạch, hãy seed trước vì bảng raw được khai báo là `source()`.

Các giá trị kết nối PostgreSQL lấy từ biến `POSTGRES_HOST`, `POSTGRES_PORT`,
`POSTGRES_NAME`, `POSTGRES_USER`, `POSTGRES_PASSWORD` trong file `.env` ở thư
mục gốc. dbt không tự đọc `.env`; `dotenv -f ..\.env run --` nạp biến vào tiến
trình dbt. `DBT_SCHEMA` chọn schema đích (mặc định `dbt_dev`). Không commit
`.env`, và giữ credential riêng thay cho placeholder trong `.env.example`.
Seed cần được nạp riêng vì source tests không có dependency edge trực tiếp tới
các seed; sau đó build với `--exclude resource_type:seed`.

## Các mục thực hành

1. [Project, seeds và source](01_project/README.md)
2. [Models, layers, `ref()` và materialization](02_models/README.md)
3. [Incremental strategies](03_incremental/README.md)
4. [Snapshots SCD Type 2](04_snapshots/README.md)
5. [Data tests, unit tests, docs và lineage](05_tests/README.md)
6. [Adapters và CI](06_adapters/README.md)
7. [Bài tập kết hợp Airflow + dbt cho Employee & Sales](07_dbt_airflow_practice/README.md)

Packages được khai báo trong `packages.yml`: `dbt_utils` và
`metaplane/dbt_expectations`. Hãy chạy `dbt deps` trước build/test.

Profile Trino/Spark và strategy incrementals phụ thuộc phiên bản adapter, cấu
hình cluster/catalog và quyền tạo bảng; xem hướng dẫn adapter trước khi dùng
trên môi trường dùng chung.
