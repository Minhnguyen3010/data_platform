# 4.2 Iceberg và Lakekeeper

Compose này chạy Lakekeeper, Trino và Spark; PostgreSQL được dùng lại từ stack
hiện có ở `1.4_linux_git_docker/docker/docker-compose.yml`. MicroCeph/RGW không
được triển khai trong Compose này vì cần cấu hình trên máy chủ Ceph.

## Yêu cầu

- Docker Engine và Docker Compose v2.23.1 trở lên (`configs.content`).
- PostgreSQL hiện có phải là phiên bản 15 trở lên và truy cập được từ container.
- RGW đã hoạt động; đã tạo bucket và S3 user có quyền đọc/ghi bucket.
- Các biến trong `.env` ở thư mục gốc đã có giá trị PostgreSQL và S3 phù hợp.

Thêm các biến ví dụ dưới đây vào `.env` gốc, thay giá trị theo môi trường:

```dotenv
LAKEKEEPER_PG_ENCRYPTION_KEY=replace_with_a_long_random_secret
LAKEKEEPER_POSTGRES_HOST=host.docker.internal
LAKEKEEPER_WAREHOUSE=default
LAKEKEEPER_VENDED_CREDENTIALS=false
S3_ENDPOINT_URL=http://host.docker.internal:7480
S3_REGION=us-east-1
S3_PATH_STYLE_ACCESS=true
S3_BUCKET=iceberg
S3_ACCESS_KEY_ID=replace_with_ceph_access_key
S3_SECRET_ACCESS_KEY=replace_with_ceph_secret_key
```

`LAKEKEEPER_POSTGRES_HOST` mặc định là `host.docker.internal`, phù hợp khi
PostgreSQL đang publish cổng 5432 trên máy chạy Docker. Nếu PostgreSQL ở máy
khác, đặt biến này thành hostname/IP mà container truy cập được. Nếu password
PostgreSQL chứa ký tự đặc biệt trong URL, đặt `LAKEKEEPER_DATABASE_URL` với
username/password đã URL-encode.

`S3_ENDPOINT_URL` phải là endpoint RGW mà cả Lakekeeper, Spark và Trino đều
truy cập được. Không dùng `localhost` trừ khi RGW thực sự chạy bên trong từng
container; trên Docker Desktop, `host.docker.internal` trỏ tới máy host.

## Khởi động

Chạy từ thư mục gốc repository để dùng `.env` hiện có:

```powershell
docker compose --env-file .env -f 1.4_linux_git_docker/docker/docker-compose.yml up -d db
docker compose --env-file .env -f 4.2_iceberg_lakekeeper/docker-compose.yml up -d
```

- Lakekeeper UI: <http://localhost:8181/ui/>
- Trino: <http://localhost:8089>
- Spark chạy trong container; mở Spark SQL bằng:

```powershell
docker compose --env-file .env -f 4.2_iceberg_lakekeeper/docker-compose.yml exec spark /opt/spark/bin/spark-sql
```

Lakekeeper dùng chung database PostgreSQL được chỉ định bởi `POSTGRES_NAME` và
tạo các bảng metadata riêng trong database đó. Đây là cấu hình lab; production
nên cấp riêng database/user cho Lakekeeper.

Lakekeeper chạy với `AUTHZ_BACKEND=allowall` để thuận tiện cho lab, không bật
xác thực người dùng. Cổng chỉ bind trên `127.0.0.1`; không mở stack này trực
tiếp ra mạng công cộng.

## Tạo Iceberg warehouse

Sau khi các container healthy, mở Lakekeeper UI, bootstrap catalog nếu được yêu
cầu, rồi tạo warehouse với các giá trị:

- Warehouse name: giá trị `LAKEKEEPER_WAREHOUSE` (mặc định `default`).
- Storage type: S3; bucket: giá trị `S3_BUCKET`.
- Endpoint, region, access key và secret key: các giá trị `S3_*` trong `.env`.
- Path-style access: bật cho RGW nếu endpoint của Ceph được cấu hình theo kiểu
  path.
- Flavor: S3-compatible.

Để ưu tiên vended credentials, chỉ bật `LAKEKEEPER_VENDED_CREDENTIALS=true` sau
khi đã cấu hình và xác nhận STS/AssumeRole của RGW hoạt động; đồng thời bật STS
và khai báo role phù hợp trong cấu hình warehouse của Lakekeeper. Nếu RGW không
hỗ trợ STS, giữ giá trị `false`; Trino dùng S3 credentials đã cấu hình và
Lakekeeper vẫn có thể dùng remote signing nếu engine/storage profile hỗ trợ.
Không đưa credentials thật vào Git.

## Kiểm tra nhanh

Kiểm tra catalog bằng Trino CLI:

```powershell
docker compose --env-file .env -f 4.2_iceberg_lakekeeper/docker-compose.yml exec trino trino --server http://localhost:8080 --catalog iceberg --execute "SHOW SCHEMAS"
```

Trong Spark SQL, kiểm tra kết nối:

```sql
SHOW NAMESPACES IN lakekeeper;
```

Lần đầu Spark chạy có thể cần Internet để tải Iceberg runtime và AWS bundle từ
Maven Central.

Nếu truy vấn lỗi do chưa tạo warehouse, quay lại Lakekeeper UI và kiểm tra
bucket, endpoint, credentials cùng quyền đọc/ghi trên bucket.

## Dừng dịch vụ

```powershell
docker compose --env-file .env -f 4.2_iceberg_lakekeeper/docker-compose.yml down
```

Lệnh trên không dừng hoặc xóa PostgreSQL hiện có.
