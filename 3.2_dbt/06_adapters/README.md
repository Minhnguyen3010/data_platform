# 06 — Adapter, cấu hình môi trường và CI

`profiles.yml.example` mặc định dùng PostgreSQL; thông tin kết nối lấy từ `.env`
ở thư mục gốc. dbt không tự đọc file này, vì vậy các lệnh ví dụ dùng
`python-dotenv` CLI. PostgreSQL phải đang chạy; có thể bật service trong Compose
từ thư mục gốc:

```powershell
docker compose --env-file .env -f 1.4_linux_git_docker\docker\docker-compose.yml up -d db
```

Sau đó từ thư mục `3.2_dbt`:

```powershell
if (-not (Test-Path 06_adapters\profiles\profiles.yml)) {
    Copy-Item 06_adapters\profiles\profiles.yml.example 06_adapters\profiles\profiles.yml
}
$env:DBT_PROFILES_DIR = (Resolve-Path 06_adapters\profiles).Path
dotenv -f ..\.env run -- dbt debug --target postgres
```

`POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_NAME`, `POSTGRES_USER`,
`POSTGRES_PASSWORD` và tùy chọn `DBT_SCHEMA` được cấu hình trong `.env`.
`DBT_SCHEMA` mặc định là `dbt_dev`; seed và snapshot dùng các schema riêng
được dbt tạo theo schema đích.

Các target Trino và Spark vẫn là profile tùy chọn. Cài adapter tương ứng và
điền biến môi trường của adapter trước khi chọn chúng:

```powershell
python -m pip install -r 06_adapters\requirements-trino.txt
dotenv -f ..\.env run -- dbt debug --target trino
```

Điền `DBT_TRINO_HOST`, `DBT_TRINO_USER`, `DBT_TRINO_CATALOG` và
`DBT_TRINO_SCHEMA` trong `.env`. Với Spark, dùng
`python -m pip install -r 06_adapters\requirements-spark.txt`, đặt
`DBT_SPARK_HOST`/`DBT_SPARK_SCHEMA` trong `.env`, rồi chạy
`dotenv -f ..\.env run -- dbt debug --target spark`. Hãy giữ file
`profiles.yml` cá nhân ngoài version control nếu thêm thông tin xác thực.

Workflow `.github/workflows/dbt-ci.yml` khởi động PostgreSQL service, cài
adapter, tải packages rồi chạy `dbt build` trên pull request và push lên
`main`. Deploy tới Spark/Trino cần cấu hình riêng ở môi trường đích và secrets
trong CI; lab này không tự triển khai hoặc ghi credential.
